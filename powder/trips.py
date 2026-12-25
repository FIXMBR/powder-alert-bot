"""The trips of one chat: "/wyjazd chopok 06.01-10.01" in Telegram, or --add-trip in the terminal. Kept in chats.json."""
import re
import unicodedata
from datetime import date, timedelta

from . import rules, sources
from .texts import day_name, local, say

REACH = 18              # days ahead that the ensembles can say something about
POWDER_CM = 10
CLEAR = 50              # % of cloud: below this the day counts as clear


class TripError(ValueError):
    """Carries a key of texts.py."""


def plain(text):
    text = unicodedata.normalize("NFKD", text.lower().replace("ł", "l"))
    return "".join(c for c in text if not unicodedata.combining(c))


def parse_dates(text, today):
    """'06.01-10.01', '6-10.01' or with years. Without a year: the next time these dates come round."""
    match = re.fullmatch(r"(\d{1,2})(?:\.(\d{1,2})(?:\.(\d{4}))?)?\.?\s*[-–]\s*(\d{1,2})\.(\d{1,2})(?:\.(\d{4}))?\.?", text.strip())
    if not match:
        raise TripError("trip_bad_dates")
    d1, m1, y1, d2, m2, y2 = (int(x) if x else None for x in match.groups())
    try:
        m1 = m1 or m2
        if y2 is None:
            y2 = y1 + (m2 < m1) if y1 else today.year
            if not y1 and date(y2, m2, d2) < today:
                y2 += 1
        end = date(y2, m2, d2)
        start = date(y1 or (y2 - 1 if (m1, d1) > (m2, d2) else y2), m1, d1)
    except ValueError:
        raise TripError("trip_bad_dates") from None
    if end < start or end < today or (end - start).days > 30:
        raise TripError("trip_bad_dates")
    return start, end


def known_place(name, spots):
    """The spot from spots.json with this name, or with a name that starts like this."""
    wanted = plain(name)
    if len(wanted) < 3:
        return None
    for exact in (True, False):
        for spot in spots:
            covers = [c if isinstance(c, str) else c["name"] for c in spot.get("covers", [])]
            known = [plain(n) for n in (spot["id"], spot["name"], spot.get("name_pl", spot["name"]), *covers)]
            if wanted in known if exact else any(k.startswith(wanted) for k in known):
                return spot
    return None


def find_place(text, spots):
    """A spot from spots.json by any of its names, otherwise a town from the geocoder. '2800m' sets the height."""
    height = re.search(r"\b(\d{3,4})\s*m\b", text)
    name = re.sub(r"\b\d{3,4}\s*m\b", "", text).strip()
    if len(name) < 3:
        raise TripError("trip_no_place")
    spot = known_place(name, spots)
    if spot:
        place = {k: spot[k] for k in ("name", "name_pl", "lat", "lon", "top", "danger", "page") if k in spot}
    else:
        town = sources.geocode(name)
        if not town:
            raise TripError("trip_no_place")
        place = {"name": town["name"], "lat": town["latitude"], "lon": town["longitude"], "top": round(town.get("elevation") or 1500)}
    if height:
        place["top"] = int(height[1])
    return place


def add(text, spots, today, trips):
    """'chopok 06.01-10.01' -> the trip, now also in the list `trips`."""
    match = re.fullmatch(r"\s*(.+?)\s+(\d[\d.]*\s*[-–]\s*\d[\d.]*)\s*", text)
    if not match:
        raise TripError("trip_help")
    start, end = parse_dates(match[2], today)
    trip = {**find_place(match[1], spots), "from": str(start), "to": str(end)}
    trips[:] = sorted([t for t in trips if (t["name"], t["from"]) != (trip["name"], trip["from"])] + [trip], key=lambda t: t["from"])
    return trip


def add_holiday(text, today, trips):
    """'06.01-10.01' -> dates without a place, to compare all places. One per chat: new dates replace the old ones."""
    start, end = parse_dates(text, today)
    found = {"name": "Holiday", "name_pl": "Urlop", "kind": "vacation", "from": str(start), "to": str(end)}
    trips[:] = sorted([t for t in trips if t.get("kind") != "vacation"] + [found], key=lambda t: t["from"])
    return found


def remove(text, trips):
    gone = [t for t in trips if plain(text.strip()) and plain(local(t)).startswith(plain(text.strip()))]
    trips[:] = [t for t in trips if t not in gone]
    return gone


def title(trip):
    start, end = date.fromisoformat(trip["from"]), date.fromisoformat(trip["to"])
    return f"{local(trip)}, {day_name(start)} – {day_name(end)}"


