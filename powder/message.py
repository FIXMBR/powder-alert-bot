"""The words of every message, as Telegram HTML. Rule of the house: if it would not change what you do tomorrow, leave it out."""
from datetime import date, datetime, timedelta
from html import escape

from . import rules
from .texts import day_name, day_range, local, say, weekday
from .trips import REACH

TOPR, LAVINY, GOPR = "https://lawiny.topr.pl/", "https://www.laviny.sk/", "https://lawiny.gopr.pl/"
# the regions of the avalanche bulletins: name in texts.py, codes, page
AREAS = (("area_pl", ("PL-12",), TOPR), ("area_skw", ("SK-01", "SK-02"), LAVINY), ("area_skz", ("SK-03",), LAVINY), ("area_nt", ("SK-05",), LAVINY),
         ("area_mf", ("SK-07",), LAVINY), ("area_vf", ("SK-06",), LAVINY), ("area_bi", ("PL-03",), GOPR), ("area_bg", ("PL-02",), GOPR))
SHOWN_CM = 5            # places with less than this on all days are not listed


def link(place, words=None):
    """The name of a spot or trip, linked to its weekly page at meteoblue."""
    page = place.get("page") or (f"{abs(place['lat']):.3f}{'N' if place['lat'] >= 0 else 'S'}"
                                 f"{abs(place['lon']):.3f}{'E' if place['lon'] >= 0 else 'W'}")
    return f'<a href="https://www.meteoblue.com/en/weather/week/{page}">{escape(words or local(place))}</a>'


def cm(value):
    return "?" if value is None else f"{value:.0f}"


def short(station):
    return station.split(" (")[0]


def degrees(value):
    return f"{round(value):d}".replace("-", "−")


def span(low, high):
    """'−5…−2°', or '−2°' when both ends round to the same."""
    low, high = degrees(low), degrees(high)
    return f"{low}°" if low == high else f"{low}…{high}°"


def first_up(words):
    return words[:1].upper() + words[1:]


def kasprowy(facts):
    return next(r for r in facts["results"] if r["spot"]["id"] == "kasprowy")


def weak_base(r):
    """True when nobody measures the base there, or it is too small."""
    return r["base"] is None or r["base"] < (r["spot"].get("min_base") or 0)


def chosen(facts, *verdicts, ahead=1):
    """Results with these verdicts, most snow first."""
    return sorted((r for r in facts["results"] if r["days"][ahead]["verdict"] in verdicts), key=lambda r: -round(r["days"][ahead]["fresh"]))


def sky_words(day):
    """'słonecznie, −7…−3°'"""
    w = day["weather"]
    return f"{say(w['sky'])}, {span(w['low'], w['high'])}" if w else ""


def danger_day(d, today):
    """'dziś', or 'jutro' once the bulletin that covers tomorrow is out."""
    noon = datetime(today.year, today.month, today.day, 12) + timedelta(days=1)
    return say("for_tomorrow" if d.get("until") and d["until"] >= noon else "today")


def codes_of(spot):
    codes = spot.get("danger") or ()
    return (codes,) if isinstance(codes, str) else tuple(codes)


def areas(facts, codes=None):
    """[(name, danger, page)] for each bulletin region with a level; codes = only the regions these belong to."""
    out = []
    for key, own, page in AREAS:
        found = [facts["danger"][c] for c in own if c in facts["danger"]]
        if found and (codes is None or set(own) & set(codes)):
            out.append((say(key), max(found, key=lambda d: d["level"]), page))
    return out


def level_words(found, today, plain=False):
    """'Lawiny jutro: Tatry PL 2, Tatry Zachodnie SK 2'. Each region gets its own day when they differ."""
    days = {danger_day(d, today) for _, d, _ in found}
    parts = []
    for name, d, page in found:
        text = f"{name} {d['level']}" if plain else f'<a href="{page}">{escape(name)}</a> <b>{d["level"]}</b>'
        parts.append(text + (f" ({danger_day(d, today)})" if len(days) > 1 else ""))
    return f"{say('avalanche')}{' ' + days.pop() if len(days) == 1 else ''}: " + ", ".join(parts)


