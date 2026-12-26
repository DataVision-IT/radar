"""Scheda «Anno per anno»: rendimenti annuali, media composta, prezzo medio."""
import sys, os, threading, http.server, functools
from datetime import date, datetime, timedelta, timezone
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); ok = True
import anni as A
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
def serie(a, z, f): 
    d = a; R = []
    while d <= z:
        if d.weekday() < 5: v = f(d); R.append((d, v, v))
        d += timedelta(days=1)
    return R
T = date(2026, 12, 24); L = {2020: 100, 2021: 110, 2022: 88, 2023: 100, 2024: 120, 2025: 126, 2026: 138.6}
R = serie(date(2020, 12, 8), date(2026, 12, 23), lambda d: L[d.year]); r = A.calcola(R, T)
chk([x[0] for x in r['y']] == [2021, 2022, 2023, 2024, 2025, 2026] and [round(x[1], 1) for x in r['y']] == [10, -20, 13.6, 20, 5, 10], 'rendimenti anno su anno %s' % [x[:2] for x in r['y']])
chk(r['y'][0][2] == 110 and abs(r['m12'] - 138.6) < .3, 'prezzo medio dell\'anno e dei 12 mesi (%s)' % r['m12'])
B = list(R); B[300] = (B[300][0], 9000.0, 9000.0); chk(A.calcola(B, T) == r, 'prezzo impossibile di un giorno: ignorato')
S = [(d, c, c * (.9 if d.year < 2024 else 1)) for d, c, _ in R]; chk(round(A.calcola(S, T)['y'][3][1], 1) == 33.3 and A.calcola(S, T)['y'][3][2] == 120, 'dividendi: nel rendimento sì, nel prezzo medio no')
chk(A.calcola(serie(date(2026, 9, 1), date(2026, 12, 23), lambda d: 10), T) == {} and A.calcola([], T) == {} and A.calcola(R[:-60], T) == {}, 'quotato da poco, vuoto o fermo da mesi: niente')
chk([x[0] for x in A.calcola([x for x in R if not (x[0].year == 2022 and x[0].month > 6)], T)['y']] == [2021, 2024, 2025, 2026], 'anni con buchi: saltati')
n0 = datetime(2026, 12, 24, 14, tzinfo=timezone.utc); V = []; f = lambda t: V.append(t) or {'y': []}
d, k = A.update(None, ['A', 'B', 'A'], n0, f); chk(V == ['VNGA60.MI', 'A', 'B'] and k == 3, 'senza doppioni')
def g(t):
    if t in ('X', 'Y', 'Z'): raise A.Vuoto(t)
    return {'y': []}
e, q = A.update(None, ['X', 'A', 'B'], n0, g); chk(q == 3 and set(e['t']) == {'VNGA60.MI', 'X', 'A', 'B'} and 'y' not in e['t']['X'], 'un titolo senza dati non ferma gli altri')
e, q = A.update(e, ['X', 'A', 'B'], n0 + timedelta(hours=1), g); chk(q == 0, 'il titolo senza dati si riprova il giorno dopo')
v0 = A.SEMPRE; A.SEMPRE = []; e, q = A.update({'t': {'X': {'y': [[2025, 5, 10]], 'r': '2026-12-01T00:00:00+00:00'}}}, ['X', 'Y', 'Z', 'A'], n0, g); chk(q == 0 and e['t']['X']['y'] and A.FERMO['fino'] > n0.timestamp(), 'tre risposte vuote di fila: è la fonte, ci si ferma e si tengono i dati'); A.SEMPRE = v0; A.FERMO['fino'] = 0.0
d, k = A.update(d, ['A'], n0 + timedelta(hours=3), f); chk(k == 0 and 'B' not in d['t'] and 'A' in d['t'], 'una lettura al giorno')
def ko(t): raise RuntimeError('401')
A.update(d, ['A'], n0 + timedelta(days=2), ko); V.clear(); x, _ = A.update(d, ['A'], n0 + timedelta(days=2, minutes=5), f); chk(not V and 'A' in x['t'], 'fonte ferma: pausa, e restano i dati vecchi')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8943), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 705}, device_scale_factor=1.5); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto('http://127.0.0.1:8943/index.html?nointro'); pg.wait_for_timeout(1500); ev = pg.evaluate
    ev("()=>{const c=new Date().getFullYear(),i=state.items.find(i=>i.t==='VNGA60.MI')||state.items.find(i=>i.s==='ETF'),q=pxNow(i).p;window.K=i.t;state.yr={updated:'x',t:{[i.t]:{p:q/1.01,d:'x',m12:q*.96,y:[[c-5,14.14,q*.75],[c-4,-14.48,q*.72],[c-3,12.63,q*.7],[c-2,14.69,q*.8],[c-1,6.72,q*.88],[c,8.6,q*.95]]},NVDA:{y:[['<img src=x>',1,1],[c-1,'x',2],[c,3,-1]],m12:'<b>',p:0}}};openSheet(i.t)}")
    t = ev("$('yrBox').innerText"); chk('+6,1%' in t and '4 anni in guadagno su 5' in t and '−14,5%' in t, 'media composta, anni in guadagno, peggiore'); chk('+9,7%' in t, "l'anno in corso segue il prezzo di adesso"); chk('4,2% sopra' in t, 'prezzo medio 12 mesi')
    chk(ev("(()=>{const b=$('yrBox').getBoundingClientRect();return[...$('yrBox').querySelectorAll('*')].every(e=>{const r=e.getBoundingClientRect();return r.right<=b.right+.5&&r.left>=b.left-.5})})()"), 'niente esce dalla scheda su 360 px')
    if len(sys.argv) > 1: pg.locator('#yrBox').screenshot(path=sys.argv[1])
    ev("closeSheet();openSheet('NVDA')"); t = ev("$('yrBox')?$('yrBox').innerHTML:''"); chk('<img' not in t and 'NaN' not in t and 'undefined' not in t and 'In media' not in t, 'dati rovinati: ignorati')
    ev("()=>{closeSheet();const c=new Date().getFullYear();state.yr.t.NVDA={p:1,y:[[c-2,5,3],[c-1,7,3]]};openSheet('NVDA')}"); t = ev("$('yrBox').innerText"); chk('Troppo pochi anni' in t and 'cambio' in t, 'due anni soli: nessuna media; titolo in dollari: lo dice')
    ev("closeSheet();state.yr=null;openSheet('AMD')"); chk(ev("$('shYr').textContent") == '', 'senza dati e senza cloud: niente scheda vuota'); chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
