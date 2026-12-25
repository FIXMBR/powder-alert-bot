"""Everything that touches the network. Errors never contain URLs, because some carry keys."""
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .rules import MODELS, WIND_FACTOR

LEVELS = {"no_snow": 0, "low": 1, "moderate": 2, "considerable": 3, "high": 4, "very_high": 5}


class SourceError(Exception):
    pass


def fetch(name, url, headers=None, data=None, tries=3):
    request = urllib.request.Request(url, data=data, headers={"User-Agent": "powder-digest/1.0", **(headers or {})})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(request, timeout=60) as reply:
                return reply.read(), reply.headers
        except urllib.error.HTTPError as err:
            problem = f"HTTP {err.code}"
            if err.code < 500 and err.code != 429:
                break
        except (OSError, ValueError) as err:
            problem = type(err).__name__
        if attempt + 1 < tries:
            # Open-Meteo counts by the minute, and /urlop alone uses up most of one
            time.sleep(61 if problem == "HTTP 429" and "open-meteo.com" in url else 5 * (attempt + 1))
    raise SourceError(f"{name}: {problem}") from None


def fetch_json(name, url, **kw):
    body, headers = fetch(name, url, **kw)
    try:
        return json.loads(body), headers
    except ValueError:
        raise SourceError(f"{name}: unreadable reply") from None


def utc(text):
    return datetime.fromisoformat(text.replace("Z", "")[:19])


# ---------- forecasts ----------

def open_meteo(spots):
    """{spot id: {model: {variable: {time: value}}}}, from yesterday to 10 days ahead."""
    variables = ("precipitation", "temperature_2m", "wind_speed_10m", "wind_speed_800hPa", "wind_speed_850hPa",
                 "wind_direction_800hPa", "cloud_cover", "sunshine_duration", "freezing_level_height")
    query = urllib.parse.urlencode({
        "latitude": ",".join(str(s["lat"]) for s in spots),
        "longitude": ",".join(str(s["lon"]) for s in spots),
        "elevation": ",".join(str(s["top"]) for s in spots),
        "hourly": ",".join(variables), "models": ",".join(MODELS),
        "past_days": 2, "forecast_days": 12, "timezone": "UTC"}, safe=",")
    reply, _ = fetch_json("Open-Meteo", f"https://api.open-meteo.com/v1/forecast?{query}")
    reply = reply if isinstance(reply, list) else [reply]
    if len(reply) != len(spots):
        raise SourceError("Open-Meteo: wrong number of places")
    out = {}
    for spot, place in zip(spots, reply):
        hourly = place["hourly"]
        times = [utc(t) for t in hourly["time"]]
        out[spot["id"]] = {
            m: {v: {t: x for t, x in zip(times, hourly.get(f"{v}_{m}", [])) if x is not None} for v in variables}
            for m in MODELS}
    return out


def ensemble(spots):
    """{spot id: [{"precipitation": ..., "temperature_2m": ...} for each of the 51 ECMWF ensemble runs]}, 15 days."""
    query = urllib.parse.urlencode({
        "latitude": ",".join(str(s["lat"]) for s in spots), "longitude": ",".join(str(s["lon"]) for s in spots),
        "elevation": ",".join(str(s["top"]) for s in spots), "hourly": "precipitation,temperature_2m",
        "models": "ecmwf_ifs025_ensemble", "forecast_days": 15, "timezone": "UTC"}, safe=",")
    reply, _ = fetch_json("two-week forecast", f"https://ensemble-api.open-meteo.com/v1/ensemble?{query}", tries=2)
    out = {}
    for spot, place in zip(spots, reply if isinstance(reply, list) else [reply], strict=True):
        hourly, times = place["hourly"], [utc(t) for t in place["hourly"]["time"]]
        out[spot["id"]] = [
            {v: {t: x for t, x in zip(times, hourly[v + name[len("precipitation"):]]) if x is not None}
             for v in ("precipitation", "temperature_2m")}
            for name in hourly if name.startswith("precipitation")]
    return out


KEEP_HOURS = 3