def danger_line(facts, places=None):
    """The levels of the regions these places are in (or of the Tatras), the problems, and which places have no bulletin."""
    codes = [c for r in places for c in codes_of(r["spot"])] if places is not None else ["PL-12", "SK-01", "SK-02", "SK-03"]
    found = areas(facts, codes)
    problems = list(dict.fromkeys(p for c in codes if c in facts["danger"] for p in facts["danger"][c]["problems"]))
    silent = [local(r["spot"]) for r in places or [] if not any(c in facts["danger"] for c in codes_of(r["spot"]))]
    parts = [level_words(found, facts["today"]) + "".join(f", {escape(say(p))}" for p in problems)] if found else []
    if silent:
        parts.append(escape(say("no_bulletin", places=", ".join(silent))))
    return first_up("; ".join(parts)) if parts else None


def level_of(place, d, today):
    """'lawiny dziś 2', for a message about one place outside the regions above."""
    return f"{say('avalanche').lower()} {danger_day(d, today)} <b>{d['level']}</b>" if d else f"{say('avalanche').lower()} ?"


def soon(facts):
    """'Ndz 27 gru: Kasprowy 16 cm', when the day after tomorrow looks good."""
    good = chosen(facts, "heads-up", ahead=2)[:3]
    return f"{first_up(day_name(facts['today'] + timedelta(days=2)))}: " + ", ".join(f"{link(r['spot'])} {cm(r['days'][2]['fresh'])} cm" for r in good) if good else None


def on_the_ground(facts):
    """[(station, old snow, new since yesterday or None, day if not today)] for the stations in the mountains that measure snow."""
    return [(short(s["name"]), s["cm"] - (s["up"] or 0), s["up"], None if s["when"] == facts["today"] else s["when"]) for s in facts["snow"][:3]]


def base_line(facts):
    """'Podkład + świeży od wczoraj: Kasprowy 54 + 11, Hala Gąsienicowa 11 + 19 cm'"""
    parts = [f"{name} {old:.0f}" + (f" + {new:.0f}" if new else "") + (f" ({weekday(when)})" if when else "") for name, old, new, when in on_the_ground(facts)]
    return escape(f"{say('base_new')}: {', '.join(parts)} cm") if parts else None


def old_snow(facts):
    """What lies under the new snow, only if something happened to it."""
    past, out = rules.snow_story(facts["wind"], facts["temp"], facts["today"]), []
    if past["thaw"]:
        out.append(say("crust", days=", ".join(weekday(d) for d in past["thaw"])))
    elif past["storm"]:
        out.append(say("gale", days=", ".join(weekday(d) for d in past["storm"])))
    return out


def warnings(facts):
    """Lines that appear only when there is something to warn about."""
    out, home = old_snow(facts), kasprowy(facts)
    halny = [weekday(facts["today"] + timedelta(days=n)) for n in (1, 2, 3) if rules.is_halny(home["days"][n]["wind"], home["days"][n]["direction"])]
    if halny:
        out.append(say("halny", days=", ".join(halny)))
    return out


def later(facts, most=2):
    """'Dalej: Bieszczady 67% na 14+ cm, 1–2 sty'"""
    found = sorted(((s, h) for s, h in facts["far"] if h and h["chance"] >= rules.HORIZON_CHANCE), key=lambda x: -x[1]["chance"])[:most]
    if not found:
        return None
    return f"{say('later')}: " + "; ".join(
        f"{link(s, short(local(s)))} " + say("chance", chance=round(h["chance"] * 100), cm=rules.TRIP_CM if s["group"] == "trip" else rules.LOUD_CM)
        + f", {day_range(h['first'], h['last'])}" for s, h in found)


def broken(facts):
    return escape(say("broken", what=", ".join(sorted({e.split(":")[0] for e in facts["errors"]})))) if facts["errors"] else None


def lines(*items):
    return "\n".join(i for i in items if i)


# ---------- the loud alert ----------

def excitement(go):
    """(big emoji sent on its own, title) for the best spot of the day."""
    top = [r for r in go if r["days"][1]["verdict"] in ("jackpot", "epic")]
    if top:                 # both are the highest level; the place with the most snow gives the name
        if max(top, key=lambda r: r["days"][1]["fresh"])["days"][1]["verdict"] == "epic":
            return "🚨🤯🚨", f"🚨🤯 <b>{say('epic')}</b> 🤯🚨"
        return "🚨💎🚨", f"🚨💎 <b>{say('jackpot')}</b> 💎🚨"
    if max(r["days"][1]["fresh"] for r in go) >= rules.BIG_CM:
        return "🚨🔥🚨", f"🚨🔥 <b>{say('big')}</b> 🔥🚨"
    return "🚨", f"🚨 <b>{say('powder')}</b> 🚨"


