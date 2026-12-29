import sys, threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8906), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 800}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8906/index.html?nointro'); pg.wait_for_timeout(600)
    ev = lambda js: pg.evaluate(js)
    A = "{t:'A',m:{price:100,sma50:90,sma200:80,rsi:50,high52:102,volRatio:1}}"
    B = "{t:'B',m:{price:50,sma50:60,sma200:70,rsi:25,high52:100,volRatio:2}}"
    C = "{t:'C',m:{price:'<b>',sma50:null,sma200:undefined,rsi:'x',high52:0,volRatio:NaN}}"
    f = lambda x, fl: ev("fltOk(%s,%s)" % (x, fl))
    chk(f(A, "{trend:'both',hi:'5'}") and not f(B, "{trend:'both'}") and f(B, "{trend:'below',hi:'far',rsi:'low',vol:'hi'}"), 'trend, distanza dal massimo, RSI e volumi')
    chk(not f(C, "{trend:'50'}") and not f(C, "{rsi:'mid'}") and not f(C, "{hi:'5'}") and not f(C, "{vol:'hi'}") and f(C, "{}"), 'dati mancanti o ostili: non passano i filtri, nessun errore')
    ev("radView('tit');state.flt={trend:'both',hi:'5'}; renderRadar()")
    n1 = ev("document.querySelectorAll('#radarList .item').length"); tot = ev("state.items.length")
    chk(n1 <= tot and 'Filtri (2 attivi)' in ev("$('fltSum').textContent") and 'filtrati' in ev("$('radarSum').textContent"), 'filtri attivi: elenco ristretto e contatore (%d su %d)' % (n1, tot))
    ev("state.flt={}; renderRadar()")
    chk(ev("document.querySelectorAll('#radarList .item').length") == min(12, tot) and ev("$('fltSum').textContent") == 'Filtri', 'azzerati: elenco intero')
    pg.click('#fltBox summary'); pg.click('#fltPre button >> nth=0'); pg.wait_for_timeout(100)
    chk(ev("state.flt.trend") == 'both' and ev("state.flt.hi") == '5', 'preset applicato col tocco')
    pg.click('#fltPre button >> nth=0'); pg.wait_for_timeout(100)
    chk(ev("fltCount()") == 0, 'secondo tocco: preset tolto')
    pg.select_option('#fRsi', 'low'); pg.wait_for_timeout(100)
    chk(ev("state.flt.rsi") == 'low', 'menu a tendina applica il filtro')
    pg.click('#fltReset'); pg.wait_for_timeout(100)
    chk(ev("fltCount()") == 0 and ev("$('fRsi').value") == '', 'pulsante Azzera')
    ev("state.flt={rsi:'low',hi:'far',vol:'lo',trend:'below'}; state.q=''; state.sector='NIENTE'; renderRadar()")
    chk('azzerare i filtri' in ev("$('radarList').innerHTML"), 'nessun risultato: suggerisce di azzerare')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
