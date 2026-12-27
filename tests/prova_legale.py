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
    chk(pg.locator('#setList [data-legal]').count()==1,'una sola voce in Impostazioni: Privacy e condizioni')
    pg.click('#setList [data-legal]'); pg.wait_for_timeout(200); T=lambda: pg.inner_text('#sheetBody')
    chk(pg.locator('[data-leg]').all_inner_texts()==['Privacy','Termini','Rimborsi','Responsabilità'] and pg.get_attribute('[data-leg=privacy]','aria-pressed')=='true','quattro schede, si parte dalla privacy')
    for k,w in (('privacy','archivio privato'),('termini','copia personale'),('rimborsi','niente da rimborsare'),('resp','Non è consulenza finanziaria')):
        pg.click('[data-leg=%s]'%k); pg.wait_for_timeout(120); r=pg.evaluate("(()=>{const b=$('legBody');return[b.scrollHeight,b.querySelectorAll('details[open]').length,b.querySelectorAll('details').length,document.documentElement.scrollWidth,[...document.querySelectorAll('[data-leg]')].filter(e=>e.classList.contains('on')).length]})()")
        chk(w in T() and r[0]<620 and r[1]==0 and r[2]>=1 and r[3]<=390 and r[4]==1,'%s: tre righe in vista, dettagli chiusi %s'%(k,r))
    pg.evaluate("document.querySelectorAll('#legBody details').forEach(d=>d.open=true)"); t=T(); chk('Yahoo Finance' in t and 'Consob' in t and 'conflitti' in t.lower() and 'undefined' not in t and '${' not in t,'fonti, conflitti e intermediari ci sono ancora')
    chk(pg.evaluate("openSettings('avv'),!!$('setList')"),"la vecchia voce doppia non c'e' piu' e non rompe nulla"); pg.evaluate("openLegal('x')"); chk('memoria' in T() or 'archivio privato' in T(),'scheda sconosciuta: privacy')
    pg.click('[data-legal-back]'); pg.wait_for_timeout(200)
    chk('Impostazioni' in T(),'torna alle impostazioni')
    pg.click('[data-close]'); pg.wait_for_timeout(100)
    chk(not pg.evaluate("document.getElementById('sheet').classList.contains('on')"),'si chiude')
    b.close()
chk(not errs,'nessun errore JS '+str(errs))
srv.shutdown(); print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
