"""The alert rule with the old (ICON) and the new (ECMWF) thaw check, same days as fin.py."""
from sim import *
R=json.load(open('R.json'))
def ec(d):
    v=[om['kasprowy','ecmwf_ifs025']['temperature_2m_previous_day1'].get(t6(d)-24*H+i*H) for i in range(34)]
    return None if None in v else max(v)
n=0
for r in R:
    r['ec']=ec(dt.date.fromisoformat(r['d'])); n+=r['ec'] is None
print('days',len(R),'without ECMWF',n)
good=lambda r,f:r['obs']>=f and r['T']<=.5 and r['base']>=50
for name,ok in(('ICON',lambda r:r['fT']<=.5),('ECMWF',lambda r:(r['ec']-.5 if r['ec'] is not None else r['fT']-.8)<=.5)):
    for th,f in((10,10),(14,14),(14,20)):
        a=[r for r in R if r['pred']>=th and ok(r) and r['base0']>=45]
        print(f'{name:6} expected>={th}: {len(a)} alerts, {sum(good(r,f) for r in a)} of {sum(good(r,f) for r in R)} days >={f} cm caught, thawed anyway {sum(r["T"]>.5 for r in a)}')
