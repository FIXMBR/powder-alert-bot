"""python -m powder [--dry-run] [--no-meteoblue] [--inbox] [--add-trip "chopok 06.01-10.01"] [--chat-id]"""
import argparse
import json
import os
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import chats as people
from . import message, record, rules, sources, styles, trips as my_trips, vacation
from .sources import SourceError
from .texts import day_name, language, local, say, use

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "data" / "log.jsonl"
CHART = ROOT / "data" / "meteogram.png"
CHARTS = ROOT / "data" / "charts"                    # the charts of trips, one file for each place
PLACES = ROOT / "data" / "places.json.gz"            # the forecast behind /urlop
EXTRA = ROOT / "data" / "extra_credits.json"        # {day: credits} spent by /raport and on trips, which leave the log alone
KASPROWY = "349190650"
# meteoblue's free plan: 10 M credits for the year.
CREDITS_PER_DAY = 60_000      # a normal day is 24,000
CREDITS_TOTAL = 9_000_000
CREDITS_BEFORE_LOG = 160_000     # spent on tests before the bot existed
CHART_CREDITS = 16_000
CHART_OLD_HOURS = 26             # the chart is bought once a day; one this old still beats none, when no new one can be had
CHART_DAYS_BEFORE = 6            # a chart covers 7 days, so from here on it shows the start of a trip
FAR_MAP_CM = 20                  # the map of the Alps comes only when this much is on its way somewhere


def load_env():
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                name, value = line.split("=", 1)
                os.environ.setdefault(name.strip(), value.strip())


def load_config():
    """spots.json, with everything in the language chosen there (or in POWDER_LANGUAGE)."""
    config = json.loads((ROOT / "spots.json").read_text())
    use(os.environ.get("POWDER_LANGUAGE") or config.get("language", "en"))
    config["source"] = {code: s.get("source", "imgw") for code, s in config["stations"].items()}
    config["valleys"] = {code for code, s in config["stations"].items() if s.get("valley")}
    config["stations"] = {code: local(s) for code, s in config["stations"].items()}
    return config


def read_log():
    if not LOG.exists():
        return []
    return [json.loads(line) for line in LOG.read_text().splitlines() if line.strip()]


def write_log(entries, entry):
    """One line per day. A second run on the same day replaces it but keeps counting credits and alerts."""
    entries = [e for e in entries if e["date"] != entry["date"]] + [entry]
    LOG.parent.mkdir(exist_ok=True)
    temp = LOG.with_suffix(".tmp")
    temp.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries))
    temp.replace(LOG)


def extra_credits():
    return json.loads(EXTRA.read_text()) if EXTRA.exists() else {}


def within_budget(log, today, credits, cost):
    """May the bot spend this much more at meteoblue? credits = what the log will say was spent today."""
    extra = extra_credits()
    spent = CREDITS_BEFORE_LOG + sum(e.get("credits", 0) for e in log if e["date"] != str(today)) + sum(extra.values())
    return credits + extra.get(str(today), 0) + cost <= CREDITS_PER_DAY and spent + credits + cost <= CREDITS_TOTAL


def note_extra(today, cost):
    extra = extra_credits()
    EXTRA.parent.mkdir(exist_ok=True)
    EXTRA.write_text(json.dumps({**extra, str(today): extra.get(str(today), 0) + cost}))


def dark(picture):
    """The chart in the poster's colours, or as it came if that does not work. The saved file stays the original."""
    try:
        from .draw import darken
        return darken(picture)
    except (ImportError, OSError, ValueError) as err:
        print(err, file=sys.stderr)
        return picture


def average(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 1) if values else None


def day_window(series, day_end):
    """24 hourly values ending at 06 UTC of that day, or [] if any is missing."""
    values = [series.get(rules.at6(day_end) - timedelta(hours=i)) for i in range(24)]
    return [] if None in values else values


def forecast_record(fc, mb, today):
    """What each source says about Kasprowy for the next three days. Used by compare.py."""
    out = {}
    for ahead in (1, 2, 3):
        end, row = today + timedelta(days=ahead), {}
        for model in rules.MODELS:
            frozen = rules.frozen_mm(fc, model, rules.at6(end) - timedelta(days=1))
            row[model] = {"snow_mm": None if frozen is None else round(frozen, 1),
                          "wind": average(day_window(fc[model]["wind_speed_10m"], end)),
                          "wind_800": average(day_window(fc[model]["wind_speed_800hPa"], end)),
                          "temp": average(day_window(fc[model]["temperature_2m"], end))}
        if mb:
            frozen = day_window(mb["frozen_mm"], end)
            row["meteoblue"] = {"snow_mm": round(sum(frozen), 1) if frozen else None,
                                "wind": average(day_window(mb["wind_kmh"], end)), "wind_800": None,
                                "temp": average(day_window(mb["temp"], end))}
        out[str(ahead)] = row
    return out


