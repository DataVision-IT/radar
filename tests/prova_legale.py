"""Informazioni legali: si apre da Impostazioni, mostra le sezioni, torna indietro, nessun errore JS."""
import sys, threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT=os.path.join(os.path.dirname(__file__),'..')
SITE=os.environ.get('SITE_DIR', ROOT)
h=functools.partial(http.server.SimpleHTTPRequestHandler, directory=SITE)
h.log_message=lambda *a,**k:None
srv=http.server.ThreadingHTTPServer(('127.0.0.1',8893),h); threading.Thread(target=srv.serve_forever,daemon=True).start()
errs=[]; ok=True
def chk(c,m):
    global ok
    print(('ok   ' if c else 'FAIL ')+m); ok=ok and c
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={'width':390,'height':800})
    pg.on('pageerror',lambda e:errs.append(str(e)))
    pg.goto('http://127.0.0.1:8893/index.html'); pg.wait_for_timeout(800)
    pg.click('#cfgBtn'); pg.wait_for_timeout(200)
    chk(pg.locator('[data-legal]').count()==1,'bottone Informazioni legali in Impostazioni')
    pg.click('[data-legal]'); pg.wait_for_timeout(200)
    t=pg.inner_text('#sheetBody')
    chk('Informazioni legali' in t and 'Rischi' in t and 'Privacy' in t,'sezioni presenti')
    chk(pg.locator('#sheetBody details').count()==8,'8 sezioni ripiegabili')
    chk('non è consulenza' in t.lower() or 'Non è' in t,'dichiara cosa non è')
    pg.click('#sheetBody details:nth-of-type(5) summary'); pg.wait_for_timeout(100)
    chk(pg.locator('#sheetBody details[open]').count()>=3,'si può aprire una sezione')
    pg.click('[data-legal-back]'); pg.wait_for_timeout(200)
    chk('Impostazioni' in pg.inner_text('#sheetBody'),'torna alle impostazioni')
    pg.click('[data-close]'); pg.wait_for_timeout(100)
    chk(not pg.evaluate("document.getElementById('sheet').classList.contains('on')"),'si chiude')
    b.close()
chk(not errs,'nessun errore JS '+str(errs))
srv.shutdown(); print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
