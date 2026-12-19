import sys, threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8897), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8897/index.html'); pg.wait_for_timeout(500)
    ls = lambda d, h: pg.evaluate("lastSession({d:'%s',h:%d})" % (d, h))
    chk(ls('2026-12-19', 800) == '2026-12-18', 'sabato: ultima seduta venerdi 18')
    chk(ls('2026-12-20', 800) == '2026-12-18', 'domenica: venerdi 18')
    chk(ls('2026-12-21', 600) == '2026-12-18', 'lunedi mattina: venerdi 18')
    chk(ls('2026-12-21', 1200) == '2026-12-21', 'lunedi sera: lunedi 21')
    chk(ls('2026-12-22', 600) == '2026-12-21', 'martedi mattina: lunedi 21')
    chk(pg.evaluate("asofLine({asof:'2026-12-17'})") != '' and pg.evaluate("asofLine({asof:'bad<'})") == '' and pg.evaluate("asofLine({})") == '', 'data valida mostrata, valori ostili scartati')
    old = pg.evaluate("(()=>{const r=romeNow();return asofLine({asof:'2000-01-03'})})()")
    chk('più vecchio' in old and '03/01' in old, 'data vecchia: avviso presente')
    new = pg.evaluate("asofLine({asof:lastSession(romeNow())})")
    chk('Prezzo della chiusura' in new and 'più vecchio' not in new, 'data aggiornata: nessun avviso')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