def rise(depth, day):
    a, b = depth.get(day), depth.get(day - timedelta(days=1))
    return None if a is None or b is None else max(0, a - b)


def latest(depth, today, max_age=7):
    days = [d for d in depth if timedelta(0) <= today - d <= timedelta(days=max_age)]
    return (max(days), depth[max(days)]) if days else (None, None)


def worst(danger, regions):
    """The highest avalanche level among one or several regions, with all their problems. until = when the first one runs out."""
    found = [danger[r] for r in ([regions] if isinstance(regions, str) else regions or []) if r in danger]
    if not found:
        return None
    return {"level": max(d["level"] for d in found), "problems": list(dict.fromkeys(p for d in found for p in d["problems"])),
            "until": min((d["until"] for d in found if d.get("until")), default=None) if all(d.get("until") for d in found) else None}


def map_data(results, trips, today):
    """{map: {"title", "points", "spots"}}: near home until tomorrow morning, and the far mountains for the next three days."""
    from . import map as snow_map
    grid, start = snow_map.grid(), rules.at6(today)
    spots = {panel: [] for panel in snow_map.PANELS}
    for r in results:
        spots[r["spot"]["map"]].append({"name": local(r["spot"]), "lat": r["spot"]["lat"], "lon": r["spot"]["lon"],
                                        "offset": r["spot"]["offset"], "cm": r["days"][1]["fresh"], "weak": message.weak_base(r)})
    for spot, fc in trips:
        days = [rules.mean_cm(fc, start + timedelta(days=i)) for i in range(3)]
        spots[spot["map"]].append({"name": message.short(local(spot)), "lat": spot["lat"], "lon": spot["lon"], "offset": spot["offset"],
                                   "cm": None if None in days else sum(days)})
    plan = {"near": (start - timedelta(days=1), 2, say("map_home", day=day_name(today + timedelta(days=1)))),
            "alps": (start, 3, say("map_wide", day=day_name(today + timedelta(days=3))))}
    cells = [(name, panel, *point) for name in plan for panel in (name, snow_map.MAPS[name]) for point in grid[panel]]
    out = {name: {"title": title, "points": {name: [], snow_map.MAPS[name]: []}, "spots": spots} for name, (_, _, title) in plan.items()}
    for (name, panel, *_), (lat, lon, fc) in zip(cells, sources.snow_grid([c[2:] for c in cells])):
        begin, length, _ = plan[name]
        days = [rules.mean_cm(fc, begin + timedelta(days=i)) for i in range(length)]
        if None not in days:
            out[name]["points"][panel].append((lat, lon, sum(days)))
    return out


UNRECORDED = ("meteoblue_chart", "map_data")        # pictures, and what is drawn from thousands of points


def careful(errors, seen=None):
    """A way to call a source that may fail: the problem goes into `errors` and the rest goes on. What it said is kept in `seen`."""
    def attempt(what, *args, default=None):
        try:
            reply = what(*args)
            name = getattr(what, "__name__", "?")
            if seen is not None and name not in UNRECORDED:
                seen[" ".join([name, *(a for a in args if isinstance(a, str) and a != os.environ.get("METEOBLUE_API_KEY"))])] = reply
            return reply
        except SourceError as err:
            errors.append(str(err))
        except (ImportError, KeyError, IndexError, TypeError, ValueError, OSError) as err:
            errors.append(f"{what.__name__}: format changed ({type(err).__name__})")
        return default

    return attempt


def snow_depths(config, today, attempt):
    """({station: {day: cm}}, {station: {day: mm}})"""
    depth, rain = {}, {}
    slovak = attempt(sources.shmu_snow, today, default={})
    for station in config["stations"]:
        if config["source"][station] == "shmu":
            depth[station], rain[station] = slovak.get(station, {}), {}
        elif config["source"][station] == "chmi":
            depth[station], rain[station] = attempt(sources.chmi_snow, station, today, default={}), {}
        else:
            depth[station], rain[station] = attempt(sources.imgw_snow, station, default=({}, {}))
    return depth, rain


def bulletins(today, attempt):
    """The avalanche level of every region."""
    danger = dict(attempt(sources.eaws, today, default={}))
    danger.update(attempt(sources.slovak, default={}))
    danger.update(attempt(sources.topr, today, default={}))
    return danger


