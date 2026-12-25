from hr import *
from statistics import mean
K='349190650'; h=hr[K]; S=syn[K]
MODS=['icon_seamless','ecmwf_ifs025','gfs_seamless']
def rise(d):
    a,b=S.get(d),S.get(d-day)
    return None if not a or not b or a['depth'] is None or b['depth'] is None else max(0,a['depth']-b['depth'])
def t6(d): return dt.datetime(d.year,d.month,d.day,6)
def ob(k,s,n):
    x=[h[s+i*H][k] for i in range(n+1) if s+i*H in h and h[s+i*H][k] is not None]
    return x if len(x)>n*.7 else None
def fsnow(d,m,L=1):   # frozen mm 06UTC d -> 06UTC d+1
    o=om['kasprowy',m]; T=om['kasprowy','icon_seamless']; s=0
    for i in range(1,25):
        t=t6(d)+i*H; p=o[f'precipitation_previous_day{L}'].get(t); te=T[f'temperature_2m_previous_day{L}'].get(t)
        if p is None or te is None: return None
        if te<0.5: s+=p
    return s
def fens(d,L,mods=MODS):
    x=[fsnow(d,m,L) for m in mods]; x=[v for v in x if v is not None]
    return mean(x) if x else None
def fx(v,s,n,L,fn):
    x=[om['kasprowy','icon_seamless'][f'{v}_previous_day{L}'].get(s+i*H) for i in range(n+1)]
    return None if None in x else fn(x)
def season(d): return d.year if d.month<=4 else (d.year+1 if d.month==12 else None)
days=[d for d in sorted(S) if season(d) in(2024,2025,2026)]
# calibrate cm per frozen mm on 2024+2025 only
A=B=0
for d in days:
    if season(d)==2026: continue
    r=rise(d); q=fens(d-day,1)
    if r is not None and q is not None: A+=r;B+=q
k=A/B
if __name__=='__main__':
    print('cm rise per forecast frozen mm (train): %.2f'%k)
    R=[]
    for d in days:
        r1,r2=rise(d-day),rise(d); q=fens(d-day,1)
        if None in(r1,r2,q): continue
        w=ob('w',t6(d)-24*H,30); T=ob('t',t6(d)-24*H,33)
        wp=ob('w',t6(d)-48*H,24)
        gust=fx('wind_gusts_10m',t6(d)-24*H,30,2,mean); tm=fx('temperature_2m',t6(d)-24*H,33,2,max)
        raw=fx('wind_speed_10m',t6(d)-24*H,30,2,mean)
        if None in(w,T,gust,tm): continue
        R.append(dict(d=d,s=season(d),obs=r1+r2,pred=r1+k*q,prev=r1,base=S[d]['depth'],base0=S[d-day]['depth'],w=mean(w),T=max(T),fw=gust/3.6/2,fT=tm-1.2,raw=raw/3.6))
    print('days evaluated',{s:sum(r['s']==s for r in R) for s in(2024,2025,2026)})
    json.dump([{**r,'d':str(r['d'])} for r in R],open('R.json','w'))
    good=lambda r,f=10:r['obs']>=f and r['w']<=8 and r['T']<=0.5 and r['base']>=50
    print('truth good>=10 per season',{s:sum(good(r) for r in R if r['s']==s) for s in(2024,2025,2026)},'>=15',{s:sum(good(r,15) for r in R if r['s']==s) for s in(2024,2025,2026)})
    def ev(name,rule,f=10):
        for ss in((2024,2025),(2026,)):
            X=[r for r in R if r['s'] in ss]; a=[r for r in X if rule(r)]; g=[r for r in X if good(r,f)]
            hit=sum(good(r,f) for r in a)
            print(f'{name:38s} {str(ss):13s} good={len(g):2d} alerts={len(a):2d} hit={hit:2d} miss={len(g)-hit:2d} false={len(a)-hit:2d}  obs fresh on alerts:',sorted(int(r['obs']) for r in a))
    for th in(6,8,10,12,15):
        ev(f'pred>={th} + wind+temp+base',lambda r:r['pred']>=th and r['fw']<=8 and r['fT']<=0.5 and r['base0']>=45)
    ev('pred>=10, snow only',lambda r:r['pred']>=10)
    ev('pred>=10, no wind rule',lambda r:r['pred']>=10 and r['fT']<=0.5 and r['base0']>=45)
    ev('pred>=10, raw surface wind',lambda r:r['pred']>=10 and r['raw']<=8 and r['fT']<=0.5 and r['base0']>=45)
    ev('already fallen only (>=10)',lambda r:r['prev']>=10 and r['fw']<=8 and r['fT']<=0.5 and r['base0']>=45)
    for th in(12,15): ev(f'BIG truth>=15, pred>={th}',lambda r:r['pred']>=th and r['fw']<=8 and r['fT']<=0.5 and r['base0']>=45,15)
    print('\nbiggest observed 48h snow days:')
    for r in sorted(R,key=lambda r:-r['obs'])[:16]: print(r['d'],{k_:round(v,1) for k_,v in r.items() if k_ not in('d','s')})
