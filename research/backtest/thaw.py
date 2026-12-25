"""Which forecast best tells whether Kasprowy stays below freezing? 33 h windows, forecasts one day ahead, Nov-Apr."""
from sim import *
def mx(m,d,L):
    v=[om['kasprowy',m][f'temperature_2m_previous_day{L}'].get(t6(d)-24*H+i*H) for i in range(34)]
    return None if None in v else v
rows=[]
for d in days:
    o=ob('t',t6(d)-24*H,33)
    s=[mx(m,d,1) for m in MODS]
    if not o or None in s: continue
    avg=[mean(x) for x in zip(*s)]
    rows.append((d,max(o),*(max(x) for x in s),max(avg),sorted(max(x) for x in s)[1]))
names_=['icon','ecmwf','gfs','mean of 3','median of maxima']
print('windows',len(rows),'really thawed (>0.5):',sum(r[1]>.5 for r in rows))
for i,n in enumerate(names_):
    e=[r[2+i]-r[1] for r in rows]; b=mean(e)
    print(f'{n:18} bias {b:+.1f}, error after removing it {mean(abs(x-b) for x in e):.2f}')
    for off in sorted({1.2,round(b,1),round(b,1)+.5}):
        call=lambda r:r[2+i]-off<=.5
        fresh={r["d"] if isinstance(r,dict) else None for r in []}
        cold=[r for r in rows if r[1]<=.5]; thaw=[r for r in rows if r[1]>.5]
        print(f'     minus {off:+.1f}: keeps {sum(map(call,cold))} of {len(cold)} cold, wrongly passes {sum(map(call,thaw))} of {len(thaw)} thaws')
snow=[r for r in rows if (rise(r[0]) or 0)+(rise(r[0]-day) or 0)>=10]
print('--- only days with 10+ cm fresh:',len(snow))
for i,n in enumerate(names_):
    for off in(1.2,round(mean(r[2+i]-r[1] for r in rows),1)):
        print(f'{n:18} minus {off:+.1f}: keeps {sum(r[2+i]-off<=.5 for r in snow if r[1]<=.5)} of {sum(r[1]<=.5 for r in snow)} cold, passes {sum(r[2+i]-off<=.5 for r in snow if r[1]>.5)} of {sum(r[1]>.5 for r in snow)} thaws')
