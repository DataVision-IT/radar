import sys, threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8902), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 800}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8902/index.html?nointro'); pg.wait_for_timeout(500)
    ev = lambda js: pg.evaluate(js)
    t = ev("explainBlock({t:'ANT',s:'Tech',m:{price:155,sma50:130,sma200:100,rsi:78,atr:6,high52:155,volRatio:2},sc:{signal:'WATCH'},dq:['Quotata da poco: poche sedute']})")
    chk('sopra la media a 50 giorni' in t and 'sopra quella a 200' in t and 'trend al rialzo' in t, 'trend sopra le medie spiegato')
    chk('non è un motivo per vendere' in t and 'molto più del solito' in t and 'quotato in dollari' in t and 'In sintesi' not in t and 'Quotata da poco' not in t, 'RSI alto, volumi alti, dollari; niente ripetizioni (sintesi e avvisi dato stanno altrove)')
    d = ev("dqBlock({dq:['Quotata da poco','<b>x</b>']})")
    chk('Quotata da poco' in d and '<b>x</b>' not in d and ev("dqBlock({})")=='', 'avvisi dato: una volta, con escape')
    s1 = ev("(state.data.fx={usd:1.0672,d:'2026-12-18'},statusBlock({t:'ANT',asof:'2026-12-17',m:{price:155.07}}))")
    chk(s1.count('<div class=\"card\"')==1 and 'Mercato USA' in s1 and '145,31' in s1, 'stato: un solo riquadro')
    chk('<details' in t and 'non previsioni' in t, 'riquadro a scomparsa con avviso: non sono previsioni')
    t2 = ev("explainBlock({t:'VNGA60.MI',s:'ETF',m:{price:37,sma50:38,sma200:36,rsi:45,atr:.3,high52:38,volRatio:1},sc:{signal:'NO'}})")
    chk('quadro è misto' in t2 and 'dollari' not in t2 and 'titolo singolo oscilla' not in t2, 'ETF in euro: niente avvisi da titolo singolo o dollari')
    chk(ev("explainBlock({t:'X',m:{price:0},sc:{}})") == '' and ev("explainBlock({})") == '' and ev("explainBlock(null)") == '', 'dati mancanti: nessun riquadro')
    t3 = ev("explainBlock({t:'ZZ',s:'Tech',m:{price:10,sma50:'<img src=x onerror=alert(1)>',sma200:9,rsi:'x',atr:1,high52:12,volRatio:1},sc:{signal:'X'},dq:['<b>x</b>']})")
    chk('<img' not in t3 and '<b>x</b>' not in t3, 'dati ostili: niente HTML iniettato')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