def many_members(places, saved=None):
    """{place id: the 51 ECMWF runs, as in trip_members} for up to 15 days, in one request.

    It is a big one (10 MB), so the reply is kept in the file `saved` and used again for a few hours.
    """
    query = urllib.parse.urlencode({
        "latitude": ",".join(str(p["lat"]) for p in places), "longitude": ",".join(str(p["lon"]) for p in places),
        "elevation": ",".join(str(p["top"]) for p in places), "models": "ecmwf_ifs025_ensemble",
        "hourly": "precipitation,temperature_2m,cloud_cover,wind_speed_850hPa,wind_speed_700hPa",
        "past_days": 2, "forecast_days": 15, "timezone": "UTC"}, safe=",")
    kept = None
    if saved and saved.exists() and time.time() - saved.stat().st_mtime < KEEP_HOURS * 3600:
        try:
            kept = json.loads(gzip.decompress(saved.read_bytes()))
        except (OSError, EOFError, ValueError):
            pass
    if not kept or kept["query"] != query:
        reply, _ = fetch_json("two-week forecast", f"https://ensemble-api.open-meteo.com/v1/ensemble?{query}", tries=2)
        kept = {"query": query, "reply": reply if isinstance(reply, list) else [reply]}
        if saved:
            saved.parent.mkdir(exist_ok=True)
            saved.write_bytes(gzip.compress(json.dumps(kept).encode(), 3))
    return {place["id"]: _members(one, place) for place, one in zip(places, kept["reply"], strict=True)}


def _members(reply, place):
    """The runs in one reply: [{variable: {time: value}}], with "wind" taken at the height of the place's top."""
    share = min(max((place["top"] - 1500) / 1500, 0), 1)        # 850 hPa is about 1500 m, 700 hPa about 3000 m
    out, hourly, times = [], reply["hourly"], [utc(t) for t in reply["hourly"]["time"]]
    for name in [n for n in hourly if n.startswith("precipitation")]:
        run = name[len("precipitation"):]
        member = {v: {t: x for t, x in zip(times, hourly[v + run]) if x is not None}
                  for v in ("precipitation", "temperature_2m", "cloud_cover")}
        member["wind"] = {t: WIND_FACTOR * (a + (b - a) * share) for t, a, b in
                          zip(times, hourly["wind_speed_850hPa" + run], hourly["wind_speed_700hPa" + run])
                          if a is not None and b is not None}
        out.append(member)
    return out


def trip_members(place):
    """ECMWF (51 runs, 15 days) and GFS (31 runs, longer) for one place, wind taken at the height of its top."""
    out = []
    for model, days in (("ecmwf_ifs025_ensemble", 15), ("gfs_seamless", 20)):
        query = urllib.parse.urlencode({
            "latitude": place["lat"], "longitude": place["lon"], "elevation": place["top"], "models": model,
            "hourly": "precipitation,temperature_2m,cloud_cover,wind_speed_850hPa,wind_speed_700hPa",
            "past_days": 2, "forecast_days": days, "timezone": "UTC"}, safe=",")
        reply, _ = fetch_json("trip forecast", f"https://ensemble-api.open-meteo.com/v1/ensemble?{query}", tries=2)
        out += _members(reply, place)
    return out


def geocode(name):
    query = urllib.parse.urlencode({"name": name, "count": 1, "language": "pl"})
    reply, _ = fetch_json("place search", f"https://geocoding-api.open-meteo.com/v1/search?{query}")
    return (reply.get("results") or [None])[0]


def snow_grid(points):
    """Hourly forecasts for the map: [(lat, lon, forecast)] for points of (lat, lon, height)."""
    out = []
    for i in range(0, len(points), 100):
        part = points[i:i + 100]
        query = urllib.parse.urlencode({
            "latitude": ",".join(str(p[0]) for p in part), "longitude": ",".join(str(p[1]) for p in part),
            "elevation": ",".join(str(p[2]) for p in part), "hourly": "precipitation,temperature_2m",
            "models": ",".join(MODELS), "past_days": 1, "forecast_days": 5, "timezone": "UTC"}, safe=",")
        reply, _ = fetch_json("map forecast", f"https://api.open-meteo.com/v1/forecast?{query}")
        for p, place in zip(part, reply, strict=True):
            hourly, times = place["hourly"], [utc(t) for t in place["hourly"]["time"]]
            out.append((p[0], p[1], {m: {v: {t: x for t, x in zip(times, hourly.get(f"{v}_{m}", [])) if x is not None}
                                         for v in ("precipitation", "temperature_2m")} for m in MODELS}))
    return out


