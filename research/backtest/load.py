import zipfile,csv,io,glob,json,datetime as dt
from collections import defaultdict
D=dt.date; H=dt.timedelta(hours=1); day=dt.timedelta(days=1)
def f(v,st): 
    if st=='8': return None
    if v=='' : return 0.0 if st=='9' else None
    return float(v)
syn=defaultdict(dict); syt=defaultdict(dict); opad=defaultdict(dict); names={}
for z in glob.glob('imgw/synop_*')+glob.glob('imgw/opad_*'):
    Z=zipfile.ZipFile(z)
    for n in Z.namelist():
        for r in csv.reader(io.StringIO(Z.read(n).decode('cp1250',errors='replace'))):
            d=D(int(r[2]),int(r[3]),int(r[4])); s=r[0]; names[s]=r[1]
            if n.startswith('s_d_t'): syt[s][d]=r
            elif n.startswith('s_d'): syn[s][d]=dict(tmax=f(r[5],r[6]),tmin=f(r[7],r[8]),tavg=f(r[9],r[10]),pr=f(r[13],r[14]),kind=r[15],depth=f(r[16],r[17]),raw=r)
            elif n.startswith('o_d'): opad[s][d]=dict(pr=f(r[5],r[6]),kind=r[7],depth=f(r[8],r[9]),new=f(r[10],r[11]))
om={}
for p in glob.glob('om/*'):
    s,rest=p[3:-5].split('_',1); m=rest.rsplit('_',1)[0]
    h=json.load(open(p))['hourly']; T=[dt.datetime.fromisoformat(t) for t in h['time']]
    o=om.setdefault((s,m),{})
    for k,v in h.items():
        if k=='time': continue
        o.setdefault(k,{}).update({t:x for t,x in zip(T,v) if x is not None})
