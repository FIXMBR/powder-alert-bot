import urllib.request,json,os,time
for m in ['icon_seamless','gfs_seamless','ecmwf_ifs025']:
  for a,b in [('2024-11-01','2025-05-01'),('2025-11-01','2026-05-01')]:
    p=f'pl/{m}_{a}.json'
    if os.path.exists(p): continue
    v=[x for x in ('wind_speed_800hPa','wind_direction_800hPa','wind_speed_10m','wind_speed_850hPa','wind_direction_850hPa')]
    u=f'https://historical-forecast-api.open-meteo.com/v1/forecast?latitude=49.232&longitude=19.982&start_date={a}&end_date={b}&hourly={",".join(v)}&models={m}&timezone=UTC&cell_selection=nearest'
    try: d=urllib.request.urlopen(u,timeout=90).read(); open(p,'wb').write(d); h=json.loads(d)['hourly']; print(m,a,{k:sum(x is not None for x in h[k]) for k in h})
    except Exception as e: print(m,a,e,getattr(e,'read',lambda:b'')()[:300])
    time.sleep(5)
