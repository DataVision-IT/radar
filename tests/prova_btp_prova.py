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
    pg.goto('http://127.0.0.1:8907/index.html?nointro'); pg.wait_for_timeout(600)
    ev = lambda js: pg.evaluate(js)
    ev("state.plan.paper=[]; state.plan.btp=[{id:'b1',name:'BTP 3% 2029 IT0005716839',isin:'IT0005716839',nom:1000,price:99.09,cpn:3,mat:'2029-09-15'}]; state.btp={IT0005716839:{p:101,d:'2026-12-18',y:2.5}}; renderPaper()")
    h = ev("$('paperList').innerHTML")
    chk('1.010,00' in h and 'Solo BTP' in h and 'su 991 €' in h, 'solo BTP: totale al prezzo di mercato (1.010 su 991): ' + h[h.find('num'):h.find('num')+80])
    ev("state.btp={}; renderPaper()")
    chk('991' in ev("$('paperList').innerHTML") and '1010,00' not in ev("$('paperList').innerHTML"), 'senza prezzo di mercato: vale quanto pagato')
    ev("state.plan.btp=[{id:'x',nom:'<b>',price:99},{id:'y',nom:1e12,price:99},{id:'z',nom:1000,price:-5}]; renderPaper()")
    chk(ev("[...$('paperList').children].map(e=>e.id).join()") == 'praBox', 'BTP ostili o impossibili ignorati')
    ev("state.btp={IT0005716839:{p:101,d:'2026-12-18'}}; state.plan.btp=[{id:'b1',name:'BTP IT0005716839',nom:1000,price:99.09,mat:'2029-09-15'}]; const it=state.items[0]; state.plan.paper=[{id:'p1',t:it.t,price:it.m.price,amt:1000,date:new Date().toISOString().slice(0,10)}]; renderPaper()")
    h = ev("$('paperList').innerHTML")
    chk(h.count('Valore del portafoglio di prova') == 1 and 'BTP 1.010 €' in h, 'azioni e BTP: un solo totale con la ripartizione')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
