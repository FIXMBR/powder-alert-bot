"""/urlop: which place is likely to be best on given days. Counts powder days in 51 weather scenarios for every place we know."""
from datetime import timedelta

from . import rules

REACH = 14                  # days ahead that the 51 runs cover
NEAR_HOURS = 4.5            # up to here a drive counts as short
POOR = 0.3                  # fewer expected powder days than this: nothing to recommend
WORTH_IT = 0.7              # a far place must promise this many more powder days than the best near one
FRESH_CM, WIND_KMH, WARM = 10, 45, 1.0      # a powder day: this much new snow in 48 h, no gale, no thaw while skiing


def middle(values, low=.2, high=.8):
    """The middle 60 % of the scenarios."""
    values = sorted(values)
    return values[int(low * (len(values) - 1))], values[round(high * (len(values) - 1))]


def days_of(start, end, today):
    """The days of the holiday that are still ahead and within reach."""
    first = max(start, today)
    return [first + timedelta(days=i) for i in range((min(end, today + timedelta(days=REACH)) - first).days + 1)]


def look(members, days):
    """One place: {"chances": a powder day, per day, "powder": expected number of them, "snow", "temp", "sun"}, or None."""
    good, sunny, temps, totals = [0] * len(days), [0] * len(days), [], []
    runs = 0
    for member in members:
        one = []
        for day in days:
            at = rules.at6(day)
            fresh = rules.member_snow(member, at, 48)
            temp, cloud, wind = (rules.window(member[v], at, 9) for v in ("temperature_2m", "cloud_cover", "wind"))
            if fresh is None or None in temp or None in cloud or None in wind:
                break
            one.append((fresh >= FRESH_CM and sum(wind) / 9 <= WIND_KMH and max(temp) <= WARM, sum(cloud) / 9 < 50, sum(temp) / 9))
        total = rules.member_snow(member, rules.at6(days[-1]), 24 * len(days))
        if len(one) < len(days) or total is None:
            continue                            # a run that ends early cannot be compared
        runs += 1
        totals.append(total)
        temps.append(sum(t for _, _, t in one) / len(one))
        for i, (powder, sun, _) in enumerate(one):
            good[i] += powder
            sunny[i] += sun
    if not runs:
        return None
    return {"chances": [g / runs for g in good], "powder": sum(good) / runs, "sun": sum(sunny) / runs / len(days),
            "snow": middle(totals), "temp": sorted(temps)[len(temps) // 2]}


def compare(places, members, days, thin=(), danger=None):
    """Every place with its numbers, the best first. thin = ids of places whose base is thin or unknown today."""
    rows = []
    for place in places:
        found = look(members.get(place["id"], []), days)
        if found:
            rows.append({"spot": place, **found, "thin": place["id"] in thin, "near": place["hours"] <= NEAR_HOURS,
                         "closed": bool(danger and (danger.get(place["id"]) or 0) >= rules.WAIT_DANGER)})
    return sorted(rows, key=lambda r: (-round(r["powder"], 1), -r["sun"]))


def advise(rows):
    """(where to go, the best alternative of the other kind). Far away only if it is clearly better."""
    fit = [r for r in rows if not r["thin"] and not r["closed"]]
    near, far = (next((r for r in fit if r["near"] is kind), None) for kind in (True, False))
    if near and far and far["powder"] - near["powder"] < WORTH_IT:
        return near, far
    return (far, near) if far else (near, None)
