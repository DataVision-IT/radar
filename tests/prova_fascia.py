#!/usr/bin/env python3
"""Fin dove può arrivare: la formula, la pagella che non bara, e la scheda nell'app."""
import functools, http.server, json, math, os, random, re, sys, threading
from datetime import date, timedelta
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); bad = 0; F = sys.argv[1] if len(sys.argv) > 1 else ''
import fascia as G
def chk(c, m):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + m)
R = random.Random(5)
def camm(v, n=400): 
    c = [100.]
    for _ in range(n): c.append(c[-1] * math.exp(R.gauss(0, v)))
    return c
chk(all(abs(sum(G.oscillazione(camm(v)) for _ in range(40)) / 40 / v - 1) < .06 for v in (.005, .015, .04)), "l'oscillazione misurata è quella vera")
c = camm(.01); d = c[:]; d[-30:] = [x * 1.4 for x in d[-30:]]; chk(G.oscillazione(d) < 1.6 * G.oscillazione(c), 'un salto solo (conti) non fa esplodere la fascia'); chk(G.oscillazione([x * 7 for x in c]) == G.oscillazione(c) or abs(G.oscillazione([x * 7 for x in c]) / G.oscillazione(c) - 1) < 1e-9, 'non dipende dal prezzo')
chk(G.oscillazione(c[:150]) is None and G.oscillazione([5.] * 260) is None and G.oscillazione([0.] + c) is not None and G.oscillazione(c[:200] + [0.]) is None, 'poca storia, prezzo fermo o zero: niente')
chk(all(q == sorted(q) and q[0] < -1 < 0 < 1 < q[4] for h in G.H for q in G.TAB[h]) and all(len(G.TAB[h]) == len(G.BIN) + 1 for h in G.H), 'gradini in ordine')
# pagella: prezzi finti, un giorno alla volta
GG = [d for d in (date(2025, 1, 1) + timedelta(k) for k in range(500)) if d.weekday() < 5]; S = {f'T{i}': camm(.015, len(GG) - 1) for i in range(60)}; doc = {}
for n in range(260, 330): doc = json.loads(json.dumps(G.aggiorna(doc, list(S) + ['BTC-USD'], lambda t: {'c': S[t][:n], 'd': [x.isoformat() for x in GG[:n]]} if t in S else None, lambda t, d: True, GG[n - 1])))
P = G.pagella(doc, 'x'); a = P['5']; att = sum(1 for n in range(260, 330) for _ in S if n + 5 < 330)
chk(a['n'] == att and P['21']['n'] == 60 * (70 - 21) and a['g'] == 65 and P['persi'] == 0, f"ogni previsione misurata una volta sola ({a['n']}, {P['21']['n']})")
man = 0
for n in range(260, 325):
    for t in S: v = max(1, round(G.oscillazione(S[t][:n]) * 1e5)) / 1e5; f = G.fascia(S[t][n - 1], v, 5); man += f[0] <= S[t][n + 4] <= f[4]
