"""Your own trips: "/wyjazd chopok 06.01-10.01" in Telegram, or --add-trip in the terminal. Kept in trips.json."""
import json
import re
import unicodedata
from datetime import date, timedelta
from pathlib import Path

from . import rules, sources
from .texts import day_name, local, say

FILE = Path(__file__).resolve().parent.parent / "trips.json"
REACH = 18              # days ahead that the ensembles can say something about
POWDER_CM = 10
CLEAR = 50              # % of cloud: below this the day counts as clear


class TripError(ValueError):
    """Carries a key of texts.py."""


def load():
    return json.loads(FILE.read_text()) if FILE.exists() else []


def save(trips):
    FILE.write_text(json.dumps(trips, ensure_ascii=False, indent=2) + "\n")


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


def find_place(text, spots):
    """A spot from spots.json by any of its names, otherwise a town from the geocoder. '2800m' sets the height."""
    height = re.search(r"\b(\d{3,4})\s*m\b", text)
    name = re.sub(r"\b\d{3,4}\s*m\b", "", text).strip()
    if len(name) < 3:
        raise TripError("trip_no_place")
    wanted, place = plain(name), None
    for exact in (True, False):
        for spot in spots:
            covers = [c if isinstance(c, str) else c["name"] for c in spot.get("covers", [])]
            known = [plain(n) for n in (spot["id"], spot["name"], spot.get("name_pl", spot["name"]), *covers)]
            if not place and (wanted in known if exact else any(k.startswith(wanted) for k in known)):
                place = {k: spot[k] for k in ("name", "name_pl", "lat", "lon", "top", "danger", "page") if k in spot}
    if not place:
        town = sources.geocode(name)
        if not town:
            raise TripError("trip_no_place")
        place = {"name": town["name"], "lat": town["latitude"], "lon": town["longitude"], "top": round(town.get("elevation") or 1500)}
    if height:
        place["top"] = int(height[1])
    return place


def add(text, spots, today):
    """'chopok 06.01-10.01' -> the saved trip."""
    match = re.fullmatch(r"\s*(.+?)\s+(\d[\d.]*\s*[-–]\s*\d[\d.]*)\s*", text)
    if not match:
        raise TripError("trip_help")
    start, end = parse_dates(match[2], today)
    trip = {**find_place(match[1], spots), "from": str(start), "to": str(end)}
    save(sorted([t for t in load() if (t["name"], t["from"]) != (trip["name"], trip["from"])] + [trip], key=lambda t: t["from"]))
    return trip


def remove(text):
    gone = [t for t in load() if plain(text.strip()) and plain(local(t)).startswith(plain(text.strip()))]
    save([t for t in load() if t not in gone])
    return gone


def title(trip):
    start, end = date.fromisoformat(trip["from"]), date.fromisoformat(trip["to"])
    return f"{local(trip)}, {day_name(start)} – {day_name(end)}"


def command(text, spots, today):
    """The answer to one Telegram message, or None if it is not a command for us."""
    word, _, rest = text.strip().partition(" ")
    word = plain(word.split("@")[0])
    try:
        if word in ("/wyjazd", "/trip"):
            return say("trip_added", trip=title(add(rest, spots, today)))
        if word in ("/wyjazdy", "/trips"):
            current = [title(t) for t in load() if t["to"] >= str(today)]
            return "\n".join(current) if current else say("trip_none")
        if word in ("/usun", "/remove"):
            gone = remove(rest)
            return say("trip_removed", trip="; ".join(title(t) for t in gone)) if gone else say("trip_none")
    except TripError as err:
        return say(str(err)) + ("" if str(err) == "trip_help" else "\n" + say("trip_help"))
    return say("bot_help") if word.startswith("/") else None


def middle(values, low=.2, high=.8):
    """The middle 60 % of the scenarios."""
    values = sorted(values)
    return values[int(low * (len(values) - 1))], values[round(high * (len(values) - 1))]


def outlook(trip, members, today):
    """What the scenarios say for each day of the trip that is still ahead and within reach."""
    start, end = max(date.fromisoformat(trip["from"]), today), date.fromisoformat(trip["to"])
    days, best_morning, covered = [], {}, {}
    for ahead in range((start - today).days, min((end - today).days, REACH) + 1):
        day = today + timedelta(days=ahead)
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
            covered[i] = covered.get(i, 0) + 1
            best_morning[i] = max(best_morning.get(i, 0), fresh)
        if snow:
            days.append({"day": day, "runs": len(snow), "temp": middle(temps), "snow": middle(snow), "clear": sum(clear) / len(clear),
                         "wind": sorted(wind)[len(wind) // 2], "powder": sum(s >= POWDER_CM for s in snow) / len(snow),
                         "best": both / len(snow)})
    # a run that ends halfway through the trip cannot say "no powder", so only runs that see every shown day are counted
    whole = [i for i, n in covered.items() if n == len(days)]
    return {"days": days, "chance": sum(best_morning[i] >= rules.LOUD_CM for i in whole) / len(whole) if whole else None}
