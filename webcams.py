import urllib.request, re, json
I={'Pas front de neige F15055':'https://wtvpictfc.feratel.com/picture/37/15055.jpeg?design=noxdesign&dcsdesign=WTP_feratel.com'}
for n,i in dict(pas_pistes=1793913586,envalira=1793900030,fontromeu=1622810406,airelles=1583172259,puigmal=1583670777,calma=1583172144,pam=1793912005,cambre=1480514742,forcats=1481061848,quillanne=1512112755,bolquere=1793912004,vars_jaffueil=1758997908,cham_triangle=1277193743,cham_brevent_bas=1483429612,cham=1617280622).items(): I[f'{n} W{i}']=f'https://imgproxy.windy.com/_/normal/plain/current/{i}/original.jpg?v=2'
O=[]
def g(u):
    q=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0 (Linux; Android 14) webcam-check'})
    with urllib.request.urlopen(q,timeout=40) as r: return r.status,dict(r.headers),r.read()
import os; os.makedirs('img',exist_ok=True)
for n,u in I.items():
    try:
        s,h,b=g(u); O.append(f"{n} {s} {len(b)} {h.get('Last-Modified')} {h.get('Content-Type')}"); open('img/'+n.split()[-1]+'.jpg','wb').write(b)
    except Exception as e: O.append(f'{n} ERREUR {e}')
for u in ('https://www.vars.com/en/live/webcams/','https://en.chamonix.com/webcams/chamonix','https://en.chamonix.com/webcams/chamonix-mont-blanc-town-1-050-m','https://www.skaping.com/vars/les-claux','https://www.skaping.com/vars'):
    try:
        s,h,b=g(u); t=b.decode('utf-8','replace'); O.append(f'{u} {s} {len(t)} XFO={h.get("X-Frame-Options")}'); O+=['   '+x for x in sorted(set(re.findall(r'https?:[^\s"\'<>\\]*(?:skaping|webcam|panomax|roundshot|viewsurf|feratel|trinum)[^\s"\'<>\\]*',t)))[:40]]
    except Exception as e: O.append(f'{u} ERREUR {e}')
open('webcams.txt','w').write('\n'.join(O))
