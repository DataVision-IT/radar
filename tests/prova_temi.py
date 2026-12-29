#!/usr/bin/env python3
"""Da tenere d'occhio: termometro, temi, notizie e voci, avviso una volta sola."""
import functools, http.server, json, math, os, random, sys, threading
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); bad = 0; F = sys.argv[1] if len(sys.argv) > 1 else ''
import temi as T
def chk(c, m):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + m)
N = datetime.now(timezone.utc)
def rss(L): return ('<rss><channel>' + ''.join(f'<item><title>{h} - {s}</title><link>{u}</link><source url="x">{s}</source><pubDate>{format_datetime(N - timedelta(hours=o))}</pubDate></item>' for h, s, o, u in L) + '</channel></rss>').encode()
U = 'https://news.google.com/x'
R = rss([('Nvidia crolla in borsa dopo i conti deludenti', 'Milano Finanza', 3, U), ('Nvidia crolla in borsa dopo conti deludenti, timori', 'ANSA', 2, U), ('Nvidia, indiscrezioni su una possibile indagine: titolo in calo', 'Reuters', 5, U), ('Broadcom potrebbe perdere una commessa per i chip, titolo giù', 'Investing.com', 6, U), ('Secondo fonti, AMD valuta una acquisizione nei chip', 'Bloomberg', 7, U),
         ('Chip per cani: ecco come registrarlo in Comune', 'Il Paese', 1, U), ('Nvidia: cos’è e come funziona il titolo in borsa', 'Investing.com', 1, U), ('Broadcom vola in borsa con i chip per i data center', 'Teleborsa', 90, U), ('Semiconduttori, il titolo Stm sale del 4% a Milano', 'Teleborsa', 4, 'javascript:alert(1)'), ('Semiconduttori, azioni europee in ripresa a metà seduta', 'Teleborsa', 4, U)])
L = T.titoli(R, T.TEMI[0][2], N); H = ' | '.join(a['h'] for a in L)
chk(len(L) == 4 and H.count('Nvidia crolla') == 1 and 'cani' not in H and 'funziona' not in H and 'data center' not in H and 'Stm' not in H, f'solo notizie del tema, recenti, senza doppioni né guide ({len(L)})'); chk(sum(a.get('v', 0) for a in L) == 2 and not [a for a in L if 'ripresa' in a['h']][0].get('v'), 'le voci sono segnate, al massimo due')
chk(all(T.voce(h) for h in ('Indiscrezioni: Eni valuta la vendita', 'Rumors su Nvidia', 'Secondo fonti la Fed è divisa', 'Trump starebbe per firmare')) and not any(T.voce(h) for h in ('La Fed alza i tassi di un quarto di punto', 'Nvidia chiude a −14%', 'Le fonderie di Stm a pieno ritmo')), 'voci e fatti distinti'); chk(T.titoli(b'<!DOCTYPE x><rss/>', 'x', N) == [], 'fonte sospetta: ignorata')
rn = random.Random(3); C = [100.]
for _ in range(280): C.append(C[-1] * math.exp(rn.gauss(0, .01)))
giu = C[:-5] + [C[-6] * (1 - .02 * k) for k in range(1, 6)]; fe = C[:-5] + [C[-6]] * 5; chk(T.mossa(giu, -1)['st'] == 2 and T.mossa(giu, 1)['st'] == -1 and T.mossa(fe, -1)['st'] == 0 and T.mossa(C[:50], -1) is None, 'forte, buono, tranquillo; poca storia: niente')
P = {x[3]: ([str(i) for i in range(len(giu))], giu if x[3] == 'SMH' else fe) for x in T.TEMI}; J = T.aggiorna(None, {'p': 27, 'pc': 24, 'at': N.isoformat()}, N, lambda q: R, lambda: P, 0); chk([r['st'] for r in J['t']] == [2, 0, 0, 0, 0] and len(J['t']) == 5, 'cinque temi')
class E429(Exception): code = 429
giri = []
def rotta(q): giri.append(q); raise E429()
Z = T.aggiorna(J, None, N, rotta, lambda: {}, 0); chk(len(giri) == 1 and Z['t'][0]['n'] and 'st' not in Z['t'][0] and Z['vix'] == J['vix'], 'fonte che rifiuta: ci si ferma subito e restano le ultime lette')
quali = []
def tre(q):
    quali.append(q)
    if len(quali) > 3: raise E429()
    return R