def meteoblue(spot, key):
    """(hourly series, credits used)"""
    query = urllib.parse.urlencode({"lat": spot["lat"], "lon": spot["lon"], "asl": spot["top"], "tz": "UTC",
                                    "format": "json", "forecast_days": 5, "apikey": key})
    reply, headers = fetch_json("meteoblue", f"https://my.meteoblue.com/packages/basic-1h?{query}", tries=2)
    hourly, times = reply["data_1h"], [utc(t) for t in reply["data_1h"]["time"]]
    series = {
        "frozen_mm": {t: (p or 0) * (f or 0) for t, p, f in zip(times, hourly["precipitation"], hourly["snowfraction"])},
        "wind_kmh": {t: w * 3.6 for t, w in zip(times, hourly["windspeed"]) if w is not None},
        "temp": dict(zip(times, hourly["temperature"])),
    }
    return series, int(headers.get("mb-credits-accounted") or 8000)


# the first has wind speed and gusts as curves; the second has wind barbs only and is the spare. The free key covers both
CHARTS = ("meteogram_extended", "meteogram_one")


def meteoblue_chart(spot, key, language="en"):
    """Meteoblue's chart for a week, from its image service: the first of CHARTS that it hands out."""
    query = urllib.parse.urlencode({"lat": spot["lat"], "lon": spot["lon"], "asl": spot["top"], "tz": "Europe/Warsaw",
                                    "windspeed_units": "kmh", "lang": language, "location_name": spot["name"], "apikey": key})
    for chart in CHARTS:
        try:
            body, _ = fetch("meteoblue chart", f"https://my.meteoblue.com/images/{chart}?{query}", tries=2)
            if body.startswith(b"\x89PNG"):
                return body
            problem = SourceError("meteoblue chart: not an image")
        except SourceError as err:
            problem = err
    raise problem


# ---------- measurements ----------

IMGW = "https://hydro-back.imgw.pl/station/meteo"
IMGW_HEADERS = {"Referer": "https://hydro.imgw.pl/"}


def imgw_snow(station):
    """{date: depth in cm} at 06 UTC. Values of 900 and up are codes, not centimetres."""
    reply, _ = fetch_json("IMGW snow", f"{IMGW}/data2?id={station}", headers=IMGW_HEADERS)
    depth = {utc(x["date"]).date(): x["value"] for x in reply.get("snowCoverSize", [])
             if x["value"] is not None and x["value"] < 900}
    rain = {utc(x["date"]).date(): x["value"] for x in reply.get("precip", []) if x["value"] is not None}
    return depth, rain


def imgw_gauge(station):
    """Hourly precipitation (mm) and temperature of the last three days."""
    reply, _ = fetch_json("IMGW rain", f"{IMGW}/data?id={station}&hoursInterval=73", headers=IMGW_HEADERS)
    return tuple({utc(x["date"]): x["value"] for x in reply.get(key) or [] if x["value"] is not None} for key in ("precip", "temperature"))


def chmi_snow(station, today):
    """{date: depth in cm} from the Czech weather service's open data. It runs about two days late."""
    out, problem = {}, None
    for day in {today, today - timedelta(days=7)}:
        try:
            reply, _ = fetch_json("ČHMÚ snow", f"https://opendata.chmi.cz/meteorology/climate/recent/data/daily/dly-{station}-{day:%Y%m}.json", tries=2)
        except SourceError as err:              # around the turn of the month one of the two files may be missing
            problem = err
            continue
        table = reply["data"]["data"]
        name, when, value = (table["header"].split(",").index(c) for c in ("ELEMENT", "DT", "VAL"))
        out.update({date.fromisoformat(r[when][:10]): float(r[value]) for r in table["values"] if r[name] == "SCE" and r[value] not in (None, "")})
    if not out and problem:
        raise problem
    return out


def shmu_snow(today):
    """{station: {date: depth in cm}} at 7:00 for the last days, from the Slovak weather service's open data (CC BY 4.0)."""
    out = {}
    for day in (today - timedelta(days=i) for i in range(4)):
        name = urllib.parse.quote(f"aws1min - {day} 07-00-00.json")
        try:
            reply, _ = fetch_json("SHMÚ snow", f"https://opendata.shmu.sk/meteorology/climate/now/data/{day:%Y%m%d}/{name}", tries=2)
        except SourceError:
            if day < today:             # this morning's file may simply not be there yet
                raise
            continue
        for row in reply["data"]:
            if row.get("sneh_pokr") is not None and 0 <= row["sneh_pokr"] < 900:
                out.setdefault(str(row["ind_kli"]), {})[day] = row["sneh_pokr"]
    return out


