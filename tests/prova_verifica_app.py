"""App: riga del controllo incrociato (ok / lieve / diverso / dato ostile), avviso di aggiornamento, link BTP, service worker."""
import sys, os, json, threading, http.server, functools
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8897), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
errs = []; ok = True
def chk(c, m):
    global ok
    print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 390, 'height': 800}); pg = ctx.new_page()
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8897/index.html'); pg.wait_for_timeout(900)
    def blocco(vf):
        return pg.evaluate("v=>vfBlock({vf:v})", vf)
    r = blocco({'p': 0.12, 'd': '2026-12-17', 'e': 'ok'})
    chk('controllato con una seconda fonte' in r and '17/12' in r and 'warn' not in r, 'scarto minimo: conferma')
    r = blocco({'p': -1.3, 'd': '2026-12-17', 'e': 'ok'})
    chk('Piccolo scarto' in r and 'warn' not in r, 'scarto lieve: spiegazione sul dividendo (anche se "e" dice ok, conta il numero)')
    r = blocco({'p': 4.2, 'd': '2026-12-17', 'e': 'ok'})
    chk('warn' in r and 'non coincidono' in r and 'broker' in r, 'scarto grande: avviso')
    for brutto in [None, 'x', {'p': 'abc', 'd': '2026-12-17'}, {'p': 5, 'd': '<img src=x onerror=alert(1)>'}, {'p': 1e9, 'd': '2026-12-17'}, {'p': 1, 'd': 'ieri'}, [], 7]:
        chk(blocco(brutto) == '', 'dato ostile ignorato: ' + json.dumps(brutto)[:40])
    # fonte dei bilanci
    r1 = pg.evaluate("x=>dataBlock(x)", {'t': 'AAPL', 'fund': {'rev': 15, 'gm': 47, 'cash': True, 'src': 'sec'}, 'asof': '2026-12-17'})
    r2 = pg.evaluate("x=>dataBlock(x)", {'t': 'AAPL', 'fund': {'rev': 15, 'gm': 47, 'cash': True, 'src': '<img src=x>'}, 'asof': '2026-12-17'})
    r3 = pg.evaluate("x=>dataBlock(x)", {'t': 'AAPL', 'fund': {'rev': 15, 'gm': 47, 'cash': True}})
    chk('depositati alla <b>SEC</b>' in r1 and 'SEC' not in r2 and 'SEC' not in r3 and '<img' not in r2, 'fonte dei bilanci mostrata solo se è la SEC')
    # avviso di aggiornamento
    chk(pg.evaluate("document.getElementById('updBar').hidden") is True, 'avviso nascosto di default')
    pg.evaluate("document.getElementById('updBar').hidden=false")
    chk(pg.locator('[data-reload]').count() == 1, 'bottone Ricarica presente')
    # link BTP
    html = pg.evaluate("btpMkt({isin:'IT0005716839',nom:1000,price:99})")
    chk('borsaitaliana.it/borsa/obbligazioni/mot/btp/scheda/IT0005716839.html' in html and 'noopener' in html and 'data-copy="IT0005716839"' in html, 'link BTP a Borsa Italiana + copia ISIN')
    chk('borsaitaliana' not in pg.evaluate("btpMkt({isin:'zzz<script>',nom:1,price:1})"), 'ISIN non valido: nessun link')
    # link ETF: scheda Borsa Italiana solo con ISIN valido, niente per azioni e ISIN ostili
    e1 = pg.evaluate("idBlock({s:'ETF',isin:'IE00BMVB5P51',dom:'IE',t:'VNGA60.MI'})")
    chk('borsaitaliana.it/borsa/etf/scheda/IE00BMVB5P51.html' in e1 and 'noopener' in e1 and 'KID' in e1, 'ETF: link Borsa Italiana + nota KID')
    chk('borsaitaliana' not in pg.evaluate("idBlock({s:'ETF',isin:'x\"><script>',dom:'IE'})"), 'ETF con ISIN ostile: nessun link')
    chk('borsaitaliana' not in pg.evaluate("idBlock({s:'Azione',isin:'US0378331005',t:'AAPL'})"), 'azione: nessun link ETF')
    # service worker: si installa e la pagina funziona offline
    pg.wait_for_timeout(800)
    sw = pg.evaluate("navigator.serviceWorker.getRegistration().then(r=>!!(r&&(r.active||r.installing||r.waiting)))")
    chk(sw, 'service worker registrato')
    pg.reload(); pg.wait_for_timeout(800)
    ctx.set_offline(True); pg.reload(); pg.wait_for_timeout(900)
    chk(pg.locator('#cfgBtn').count() == 1, 'offline: l\'app si apre dalla cache')
    b.close()
chk(not errs, 'nessun errore JS ' + str(errs))
srv.shutdown(); print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
