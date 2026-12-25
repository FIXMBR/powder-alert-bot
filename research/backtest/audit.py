"""Checks behind AUDIT.md: is the wind of the skiing hours usable, and how good is the forecast half of the rule on its own?"""
from sim import *
F={'icon_seamless':2.57,'ecmwf_ifs025':3.1,'gfs_seamless':3.2}
def est(s,n,L=1):
    out=[]
    for m,f_ in F.items():
        v=[om['kasprowy',m][f'wind_speed_10m_previous_day{L}'].get(s+i*H) for i in range(1,n+1)]
        if None not in v: out.append(f_*mean(v))
    return mean(out) if len(out)==3 else None
def cmp(name,pairs):
    a,b=zip(*pairs); ma,mb=mean(a),mean(b); c=sum((x-ma)*(y-mb) for x,y in pairs)/(sum((x-ma)**2 for x in a)*sum((y-mb)**2 for y in b))**.5
    lab=lambda k:0 if k<=20 else 1 if k<=30 else 2 if k<=45 else 3
    print(f'{name}: n {len(pairs)}, forecast {ma:.1f}, measured {mb:.1f} km/h, corr {c:.2f}, avg error {mean(abs(x-y) for x,y in pairs):.1f}, same label {sum(lab(x)==lab(y) for x,y in pairs)/len(pairs):.0%}, off by 2+ {sum(abs(lab(x)-lab(y))>1 for x,y in pairs)/len(pairs):.0%}')
day9,all30=[],[]
for d in days:
    o=ob('w',t6(d)+H,8); e=est(t6(d),9)
    if o and e is not None: day9.append((e,mean(o)*3.6))
    o=ob('w',t6(d)-24*H+H,29); e=est(t6(d)-24*H,30)
    if o and e is not None: all30.append((e,mean(o)*3.6))
cmp('skiing hours, 9 h',day9); cmp('24 h before + 6 h',all30)
both=[(mean([ob('w',t6(d)-24*H+H,29)][0])*3.6,mean(ob('w',t6(d)+H,8))*3.6) for d in days if ob('w',t6(d)-24*H+H,29) and ob('w',t6(d)+H,8)]
print('what the poster shows (30 h) vs that day itself, both MEASURED: average gap %.1f km/h, over 10 km/h apart on %d of %d days'%(mean(abs(a-b) for a,b in both),sum(abs(a-b)>10 for a,b in both),len(both)))
R=[]
for d in days:
    r1,r2=rise(d-day),rise(d); q=fens(d-day,1)
    if None not in(r1,r2,q): R.append((d,r1,r2,k*q))
print('\nforecast half alone, next 24 h, days',len(R))
for th in(7,10,14):
    big=[r for r in R if r[2]>=th]; al=[r for r in R if r[3]>=th]
    print(f'  >= {th} cm: happened {len(big)}, forecast {len(al)}, both {sum(r[2]>=th for r in al)}; forecast but under half of it: {sum(r[2]<th/2 for r in al)}')
A=[r for r in R if r[1]+r[3]>=14]; print('days with expected>=14:',len(A),'; share already measured that morning: %.0f%%'%(100*sum(r[1] for r in A)/sum(r[1]+r[3] for r in A)),'; already >=14 on the ground:',sum(r[1]>=14 for r in A))
B=[r for r in R if r[1]+r[2]>=20]; print('days with 20+ cm:',len(B),'of them already 14+ measured the morning before:',sum(r[1]>=14 for r in B))
