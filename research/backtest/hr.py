from load import *
hr=defaultdict(dict)
for z in glob.glob('term/*.zip'):
    Z=zipfile.ZipFile(z)
    for n in Z.namelist():
        for r in csv.reader(io.StringIO(Z.read(n).decode('cp1250',errors='replace'))):
            if r[0] not in('349190650','350150510'): continue
            t=dt.datetime(int(r[2]),int(r[3]),int(r[4]),int(r[5]))
            g=lambda i,s: None if r[s]=='8' or r[i]=='' else float(r[i])
            hr[r[0]][t]=dict(dir=g(23,24),w=0.0 if r[26]=='9' else g(25,26),gust=g(27,28),t=g(29,30))
