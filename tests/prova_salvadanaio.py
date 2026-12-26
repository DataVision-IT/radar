import sys, threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8896), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True; errs = []
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 800}); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8896/index.html'); pg.wait_for_timeout(600)
    r = pg.evaluate("""()=>{const a=goalCalc(goalClean({saved:1000,target:1100,monthly:0,rate:0,tax:26})),b=goalCalc(goalClean({saved:1000,target:1100,monthly:50,rate:0,tax:26})),
      c=goalCalc(goalClean({saved:1000,target:1100,monthly:0,rate:5,tax:26})),d=goalCalc(goalClean({saved:2000,target:1100})),e=goalCalc(goalClean({saved:1000,target:1e9,monthly:0,rate:0}));
      return [a.reach,b.reach,c.reach,d.reach,e.reach,Math.round(c.y1*100)/100,Math.round(goalCalc(goalClean({saved:1000,target:2000,monthly:0,rate:10,tax:0})).y1*100)/100]}""")
    chk(r[0] is None and r[1] == 2 and r[3] == 0 and r[4] is None, 'tempi: senza versamenti né interessi mai; 50 €/mese → 2 mesi; già raggiunto → 0; irraggiungibile → mai (%s)' % r)
    chk(30 <= r[2] <= 34, f'solo interessi 5 per cento lordo, tasse 26: circa 2,6 anni (mesi: {r[2]})')
    chk(abs(r[6] - 1100.0) < 0.01, f'10 per cento annuo senza tasse: 1000 diventa 1100 in 12 mesi ({r[6]})')
    h2 = pg.evaluate("goalClean({name:'<b>x</b>'.repeat(30),saved:'abc',target:-5,monthly:1e99,rate:999,tax:7})")
    chk(h2['saved'] == 0 and h2['target'] == 0 and h2['monthly'] == 1e7 and h2['rate'] == 30 and h2['tax'] == 26 and '<' not in h2['name'] and len(h2['name']) <= 30, 'dati ostili ripuliti: %s' % h2)
    pg.evaluate("goTab($('goalBox').closest('.tab').id.slice(2))")
    pg.evaluate("goTab('diary');diaryView('goal');$('goalBox').open=true"); pg.fill('#gName', 'Fondo <img src=x onerror=alert(1)>'); pg.fill('#gSaved', '1000'); pg.fill('#gTarget', '1100'); pg.fill('#gMonthly', '25'); pg.fill('#gRate', '2')
    pg.dispatch_event('#gRate', 'change'); pg.wait_for_timeout(200)
    out = pg.inner_text('#goalOut')
    chk('Ci arrivi tra' in out and '%' in out and 'Tra 12 mesi' in out, 'riepilogo mostrato: ' + out.replace('\n', ' ')[:110])
    chk(pg.evaluate("document.querySelectorAll('#goalOut img').length") == 0, 'nome ostile non inserisce HTML')
    saved = pg.evaluate("JSON.stringify(state.plan.goal)")
    chk('"saved":1000' in saved and '"monthly":25' in saved, 'obiettivo salvato nel piano')
    pg.reload(); pg.wait_for_timeout(600)
    chk(pg.evaluate("$('gSaved').value") == '1000' and pg.evaluate("$('gTarget').value") == '1100', 'dopo la ricarica i valori ci sono ancora')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
