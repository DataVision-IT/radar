"""Mercato rialzista, cauto, ribassista: spiegato in parole semplici con i numeri del giorno."""
import sys, threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); ok = True
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8941), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
M = "{regime:'%s',spy:{price:%s,sma50:%s,sma200:%s,chg1d:.79,rsi:55},vix:15.6,breadth200:44,breadth50:44,highs:274,n:3508}"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 800}); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto('http://127.0.0.1:8941/index.html?nointro'); pg.wait_for_timeout(1200); pg.evaluate("radView('merc')")
    chk(pg.evaluate("!!$('regWhat')&&!$('regWhat').open"), 'chiusa finché non la tocchi, anche senza i dati S&P')
    put = lambda *a: pg.evaluate("state.market=" + M % a + ";renderMarket()")
    put('cauto', 734.44, 736.98, 732.49); pg.click('#regWhat summary'); t = pg.inner_text('#regWhat')
    chk(all(x in t for x in ('0,34% sotto', '0,27% sopra', 'Tiene la media lunga ma non quella recente', '3.508', '15,60', 'calmo')), 'cauto: dice perché, con i numeri del giorno')
    chk(pg.evaluate("[...document.querySelectorAll('.rgi.on')].map(e=>e.querySelector('b').textContent)") == ['Cauto'], 'evidenziato solo lo stato di oggi')
    if len(sys.argv) > 1: pg.locator('#mktCard').screenshot(path=sys.argv[1])
    put('cauto', 740, 730, 735); chk('È sopra tutte e due' in pg.inner_text('#regWhat'), 'cauto per incrocio delle medie: motivo diverso')
    put('ribassista', 700, 720, 730); t = pg.inner_text('#regWhat'); chk(pg.evaluate("$('regWhat').open&&document.querySelector('.rgi.on b').textContent") == 'Ribassista' and 'cauto»' not in t, 'dati nuovi: resta aperta e cambia stato')
    chk(pg.evaluate("document.documentElement.scrollWidth<=innerWidth"), 'ci sta tutto su 360 px')
    # stessa regola dello scanner
    s = open(os.path.join(ROOT, 'scanner/scan.py')).read(); chk('"rialzista" if m["price"] > m["sma50"] > m["sma200"] else ("cauto" if m["price"] > m["sma200"] else "ribassista")' in s, 'le parole descrivono la regola vera dello scanner')
    pg.evaluate("state.market={regime:'<img src=x>',spy:null,vix:null,breadth200:'<b>',breadth50:1,highs:1};renderMarket()"); chk(pg.evaluate("!document.querySelector('#mktCard img')"), 'dati strani: niente codice iniettato')
    chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