def fallen(r):
    """'spadło 11, spadnie 4': the two parts of the fresh snow. Only where a station on the spot measures snow."""
    fell = round(r["fallen"] or 0)
    if not r["spot"].get("own_snow") or fell < 1:
        return None
    more = round(r["days"][1]["fresh"]) - fell
    return say("fell", cm=fell) + (f", {say('to_come', cm=more)}" if more >= 1 else "")


def loud(facts):
    """(big emoji or None, text), or None when there is nothing to shout about."""
    go, wait = chosen(facts, "loud", "jackpot", "epic"), [r for r in chosen(facts, "wait") if r["days"][1]["fresh"] >= rules.LOUD_CM]
    if not go and not wait:
        return None
    # a level 4 anywhere in the list sets the tone, however good the other places are
    emoji, title = (None, f"⛔ <b>{say('wait')}</b>") if wait else excitement(go)
    out = [f"{title}\n{day_name(facts['today'] + timedelta(days=1))}\n"]
    for r in wait + go:
        words = [f"<b>{link(r['spot'])} {cm(r['days'][1]['fresh'])} cm</b>", fallen(r), say(r["days"][1]["wind_label"])]
        out.append(", ".join(w for w in words if w))
    out.append("")
    out.append(first_up(sky_words((wait + go)[0]["days"][1])))
    out.append(danger_line(facts, wait + go))
    out += warnings(facts)
    return emoji, "\n".join(out).strip()


def storm(spot, found, chance, danger, today):
    """A big storm in the far mountains."""
    amounts = [round(v) for v in found["cm"].values()]
    text = f"<b>{link(spot)}</b>: " + say("storm", cm=f"{min(amounts)}–{max(amounts)}", days=day_range(found["ends"] - timedelta(days=3), found["ends"]))
    more = [say("storm_chance", chance=round(chance * 100), cm=rules.TRIP_CM)] if chance is not None else []
    if danger:
        more.append(level_of(spot, danger, today))
    return text + ("\n" + ", ".join(more) if more else "")


# ---------- the daily report in words ----------

def tables(facts):
    """A: everything in numbers."""
    today, home = facts["today"], kasprowy(facts)
    shown = sorted((r for r in facts["results"] if max(r["days"][n]["fresh"] or 0 for n in (1, 2, 3)) >= SHOWN_CM), key=lambda r: -(r["days"][1]["fresh"] or 0))
    rows, thin = [], False
    for r in shown:
        weak = weak_base(r)
        thin |= weak
        name = (local(r["spot"], "short_name") or local(r["spot"]))[:12] + ("*" if weak else "")
        rows.append(f"{name:13}" + "".join(f"{cm(r['days'][n]['fresh']):>4}" for n in (1, 2, 3)) + f"{cm(r['days'][1]['wind']):>6}")
    snow = "<pre>" + escape("\n".join([f"{'cm':13}" + "".join(f"{weekday(today + timedelta(days=n)):>4}" for n in (1, 2, 3)) + "  km/h", *rows])) + "</pre>" if rows else say("nothing")
    sky = []
    for n in (1, 2, 3):
        d, w = home["days"][n], home["days"][n]["weather"]
        came = "" if d["direction"] is None else f" {rules.compass(d['direction'])}"
        sky.append(f"{weekday(today + timedelta(days=n)):4}{span(w['low'], w['high']) if w else '?':9}{say(w['sky']) if w else '?':11}{cm(d['wind'])} km/h{came}")
    return lines(f"<b>{first_up(day_name(today + timedelta(days=1)))}</b>", snow, say("thin") if thin else None,
                 "<pre>" + escape("\n".join(["Kasprowy", *sky])) + "</pre>", base_line(facts), danger_line(facts, shown or None), *warnings(facts), soon(facts), later(facts), broken(facts))


def notable(facts, most=3):
    """The places the short texts talk about, or None when there are none."""
    for verdicts in (("wait",), ("jackpot", "epic", "loud", "look"), ("thin",), ("thaw",)):
        found = chosen(facts, *verdicts)[:most]
        if found:
            return found
    return None


def headline(facts, most=3):
    """'Kasprowy 15 cm, Tatry Zachodnie 15 cm', or None on a day without powder."""
    for verdicts, but in ((("jackpot", "epic", "loud", "look"), None), (("thin",), "weak"), (("thaw",), "thaw")):
        found = chosen(facts, *verdicts)[:most]
        if found:
            return ", ".join(f"{link(r['spot'])} <b>{cm(r['days'][1]['fresh'])} cm</b>" for r in found) + (f", {say(but)}" if but else "")
    return None


