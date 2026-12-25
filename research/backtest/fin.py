import json,datetime as dt,os
from collections import Counter
R=json.load(open('R.json'))
for r in R:
    j=json.load(open(f"av/{r['d']}.json"))['maxDangerRatings'] if os.path.exists(f"av/{r['d']}.json") else {}
    r['av']=j.get('PL-12')
good=lambda r,f=10:r['obs']>=f and r['T']<=0.5 and r['base']>=50
def eps(a):
    n=0;p=None
    for r in a:
        d=dt.date.fromisoformat(r['d'])
        if p is None or (d-p).days>2: n+=1
        p=d
    return n
def ev(name,rule,f):
    for ss in((2024,2025),(2026,)):
        X=[r for r in R if r['s'] in ss]; a=[r for r in X if rule(r)]; g=[r for r in X if good(r,f)]; hit=sum(good(r,f) for r in a)
        print(f'{name:34s}{str(ss):13s} good={len(g):2d} alerts={len(a):2d} ({eps(a)} storms) hit={hit:2d} miss={len(g)-hit:2d} false={len(a)-hit:2d} near(obs>=.7f)={sum(r["obs"]>=.7*f for r in a)} windy-obs>8m/s={sum(r["w"]>8 for r in a)}')
for f,ths in((10,(8,10,12)),(20,(12,14,16,18,20))):
    print('--- truth: >=%dcm/48h, stayed cold, base>=50 (wind not judged)'%f)
    for th in ths:
        for gate in(99,14,10): ev(f'pred>={th}, skip if fc wind>{gate}',lambda r:r['pred']>=th and r['fT']<=0.5 and r['base0']>=45 and r['fw']<=gate,f)
print('danger, all days',sorted(Counter(r['av'] for r in R).items(),key=str))
print('danger on good>=10',sorted(Counter(r['av'] for r in R if good(r)).items(),key=str),'on >=20',sorted(Counter(r['av'] for r in R if good(r,20)).items(),key=str))
# days after: does danger drop while snow stays cold?
for r in R:
    if good(r,20): print(r['d'],'obs',r['obs'],'wind',round(r['w']*3.6),'km/h danger',r['av'],'pred',round(r['pred'],1))
print('false/hit list at pred>=10'); print([(r['d'],round(r['pred']),round(r['obs']),r['av']) for r in R if r['pred']>=10 and r['fT']<=.5 and r['base0']>=45 and r['s']==2026])