def run(today, use_meteoblue, with_chart=True, compare=True):
    config = load_config()
    log, errors = read_log(), []
    earlier = next((e for e in log if e["date"] == str(today)), {})
    key = os.environ.get("METEOBLUE_API_KEY") if use_meteoblue else None
    seen = {}
    attempt = careful(errors, seen)

    spots = [s for s in config["spots"] if rules.in_season(s, today + timedelta(days=1))]
    forecasts = sources.open_meteo(spots)           # nothing works without this one, so let it fail loudly

    depth, rain = snow_depths(config, today, attempt)
    wind_obs, temp_obs = attempt(sources.imgw_hourly, KASPROWY, default=({}, {}))

    danger = bulletins(today, attempt)

    kasprowy_fc = forecasts["kasprowy"]
    calm_wind = rules.storm_wind(kasprowy_fc, today, wind_obs)
    results = []
    for spot in (s for s in spots if s["group"] != "trip"):
        fc = forecasts[spot["id"]]
        fallen = rise(depth.get(spot.get("rise_station"), {}), today)
        if spot.get("gauge_station"):
            fallen = rules.gauge_cm(*attempt(sources.imgw_gauge, spot["gauge_station"], default=({}, {})), today)
        measured = fallen
        if fallen is not None and spot.get("borrowed"):
            # the station is on another mountain: meet the models halfway, and do not call it measured
            modelled = rules.mean_cm(fc, rules.at6(today) - timedelta(days=1))
            measured, fallen = (fallen if modelled is None else (fallen + modelled) / 2), None
        _, base = latest(depth.get(spot.get("base_station"), {}), today)
        level = worst(danger, spot.get("danger"))
        days = {}
        for n in (1, 2, 3):
            fresh = rules.expected_fresh(fc, today, n, measured)
            start = rules.at6(today) + timedelta(days=n)            # wind and sky are those of the skiing hours that day
            wind = rules.kasprowy_wind(kasprowy_fc, start, rules.SKI_HOURS) if spot.get("tatras") else rules.summit_wind(fc, start, rules.SKI_HOURS, spot["top"])
            days[n] = {"fresh": fresh, "wind": wind, "wind_label": rules.wind_label(wind),
                       "direction": rules.wind_direction(fc, start, rules.SKI_HOURS), "weather": rules.weather(fc, today, n),
                       "verdict": rules.verdict(fresh, rules.stays_cold(fc, today, n), base,
                                                spot.get("min_base"), level and level["level"], n,
                                                calm_wind if spot.get("tatras") else None, wind)}
        _, low = latest(depth.get(spot.get("low_station"), {}), today)
        results.append({"spot": spot, "days": days, "danger": level, "base": base, "low": low,
                        "fallen": fallen, "coming": rules.mean_cm(fc, rules.at6(today))})

    # meteoblue: its forecast for Kasprowy feeds the comparison, its chart goes into the report
    credits = earlier.get("credits", 0)

    def affordable(cost):
        return key and within_budget(log, today, credits, cost)

    kasprowy = next(s for s in spots if s["id"] == "kasprowy")
    mb_kasprowy = meteogram = None
    if compare and affordable(8000):
        reply = attempt(sources.meteoblue, kasprowy, key)
        if reply:
            mb_kasprowy, cost = reply
            credits += cost
    if with_chart:
        made = CHART.stat().st_mtime if CHART.exists() else 0
        picture = CHART.read_bytes() if date.fromtimestamp(made) == date.today() else None
        if not picture and affordable(CHART_CREDITS):
            picture = attempt(sources.meteoblue_chart, kasprowy, key, language())
            if picture:
                CHART.parent.mkdir(exist_ok=True)
                CHART.write_bytes(picture)
                if compare:
                    credits += CHART_CREDITS
                else:
                    note_extra(today, CHART_CREDITS)
        if not picture and time.time() - made < CHART_OLD_HOURS * 3600:
            picture = CHART.read_bytes()
        if picture:
            meteogram = ("", picture)         # the chart carries its own title
        elif key and not affordable(CHART_CREDITS):
            errors.append("meteoblue chart: credit limit")      # never leave it out without a word

    # two weeks ahead, from the ensemble
    far_spots = [s for s in spots if s["group"] == "trip" or s.get("horizon")]
    members = attempt(sources.ensemble, far_spots, default={})
    far = [(s, rules.horizon(members[s["id"]], today, *((rules.TRIP_CM, 72) if s["group"] == "trip" else (rules.LOUD_CM, 48))))
           for s in far_spots if s["id"] in members]

    # trips: message once per storm, and once more when it firms up
    past = [t for e in log if e["date"] != str(today) for t in e.get("trips", [])] + earlier.get("trips", [])
    trips, storms = list(earlier.get("trips", [])), []
    for spot in (s for s in spots if s["group"] == "trip"):
        storm = rules.trip_storm(forecasts[spot["id"]], today)
        if not storm:
            continue
        chance = rules.storm_chance(members.get(spot["id"], []), rules.at6(storm["ends"]), rules.TRIP_CM, 72)
        if storm["stage"] == "early" and chance is not None and chance < rules.HORIZON_CHANCE:
            continue
        known = any(t["spot"] == spot["id"] and t["stage"] in (storm["stage"], "likely")
                    and abs((date.fromisoformat(t["ends"]) - storm["ends"]).days) <= 4 for t in past)
        if not known:
            trips.append({"spot": spot["id"], "stage": storm["stage"], "ends": str(storm["ends"])})
            storms.append(message.storm(spot, storm, chance, worst(danger, spot.get("danger")), today))

    snow = []
    for station, name in config["stations"].items():
        when, value = latest(depth[station], today, max_age=3)
        if station not in config["valleys"] and when is not None:
            snow.append({"name": name, "cm": value, "up": rise(depth[station], today) if when == today else None, "when": when})

    observed = {}
    for back in (0, 1, 2):
        end = today - timedelta(days=back)
        observed[str(end)] = {"rise_cm": rise(depth.get(KASPROWY, {}), end), "depth_cm": depth.get(KASPROWY, {}).get(end),
                              "precip_mm": rain.get(KASPROWY, {}).get(end),
                              "wind": average(day_window(wind_obs, end)), "temp": average(day_window(temp_obs, end))}

    far_places = [(s, forecasts[s["id"]]) for s in spots if s["group"] == "trip"]
    facts = {"today": today, "results": results, "danger": danger, "snow": snow, "depth": depth.get(KASPROWY, {}),
             "wind": wind_obs, "temp": temp_obs, "far": far, "errors": errors, "maps": attempt(map_data, results, far_places, today)}
    alert = message.loud(facts)
    home = message.kasprowy(facts)
    entry = {"date": str(today), "credits": credits, "trips": trips, "alert": bool(alert) or earlier.get("alert", False),
             "expected_cm": {r["spot"]["id"]: average([r["days"][1]["fresh"]]) for r in results},
             "danger": home["danger"] and home["danger"]["level"], "errors": errors,
             "forecast": forecast_record(forecasts["kasprowy"], mb_kasprowy, today), "observed": observed}
    if entry["forecast"]["1"].get("meteoblue") is None and earlier.get("forecast"):
        entry["forecast"] = earlier["forecast"]
    entry["horizon"] = [{"spot": s["id"], "chance": round(h["chance"], 2), "first": str(h["first"]), "last": str(h["last"])} for s, h in far if h]
    # kept to find out one day how good the odds are more than a week ahead
    odds = {n: rules.storm_chance(members.get("kasprowy", []), rules.at6(today + timedelta(days=n)), my_trips.POWDER_CM, 48) for n in range(2, 15)}
    entry["odds_10cm"] = {str(n): round(p, 2) for n, p in odds.items() if p is not None}
    entry["calm_wind"] = average([calm_wind])
    raw = {"date": today, "errors": errors, "alert": alert, "storms": storms, "calm_wind": calm_wind, "horizon": {s["id"]: h for s, h in far},
           "places": {r["spot"]["id"]: {k: v for k, v in r.items() if k != "spot"} for r in results}, "forecasts": forecasts, "sources": seen}
    return {"facts": facts, "raw": raw, "alert": alert, "storms": storms, "meteogram": meteogram, "entry": entry, "log": log}


