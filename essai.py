import subprocess, sys, os, threading, http.server, functools
subprocess.run([sys.executable,'-m','pip','install','-q','--break-system-packages','playwright'],check=True)
import site, importlib; site.addsitedir(site.getusersitepackages()); importlib.invalidate_caches()
from playwright.sync_api import sync_playwright
os.makedirs('windy',exist_ok=True)
s=http.server.ThreadingHTTPServer(('127.0.0.1',8123),functools.partial(http.server.SimpleHTTPRequestHandler,directory='.')); threading.Thread(target=s.serve_forever,daemon=True).start()
L={'pas':'spot=476964','cab':'lat=42.497&lng=2.106','bol':'lat=42.503&lng=2.064','fon':'spot=374954','var':'spot=454529','cha':'spot=232554'}
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path='/usr/bin/google-chrome')
    for taille,(w,h) in {'tel':(412,915),'g6':(1920,720)}.items():
        for k,q in L.items():
            if taille=='g6' and k!='pas': continue
            c=b.new_context(viewport={'width':w,'height':h},locale='fr-FR',timezone_id='Europe/Paris'); p=c.new_page(); R=[]
            p.on('console',lambda m:R.append('console '+m.type+' '+m.text[:200]) if m.type in('error','warning') else None); p.on('requestfailed',lambda r:R.append('refus '+r.url[:160]))
            hotes=set(); p.on('request',lambda r:hotes.add(r.url.split('/')[2]))
            p.goto('http://127.0.0.1:8123/windy.html?'+q); 
            try: p.wait_for_function('plein()',timeout=30000)
            except Exception as e: R.append('PAS PLEIN')
            p.wait_for_timeout(5000); p.screenshot(path=f'windy/{taille}_{k}.png',full_page=True)
            print(taille,k,'td',p.evaluate("d.querySelectorAll('td').length"),'haut',p.evaluate('document.body.scrollHeight'),'large',p.evaluate('document.documentElement.scrollWidth'),'info',p.evaluate('info.hidden?"":info.textContent'),'liens',p.evaluate("[...d.querySelectorAll('a')].map(a=>a.textContent.trim().slice(0,40)+' > '+a.href).slice(0,4)"),'hotes',sorted(hotes)); print('  ',R[:6]); print('  ',p.evaluate("d.innerText.replace(/\\s+/g,' ').slice(0,260)"),flush=True); c.close()
    b.close()