def brief(facts):
    """B: a handful of lines."""
    d = kasprowy(facts)["days"][1]
    wait = chosen(facts, "wait")
    return lines(f"<b>{first_up(day_name(facts['today'] + timedelta(days=1)))}</b>",
                 f"<b>{say('wait')}</b>: " + ", ".join(f"{link(r['spot'])} {cm(r['days'][1]['fresh'])} cm" for r in wait) if wait else headline(facts) or say("nothing"),
                 first_up(", ".join(w for w in (say(d["wind_label"]), sky_words(d)) if w)),
                 danger_line(facts, notable(facts)), *warnings(facts), soon(facts), later(facts, 1), broken(facts))


def story(facts):
    """C: a few sentences."""
    home, wait = kasprowy(facts), chosen(facts, "wait")
    d, good = home["days"][1], headline(facts)
    start = f"<b>{say('wait')}</b>: " + ", ".join(f"{link(r['spot'])} {cm(r['days'][1]['fresh'])} cm" for r in wait) + "." if wait else say("best", places=good) if good else say("nothing") + "."
    ground = f"{base_line(facts)}." if facts["snow"] else ""
    sentences = [start, first_up(", ".join(w for w in (say(d["wind_label"]), sky_words(d)) if w)) + ".", *([ground] if ground else []), *(w + "." for w in warnings(facts))]
    if danger_line(facts, notable(facts)):
        sentences.append(danger_line(facts, notable(facts)) + ".")
    return lines(f"<b>{first_up(day_name(facts['today'] + timedelta(days=1)))}.</b> " + " ".join(sentences), soon(facts), later(facts, 1), broken(facts))


def under_poster(facts):
    """D: the poster in words, sent only if the picture will not go through."""
    wait = chosen(facts, "wait")
    first = f"<b>{say('wait')}</b>. {danger_line(facts, wait)}" if wait else headline(facts) or say("nothing")
    return lines(f"{first_up(day_name(facts['today'] + timedelta(days=1)))}: {first}", broken(facts))


# ---------- the user's own trips ----------

def starts(away):
    """'za 12 dni', 'jutro' or 'trwa'"""
    return say("trip_in", days=away) if away > 1 else say("for_tomorrow") if away == 1 else say("trip_now")


def my_trip(trip, found, danger, today):
    """The report for one of the user's own trips. found = trips.outlook()."""
    start, end = date.fromisoformat(trip["from"]), date.fromisoformat(trip["to"])
    away, days = (start - today).days, [d for d in found["days"] if d["trip"]]
    head = f"<b>{link(trip)}</b> {day_range(start, end)}, " + starts(away)
    if not days:
        return f"{head}, {say('trip_far', day=day_name(start - timedelta(days=REACH)))}"
    table = [f"{'':7}{'°C':10}{'cm':7}{say('sun'):>6}  km/h"]
    for d in days:
        low, high = (cm(v) for v in d["snow"])
        table.append(f"{weekday(d['day']) + ' ' + str(d['day'].day):7}{span(*d['temp']):10}{low if low == high else low + '–' + high:7}{round(d['clear'] * 100):>5}%{cm(d['wind']):>6}")
    facts = [say("trip_powder", chance=round(found["chance"] * 100))] if found["chance"] is not None else []
    best = max(days, key=lambda d: d["best"])
    if best["best"] >= .1:
        facts.append(say("trip_best", day=day_name(best["day"]), chance=round(best["best"] * 100)))
    if (days[0]["day"] - today).days > 7:
        facts.append(say("trip_trend"))
    if danger and away <= 3:
        facts.append(level_of(trip, danger, today))
    return f"{head}\n<pre>{escape(chr(10).join(table))}</pre>\n{', '.join(facts)}"


def holiday(trip, rows, days, today):
    """/urlop in words, for when the picture does not work."""
    from .vacation import advise
    go, _ = advise(rows)
    table = [f"{say('powder_row'):>21}{'cm':>8}{'°C':>5}"]
    for r in rows[:12]:
        low, high = (cm(v) for v in r["snow"])
        table.append(f"{short(local(r['spot']))[:15]:16}{r['powder']:>5.1f}{low + '–' + high:>8}{degrees(r['temp']):>5}{' *' if r['thin'] else ''}")
    lines_ = [f"<b>{escape(local(trip))}</b> {day_range(days[0], days[-1])}" + (f": <b>{escape(short(local(go['spot'])))}</b>" if go else ""), f"<pre>{escape(chr(10).join(table))}</pre>"]
    return "\n".join(lines_ + ([say("thin")] if any(r["thin"] for r in rows[:12]) else []))
