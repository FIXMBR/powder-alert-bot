import urllib.request,re,os,json,urllib.parse
B='https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_meteorologiczne/dobowe'
def g(u,t=90): return urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'research-script'}),timeout=t).read()
for kind in ['opad','synop']:
  for y in [2023,2024,2025,2026]:
    idx=g(f'{B}/{kind}/{y}/').decode('latin1')
    for f in sorted(set(re.findall(r'href="([^"/]+\.zip)"',idx))):
      m=re.match(r'\d{4}_(\d+)',f); n=m.group(1)
      if len(n)==2 and int(n) in (6,7,8,9): continue
      if len(n)==3 and n not in ('625','650','628','510'): continue
      p=f'imgw/{kind}_{f}'
      if not os.path.exists(p): open(p,'wb').write(g(f'{B}/{kind}/{y}/{f}'))
print(sorted(os.listdir('imgw')))
spots={'kasprowy':(49.232,19.982,1987),'gasienicowa':(49.244,20.006,1520),'sniezka':(50.736,15.740,1603),'cisna':(49.21,22.33,560),'tarnica':(49.075,22.727,1346),'pilsko':(49.545,19.319,1557),'korbielow':(49.57,19.35,650)}
v=['snowfall','precipitation','temperature_2m','wind_speed_10m','wind_gusts_10m','wind_direction_10m']
for s,(la,lo,el) in spots.items():
  for mod in ['icon_seamless','ecmwf_ifs025','gfs_seamless']:
    for a,b in [('2024-01-01','2024-05-01'),('2024-11-01','2025-05-01'),('2025-11-01','2026-05-01')]:
      p=f'om/{s}_{mod}_{a}.json'
      if os.path.exists(p): continue
      h=','.join(x+f'_previous_day{d}' for d in (1,2,3) for x in v)
      q=f'https://previous-runs-api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&elevation={el}&start_date={a}&end_date={b}&hourly={h}&models={mod}&timezone=UTC'
      import time
      try: data=g(q); open(p,'wb').write(data); import time; time.sleep(4)
      except Exception as e: print(p,e, getattr(e,'read',lambda:b'')()[:200])