def trip_chart(trip, today):
    """Meteoblue's chart for the place of a trip, bought once a day however many chats go there. None if there is no key."""
    path = CHARTS / ("".join(c if c.isalnum() else "-" for c in my_trips.plain(trip["name"])) + f"-{trip['top']}.png")
    made = path.stat().st_mtime if path.exists() else 0
    if date.fromtimestamp(made) == date.today():
        return path.read_bytes()
    key, log = os.environ.get("METEOBLUE_API_KEY"), read_log()
    if not key:
        return None
    try:
        if not within_budget(log, today, next((e.get("credits", 0) for e in log if e["date"] == str(today)), 0), CHART_CREDITS):
            raise SourceError("meteoblue chart: credit limit")
        picture = sources.meteoblue_chart({**trip, "name": local(trip)}, key, language())
    except SourceError:
        if time.time() - made < CHART_OLD_HOURS * 3600:
            return path.read_bytes()
        raise
    note_extra(today, CHART_CREDITS)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(picture)
    return picture


_compared = {}          # {day: (places, runs, ids with a thin base)}, so that several chats share one download


def all_places(today):
    """Everything /urlop compares: our places and the ones further away, with their scenarios."""
    if today not in _compared:
        config, attempt = load_config(), careful([])
        places = config["spots"] + config["vacation"]
        depth, _ = snow_depths(config, today, attempt)
        # in the Alps the lifts start high enough; around here we only believe a base that somebody measured
        thin = {p["id"] for p in places if p["hours"] <= vacation.NEAR_HOURS
                and message.weak_base({"spot": p, "base": latest(depth.get(p.get("base_station"), {}), today)[1]})}
        _compared[today] = places, sources.many_members(places, PLACES), thin
    return _compared[today]


