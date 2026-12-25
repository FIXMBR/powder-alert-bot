"""Heads-up two mornings ahead: is there enough skill? pred for D = k*(forecast D-2->D-1 at lead 1 + D-1->D at lead 2)"""
from sim import *
R=[]
for d in days:
    r1,r2=rise(d-day),rise(d); a,b=fens(d-2*day,1),fens(d-day,2)
    if None in(r1,r2,a,b) or S[d-2*day]['depth'] is None: continue
    T=ob('t',t6(d)-24*H,33); tm=fx('temperature_2m',t6(d)-24*H,33,3,max)
    if T and tm is not None: R.append((d,season(d),r1+r2,k*(a+b),max(T),tm-1.2,S[d]['depth'],S[d-2*day]['depth']))
print('days',len(R))
for th in(10,12,14,16,18):
    al=[r for r in R if r[3]>=th and r[5]<=.5 and r[7]>=45]
    print(f'pred>={th}: alerts {len(al)}, obs>=14cm {sum(r[2]>=14 for r in al)}, obs<7cm {sum(r[2]<7 for r in al)}',
      *(f'| caught {sum(r[2]>=f and r[4]<=.5 and r[6]>=50 for r in al)} of {sum(r[2]>=f and r[4]<=.5 and r[6]>=50 for r in R)} days >={f}cm' for f in(10,20)))