def command(text, spots, today, trips):
    """The answer to a command about trips, or None if it is another command. Changes the list `trips`."""
    word, _, rest = text.strip().partition(" ")
    word = plain(word.split("@")[0])
    try:
        if word in ("/wyjazd", "/trip"):
            return say("trip_added", trip=title(add(rest, spots, today, trips)))
        if word in ("/urlop", "/holiday"):
            saved = next((t for t in trips if t.get("kind") == "vacation" and t["to"] >= str(today)), None)
            if rest.strip():
                saved = add_holiday(rest, today, trips)
            return say("trip_added", trip=title(saved)) if saved else say("holiday_help")
        if word in ("/wyjazdy", "/trips"):
            current = [title(t) for t in trips if t["to"] >= str(today)]
            return "\n".join(current) if current else say("trip_none")
        if word in ("/usun", "/remove"):
            gone = remove(rest, trips)
            return say("trip_removed", trip="; ".join(title(t) for t in gone)) if gone else say("trip_none")
    except TripError as err:
        help_ = "holiday_help" if word in ("/urlop", "/holiday") else "trip_help"
        return say(str(err)) + ("" if str(err) == "trip_help" else "\n" + say(help_))
    return None


def middle(values, low=.2, high=.8):
    """The middle 60 % of the scenarios."""
    values = sorted(values)
    return values[int(low * (len(values) - 1))], values[round(high * (len(values) - 1))]


def midnight(day):
    """The start of a day in Kraków in winter, in UTC."""
    return rules.at6(day) - timedelta(hours=7)


def curves(members, name, start, hours, step=3):
    """[(time, low, middle, high)] every few hours, from the runs that reach that far."""
    out = []
    for t in (start + timedelta(hours=i) for i in range(0, hours + 1, step)):
        values = sorted(m[name][t] for m in members if t in m[name])
        if values:
            low, high = middle(values)
            out.append((t, low, values[len(values) // 2], high))
    return out


def sky_kind(members, day):
    """The weather sign for the hours 7 to 16 of a day, as most runs have it."""
    counts = {}
    for member in members:
        rain, temp, cloud = (rules.window(member[v], rules.at6(day), 9) for v in ("precipitation", "temperature_2m", "cloud_cover"))
        if None in rain or None in temp or None in cloud:
            continue
        cover = sum(cloud) / 9
        wet = sum(rain) >= 1
        kind = ("rain" if sum(temp) / 9 > 1 else "snowfall") if wet else "sunny" if cover < 30 else "partly cloudy" if cover < 70 else "cloudy"
        counts[kind] = counts.get(kind, 0) + 1
    return max(counts, key=counts.get) if counts else "cloudy"


def outlook(trip, members, today, before=3):
    """What the scenarios say for each day of the trip that is still ahead and within reach, and for a few days `before` it."""
    first, end = date.fromisoformat(trip["from"]), date.fromisoformat(trip["to"])
    start = max(first - timedelta(days=before), today)
    days, best_morning, covered = [], {}, {}
    for ahead in range((start - today).days, min((end - today).days, REACH) + 1):
        day, own = today + timedelta(days=ahead), today + timedelta(days=ahead) >= first
        temps, snow, clear, wind, both = [], [], [], [], 0
        for i, member in enumerate(members):
            fresh = rules.member_snow(member, rules.at6(day), 48)
            temp, cloud, blow = (rules.window(member[v], rules.at6(day), 9) for v in ("temperature_2m", "cloud_cover", "wind"))
            if fresh is None or None in temp or None in cloud or None in blow:
                continue
            sunny = sum(cloud) / 9 < CLEAR
            temps.append(sum(temp) / 9)
            snow.append(fresh)
            clear.append(sunny)
            wind.append(sum(blow) / 9)
            both += sunny and fresh >= POWDER_CM
            if own:
                covered[i] = covered.get(i, 0) + 1
                best_morning[i] = max(best_morning.get(i, 0), fresh)
        new = sorted(s for s in (rules.member_snow(m, midnight(day) + timedelta(hours=23), 24) for m in members) if s is not None)
        if snow and new:
            low, high = middle(new)
            days.append({"day": day, "trip": own, "runs": len(snow), "temp": middle(temps), "snow": middle(snow), "clear": sum(clear) / len(clear),
                         "wind": sorted(wind)[len(wind) // 2], "powder": sum(s >= POWDER_CM for s in snow) / len(snow),
                         "best": both / len(snow), "new": (low, new[len(new) // 2], high), "sky": sky_kind(members, day)})
    # a run that ends halfway through the trip cannot say "no powder", so only runs that see every shown day are counted
    whole = [i for i, n in covered.items() if n == sum(d["trip"] for d in days)]
    return {"days": days, "chance": sum(best_morning[i] >= rules.LOUD_CM for i in whole) / len(whole) if whole else None,
            **{key: curves(members, name, midnight(days[0]["day"]), 24 * len(days)) if days else []
               for key, name in (("temp", "temperature_2m"), ("wind", "wind"))}}