def drawing(theme, make, *facts):
    """One of our own pictures, or None if it cannot be drawn."""
    try:
        from . import draw, trip_card
        draw.use(theme)
        return getattr(trip_card, make)(*facts)
    except (ImportError, OSError, ValueError) as err:
        print(err, file=sys.stderr)
        return None


def one_trip(trip, today, danger, theme, buy):
    """What to send about one trip, as arguments for deliver()."""
    start, end = date.fromisoformat(trip["from"]), date.fromisoformat(trip["to"])
    away, picture = (start - today).days, None
    if trip.get("kind") == "vacation":
        if away > vacation.REACH:
            return [{"text": f"{message.escape(my_trips.title(trip))}. {message.first_up(say('holiday_far', day=day_name(start - timedelta(days=vacation.REACH))))}"}]
        places, members, thin = all_places(today)
        days = vacation.days_of(start, end, today)
        levels = {p["id"]: (worst(danger, p.get("danger")) or {}).get("level") for p in places} if away <= 3 else {}
        rows = vacation.compare(places, members, days, thin, levels)
        if not rows:
            raise SourceError("two-week forecast: no complete runs")
        words, picture = message.holiday(trip, rows, days, today), drawing(theme, "holiday", trip, rows, days, today)
        return [{"photo": ("", picture), "instead": words} if picture else {"text": words}]
    found = my_trips.outlook(trip, sources.trip_members(trip) if away <= my_trips.REACH else [], today)
    level = worst(danger, trip.get("danger"))
    words = message.my_trip(trip, found, level, today)
    if any(d["trip"] for d in found["days"]):
        picture = drawing(theme, "trip", trip, found, level, today)
    out = [{"photo": ("", picture), "instead": words} if picture else {"text": words}]
    if buy and away <= CHART_DAYS_BEFORE:
        chart = trip_chart(trip, today)
        if chart:
            out.append({"photo": ("", dark(chart) if theme == "dark" else chart), "quiet": True})
    return out


def trip_reports(trips, today, danger, every_day=True, theme="dark", buy=False):
    """The reports for the trips of one chat that are not over yet. Problems stay in it too. buy = may spend meteoblue credits.

    More than a week ahead little changes from day to day, so then it comes every third day.
    """
    out = []
    for trip in trips:
        if trip["to"] < str(today):
            continue
        away = (date.fromisoformat(trip["from"]) - today).days
        if not every_day and away > 7 and away % 3:
            continue
        try:
            out += one_trip(trip, today, danger, theme, buy)
        except (SourceError, KeyError, TypeError) as err:
            problem = str(err) if isinstance(err, SourceError) else f"format changed ({type(err).__name__})"
            out.append({"text": message.escape(f"{my_trips.title(trip)}. {say('broken', what=problem)}")})
    return out


def report_now(today, chat, chats):
    """/raport: a fresh report for the chat that asked. The log is left alone; the chart is bought only if there is none from today."""
    send(say("report_wait"), chat=chat)
    try:
        result = run(today, use_meteoblue=True, compare=False)
    except Exception as err:                    # whatever happens, there is an answer
        send(f"🔧 {say('failed')}: {message.escape(str(err) if isinstance(err, SourceError) else type(err).__name__)}", chat=chat)
        return
    for item in messages(result, {**chats[chat], "daily": True, "alerted": None}, today, every_day=True, buy=True):
        deliver(item, chat)
    record.save(result.get("raw", {}), only_if_old=True)


def show_trip(trip, today, chat, theme):
    """Right after /wyjazd or /urlop: what the forecast says so far."""
    soon = (date.fromisoformat(trip["from"]) - today).days <= 3
    for item in trip_reports([trip], today, bulletins(today, careful([])) if soon else {}, theme=theme, buy=True):
        deliver(item, chat)


def set_menu():
    """The command menu, the same in private chats and in groups."""
    menu = [{"command": c, "description": say(f"menu_{c}")} for c in ("help", "raport", "ustawienia", "codziennie", "alerty", "wyjazd", "urlop", "wyjazdy", "usun", "ocena", "wersja", "motyw")]
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    for kind in ("all_private_chats", "all_group_chats"):
        sources.telegram(token, "setMyCommands", {"commands": json.dumps(menu), "scope": json.dumps({"type": kind})})
    # the owner once had a menu of their own, which would hide this one
    sources.telegram(token, "deleteMyCommands", {"scope": json.dumps({"type": "chat", "chat_id": int(people.owner())})})


