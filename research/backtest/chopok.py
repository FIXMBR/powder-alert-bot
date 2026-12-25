import sys,io,contextlib; sys.path.insert(0,__file__.rsplit('/',1)[0])
with contextlib.redirect_stdout(io.StringIO()): from standins import *
def test(name,first):
    R=[]
    for d in sorted(depth['chopok']):
        if not season(d): continue
        r1,r2,q0,q,rk=rise('chopok',d-day),rise('chopok',d),frozen('chopok',t6(d-2*day)),frozen('chopok',t6(d-day)),rise('kasprowy',d-day); kb=depth['kasprowy'].get(d-day); t=win('chopok','ecmwf_ifs025','temperature_2m',t6(d-day),33)
        if None in(r1,r2,q0,q,rk,kb) or None in t: continue
        R.append((r1+r2,first(rk,.73*q0)+.73*q,max(t)-.5<=.5,kb>=60,depth['chopok'][d-day]>=45))
    o=[]
    for th in(10,14):
        a=[r for r in R if r[1]>=th and r[2] and r[3]]; g=[r for r in R if r[0]>=th and r[2] and r[4]]
        o.append(f'>={th}: {len(a)} alerts, {sum(r[0]>=th for r in a)} right, {sum(r[0]<.5*th for r in a)} under half; caught {sum(r[1]>=th and r[3] for r in g)} of {len(g)}')
    print(f'{name:34}',' | '.join(o))
test('forecast only',lambda k,q:q); test('Kasprowy measured',lambda k,q:k); test('mean of both',lambda k,q:(k+q)/2); test('the larger',max)
