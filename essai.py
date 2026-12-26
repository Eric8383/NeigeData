import json, gzip, urllib.request, time
d=json.load(open('neige.json')); P={}
S=[('s:'+i,None,x['alt']) for i,x in d['secteurs'].items()]
import releve
for s in releve.SECTEURS: P['s:'+s['id']]=(s['lat'],s['lon'],s['alt'])
import csv,io
t=releve.table(releve.lire('https://static.data.gouv.fr/resources/archive-reseau-nivo-meteorologique/20260422-141208/observations-liste-postes-nivo-20250710.csv'),'st')
st={l['ID'].zfill(5):(float(l['Latitude']),float(l['Longitude']),float(l['Altitude'])) for l in t}
for x in d['secteurs'].values():
    for m in x['m']: P['m:'+m['id']]=st[m['id']]
open('trace.txt','w').write(str(P)); K=list(P); out={}
for a,b in (('2025-06-26','2025-12-25'),('2025-12-26','2026-06-25'),('2026-06-26','2026-12-25')):
    for c in range(0,len(K),6):
        G=K[c:c+6]; q='&'.join(n+'='+','.join(str(P[k][j]) for k in G) for j,n in enumerate(('latitude','longitude','elevation')))
        r=json.loads(releve.lire(f'https://historical-forecast-api.open-meteo.com/v1/forecast?{q}&hourly=temperature_2m,precipitation,snowfall,snow_depth&timezone=UTC&start_date={a}&end_date={b}'))
        for k,x in zip(G,r):
            o=out.setdefault(k,dict(p=P[k],debut='2025-06-26',t=[],r=[],s=[],h=[])); h=x['hourly']; o['t']+=h['temperature_2m']; o['r']+=h['precipitation']; o['s']+=h['snowfall']; o['h']+=h['snow_depth'][12::24]
        time.sleep(3)
gzip.open('essai.json.gz','wt').write(json.dumps(out,separators=(',',':')))
