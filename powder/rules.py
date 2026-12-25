"""The decisions: how much fresh snow to expect and what is worth an alert.

Thresholds come from the Kasprowy backtest in RESEARCH.md. They are unproven for other spots.
"""
import math
from datetime import datetime, timedelta

MODELS = ("icon_seamless", "ecmwf_ifs025", "gfs_seamless")
CM_PER_MM = 0.73        # measured depth rise per mm of forecast frozen precipitation
FROZEN_BELOW = 0.5      # °C
THAW_BIAS = {"ecmwf_ifs025": 0.5, "icon_seamless": 2.0}     # °C to take off the warmest hour before calling it a thaw
LOUD_CM = 14
LOOK_CM = 10
BIG_CM = 20
EPIC_CM = 30
HEADS_UP_CM = 12        # two mornings ahead
CALM_KMH = 20           # "no wind": mean over the 54 h around the storm; Kasprowy averages 23
MID_KMH = 30            # "some wind": up to here 30 cm are worth as much as 14 cm without wind
TRIP_CM = 40            # in 72 h
WAIT_DANGER = 4         # from this avalanche level on: "wait", not "go"
WIND_FACTOR = 1.2       # pressure-level wind reads low against the Kasprowy station
# Surface wind on Kasprowy comes out at a third of the real one. These factors match the station's mean.
KASPROWY_FACTORS = {"icon_seamless": 2.57, "ecmwf_ifs025": 3.1, "gfs_seamless": 3.2}


def at6(day):
    """06:00 UTC, when IMGW reads snow depth."""
    return datetime(day.year, day.month, day.day, 6)


def window(series, start, hours):
    return [series.get(start + timedelta(hours=i)) for i in range(1, hours + 1)]


def frozen_mm(fc, model, start, hours=24):
    """Frozen precipitation after `start`, or None if the model does not reach that far."""
    rain = window(fc[model]["precipitation"], start, hours)
    # ICON temperature is the best of the three on Kasprowy, but it ends after a week.
    temp = window(fc["icon_seamless"]["temperature_2m"], start, hours)
    if None in temp:
        temp = window(fc[model]["temperature_2m"], start, hours)
    if None in rain or None in temp:
        return None
    return sum(r for r, t in zip(rain, temp) if t < FROZEN_BELOW)


def mean_cm(fc, start):
    values = [v for v in (frozen_mm(fc, m, start) for m in MODELS) if v is not None]
    return CM_PER_MM * sum(values) / len(values) if values else None


def gauge_cm(rain, temp, today):
    """Fresh snow of the last 24 h from a rain gauge: precipitation in freezing hours. None if hours are missing.

    Checked at three stations with snow readings: 1 to 2 cm off on average (research/backtest, RESEARCH.md).
    """
    hours = [at6(today) - timedelta(hours=i) for i in range(24)]
    known = [h for h in hours if h in rain and h in temp]
    return CM_PER_MM * sum(rain[h] for h in known if temp[h] < FROZEN_BELOW) if len(known) >= 22 else None


def expected_fresh(fc, today, ahead, measured_rise=None):
    """Fresh snow over the 48 h up to 06 UTC, `ahead` days from today."""
    start = at6(today) + timedelta(days=ahead - 2)
    first = measured_rise if ahead == 1 and measured_rise is not None else mean_cm(fc, start)
    second = mean_cm(fc, start + timedelta(days=1))
    return None if first is None or second is None else first + second


def stays_cold(fc, today, ahead):
    """No thaw from the morning before until mid-afternoon on the day itself.

    ECMWF tells this best on Kasprowy (research/backtest/thaw.py). ICON reads too warm in the sun and only fills in.
    """
    for model, bias in THAW_BIAS.items():
        temp = window(fc[model]["temperature_2m"], at6(today) + timedelta(days=ahead - 1), 33)
        if None not in temp:
            return max(temp) - bias <= 0.5
    return None


def summit_wind(fc, start, hours, top):
    """Mean km/h on exposed ground over the hours after `start`, from the wind at about 1500 or 2000 m."""
    level, means = "wind_speed_800hPa" if top >= 1700 else "wind_speed_850hPa", []
    for model in ("icon_seamless", "gfs_seamless"):
        values = window(fc[model].get(level, {}), start, hours)
        if None not in values:
            means.append(sum(values) / len(values))
    return WIND_FACTOR * sum(means) / len(means) if means else None


