import subprocess, sys, threading, http.server, functools, site, importlib
subprocess.run([sys.executable,'-m','pip','install','-q','--break-system-packages','playwright'],check=True)
site.addsitedir(site.getusersitepackages()); importlib.invalidate_caches()
from playwright.sync_api import sync_playwright
s=http.server.ThreadingHTTPServer(('127.0.0.1',8123),functools.partial(http.server.SimpleHTTPRequestHandler,directory='.')); threading.Thread(target=s.serve_forever,daemon=True).start()
with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path='/usr/bin/google-chrome'); p=b.new_page()
    def rep(r):
        if 'windy.app' in r.url:
            h=r.headers; print(r.status,r.url,{k:h.get(k) for k in('server','cf-mitigated','cf-ray','content-type','access-control-allow-origin')})
            if r.status>=400:
                try: print('   corps :',r.text()[:300].replace('\n',' '))
                except Exception as e: print('   corps illisible',str(e)[:80])
    p.on('response',rep); p.goto('http://127.0.0.1:8123/windy.html?spot=476964'); p.wait_for_timeout(6000); b.close()
