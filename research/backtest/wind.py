from hr import *
from statistics import mean
import os
h=hr['349190650']
for m in ['icon_seamless','gfs_seamless','ecmwf_ifs025']:
  P={}
  for p in glob.glob(f'pl/{m}_*'):
    d=json.load(open(p))['hourly']
    for k in d:
      if k!='time': P.setdefault(k,{}).update({dt.datetime.fromisoformat(t):x for t,x in zip(d['time'],d[k]) if x is not None})
  for k in P:
    if 'speed' not in k: continue
    q=[(P[k][t],h[t]['w']*3.6) for t in P[k] if t in h and h[t]['w'] is not None]
    if len(q)<500: continue
    a,b=zip(*q); ma,mb=mean(a),mean(b); c=sum((x-ma)*(y-mb) for x,y in q)/(sum((x-ma)**2 for x in a)*sum((y-mb)**2 for y in b))**.5
    dq=defaultdict(list)
    for t in P[k]:
      if t in h and h[t]['w'] is not None: dq[t.date()].append((P[k][t],h[t]['w']*3.6))
    D2=[(mean(x for x,_ in v),mean(y for _,y in v)) for v in dq.values() if len(v)>18]
    hi=[sum(x>=35 and y>=35 for x,y in D2),sum(x<35 and y>=35 for x,y in D2),sum(x>=35 and y<35 for x,y in D2)]
    print(m,k,len(q),'model %.1f obs %.1f corr %.2f'%(ma,mb,c),'daily mean>=35km/h hit/miss/false',hi)
