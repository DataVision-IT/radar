import sys, threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8907), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 800}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8907/index.html'); pg.wait_for_timeout(600)
    ev = lambda js: pg.evaluate(js)
    r = ev("costiCalc({etf:1000,az:1000,fix:1,pct:0,fx:0.25,gE:7,gA:15,tax:26})")
    chk(abs(r['entry'] - 4.5) < 1e-9 and abs(r['round'] - 9) < 1e-9, 'costi: entrata 4,50 e totale 9,00 € (%s)' % r['round'])
    chk(abs(r['beE'] - 0.2) < 1e-9 and abs(r['beA'] - 0.7) < 1e-9 and abs(r['beAll'] - 0.45) < 1e-9, 'soglie di pareggio ETF 0,2%, azione 0,7%, totale 0,45%')
    # netto: ETF 70 - 18.20 di tassa (le commissioni non la riducono) - 2 = 49.80 ; azione 150-7=143 -> 105.82
    chk(abs(r['net'] - 155.62) < 1e-6 and abs(r['netPct'] - 7.781) < 1e-6, 'netto dopo costi e tasse 155,62 € (%s)' % r['net'])
    chk(abs(r['need5'] - (5/0.74 + (2/0.74 + 7)/2000*100)) < 1e-9, 'rialzo lordo necessario per +5% netto')
    l = ev("costiCalc({etf:1000,az:0,fix:1,pct:0.1,fx:0,gE:-10,gA:0,tax:26})")
    chk(l['E']['tax'] == 0 and l['E']['net'] < -100 and l['beA'] is None, 'perdita: nessuna tassa, importo zero ignorato')
    chk(ev("costiCalc({etf:-5,az:100,fix:1,pct:0,fx:0,gE:1,gA:1,tax:26})") is None and ev("costiCalc({etf:'x',az:'',fix:1,pct:0,fx:0,gE:1,gA:1,tax:26})") is None and ev("costiCalc({etf:100,az:0,fix:1,pct:0,fx:0,gE:1,gA:1,tax:100})") is None, 'input negativi, testo o tasse al 100%: rifiutati')
    pg.click('button[data-tab=calc]'); pg.wait_for_timeout(200)
    txt = ev("$('kOut').textContent")
    chk('Costo per entrare' in txt and '4,50' in txt and 'Netto, prima del bollo' in txt and 'Bollo, ogni anno' in txt, 'scheda visibile nel tab Calcola')
    ev("calcView('costi')"); pg.fill('#kEtf', '3000'); pg.fill('#kAz', '0'); pg.wait_for_timeout(100)
    t2 = ev("$('kOut').textContent")
    chk('2,00' in t2 and '–' in t2, 'cambia importi: ricalcolo, azione assente = trattino')
    pg.fill('#kEtf', '-1'); pg.fill('#kAz', '-1'); pg.wait_for_timeout(100)
    chk('valori validi' in ev("$('kOut').textContent"), 'valori non validi: messaggio')
    chk(not ev("/\\bNaN\\b|undefined/.test(document.getElementById('costCard').textContent)"), 'nessun NaN/undefined')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
