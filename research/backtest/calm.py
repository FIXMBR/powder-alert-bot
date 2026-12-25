"""How rare is powder without wind on Kasprowy, and can a morning run see it coming?"""
from sim import *
P={}
for m in ('icon_seamless','gfs_seamless'):
    for p in glob.glob(f'pl/{m}_*'):
        x=json.load(open(p))['hourly']; P.setdefault(m,{}).update({dt.datetime.fromisoformat(t):v for t,v in zip(x['time'],x['wind_speed_800hPa']) if v is not None})
def fc800(s,n):
    out=[]
    for m in P:
        v=[P[m].get(s+i*H) for i in range(1,n+1)]
        if None not in v: out.append(mean(v))
    return 1.2*mean(out) if len(out)==2 else None
def fc10(s,n):     # surface wind as forecast ~24 h ahead, each model scaled to the station's mean
    out=[]
    for m,f_ in (('icon_seamless',2.57),('ecmwf_ifs025',3.1),('gfs_seamless',3.2)):
        v=[om['kasprowy',m]['wind_speed_10m_previous_day1'].get(s+i*H) for i in range(1,n+1)]
        if None not in v: out.append(f_*mean(v))
    return mean(out) if out else None
R=[]
for d in days:
    r1,r2=rise(d-day),rise(d); q=fens(d-day,1)
    w=ob('w',t6(d)-48*H,54); past=ob('w',t6(d)-48*H,24); T=ob('t',t6(d)-24*H,33); tm=fx('temperature_2m',t6(d)-24*H,33,2,max)
    if None in(r1,r2,q,tm) or not w or not past or not T or S[d]['depth'] is None: continue
    w=[x*3.6 for x in w]
    R.append(dict(d=d,obs=r1+r2,pred=r1+k*q,mean=mean(w),top=max(w),past=mean(past)*3.6,f800=fc800(t6(d)-24*H,30),f10=fc10(t6(d)-24*H,30),
        cold=max(T)<=.5,fcold=tm-1.2<=.5,base=S[d]['depth']>=50,b0=S[d-day]['depth']>=45))
print('days',len(R),'winters 3')
q=sorted(r['mean'] for r in R); print('54h mean wind km/h, all days: 10/25/50/75/90%',[round(q[int(len(q)*f)]) for f in(.1,.25,.5,.75,.9)])
for f in (10,14,20):
    g=[r for r in R if r['obs']>=f and r['cold'] and r['base']]
    print(f'>= {f} cm:',len(g),'days; mean wind sorted',sorted(round(r['mean']) for r in g))
    for c in(15,18,20,22,25): print(f'    calm mean<={c}:',sum(r['mean']<=c for r in g), [str(r['d']) for r in g if r['mean']<=c] if c in(18,20) else '')
print('--- can the morning run tell? truth: obs>=10, cold, base, 54h mean wind<=20')
truth=lambda r:r['obs']>=10 and r['cold'] and r['base'] and r['mean']<=20
for name in('f800','f10'):
    X=[r for r in R if r[name] is not None]
    for th in(10,14):
        for c in(16,18,20,22,24):
            est=lambda r:(24*r['past']+30*r[name])/54
            a=[r for r in X if r['pred']>=th and r['fcold'] and r['b0'] and est(r)<=c]
            print(name,f'pred>={th} est wind<={c}: alerts {len(a)}, right {sum(map(truth,a))} of {sum(map(truth,X))}; real wind on alerts',[round(r['mean']) for r in a],'cm',[round(r['obs']) for r in a])
