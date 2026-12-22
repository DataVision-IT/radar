"""Animazione iniziale: completa la prima volta nel giorno, rapida dopo, un tocco la salta, la classica resta come riserva."""
import sys, os, threading, http.server, functools
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); ok = True
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8931), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
U = 'http://127.0.0.1:8931/index.html'
def durata(pg):
    return pg.evaluate("()=>new Promise(r=>{const t=performance.now(),f=()=>document.getElementById('intro')?setTimeout(f,30):r(Math.round(performance.now()-t));f()})")
SANO = "[!$('intro'),state.items.length>5,[...document.body.children].every(n=>!n.style.transform&&!n.style.willChange),document.documentElement.scrollWidth<=innerWidth]"
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(viewport={'width': 360, 'height': 705}); pg = c.new_page(); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto(U); pg.wait_for_timeout(700); m = pg.evaluate("[!!document.querySelector('#intro.cv canvas'),state.items.length]"); d1 = durata(pg)
    chk(m == [True, 0], 'parte la città e i titoli aspettano (%s)' % m); chk(5000 < d1 < 11000 and pg.evaluate(SANO) == [True] * 4, 'versione completa, poi app integra (%s ms, %s)' % (d1, pg.evaluate(SANO)))
    p2 = c.new_page(); p2.on('pageerror', lambda e: er.append(str(e))); p2.goto(U); d2 = durata(p2); chk(1200 < d2 < 4200 and d2 < d1 - 2500 and p2.evaluate(SANO) == [True] * 4, 'stessa giornata: ingresso rapido (%s ms)' % d2)
    p2.reload(); p2.wait_for_timeout(300); chk(p2.evaluate("!$('intro')"), 'stessa sessione: nessuna intro')
    p3 = c.new_page(); p3.goto(U); p3.evaluate("localStorage.removeItem('ar_introg');sessionStorage.clear()"); p3.reload(); p3.wait_for_timeout(900); p3.mouse.click(180, 300); p3.wait_for_timeout(1100); chk(p3.evaluate(SANO) == [True] * 4, 'un tocco la salta')
    p3.evaluate("localStorage.setItem('ar_introv','classica');sessionStorage.clear()"); p3.reload(); p3.wait_for_timeout(600); chk(p3.evaluate("!!document.querySelector('#intro.go:not(.cv) .st')"), 'la classica resta disponibile'); durata(p3)
    p3.evaluate("localStorage.setItem('ar_introv','<img>')"); chk(p3.evaluate("introScelta()") == 'citta', 'scelta rovinata: torna la città')
    for v in ('eco', 'linea', 'polvere', 'citta', 'classica'):
        p3.evaluate("openSettings()"); p3.select_option('#introV', v); p3.click('[data-intro-try]'); p3.wait_for_selector('#intro', state='attached', timeout=3000); dv = durata(p3); chk(p3.evaluate(SANO) == [True] * 4 and p3.evaluate("localStorage.ar_introv") == v, 'prova dalle impostazioni: %s (%s ms)' % (v, dv))
    # durante l'ingresso l'app vera è dentro la candela e la barra in basso resta al suo posto
    p3.evaluate("()=>{window.R=[];introProva('rapida');const f=()=>{const n=document.querySelector('.tabbar').getBoundingClientRect(),t=document.querySelector('.top').style.transform;if(t)R.push([+t.match(/scale\\(([\\d.]+)/)[1],n.bottom,n.width]);if(document.getElementById('intro'))requestAnimationFrame(f)};f()}"); durata(p3); r = p3.evaluate("R")
    chk(len(r) > 8 and r[0][0] < .4 and r[-1][0] > .97 and abs(r[-1][1] - 705) < 12 and all(a[0] <= z[0] + 1e-6 for a, z in zip(r, r[1:])), 'la home cresce dalla candela allo schermo intero (%s … %s)' % (r[:1], r[-1:]))
    chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
