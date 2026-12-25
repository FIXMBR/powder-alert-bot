import sys; sys.path.insert(0,__file__.rsplit('/',1)[0])
from places import *
import zipfile,csv,io
K={}
for z in glob.glob('../imgw/synop_*'):
    Z=zipfile.ZipFile(z)
    for n in Z.namelist():
        if n.startswith('s_d_t'): continue
        for r in csv.reader(io.StringIO(Z.read(n).decode('cp1250','replace'))):
            if r[0] in('349190650','349200628') and r[17]!='8': K.setdefault(r[0],{})[D(int(r[2]),int(r[3]),int(r[4]))]=float(r[16] or 0)
depth['kasprowy']=K['349190650']; depth['gasienicowa']=K['349200628']
season=lambda d:d.month in(12,1,2,3,4)
print('WITHOUT any measured snow (forecast for both days):')
for s,base in(('chopok',45),('lysa',25)):
    R=[]
    for d in sorted(depth[s]):
        if not season(d): continue
        r1,r2,q0,q,b=rise(s,d-day),rise(s,d),frozen(s,t6(d-2*day)),frozen(s,t6(d-day)),depth[s].get(d-day); t=win(s,'ecmwf_ifs025','temperature_2m',t6(d-day),33)
        if None in(r1,r2,q0,q,b) or None in t: continue
        R.append((r1+r2,.73*(q0+q),max(t)-.5<=.5,b))
    for th,f in((10,10),(14,14),(14,20)):
        a=[r for r in R if r[1]>=th and r[2] and r[3]>=base]; g=[r for r in R if r[0]>=f and r[2] and r[3]>=base]
        print(f'  {s}: expected>={th}: {len(a)} alerts, {sum(r[0]>=f for r in a)} had >={f}, {sum(r[0]>=.7*th for r in a)} had >={.7*th:.0f}; caught {sum(r[1]>=th for r in g)} of {len(g)}')
print('Which live station tells whether Chopok has 45 cm?')
for p in('kasprowy','gasienicowa','lomnicky','skalnate','strbske'):
    c=[(depth[p][d],depth['chopok'][d]) for d in depth['chopok'] if season(d) and depth['chopok'][d] is not None and depth[p].get(d) is not None]
    a,b=zip(*c); ma,mb=mean(a),mean(b); r=sum((x-ma)*(y-mb) for x,y in c)/(sum((x-ma)**2 for x in a)*sum((y-mb)**2 for y in b))**.5
    print(f'  {p}: {len(c)} days, mean {ma:.0f} vs Chopok {mb:.0f}, corr {r:.2f}; agree on 45 cm {sum((x>=45)==(y>=45) for x,y in c)/len(c):.0%}, says enough but Chopok under 45: {sum(x>=45 and y<45 for x,y in c)}, at 60: {sum(x>=60 and y<45 for x,y in c)} (keeps {sum(x>=60 and y>=45 for x,y in c)} of {sum(y>=45 for x,y in c)})')
import statistics as S
for p in('skalnate','strbske','lomnicky','kasprowy','gasienicowa'):
    v=[depth[p][d] for d in depth[p] if season(d) and d>=D(2025,1,1) and depth[p][d] is not None]; print('  winter depth',p,'median',S.median(v),'max',max(v),'days>=45',sum(x>=45 for x in v),'of',len(v))
