import sys, threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8915), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
src = open(os.path.join(ROOT, 'index.html')).read()
chk('id="demoBanner" style="display:none"' in src and 'Carico i dati' in src, 'all apertura niente "Modalità demo" finché i dati non sono arrivati')
SW = """([sel,x0,y0,x1,y1,ms])=>{const el=sel?document.querySelector(sel):document.body;const mk=(t,x,y)=>new Touch({identifier:1,target:el,clientX:x,clientY:y});
 const fire=(type,x,y)=>el.dispatchEvent(new TouchEvent(type,{bubbles:true,cancelable:true,touches:type==='touchend'?[]:[mk(type,x,y)],changedTouches:[mk(type,x,y)],targetTouches:[]}));
 fire('touchstart',x0,y0);fire('touchend',x1,y1);return document.querySelector('.tab.on').id}"""
with sync_playwright() as p:
    b = p.chromium.launch(); ctx = b.new_context(viewport={'width': 390, 'height': 800}, has_touch=True); pg = ctx.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8915/index.html?nointro'); pg.wait_for_timeout(800)
    sw = lambda sel, x0, y0, x1, y1: pg.evaluate(SW, [sel, x0, y0, x1, y1, 0])
    chk(pg.evaluate("document.querySelector('.tab.on').id") == 't-radar', 'parte dal Radar')
    chk(sw('#radarSum', 300, 400, 100, 410) == 't-candles', 'sinistra: Radar -> Candele')
    chk(sw('.tab.on', 300, 400, 100, 400) == 't-plan', 'sinistra: Candele -> Piano')
    chk(sw('.tab.on', 100, 400, 300, 395) == 't-candles', 'destra: Piano -> Candele')
    pg.evaluate("goTab('radar')")
    chk(sw('#radarSum', 100, 400, 300, 400) == 't-radar', 'destra sul primo: resta Radar')
    pg.evaluate("goTab('diary')")
    chk(sw('.tab.on', 300, 400, 100, 400) == 't-diary', 'sinistra sull ultimo: resta Diario')
    pg.evaluate("goTab('radar')")
    chk(sw('#radarSum', 300, 400, 100, 600) == 't-radar', 'gesto più verticale che orizzontale: ignorato')
    chk(sw('#radarSum', 300, 400, 260, 400) == 't-radar', 'gesto troppo corto: ignorato')
    chk(sw('#radarSum', 10, 400, 0, 400) == 't-radar' and sw('#radarSum', 380, 400, 200, 400) == 't-radar', 'partenza dal bordo dello schermo: ignorata (gesto indietro di Android)')
    chk(sw('#q', 300, 400, 100, 400) == 't-radar', 'da un campo di testo: ignorato')
    chk(sw('#hlCard .hl', 300, 400, 100, 400) == 't-radar', 'dal carosello In evidenza: scorre il carosello, non cambia sezione')
    chk(sw('#secChips', 300, 400, 100, 400) == 't-radar', 'dai chip dei settori: ignorato')
    pg.evaluate("openSheet(state.items[0].t)")
    chk(sw('#sheetBody', 300, 400, 100, 400) == 't-radar', 'con la scheda del titolo aperta: ignorato')
    pg.evaluate("closeSheet()")
    chk(sw('#radarSum', 300, 400, 100, 400) == 't-candles', 'dopo la chiusura della scheda: torna a funzionare')
    cls = pg.evaluate("document.querySelector('.tab.on').className")
    chk('sw-n' in cls, 'animazione di ingresso applicata (%s)' % cls)
    pg.evaluate("goTab('plan')"); chk('sw-' not in pg.evaluate("document.querySelector('.tab.on').className"), 'cambio con la barra in basso: nessuna animazione laterale')
    pg.evaluate("openSheet(state.items[0].t)")
    chk(pg.evaluate("$('sheet').classList.contains('on')"), 'scheda aperta per la prova della chiusura')
    pg.evaluate(SW, ['#sheetBody', 200, 200, 200, 260, 0]); chk(pg.evaluate("$('sheet').classList.contains('on')"), 'tirata corta verso il basso: resta aperta')
    pg.evaluate(SW, ['#sheetBody', 200, 200, 330, 400, 0]); chk(pg.evaluate("$('sheet').classList.contains('on')"), 'gesto diagonale: resta aperta')
    pg.evaluate("document.getElementById('sheetBody').scrollTop=0;document.getElementById('sheetBody').style.maxHeight='200px';document.getElementById('sheetBody').scrollTop=50")
    pg.evaluate(SW, ['#sheetBody', 200, 200, 200, 400, 0]); chk(pg.evaluate("$('sheet').classList.contains('on')"), 'scheda scorsa verso il basso: la tirata non chiude')
    pg.evaluate("document.getElementById('sheetBody').scrollTop=0;document.getElementById('sheetBody').style.maxHeight=''")
    pg.evaluate(SW, ['#sheetBody', 200, 200, 200, 400, 0]); chk(not pg.evaluate("$('sheet').classList.contains('on')"), 'tirata netta verso il basso dalla cima: chiude')
    pg.evaluate("openSheet(state.items[0].t)")
    pg.evaluate(SW, ['#sheetBody button', 200, 200, 200, 400, 0]); chk(pg.evaluate("$('sheet').classList.contains('on')"), 'partenza da un pulsante: ignorata')
    pg.evaluate("closeSheet()")
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