Y = T.aggiorna(None, None, N, tre, lambda: {}, 0); primi = quali[:]; quali.clear(); Y = T.aggiorna(Y, None, N + timedelta(hours=2), tre, lambda: {}, 0); chk(quali[:2] == [T.TEMI[3][1], T.TEMI[4][1]] and primi[0] == T.TEMI[0][1] and [r['id'] for r in Y['t']] == [x[0] for x in T.TEMI], 'se la fonte si ferma a metà, al giro dopo comincia da chi è rimasto indietro')
S = {}; A = [bool(T.avviso({'p': p}, S)) for p in (15, 24, 26, 30, 24, 26, 19, 27)]; chk(A == [False, False, True, False, False, False, False, True], 'avviso una volta sola, poi di nuovo solo dopo la calma'); chk('Non vuol dire vendere' in T.avviso({'p': 40}, {}), 'e non spaventa')
sc = open(os.path.join(ROOT, 'scanner', 'scan.py'), encoding='utf-8').read(); chk('temi.json' in open(os.path.join(ROOT, '.github/workflows/scan.yml')).read() and sc.index('temi.aggiorna(') < sc.index('series = download_all('), 'si conserva fra le scansioni')
import scan
scan.mercati.vivi = lambda k: {}; scan.mercati.vivo = lambda s: {'p': 31, 'pc': 24, 'at': 'x'}; scan.each_room = lambda f: [f()]; M = []; scan.telegram = M.append; scan.notifica = lambda *a: None; put = []; scan.cloud_put = lambda *a: put.append(a); scan.MERV.update(k={}, kat=9e12)
for st in (None, {'sent': {'a': 1}}): scan.cloud_get = lambda c, d, st=st: st; scan.MERV['at'] = 0; scan.mercati_vivi(0)
chk(len(M) == 1 and [p for p in put if p[0] == 'alerts'][0][2] == {'sent': {'a': 1}, 'vix': 'alto'}, 'archivio non letto: silenzio; letto: un avviso, senza perdere gli altri già mandati')
ev = json.load(open(os.path.join(ROOT, 'scanner', 'events.json'), encoding='utf-8'))['events']; chk([e['d'] for e in ev] == sorted(e['d'] for e in ev) and sum(e['k'] == 'Lavoro USA' for e in ev) == 12 and ev[0]['d'] >= '2026-12-17', 'calendario in ordine, con i dati sul lavoro')
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if 'temi.json' in self.path: b = json.dumps(J).encode(); self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        else: super().do_GET()
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2, timezone_id='Europe/Rome'); er = []; pg.on('pageerror', lambda e: er.append(str(e))); pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html?nointro'); pg.wait_for_timeout(1500); e = pg.evaluate
    e("document.querySelector('[data-ack]')&&document.querySelector('[data-ack]').click()"); e("radView('merc')"); t = pg.inner_text('#temCard'); chk('MERCATO AGITATO' in t and 'Si muove forte: intelligenza artificiale' in t and not e("document.querySelector('#temCard details').open"), 'chiusa dice già l\'essenziale'); pg.click('#temCard summary'); e("state.watch=[{t:'NVDA'}];renderTemi()"); pg.click('[data-tem="ai"]'); t = pg.inner_text('#temCard')
    chk('27 volte su 100' in t and 'Non vuol dire vendere' in t and 'NON CONFERMATA' in t and 'NVDA' in t and '20 novembre' in t, 'termometro, voci segnate, titoli tuoi toccati')
    if F: e("$('temCard').scrollIntoView()"); pg.wait_for_timeout(150); pg.screenshot(path=F + '/t1.png')
    e("state.temi.vix={p:15,pc:16,at:new Date(Date.now()-36e5).toISOString()};renderTemi()"); chk('MERCATO CALMO' in pg.inner_text('#temCard') and '4 volte su 100' in pg.inner_text('#temCard'), 'calmo'); e("state.merV={updated:'q',q:{'^VIX':{p:19,pc:15,at:new Date().toISOString()}}};renderTemi()"); chk('MERCATO NERVOSO' in pg.inner_text('#temCard'), 'vince la lettura più recente')
    chk(e("[...document.querySelectorAll('#temCard [data-tem]')].every(x=>x.offsetHeight>=44)&&document.documentElement.scrollWidth<=360"), 'sta nello schermo')
    chk(e("[10,14,18,21.5,25,40,90].map(p=>Math.round(temPos(p)))") == [0, 17, 33, 50, 67, 100, 100], 'il pallino sta sopra la sua scritta'); e("state.merV=null;state.temi={vix:{p:'<b>',at:'x'},t:[{id:'ai',r5:'<b>',st:'<b>',n:[{h:'<img src=x onerror=window.__p=1>',u:'https://a.b/\"><img src=x onerror=window.__p=2>',s:'<i>',at:new Date().toISOString()},null,{h:5}]},{id:'constructor'},{id:'<x>'},null]};renderTemi()"); pg.wait_for_timeout(150); chk(not e("window.__p||document.querySelector('#temCard img')") and e("document.querySelectorAll('#temCard [data-tem]').length") == 1, 'dati rovinati: niente codice'); e("state.temi=null;renderTemi()"); chk(pg.inner_text('#temCard') == '' and not er, 'senza dati non compare, nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if not bad else f'{bad} ERRORI'); sys.exit(bool(bad))
