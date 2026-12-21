import sys, threading, http.server, functools, os, re
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8912), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
src = open(os.path.join(ROOT, 'index.html')).read()
chk('setTimeout(k,2100)' in src and 'setTimeout(k,4700)' not in src, 'apertura breve (circa 2 secondi)')
chk('overscroll-behavior:contain' in src, 'la scheda non fa partire il ricaricamento della pagina')
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 800}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8912/index.html?nointro'); pg.wait_for_timeout(600)
    ev = lambda js: pg.evaluate(js)
    t = ev("(state.items.slice().sort((a,b)=>a.sc.total-b.sc.total).find(i=>!i.t.includes('.')&&i.t.length>=3)||{}).t")
    ev("state.sector='Tutti';state.q=%r.toLowerCase();renderRadar()" % t)
    first = ev("document.querySelector('#radarList .item').dataset.t")
    chk(first == t, 'ricerca: il ticker esatto %s esce per primo (%s)' % (t, first))
    ev("state.q='';state.sig={log:[{t:'%s',d:new Date().toISOString().slice(0,10),sc:99}]};renderRadar();renderToday()" % ev("state.items.find(i=>i.sc.signal==='ENTRA'||i.sc.signal==='WATCH').t"))
    chk('Nuovi segnali' not in ev("$('todayCard').innerHTML"), 'riquadro "Per te oggi": niente segnali ripetuti')
    chk('Per te oggi' in ev("$('todayCard').innerHTML") and 'ribassista' not in ev("$('todayCard').innerHTML"), 'titolo nuovo, regime non ripetuto')
    chk('Nuovo ·' in ev("$('hlCard').innerHTML"), 'In evidenza: etichetta "Nuovo" per i segnali dell ultima giornata')
    ev("state.sig={since:'2026-12-01',total:3,log:[{t:'A',d:'2026-12-18',sc:80,r:{}}],summary:{},byClass:{}};renderLive()")
    chk('<details class="card" open' not in ev("$('liveCard').innerHTML"), 'prova dal vivo chiusa di default')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
