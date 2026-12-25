import urllib.request,json,time
S={'Kasprowy':(49.232,19.982,1987),'Pilsko':(49.545,19.319,1557),'Tarnica':(49.075,22.727,1346),'Chopok':(48.943,19.59,2000),'Hochschwab':(47.62,15.14,2100),'Dachstein':(47.48,13.62,2300),'Gastein':(47.12,13.13,2300),'Zillertal':(47.17,11.86,2300),'Arlberg':(47.13,10.21,2300),'Julian Alps':(46.378,13.837,2000),'Rodna':(47.598,24.635,2000),'Fagaras':(45.6,24.62,2100)}
for n,(la,lo,el) in S.items():
  out=[]
  for a,b in(('2023-12-01','2024-04-15'),('2024-12-01','2025-04-15'),('2025-12-01','2026-04-15')):
    u=f'https://historical-forecast-api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&elevation={el}&start_date={a}&end_date={b}&daily=snowfall_sum&models=icon_seamless&timezone=Europe/Warsaw'
    x=json.load(urllib.request.urlopen(u,timeout=60))['daily']['snowfall_sum']; x=[v or 0 for v in x]
    s3=[sum(x[i-2:i+1]) for i in range(2,len(x))]
    def ep(th):
      c=0;last=-9
      for i,v in enumerate(s3):
        if v>=th:
          if i-last>4:c+=1
          last=i
      return c
    out.append((round(sum(x)),ep(30),ep(40),ep(50),ep(60),round(max(s3)))); time.sleep(1.5)
  print(f'{n:12s} (season cm, storms with 72h>=30,40,50,60, max72h)',out)
