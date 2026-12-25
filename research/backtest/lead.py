"""How often the snow forecast for Kasprowy came true, by how many days ahead it was made. Three winters, December to April.

Forecast: 48 h up to a morning, three models averaged, each value as forecast 1 to 7 days before (Open-Meteo previous runs).
Truth: rise of the snow depth over the same 48 h. Run from ./data, after the files in ./lead are there (`python3 ../lead.py get`).
"""
import datetime as dt
import json
import math
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from statistics import mean

MODELS, WINTERS = ('icon_seamless', 'ecmwf_ifs025', 'gfs_seamless'), (('2024-01-01', '2024-05-01'), ('2024-11-01', '2025-05-01'), ('2025-11-01', '2026-05-01'))


def get(job):
    model, (start, end) = job
    path = f'lead/kasprowy_{model}_{start}.json'
    if os.path.exists(path):
        return
    hourly = ','.join(f'{v}_previous_day{d}' for d in range(1, 8) for v in ('precipitation', 'temperature_2m', 'wind_speed_10m'))
    url = f'https://previous-runs-api.open-meteo.com/v1/forecast?latitude=49.232&longitude=19.982&elevation=1987&start_date={start}&end_date={end}&hourly={hourly}&models={model}&timezone=UTC'
    body = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'powder-digest/1.0'}), timeout=90).read()
    open(path, 'wb').write(body)


if 'get' in sys.argv:
    os.makedirs('lead', exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(get, [(m, w) for m in MODELS for w in WINTERS]))

from sim import S, rise, season, day, t6, H, ob  # noqa: E402  (reads the station files)

om = {m: {} for m in MODELS}
for m in MODELS:
    for start, _ in WINTERS:
        hourly = json.load(open(f'lead/kasprowy_{m}_{start}.json'))['hourly']
        times = [dt.datetime.fromisoformat(t) for t in hourly['time']]
        for name, values in hourly.items():
            if name != 'time':
                om[m].setdefault(name, {}).update((t, v) for t, v in zip(times, values) if v is not None)


def snow(d, lead, m):
    """cm in the 48 h up to 06 UTC of day d, as forecast `lead` days before"""
    total = 0
    for i in range(48):
        t = t6(d) - i * H
        rain = om[m][f'precipitation_previous_day{lead}'].get(t)
        temp = om['icon_seamless'][f'temperature_2m_previous_day{lead}'].get(t, om[m][f'temperature_2m_previous_day{lead}'].get(t))
        if rain is None or temp is None:
            return None
        total += rain if temp < .5 else 0
    return .73 * total


def temp_miss(d, lead):
    got = ob('t', t6(d), 9)
    said = [mean(x) for x in ([om[m][f'temperature_2m_previous_day{lead}'].get(t6(d) + i * H) for i in range(10)] for m in MODELS) if None not in x]
    return abs(mean(got) - mean(said)) if got and said else None


days = [d for d in sorted(S) if season(d) in (2024, 2025, 2026)]
print('lead   days models | said>=10: n  >=10  >=7  <4 | fell>=10: n  said>=10 >=7 | said>=14: n >=10 | corr  mean miss cm | temp miss')
for lead in range(1, 8):
    rows = []
    for d in days:
        a, b = rise(d), rise(d - day)
        said = [s for s in (snow(d, lead, m) for m in MODELS) if s is not None]
        if a is not None and b is not None and said:
            rows.append((mean(said), a + b, len(said)))
    al, big, sure = [r for r in rows if r[0] >= 10], [r for r in rows if r[1] >= 10], [r for r in rows if r[0] >= 14]
    share = lambda x, ok: 100 * sum(map(ok, x)) / max(len(x), 1)
    mx, my = mean(r[0] for r in rows), mean(r[1] for r in rows)
    corr = sum((r[0] - mx) * (r[1] - my) for r in rows) / math.sqrt(sum((r[0] - mx) ** 2 for r in rows) * sum((r[1] - my) ** 2 for r in rows))
    miss = [x for x in (temp_miss(d, lead) for d in days) if x is not None]
    print(f'{lead}   {len(rows):4d}  {mean(r[2] for r in rows):.1f}  | {len(al):3d} {share(al, lambda r: r[1] >= 10):4.0f}% {share(al, lambda r: r[1] >= 7):4.0f}% {share(al, lambda r: r[1] < 4):4.0f}% '
          f'| {len(big):3d} {share(big, lambda r: r[0] >= 10):4.0f}% {share(big, lambda r: r[0] >= 7):4.0f}% | {len(sure):3d} {share(sure, lambda r: r[1] >= 10):4.0f}% | {corr:.2f} {mean(abs(r[0] - r[1]) for r in rows):.1f} | {mean(miss):.1f}')
rows = [(rise(d) + rise(d - day)) for d in days if rise(d) is not None and rise(d - day) is not None]
print(f'any day: >=10 cm on {100 * mean(r >= 10 for r in rows):.0f}% of {len(rows)}')