def is_member(user, chats):
    """Is this person in one of our groups? If Telegram will not say, whoever has used a command there counts."""
    for group, chat in people.groups(chats).items():
        try:
            found = sources.telegram(os.environ["TELEGRAM_BOT_TOKEN"], "getChatMember", {"chat_id": group, "user_id": user})["result"]
        except SourceError:
            if user in chat.get("members", []):
                return True
            continue
        if found["status"] in ("creator", "administrator", "member") or found.get("is_member"):
            return True
    return False


def admit(post, chats):
    """The id of the chat a command came from, or None if the bot does not work there.

    Works for the owner, for groups the owner chose, and for members of those groups in private.
    """
    chat, sender = post["chat"], str(post.get("from", {}).get("id", ""))
    number, group = str(chat["id"]), "group" in chat.get("type", "")
    name = chat.get("title") or chat.get("first_name") or ""
    if number not in chats or chats[number]["gone"]:
        if group and sender != people.owner():
            return None
        if not group and number != people.owner() and not is_member(sender, chats):
            send(say("members_only"), chat=number)
            return None
        # people have the daily report in the group already, so in private it starts switched off
        chats.setdefault(number, people.new(kind="group" if group else "private", daily=group))["gone"] = False
    chats[number]["name"] = name or chats[number]["name"]
    if group and sender and sender not in chats[number].setdefault("members", []):
        chats[number]["members"].append(sender)
    return number


def help_text():
    """/help, with the numbers the rules really use."""
    config = load_config()
    return say("help", trip=rules.TRIP_CM, loud=rules.LOUD_CM, big=rules.BIG_CM, epic=rules.EPIC_CM, wait=rules.WAIT_DANGER, powder=my_trips.POWDER_CM,
               places=len(config["spots"] + config["vacation"]), near=round(rules.came_true(1) * 100), far=round(rules.came_true(7) * 100))


def settings(chat, today):
    """/ustawienia: everything that is set in this chat."""
    trips = [my_trips.title(t) for t in chat["trips"] if t["to"] >= str(today)]
    return "\n".join((say("set_daily", state=say("on" if chat["daily"] else "off")), say("set_alerts", state=say("on" if chat["alerts"] else "off")),
                      say("set_style", letter=chat["style"], style=say("style_" + styles.STYLES[chat["style"]])), say("set_theme", theme=say(f"theme_{chat['theme']}")),
                      say("set_trips", trips="; ".join(trips) or say("set_none")), "", say("set_change")))


def answer(text, chat, spots, today):
    """The reply to a command other than /raport. Changes the settings and the trips in `chat`."""
    word, *rest = text.split()
    word = my_trips.plain(word.split("@")[0])
    if word in ("/wersja", "/style"):
        return styles.choose(rest, chat)
    if word in ("/motyw", "/theme"):
        wish = my_trips.plain(rest[0]) if rest else ""
        chat["theme"] = "light" if wish in ("light", "jasny") else "dark" if wish in ("dark", "ciemny") else {"dark": "light", "light": "dark"}[chat["theme"]]
        return settings(chat, today)
    if word in ("/ocena", "/rate"):
        return record.rate(rest, spots, today, chat["kind"])
    if word in ("/ustawienia", "/settings"):
        return settings(chat, today)
    switch = {"/codziennie": "daily", "/daily": "daily", "/alerty": "alerts", "/alerts": "alerts"}.get(word)
    if switch:
        wish = my_trips.plain(rest[0]) if rest else ""
        chat[switch] = True if wish in ("on", "tak", "wl", "wlacz") else False if wish in ("off", "nie", "wyl", "wylacz") else not chat[switch]
        return settings(chat, today)
    try:
        return my_trips.command(text, spots, today, chat["trips"])
    except SourceError as err:
        return f"{say('broken')}: {err}"


def moved(update, chats):
    """The bot was added to a chat or removed from one."""
    chat, status = update["chat"], update["new_chat_member"]["status"]
    number, name = str(chat["id"]), message.escape(chat.get("title", ""))
    if status in ("left", "kicked"):
        if number in chats:
            chats[number]["gone"] = True
    elif number in chats and not chats[number]["gone"]:
        pass                                    # only its rights changed
    elif "group" not in chat.get("type", ""):
        if number in chats:
            chats[number]["gone"] = False
    elif str(update.get("from", {}).get("id")) == people.owner():
        chats.setdefault(number, people.new(kind="group"))["gone"] = False
        chats[number]["name"] = chat.get("title", "")
        send(say("group_joined", name=name))
    else:
        send(say("group_added", name=name))


