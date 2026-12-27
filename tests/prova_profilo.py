import sys, threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8908), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 800}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8908/index.html'); pg.wait_for_timeout(600)
    ev = lambda js: pg.evaluate(js)
    chk(ev("$('profSum').textContent") == 'Broker e profilo' and ev("$('kFix').value") == '1', 'senza profilo: valori di esempio')
    pg.click('button[data-tab=plan]'); pg.click('#profSum')
    for i, v in [('pYears', '3'), ('pGoal', '8'), ('pBroker', 'Broker X'), ('pFix', '2'), ('pPct', '0.1'), ('pFx', '0.5'), ('pTax', '26')]:
        pg.fill('#' + i, v)
    ev("$('allocBox').open=true;$('capEdit').open=true"); pg.fill('#pCap', '2500'); pg.wait_for_timeout(150)
    chk(ev("[$('kFix').value,$('kPct').value,$('kFx').value,$('kTax').value].join('|')") == '2|0.1|0.5|26', 'profilo precompila il costo dei due ordini')
    chk(ev("$('cCap').value") == '2500', 'capitale del Piano nel Calcola')
    chk(ev("$('profSum').textContent") == 'Broker X', 'titolo mostra il broker')
    chk(ev("state.plan.prof.goal") == 8 and ev("state.plan.prof.years") == 3, 'salvato nel piano')
    t = ev("$('kOut').textContent")
    chk('tuo obiettivo' in t and '+8,00% netto in 3,00 anni' in t, 'riga dell\'obiettivo personale (%s)' % t[-160:])
    r = ev("costiCalc({etf:1000,az:0,fix:1,pct:0,fx:0,gE:5,gA:0,tax:26,goal:8,years:3})")
    chk(abs(r['annual'] - ((1.08 ** (1/3)) - 1) * 100) < 1e-9 and abs(r['needG'] - (8/0.74 + 0.2/0.74)) < 1e-9, 'obiettivo annualizzato e rialzo lordo necessario')
    pg.fill('#pBroker', '<img src=x onerror=alert(1)>'); pg.wait_for_timeout(100)
    chk('<' not in ev("state.plan.prof.broker") and ev("document.querySelectorAll('#profCard img').length") == 0, 'testo ostile nel broker neutralizzato')
    pg.fill('#pFix', '-5'); pg.fill('#pYears', '999'); pg.wait_for_timeout(100)
    chk(ev("state.plan.prof.fix") == 0 and ev("state.plan.prof.years") == 60, 'valori fuori limite riportati nei limiti')
    pg.fill('#pFix', ''); pg.wait_for_timeout(100)
    chk(ev("$('kFix').value") == '1', 'campo svuotato: torna il valore di esempio')
    chk(ev("JSON.stringify(profClean(null))") == ev("JSON.stringify(profClean({years:'x',goal:'y',broker:5,fix:NaN}))").replace('"broker":"5"', '"broker":""') , 'profilo vuoto o corrotto: tutto vuoto')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