chk(a['a'] == man and 82 < 100 * a['a'] / a['n'] < 97, f"conto rifatto a mano: {man} riuscite su {a['n']}")
prima = json.dumps(doc['log']['21']); S2 = {t: [x * 2 for x in c] for t, c in S.items()}; G.aggiorna(doc, list(S), lambda t: {'c': S2[t][:329], 'd': [x.isoformat() for x in GG[:329]]}, lambda t, d: True, GG[328]); chk(json.dumps(doc['log']['21']) == prima, 'una previsione scritta non si cambia più')
e = G.aggiorna({}, ['T0'], lambda t: {'c': S[t][:300], 'd': [x.isoformat() for x in GG[:300]]}, lambda t, d: False, GG[299]); chk(list(e['log']['5']) == [GG[298].isoformat()], 'seduta in corso: non conta')
e = G.aggiorna({'v': 1, 'dal': '', 'log': {'5': {'2025-01-10': {'SPARITO': 900}}, '21': {}}, 'tot': {}, 'persi': 0}, [], lambda t: None, lambda t, d: True, date(2026, 1, 1)); chk(e['persi'] == 1 and not e['log']['5'], 'titolo sparito: contato fra i persi, non dimenticato')
chk(G.aggiorna('rotto', [], lambda t: None, lambda t, d: True, date(2026, 1, 1))['v'] == G.VERSIONE, 'archivio rovinato: si riparte')
s = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read(); m = re.search(r'FA_TAB=\{5:(\[\[.*?\]\]),21:(\[\[.*?\]\])\},FA_BIN=\[([^\]]+)\]', s); chk(bool(m) and json.loads(m[1]) == G.TAB[5] and json.loads(m[2]) == G.TAB[21] and [float(x) for x in m[3].split(',')] == list(G.BIN), 'stessa tabella nel programma e nell\'app')
chk('previsioni.json pagella.json' in open(os.path.join(ROOT, '.github/workflows/scan.yml')).read(), 'il registro passa da una scansione alla successiva')
PG = {'updated': 'x', 'dal': '2026-12-29', 'persi': 0, '5': {'n': 3000, 'a': 2700, 'm': 1500, 's': 150, 'g': 5, 'att': 0}, '21': {'n': 0, 'a': 0, 'm': 0, 's': 0, 'g': 0, 'att': 9}}
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if 'pagella.json' in self.path: b = json.dumps(PG).encode(); self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        else: super().do_GET()
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start(); U = f'http://127.0.0.1:{srv.server_port}/index.html?nointro'
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2, timezone_id='Europe/Rome'); er = []; pg.on('pageerror', lambda e: er.append(str(e))); pg.goto(U); pg.wait_for_timeout(1300); ev = pg.evaluate
    ev("openSheet('NVDA')"); chk(not ev("!!$('faBox')"), 'senza il dato non si inventa niente'); ev("closeSheet()")
    px = ev("(()=>{const x=state.items.find(i=>i.t==='NVDA');x.vg=.034;x.x={...x.x,er:''};openSheet('NVDA');return pxNow(x).p})()"); pg.wait_for_timeout(400); f = G.fascia(px, .034, 21); t = ev("$('faBox').innerText"); it = lambda v, k=2: f'{v:,.{k}f}'.replace(',', '_').replace('.', ',').replace('_', '.')
    chk(it(f[0]) in ev("$('faSvg').textContent") and it(f[4]) in ev("$('faSvg').textContent"), f'fascia del mese come nel programma ({it(f[0])} – {it(f[4])})'); chk(f'fra {round(500 * f[0] / px)} € e {round(500 * f[4] / px)} €' in t and 'non se salirà' in t, 'in euro su 500')
    pg.fill('#faE', '200'); t = ev("$('faTx').innerText"); chk(f'fra {round(200 * f[0] / px)} € e {round(200 * f[4] / px)} €' in t, 'cambia con la cifra scritta'); pg.click('[data-fah="5"]'); g = G.fascia(px, .034, 5); t = ev("$('faBox').innerText"); chk(f'fra {round(200 * g[0] / px)} € e {round(200 * g[4] / px)} €' in t and ev("$('faE').value") == '200' and g[4] < f[4], 'una settimana: più stretta, cifra ricordata')
    ev("document.querySelector('#faBox details').open=true"); t = ev("$('faPg').innerText"); chk('89,5' in t and '88,6' in t and '3.000 previsioni' in t and t.count('in attesa') == 1 and '29/12' in t and 'Covid' in t, 'la pagella: passato, dal vivo e dove sbaglia')
    if F: pg.click('[data-fah="21"]'); ev("$('faBox').scrollIntoView()"); pg.wait_for_timeout(200); pg.screenshot(path=F + '/fa1.png'); ev("document.querySelector('#faBox details').open=true;$('faPg').scrollIntoView()"); pg.wait_for_timeout(200); pg.screenshot(path=F + '/fa2.png')
    ev("closeSheet()"); ev("(()=>{const x=state.items.find(i=>i.t==='NVDA'),d=new Date(Date.now()+3*864e5).toISOString().slice(0,10);x.x={...x.x,er:d};openSheet('NVDA')})()"); chk('Presenta i conti fra' in ev("$('faBox').innerText"), 'conti vicini: avvisa'); chk(ev("document.querySelector('#sheet > div').scrollWidth<=360&&[...document.querySelectorAll('#faBox button')].every(b=>b.offsetHeight>=36)"), 'sta nello schermo')
    for v in ('null', '-1', '9', '"<img>"', '0'): ev(f"(()=>{{const x=state.items.find(i=>i.t==='NVDA');x.vg={v};openSheet('NVDA')}})()"); chk(not ev("!!$('faBox')"), f'valore rovinato {v}: niente scheda')
    ev("(()=>{const x=state.items.find(i=>i.t==='NVDA');x.vg=.0002;openSheet('NVDA')})()"); chk('Si muove pochissimo' in ev("$('faBox').innerText"), 'fondo quasi fermo: solo una riga'); chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if not bad else f'{bad} ERRORI'); sys.exit(bool(bad))