def read_inbox(today, wait=0):
    """Answers the commands sent to the bot since last time, each in the chat it came from.

    `wait` = seconds to hold the line open, so that an answer comes at once.
    """
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    updates = sources.telegram(token, "getUpdates", {"timeout": wait})["result"]
    spots, chats, me = load_config()["spots"], people.load(), None
    for update in updates:
        # tell Telegram this one is done first, so a crash does not repeat it
        sources.telegram(token, "getUpdates", {"offset": update["update_id"] + 1, "limit": 1, "timeout": 0})
        post = update.get("message") or {}
        text = post.get("text") or ""
        try:
            if update.get("my_chat_member"):
                moved(update["my_chat_member"], chats)
            elif post.get("migrate_to_chat_id") and str(post["chat"]["id"]) in chats:       # Telegram gives a growing group a new id
                chats[str(post["migrate_to_chat_id"])] = chats.pop(str(post["chat"]["id"]))
            elif text.startswith("/"):
                word, _, wanted = text.split()[0].partition("@")
                if wanted and me is None:
                    me = sources.telegram(token, "getMe")["result"]["username"].lower()
                if wanted and wanted.lower() != me:
                    continue                    # meant for another bot in the group
                chat = admit(post, chats)
                if chat is None:
                    continue
                if word.lower() in ("/raport", "/report"):
                    people.save(chats)
                    report_now(today, chat, chats)
                    continue
                before = [id(t) for t in chats[chat]["trips"]]
                if my_trips.plain(word) in ("/help", "/pomoc", "/start"):
                    people.save(chats)
                    send(help_text(), chat=chat)
                    continue
                reply = answer(text, chats[chat], spots, today)
                people.save(chats)
                fresh = [t for t in chats[chat]["trips"] if id(t) not in before]
                if my_trips.plain(word) in ("/urlop", "/holiday") and not text.split()[1:]:
                    fresh = [t for t in chats[chat]["trips"] if t.get("kind") == "vacation" and t["to"] >= str(today)]
                if reply is None and (wanted or chats[chat]["kind"] == "private"):
                    reply = say("unknown")
                if reply:
                    send(message.escape(reply), chat=chat)
                for trip in fresh:
                    show_trip(trip, today, chat, chats[chat]["theme"])
        except SourceError as err:              # one chat that cannot be reached must not stop the others
            print(err, file=sys.stderr)
        finally:
            people.save(chats)


def send(text=None, photo=None, chat=None, quiet=False):
    """To the owner, unless another chat is named. quiet = without a sound."""
    token, chat = os.environ["TELEGRAM_BOT_TOKEN"], chat or os.environ["TELEGRAM_CHAT_ID"]
    if photo:
        sources.telegram(token, "sendPhoto", {"chat_id": chat, "caption": photo[0], "parse_mode": "HTML", "disable_notification": json.dumps(quiet)}, photo[1])
    else:
        sources.telegram(token, "sendMessage", {"chat_id": chat, "text": text, "parse_mode": "HTML", "disable_notification": json.dumps(quiet),
                                                "link_preview_options": json.dumps({"is_disabled": True})})


def deliver(item, chat=None):
    """Like send(), but when a picture will not go through, its words still do."""
    item = dict(item)
    instead = item.pop("instead", None)
    try:
        send(**item, chat=chat)
    except SourceError as err:
        words = instead or item["photo"][0] if "photo" in item else None
        if words is None:
            raise
        print(err, file=sys.stderr)
        if words and not item.get("quiet"):
            send(words, chat=chat)


def messages(result, chat, today, every_day=False, buy=False):
    """What one chat gets, in order, as arguments for deliver(). Alerts and the daily report are switched separately; trips always come."""
    out = []
    if chat["alerts"] and result["alert"] and chat["alerted"] != str(today):
        emoji, text = result["alert"]
        if emoji:
            out.append({"text": emoji})         # emoji on their own show up huge
        out.append({"text": text})
    if chat["alerts"]:
        out += [{"text": t} for t in result["storms"]]
    if chat["daily"]:
        out += daily(result, chat["style"], chat["theme"])
    return out + trip_reports(chat["trips"], today, result["facts"]["danger"], every_day, chat["theme"], buy)