def imgw_hourly(station):
    """Hourly wind (km/h) and temperature of the last seven days."""
    reply, _ = fetch_json("IMGW wind", f"{IMGW}/data?id={station}&hoursInterval=169", headers=IMGW_HEADERS)
    return ({utc(x["date"]): x["value"] * 3.6 for x in reply["wind"].get("velocityObs", []) if x["value"] is not None},
            {utc(x["date"]): x["value"] for x in reply.get("temperature", []) if x["value"] is not None})


# ---------- avalanche danger: {region: {"level": int, "problems": [...]}} ----------

def topr(today):
    """TOPR publishes in the evening for the next day, so the current file is usually yesterday's."""
    for day in (today, today - timedelta(days=1)):
        try:
            reply, _ = fetch_json("TOPR", f"https://lawiny.topr.pl/wp-content/uploads/caaml/caaml_en_{day}.json", tries=2)
        except SourceError as err:
            problem = err
            continue
        return {"PL-12": _bulletin(reply[0])}
    raise problem


def slovak():
    reply, _ = fetch_json("laviny.sk", "https://static.laviny.sk/bulletins/latest/SK_en_CAAMLv6_2022.json")
    return {r["regionID"]: _bulletin(b) for b in reply["bulletins"] for r in b["regions"]}


def _local(text):
    """'2026-12-25T23:00:00Z' or TOPR's '2026-12-25T20:00:00000' as Polish local time."""
    if not text:
        return None
    moment = utc(text)
    return moment.replace(tzinfo=ZoneInfo("UTC")).astimezone(ZoneInfo("Europe/Warsaw")).replace(tzinfo=None) if text.endswith("Z") else moment


def _bulletin(b):
    levels = [LEVELS[r["mainValue"]] for r in b.get("dangerRatings", []) if r.get("mainValue") in LEVELS]
    if not levels:
        raise SourceError("avalanche bulletin: no danger level in it")
    details = [{"type": p["problemType"].replace("_", " "), "aspects": p.get("aspects") or [],
                "above": (p.get("elevation") or {}).get("lowerBound"), "below": (p.get("elevation") or {}).get("upperBound")}
               for p in b.get("avalancheProblems", [])]
    return {"level": max(levels), "problems": list(dict.fromkeys(p["type"] for p in details)), "details": details,
            "until": _local((b.get("validTime") or {}).get("endTime"))}


def eaws(today):
    """Unofficial collection of all European bulletins. Used where there is no direct source."""
    for day in (today, today - timedelta(days=1)):
        try:
            reply, _ = fetch_json("EAWS ratings", f"https://static.avalanche.report/eaws_bulletins/{day}/{day}.ratings.json", tries=2)
        except SourceError as err:
            problem = err
            continue
        out = {}
        for region, level in reply["maxDangerRatings"].items():
            if ":" in region:
                continue
            # the Tatras come as PL-12-01 and PL-12-02 there; the whole takes the highest level of its parts
            for name in {region, region.rsplit("-", 1)[0]}:
                if level > out.get(name, {"level": -1})["level"]:
                    out[name] = {"level": level, "problems": [], "until": None}
        return out
    raise problem


# ---------- Telegram ----------

def telegram(token, method, fields=None, photo=None):
    url = f"https://api.telegram.org/bot{token}/{method}"
    if photo is None:
        body, headers = urllib.parse.urlencode(fields or {}).encode(), {}
    else:
        mark, kind = uuid.uuid4().hex, "png" if photo.startswith(b"\x89PNG") else "jpeg"
        body = b"".join(f'--{mark}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in fields.items())
        body += (f'--{mark}\r\nContent-Disposition: form-data; name="photo"; filename="snow.{kind}"\r\n'
                 f"Content-Type: image/{kind}\r\n\r\n").encode() + photo + f"\r\n--{mark}--\r\n".encode()
        headers = {"Content-Type": f"multipart/form-data; boundary={mark}"}
    return fetch_json("Telegram", url, data=body, headers=headers)[0]