def kasprowy_wind(fc, start, hours):
    """Mean km/h on Kasprowy over the hours after `start`, corrected to what the station shows."""
    means = []
    for model, factor in KASPROWY_FACTORS.items():
        values = window(fc[model]["wind_speed_10m"], start, hours)
        if None not in values:
            means.append(factor * sum(values) / hours)
    return sum(means) / len(means) if means else None


def storm_wind(fc, today, measured):
    """Mean wind on Kasprowy from yesterday morning to tomorrow noon: measured so far, then forecast."""
    start = at6(today)
    seen = [measured[t] for t in (start - timedelta(hours=i) for i in range(24)) if t in measured]
    past = sum(seen) / len(seen) if len(seen) >= 18 else kasprowy_wind(fc, start - timedelta(days=1), 24)
    ahead = kasprowy_wind(fc, start, 30)
    return None if past is None or ahead is None else (24 * past + 30 * ahead) / 54


def wind_direction(fc, start, hours):
    """Direction the wind blows from at about 2000 m, in degrees (ICON)."""
    speed = window(fc["icon_seamless"]["wind_speed_800hPa"], start, hours)
    angle = window(fc["icon_seamless"]["wind_direction_800hPa"], start, hours)
    pairs = [(s, math.radians(a)) for s, a in zip(speed, angle) if s is not None and a is not None]
    return mean_direction(pairs)


def mean_direction(pairs):
    if not pairs:
        return None
    east, north = sum(s * math.sin(a) for s, a in pairs), sum(s * math.cos(a) for s, a in pairs)
    return math.degrees(math.atan2(east, north)) % 360


def compass(degrees):
    return ("N", "NE", "E", "SE", "S", "SW", "W", "NW")[round(degrees / 45) % 8]


def wind_label(kmh):
    if kmh is None:
        return "unknown wind"
    if kmh <= CALM_KMH:
        return "calm"
    return "some wind" if kmh <= MID_KMH else "windy" if kmh <= 45 else "stormy"


def is_halny(kmh, degrees):
    """Warm, strong wind from the south that wrecks snow in the Tatras."""
    return kmh is not None and degrees is not None and kmh > 45 and 135 <= degrees <= 235


def verdict(fresh, cold, base, min_base, danger, ahead, storm=None, day_wind=None):
    """What to say about a place. The first line that fits wins:

    tomorrow (ahead 1): None under 10 cm, 'wait' at avalanche level 4+, 'thaw', 'thin' = base too small or not measured,
    the two top alerts, equally good: 'jackpot' = 14 cm without wind and 'epic' = 30 cm with at most some wind,
    then 'loud' from 14 cm and 'look' from 10. storm = storm_wind(), only known for the Tatras; elsewhere day_wind stands in.
    The day after (ahead 2): 'heads-up' or None.
    """
    if fresh is None or cold is None or ahead not in (1, 2):
        return None
    solid = base is not None and base >= (min_base or 0)
    if ahead == 2:
        return "heads-up" if cold and solid and fresh >= HEADS_UP_CM else None
    if fresh < LOOK_CM:
        return None
    if danger and danger >= WAIT_DANGER:
        return "wait"
    if not cold:
        return "thaw"
    if not solid:
        return "thin"
    if fresh < LOUD_CM:
        return "look"
    if storm is not None and storm <= CALM_KMH:
        return "jackpot"
    wind = storm if storm is not None else day_wind
    return "epic" if fresh >= EPIC_CM and wind is not None and wind <= MID_KMH else "loud"


def snow_story(wind, temp, today, days=6):
    """What the wind and the thaw did to the old snow on Kasprowy: {"thaw": [days], "storm": [days]} from hourly readings."""
    found = {"thaw": [], "storm": []}
    for back in range(days, 0, -1):
        day = today - timedelta(days=back)
        hours = [datetime(day.year, day.month, day.day) + timedelta(hours=h) for h in range(24)]
        warm, blow = [temp[h] for h in hours if h in temp], [wind[h] for h in hours if h in wind]
        if sum(t > 0.5 for t in warm) >= 3:
            found["thaw"].append(day)
        if len(blow) >= 18 and sum(blow) / len(blow) > 45:
            found["storm"].append(day)
    return found


def in_season(spot, day):
    if "season" not in spot:
        return True
    start, end = spot["season"]
    key = day.strftime("%m-%d")
    return key >= start or key <= end