def daily(result, style, theme="dark"):
    """The report itself. Drawn once for each look and theme, however many chats want it."""
    drawn, facts = result.setdefault("drawn", {}), result["facts"]
    try:
        from . import draw
        draw.use(theme)
    except ImportError as err:                  # no Pillow: no pictures of our own, so no theme either
        print(err, file=sys.stderr)
    if (style, theme) not in drawn:
        drawn[style, theme] = styles.report(style, facts)
    if ("extra", theme) not in drawn:
        extra = drawn["extra", theme] = []
        if facts["maps"] and any((s["cm"] or 0) >= FAR_MAP_CM for s in facts["maps"]["alps"]["spots"]["alps"] + facts["maps"]["alps"]["spots"]["fagaras"]):
            try:
                from . import map as snow_map
                far = facts["maps"]["alps"]
                extra.append({"photo": ("", snow_map.render("alps", far["title"], far["points"], far["spots"])), "quiet": True})
            except (ImportError, OSError, ValueError) as err:
                print(err, file=sys.stderr)
        if result["meteogram"]:
            words, chart = result["meteogram"]
            extra.append({"photo": (words, dark(chart) if theme == "dark" else chart), "quiet": True})
    return drawn[style, theme] + drawn["extra", theme]


def main():
    parser = argparse.ArgumentParser(prog="powder")
    parser.add_argument("--dry-run", action="store_true", help="print instead of sending; the log is not touched")
    parser.add_argument("--no-meteoblue", action="store_true", help="spend no meteoblue credits")
    parser.add_argument("--inbox", action="store_true", help="only answer the messages sent to the bot")
    parser.add_argument("--set-menu", action="store_true", help="put the commands into the Telegram menu")
    parser.add_argument("--add-trip", metavar="TRIP", help='for example "chopok 06.01-10.01"')
    parser.add_argument("--chat-id", action="store_true", help="show the chat id after you have written to your bot")
    args = parser.parse_args()
    load_env()

    if args.chat_id:
        updates = sources.telegram(os.environ["TELEGRAM_BOT_TOKEN"], "getUpdates")["result"]
        found = [(u.get("message") or u.get("my_chat_member") or {}).get("chat") for u in updates]
        chats = {c["id"]: c.get("title") or c.get("first_name", "") for c in found if c}
        print("\n".join(f"{i}  {n}" for i, n in chats.items()) or "No messages yet. Write anything to your bot, then run this again.")
        return 0

    if not args.dry_run and not (os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID")):
        print("TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID are not set. Use --dry-run to only print.", file=sys.stderr)
        return 2
    today = datetime.now(ZoneInfo("Europe/Warsaw")).date()
    spots = load_config()["spots"]
    if args.add_trip:
        chats = people.load()
        print(my_trips.command(f"/trip {args.add_trip}", spots, today, chats[people.owner()]["trips"]))
        people.save(chats)
        return 0
    if args.set_menu:
        set_menu()
        return 0
    if args.inbox:
        try:
            read_inbox(today, wait=50)
        except SourceError as err:
            print(err, file=sys.stderr)
            return 1
        return 0
    if not args.dry_run:
        try:
            read_inbox(today)
        except SourceError as err:
            print(err, file=sys.stderr)
    chats = people.load()
    wanted = any(c["daily"] and not c["gone"] for c in chats.values())      # no chart if nobody is going to see it
    try:
        result = run(today, not args.no_meteoblue, with_chart=wanted and not args.dry_run)
    except Exception as err:
        if not args.dry_run:
            send(f"🔧 {say('failed')}: {message.escape(str(err) if isinstance(err, SourceError) else type(err).__name__)}")
        raise

    if args.dry_run:
        out = messages(result, {**chats[people.owner()], "alerted": None}, today)
        for number, item in enumerate((m for m in out if "photo" in m), 1):
            (ROOT / f"picture{number}.jpg").write_bytes(item["photo"][1])
        print("\n\n---------- next message ----------\n\n".join(m["text"] if "text" in m else f"[picture] {m['photo'][0]}" for m in out))
        print(f"\n[dry run: nothing sent, nothing logged; meteoblue credits today {result['entry']['credits']}]")
        return 0
    write_log(result["log"], {**result["entry"], "trips": []})      # credits count even if Telegram fails
    record.save(result.get("raw", {}))
    for number, chat in chats.items():                              # the owner comes first
        if chat["gone"]:
            continue
        try:
            for item in messages(result, chat, today, buy=not args.no_meteoblue):
                deliver(item, number)
        except SourceError as err:
            if number == people.owner():
                raise                           # the timer tries again later, for everybody
            print(f"{chat['kind']}: {err}", file=sys.stderr)        # the others have theirs; do not repeat it because of one
            send(say("chat_failed", name=message.escape(chat["name"] or number), problem=message.escape(str(err))))
            continue
        if result["alert"] and chat["alerts"]:
            chat["alerted"] = str(today)
            people.save(chats)
        if number == people.owner():
            write_log(result["log"], result["entry"])
    try:
        record.backup()
    except OSError as err:
        print(err, file=sys.stderr)
        send(say("backup_failed", problem=message.escape(str(err))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
