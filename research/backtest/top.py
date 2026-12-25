"""How often would the top alert fire: 14 cm without wind, or 30 cm with at most moderate wind (30 or 45 km/h)? Kasprowy, three winters."""
import io,contextlib
with contextlib.redirect_stdout(io.StringIO()): from calm import *
def ec(d):
    v=[om['kasprowy','ecmwf_ifs025']['temperature_2m_previous_day1'].get(t6(d)-24*H+i*H) for i in range(34)]; return None if None in v else max(v)-.5<=.5
for r in R: r['est']=(24*r['past']+30*r['f10'])/54; r['ok']=(ec(r['d']) if ec(r['d']) is not None else r['fcold']) and r['b0']
A=[r for r in R if r['pred']>=14 and r['ok']]
show=lambda x:[(str(r['d']),'%.0f cm (was %.0f)'%(r['pred'],r['obs']),'%.0f km/h (was %.0f)'%(r['est'],r['mean'])) for r in x]
print('loud alerts',len(A)); print('14+ calm',show([r for r in A if r['est']<=20])); print('30+',show([r for r in A if r['pred']>=30]))
print('measured: 14+ and calm',sum(r['obs']>=14 and r['mean']<=20 and r['cold'] and r['base'] for r in R),'; 30+ and <=30 km/h',sum(r['obs']>=30 and r['mean']<=30 and r['cold'] and r['base'] for r in R))
