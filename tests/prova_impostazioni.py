"""Impostazioni a elenco: ogni voce si apre da sola, dice com'è impostata, indietro torna all'elenco."""
import sys, os, threading, http.server, functools
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8947), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=1.5); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto('http://127.0.0.1:8947/index.html?nointro'); pg.wait_for_timeout(1500); ev = pg.evaluate; pg.click('#cfgBtn'); pg.wait_for_timeout(300)
    chk(ev("document.querySelectorAll('.setr').length===Object.keys(SET).filter(k=>k!=='fb'&&k!=='esempio'&&k!=='studio'&&k!=='aiuto').length&&!document.querySelector('[data-set=fb],[data-set=esempio]')&&!$('sheetBody').querySelector('input,select,details')"), 'elenco con tutte le voci, niente già aperto')
    chk(ev("[...document.querySelectorAll('.setr')].every(e=>e.querySelector('svg')&&e.querySelector('.sett .note').textContent.length>3&&e.getBoundingClientRect().height>=56)"), 'ogni riga ha icona e stato, e si tocca bene')
    if len(sys.argv) > 1: pg.screenshot(path=sys.argv[1] + '-lista.png')
    ids = {'push': '#pushBox', 'pin': '#pinNew', 'intro': '#introV', 'sync': '#cfgUrl', 'fh': '#fhK', 'loghi': '#bfId', 'merc': '.card', 'dati': '[data-wipe]', 'legal': '[data-legal-back]'}
    for k, sel in ids.items():
        pg.click('[data-set=%s]' % k); pg.wait_for_timeout(250); n = pg.locator('#sheetBody ' + sel).count(); st = ev("[$('sheetBody').querySelectorAll('h2').length,$('sheetBody').querySelector('h2').textContent,document.documentElement.scrollWidth<=innerWidth,/undefined|\\$\\{|\\[object/.test($('sheetBody').innerText)]")
        if len(sys.argv) > 1 and k in ('push', 'intro', 'dati', 'sync'): pg.screenshot(path=sys.argv[1] + '-%s.png' % k)
        chk(n >= 1 and st[0] == 1 and st[2] and not st[3], 'si apre da sola: %s' % st[1]); pg.click('[data-set-back]'); pg.wait_for_timeout(100); chk(ev("!!$('setList')"), 'e torna all\'elenco') if k == 'legal' else None
    pg.click('[data-set=intro]'); pg.go_back(); pg.wait_for_timeout(200); chk(ev("!!$('setList')&&$('sheet').classList.contains('on')"), 'tasto indietro del telefono: torna all\'elenco'); pg.go_back(); pg.wait_for_timeout(200); chk(not ev("$('sheet').classList.contains('on')"), 'ancora indietro: chiude')
    ev("openSheet('NVDA')"); pg.go_back(); pg.wait_for_timeout(200); chk(not ev("$('sheet').classList.contains('on')"), 'le schede dei titoli si chiudono come prima')
    pg.click('#cfgBtn'); pg.click('[data-set=pin]'); pg.fill('#pinNew', '1234'); pg.click('[data-pin-set]'); pg.wait_for_timeout(1500); chk('attivo' in pg.inner_text('#sheetBody'), 'PIN attivato: resta sulla sua pagina'); pg.click('[data-set-back]'); chk('Attivo' in pg.inner_text('[data-set=pin]'), 'e l\'elenco lo dice')
    chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
