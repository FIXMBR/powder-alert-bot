"""Replays the bot on past days: python3 research/demo.py 2026-03-27 [more days] [--style d]

Real archives: Open-Meteo's stored forecasts, IMGW measurements (research/backtest/data, see run.sh) and avalanche bulletins.
The stored forecasts are the freshest run of each hour, so they are a bit better than what the bot would have had that morning.
There is no archive of the two-week ensemble, nor of the Slovak stations used here, so those parts are missing. Nothing is sent.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from powder import __main__ as bot, rules, sources, styles, trips      # noqa: E402

DATA = ROOT / "research" / "backtest" / "data"
ARCHIVE = "https://historical-forecast-api.open-meteo.com/v1/forecast?"


def rows(pattern, start):
    for path in DATA.glob(pattern):
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():
                if name.startswith(start) and not name.startswith(start + "_t"):
                    yield from csv.reader(io.StringIO(z.read(name).decode("cp1250", "replace")))


def measurements():
    depth, wind, temp = defaultdict(dict), {}, {}
    for pattern, start, d, s in (("imgw/opad_*.zip", "o_d", 8, 9), ("imgw/synop_*.zip", "s_d", 16, 17)):
        for r in rows(pattern, start):
            if r[s] != "8" and (r[d] or r[s] == "9"):
                depth[r[0]][date(int(r[2]), int(r[3]), int(r[4]))] = float(r[d] or 0)
    for r in rows("term/*.zip", "s_t"):
        if r[0] == bot.KASPROWY:
            t = datetime(int(r[2]), int(r[3]), int(r[4]), int(r[5]))
            if r[26] != "8":
                wind[t] = float(r[25] or 0) * 3.6
            if r[30] != "8" and r[29]:
                temp[t] = float(r[29])
    return depth, wind, temp


def archived_forecast(points, variables, first, last):
    """[{model: {variable: {time: value}}}] for points of (lat, lon, height). Small requests, kept on disk: the archive is slow."""
    folder = DATA / "demo"
    folder.mkdir(parents=True, exist_ok=True)
    out = [{} for _ in points]
    for model in rules.MODELS:
        for i in range(0, len(points), 5):
            part = points[i:i + 5]
            query = urllib.parse.urlencode({
                "latitude": ",".join(str(p[0]) for p in part), "longitude": ",".join(str(p[1]) for p in part),
                "elevation": ",".join(str(p[2]) for p in part), "hourly": ",".join(variables), "models": model,
                "start_date": first, "end_date": last, "timezone": "UTC"}, safe=",")
            kept = folder / (hashlib.sha1(query.encode()).hexdigest() + ".json")
            if not kept.exists():
                for attempt in range(12):        # the first request for a period can take minutes
                    try:
                        body = urllib.request.urlopen(ARCHIVE + query, timeout=130).read()
                        break
                    except OSError as err:
                        print("archive, trying again:", type(err).__name__, file=sys.stderr, flush=True)
                        time.sleep(3)
                json.loads(body)
                kept.write_bytes(body)
                time.sleep(1)
            reply = json.loads(kept.read_text())
            for n, place in enumerate(reply if isinstance(reply, list) else [reply]):
                hourly = place["hourly"]
                times = [sources.utc(t) for t in hourly["time"]]
                out[i + n][model] = {v: {t: x for t, x in zip(times, hourly.get(v, [])) if x is not None} for v in variables}
    return out


VARIABLES = ("precipitation", "temperature_2m", "wind_speed_10m", "wind_speed_800hPa", "wind_speed_850hPa",
             "wind_direction_800hPa", "cloud_cover", "sunshine_duration", "freezing_level_height")


def replay(day, measured, with_map=True):
    depth, wind, temp = measured
    seen_until = rules.at6(day)
    first, last = day - timedelta(days=2), day + timedelta(days=11)

    def open_meteo(spots):
        found = archived_forecast([(s["lat"], s["lon"], s["top"]) for s in spots], VARIABLES, first, last)
        return {s["id"]: f for s, f in zip(spots, found)}

    def snow_grid(points):
        found = archived_forecast(points, ("precipitation", "temperature_2m"), day - timedelta(days=1), day + timedelta(days=3))
        return [(p[0], p[1], f) for p, f in zip(points, found)]

    def slovak():
        reply, _ = sources.fetch_json("laviny.sk", f"https://static.laviny.sk/bulletins/{day}/{day}_SK_en_CAAMLv6_2022.json", tries=1)
        return {r["regionID"]: sources._bulletin(b) for b in reply["bulletins"] for r in b["regions"]}

    def quiet(function):
        def inner(*args):
            try:
                return function(*args)
            except sources.SourceError:
                return {}                   # the European collection fills in the level
        return inner

    known = lambda series: {t: v for t, v in series.items() if seen_until - timedelta(hours=169) < t <= seen_until}      # noqa: E731
    fakes = {
        "open_meteo": open_meteo, "snow_grid": snow_grid, "slovak": quiet(slovak), "topr": quiet(sources.topr),
        "ensemble": lambda spots: {}, "shmu_snow": lambda day: {}, "chmi_snow": lambda station, day: {}, "imgw_gauge": lambda station: ({}, {}),
        "imgw_snow": lambda station: ({d: v for d, v in depth[station].items() if d <= day and v < 900}, {}),
        "imgw_hourly": lambda station: (known(wind), known(temp))}
    with mock.patch.multiple(sources, **fakes), mock.patch.object(bot, "read_log", return_value=[]), \
            mock.patch.object(trips, "load", return_value=[]), \
            (mock.patch.object(bot, "map_data", lambda *a: None) if not with_map else mock.patch.object(bot, "LOG", bot.LOG)):
        return bot.run(day, use_meteoblue=False, with_chart=False, every_day=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("days", nargs="+", type=date.fromisoformat)
    parser.add_argument("--style", default="a", choices=styles.STYLES)
    parser.add_argument("--no-map", action="store_true")
    parser.add_argument("--save", type=Path, help="folder for the pictures")
    args = parser.parse_args()
    bot.load_env()
    measured = measurements()
    for day in args.days:
        result = replay(day, measured, not args.no_map)
        with mock.patch.object(styles, "current", return_value=args.style):
            items = bot.public_messages(result)
        print(f"\n######## {day}")
        for n, item in enumerate(items):
            if "photo" in item:
                print(f"[picture: {item['photo'][0]}]")
                if args.save:
                    (args.save / f"{day}-{n}.jpg").write_bytes(item["photo"][1])
            else:
                print(re.sub("<[^>]*>", "", item["text"]) + "\n---")


if __name__ == "__main__":
    main()
