"""Animazione iniziale: completa a ogni apertura, un tocco la salta, tutte provabili, la classica resta come riserva."""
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
def parte(pg):      # guarda ogni 30 ms dal documento: l'attesa di Playwright con l'animazione in corso a volte non si accorge che è partita
    if not pg.evaluate("()=>new Promise(r=>{const t=performance.now(),f=()=>document.getElementById('intro')?r(true):performance.now()-t>3000?r(false):setTimeout(f,30);f()})"): raise SystemExit("FAIL l'animazione non parte dal pulsante Guarda")
SANO = "[!$('intro'),state.items.length>5,[...document.body.children].every(n=>!n.style.transform&&!n.style.willChange),document.documentElement.scrollWidth<=innerWidth]"
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(viewport={'width': 360, 'height': 705}); pg = c.new_page(); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto(U); pg.wait_for_timeout(700); m = pg.evaluate("[!!document.querySelector('#intro.cv canvas'),state.items.length]"); d1 = durata(pg)
    chk(m == [True, 0], 'parte la goccia e i titoli aspettano (%s)' % m); chk(2400 < d1 < 9500 and pg.evaluate(SANO) == [True] * 4, 'versione completa, poi app integra (%s ms, %s)' % (d1, pg.evaluate(SANO)))
    pg.reload(); pg.wait_for_timeout(500); d2 = durata(pg); chk(d2 > 2800 and pg.evaluate(SANO) == [True] * 4, 'riaperta subito: di nuovo completa (%s ms)' % d2)
    FI = "(h)=>{Object.defineProperty(document,'hidden',{value:h,configurable:true});document.dispatchEvent(new Event('visibilitychange'))}"; AV = "m=>{const n=Date.now()+m*6e4;Date.now=()=>n}"
    pg.evaluate(FI, True); pg.evaluate(AV, 2); pg.evaluate(FI, False); chk(not pg.evaluate("!!$('intro')"), 'fuori per 2 minuti: niente animazione')
    pg.evaluate(FI, True); pg.evaluate(AV, 9); pg.evaluate("openSettings()"); pg.evaluate(FI, False); chk(not pg.evaluate("!!$('intro')"), 'scheda aperta: non copre quello che stai facendo'); pg.evaluate("closeSheet()"); pg.wait_for_timeout(400)
    pg.evaluate(FI, True); pg.evaluate(AV, 9); pg.evaluate(FI, False); chk(pg.evaluate("!!document.querySelector('#intro.cv canvas')"), 'fuori per 9 minuti: riparte'); pg.mouse.click(180, 300); pg.wait_for_timeout(500); chk(pg.evaluate(SANO) == [True] * 4, 'e si salta con un tocco')
    p3 = c.new_page(); p3.goto(U); p3.evaluate("0"); p3.reload(); p3.wait_for_timeout(900); p3.mouse.click(180, 300); p3.wait_for_timeout(1100); chk(p3.evaluate(SANO) == [True] * 4, 'un tocco la salta')
    p3.evaluate("localStorage.setItem('ar_introv','classica');0"); p3.reload(); p3.wait_for_timeout(600); chk(p3.evaluate("!!document.querySelector('#intro.go:not(.cv) .st')"), 'la classica resta disponibile'); durata(p3)
    p3.evaluate("localStorage.setItem('ar_introv','<img>')"); chk(p3.evaluate("introScelta()") == 'gocciaradar', 'scelta rovinata: torna quella principale')
    chk(p3.evaluate("localStorage.removeItem('ar_introf'),new Set(Array.from({length:13},()=>introVera('caso'))).size") == 13, 'sorpresa: le mostra tutte prima di ripetersi')
    for v in ('liquido', 'caveau', 'eclissi', 'goccia', 'battito', 'assembla', 'radoro', 'flusso', 'citta', 'eco', 'linea', 'polvere', 'gocciaradar', 'classica'):
        p3.evaluate("openSettings('intro')"); p3.select_option('#introV', v); p3.click('[data-intro-try]'); parte(p3); dv = durata(p3); chk(p3.evaluate(SANO) == [True] * 4 and p3.evaluate("localStorage.ar_introv") == v, 'prova dalle impostazioni: %s (%s ms)' % (v, dv))
    # il modo di entrare nella home si sceglie a parte e resta salvato
    for x in ('porta', 'onda', 'giro', 'colonne', 'taglio', 'polvere', 'caso', 'candela'):
        p3.evaluate("openSettings('intro')"); p3.select_option('#introV', 'rapida'); p3.select_option('#introX', x); p3.click('[data-intro-try]'); parte(p3); dv = durata(p3)
        chk(p3.evaluate(SANO) == [True] * 4 and p3.evaluate("[localStorage.ar_introv,localStorage.ar_introx]") == ['rapida', x] and 400 < dv < 6000, 'ingresso %s (%s ms)' % (x, dv))
    p3.evaluate("localStorage.setItem('ar_introx','<img>')"); chk(p3.evaluate("introX()") == 'candela', 'ingresso rovinato: torna Dentro la candela')
    chk(p3.evaluate("localStorage.removeItem('ar_introxf'),localStorage.setItem('ar_introx','caso'),new Set(Array.from({length:7},()=>introXVera())).size") == 7, 'ingresso a sorpresa: li mostra tutti'); p3.evaluate("localStorage.removeItem('ar_introx')")
    # durante l'ingresso l'app vera è dentro la candela e la barra in basso resta al suo posto
    p3.evaluate("()=>{window.R=[];introProva('rapida');const f=()=>{const n=document.querySelector('.tabbar').getBoundingClientRect(),t=document.querySelector('.top').style.transform;if(t)R.push([+t.match(/scale\\(([\\d.]+)/)[1],n.bottom,n.width]);if(document.getElementById('intro'))requestAnimationFrame(f)};f()}"); durata(p3); r = p3.evaluate("R")
    chk(len(r) > 8 and r[0][0] < .4 and r[-1][0] > .97 and abs(r[-1][1] - 705) < 12 and all(a[0] <= z[0] + 1e-6 for a, z in zip(r, r[1:])), 'la home cresce dalla candela allo schermo intero (%s … %s)' % (r[:1], r[-1:]))
    # bordi sopra e sotto dello stesso nero delle barre del telefono, per tutta la durata di ogni animazione
    ds = p3.evaluate("""async()=>{const R={};for(const v of IntroTR.nomi){const e=document.createElement('div');document.body.appendChild(e);const I=IntroTR.play(e,v,'candela',()=>{},()=>{}),cv=e.querySelector('canvas'),c=cv.getContext('2d');let m=0,n=0;I.go();const t=performance.now();while(performance.now()-t<2600){for(const y of [0,cv.height-1]){const d=c.getImageData(0,y,cv.width,1).data;for(let i=0;i<d.length;i+=16)m=Math.max(m,Math.abs(d[i]-11),Math.abs(d[i+1]-11),Math.abs(d[i+2]-13))}n++;await new Promise(r=>requestAnimationFrame(r))}I.stop();e.remove();R[v]=[m,n]}return R}""")
    chk(len(ds) == 14 and all(m <= 1 and n > 5 for m, n in ds.values()), 'nessuna fascia sopra o sotto in tutte le animazioni %s' % {k: v for k, v in ds.items() if v[0] > 1})
    chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
