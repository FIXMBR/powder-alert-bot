import urllib.request,urllib.error,json,datetime as dt,time,os
from concurrent.futures import ThreadPoolExecutor
def one(d):
    p=f'av/{d}.json'
    if os.path.exists(p): return 'c'
    try: b=urllib.request.urlopen(f'https://static.avalanche.report/eaws_bulletins/{d}/{d}-PL-12.ratings.json',timeout=30).read(); open(p,'wb').write(b); return 200
    except urllib.error.HTTPError as e: return e.code
    except Exception as e: return str(e)[:40]
days=[]
for a,b in [('2023-12-01','2024-04-30'),('2024-12-01','2025-04-30'),('2025-12-01','2026-04-30')]:
    d=dt.date.fromisoformat(a)
    while d<=dt.date.fromisoformat(b): days.append(d); d+=dt.timedelta(days=1)
with ThreadPoolExecutor(3) as ex: r=list(ex.map(one,days))
from collections import Counter
print(Counter((str(d)[:7],x) for d,x in zip(days,r)))
fs=sorted(os.listdir('av')); 
if fs: print(fs[0],open('av/'+fs[len(fs)//2]).read()[:500])
