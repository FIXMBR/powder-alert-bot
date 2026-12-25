"""The alert rule away from Kasprowy: Chopok (Slovak daily data) and Lysa hora (Czech), same formula and limits.
Run from a folder with sk.json, lysa.json and om/ (see RESEARCH.md for where they come from)."""
import json,glob,datetime as dt,sys
from statistics import mean
D=dt.date; day=dt.timedelta(days=1); H=dt.timedelta(hours=1)
sk=json.load(open('sk.json')); ok=lambda v:None if v is None or v>=900 else max(v,0)
depth={n:{D.fromisoformat(r['datum'][:10]):ok(r['sneh_pokr']) for r in sk if r['ind_kli']==k} for n,k in(('chopok',11916),('lomnicky',11930),('skalnate',11931),('strbske',11933))}
depth['lysa']={D.fromisoformat(a):b for a,b in json.load(open('lysa.json')).items()}
om={}
for p in glob.glob('om/*.json'):
    s,rest=p[3:-5].split('_',1); m=rest.rsplit('_',1)[0]; h=json.load(open(p))['hourly']; o=om.setdefault((s,m),{})
    for k,v in h.items():
        if k!='time': o.setdefault(k,{}).update({dt.datetime.fromisoformat(t):x for t,x in zip(h['time'],v) if x is not None})
M=('icon_seamless','ecmwf_ifs025','gfs_seamless'); t6=lambda d:dt.datetime(d.year,d.month,d.day,6)
def win(s,m,v,start,n): return [om[s,m][v+'_previous_day1'].get(start+i*H) for i in range(1,n+1)]
def frozen(s,start):
    out=[]
    for m in M:
        p,t=win(s,m,'precipitation',start,24),win(s,'icon_seamless','temperature_2m',start,24)
        if None not in p and None not in t: out.append(sum(a for a,b in zip(p,t) if b<.5))
    return mean(out) if out else None
def rise(s,d):
    a,b=depth[s].get(d),depth[s].get(d-day); return None if a is None or b is None else max(0,a-b)
if __name__=='__main__':
  for s,base in(('chopok',45),('lysa',25)):
    R=[]
    for d in sorted(depth[s]):
        if d.month not in(12,1,2,3,4): continue
        r1,r2,q=rise(s,d-day),rise(s,d),frozen(s,t6(d-day)); b=depth[s].get(d-day)
        t=win(s,'ecmwf_ifs025','temperature_2m',t6(d-day),33)
        if None in(r1,r2,q,b) or None in t: continue
        R.append(dict(d=d,obs=r1+r2,new=r2,fc=.73*q,pred=r1+.73*q,cold=max(t)-.5<=.5,base=b))
    print(f"\n{s}: {len(R)} days, base>={base} on {sum(r['base']>=base for r in R)}; forecast {sum(r['fc'] for r in R):.0f} cm, rose {sum(r['new'] for r in R):.0f} cm")
    for th,f in((10,10),(14,14),(14,20)):
        a=[r for r in R if r['pred']>=th and r['cold'] and r['base']>=base]; g=[r for r in R if r['obs']>=f and r['cold'] and r['base']>=base]
        print(f"  expected>={th}: {len(a)} alerts, {sum(r['obs']>=f for r in a)} had >={f} cm ({sum(r['obs']>=.7*th for r in a)} had >={.7*th:.0f}); caught {sum(r['pred']>=th for r in g)} of {len(g)} days with >={f}")
    n=[r for r in R if r['new']>=10]; c=[r for r in R if r['fc']>=10]; print(f"  forecast half alone, 10+ cm in the next 24 h: happened {len(n)}, seen {sum(r['fc']>=10 for r in n)}, forecast {len(c)}")