def trip_storm(fc, today, horizon=10):
    """The fullest 72 h window of the first storm in which at least two models give TRIP_CM, or None."""
    best = None
    for end in range(3, horizon + 1):
        start = at6(today) + timedelta(days=end - 3)
        cm = {}
        for model in MODELS:
            mm = frozen_mm(fc, model, start, 72)
            if mm is not None:
                cm[model] = mm * CM_PER_MM
        if sum(v >= TRIP_CM for v in cm.values()) >= 2:
            if best is None or sum(cm.values()) / len(cm) > sum(best["cm"].values()) / len(best["cm"]):
                best = {"ends": today + timedelta(days=end), "days_out": end, "cm": cm}
        elif best:
            break
    if best:
        best["stage"] = "early" if best["days_out"] > 5 else "likely"
    return best


def weather(fc, today, ahead):
    """The skiing day, 8:00 to 16:00, at the top of the spot. None if ICON does not reach that far."""
    start, icon = at6(today) + timedelta(days=ahead), fc["icon_seamless"]
    temp, sun, zero, rain = (window(icon[v], start, 9) for v in (
        "temperature_2m", "sunshine_duration", "freezing_level_height", "precipitation"))
    if None in temp or None in sun or None in rain:
        return None
    second = window(fc["ecmwf_ifs025"]["temperature_2m"], start, 9)
    if None not in second:          # ICON is about 1 °C too warm on Kasprowy, ECMWF about 1 °C too cold
        temp = [(a + b) / 2 for a, b in zip(temp, second)]
    zero = [z for z in zero if z is not None]
    hours, wet = sum(sun) / 3600, sum(rain)
    if wet >= 1:
        sky = "snowfall" if sum(temp) / len(temp) < FROZEN_BELOW else "rain"
    else:
        sky = "sunny" if hours >= 5.5 else "partly cloudy" if hours >= 2.5 else "cloudy"
    return {"low": min(temp), "high": max(temp), "sky": sky, "sun_h": hours,
            "zero_m": sum(zero) / len(zero) if zero else None}


SKI_HOURS = 9               # after 06 UTC: 7:00 to 16:00 in winter
HORIZON = range(4, 15)      # days ahead, after the three days in the main table
# How often 10+ cm in 48 h really fell on Kasprowy when the forecast said so, by days ahead (three winters, research/backtest/lead.py).
# On any winter day it is 12 %. Nobody keeps older forecasts for free, so after a week we do not know.
CAME_TRUE = ((2, .70), (4, .57), (7, .38))
HORIZON_CHANCE = 0.25       # below this it is not worth a mention


def member_snow(member, end, hours):
    """Fresh snow in cm in one ensemble run over the `hours` before `end`, or None if the run does not cover them."""
    rain = window(member["precipitation"], end - timedelta(hours=hours), hours)
    temp = window(member["temperature_2m"], end - timedelta(hours=hours), hours)
    if None in rain or None in temp:
        return None
    return CM_PER_MM * sum(r for r, t in zip(rain, temp) if t < FROZEN_BELOW)


def storm_chance(members, end, cm, hours):
    """Share of ensemble members with at least `cm` of fresh snow in the `hours` before `end`. Not calibrated."""
    snow = [s for s in (member_snow(m, end, hours) for m in members) if s is not None]
    return sum(s >= cm for s in snow) / len(snow) if snow else None


def came_true(ahead):
    """The share for a forecast this many days ahead, or None."""
    return next((share for days, share in CAME_TRUE if ahead <= days), None)


def horizon(members, today, cm, hours):
    """The best chance of a storm in 4 to 14 days, from the ensemble: {"chance", "first", "last"} or None."""
    chances = {}
    for ahead in HORIZON:
        chance = storm_chance(members, at6(today) + timedelta(days=ahead), cm, hours)
        if chance is not None:
            chances[ahead] = chance
    if not chances:
        return None
    peak = max(chances, key=chances.get)
    first = last = peak
    while chances.get(first - 1, 0) >= max(HORIZON_CHANCE, chances[peak] * .7):
        first -= 1
    while chances.get(last + 1, 0) >= max(HORIZON_CHANCE, chances[peak] * .7):
        last += 1
    return {"chance": chances[peak], "first": today + timedelta(days=first), "last": today + timedelta(days=last)}
