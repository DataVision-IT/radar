#!/usr/bin/env python3
"""Mercati (indici, materie prime, valute, cripto) e conto di pratica con soldi finti."""
import functools, http.server, json, os, sys, threading
from datetime import date, datetime, timedelta, timezone
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); bad = 0; F = sys.argv[1] if len(sys.argv) > 1 else ''
import mercati as M
def chk(c, m):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + m)
D = [(date.today() - timedelta(299 - i)).isoformat() for i in range(300)]; C = [100 * (1 + .002 * (i % 5)) for i in range(300)]
r = M.riga('^X', 'ind', 'X', 'u', '', D, C); chk(r['ch'] == round((C[-1] / C[-2] - 1) * 100, 2) and len(r['s']) == 60 and r['hi'] == 100.8 and 'y1' in r and 'rol' not in r, 'variazione, minimo e massimo')
serie = C[:-1] + [97.]; vero = (D[-40:], [98.] * 38 + [97.29, 97.]); g = M.riga('BZ=F', 'mat', 'Petrolio', 'u', '', D, serie, vero); chk(g['ch'] == round((97 / 97.29 - 1) * 100, 2) and g['m1'] == -1.0 and 'rol' not in g and M.riga('^X', 'ind', 'X', 'u', '', D, serie)['ch'] < -3, 'petrolio: si confronta lo stesso contratto, non due scadenze diverse')
for k, t in (('niente contratto', None), ('contratto fermo a prezzi lontani', (D[:-1], [150.] * 299)), ('contratto con un altro prezzo', (D, C[:-1] + [80.])), ('contratto rotto', ([D[-1]], [float('nan')]))): z = M.riga('NG=F', 'mat', 'Gas', 'u', '', D, serie, t); chk(z['ch'] is None and z['m1'] is None and z['rol'] == 1, k + ': nessuna variazione inventata')
n = M.riga('GC=F', 'mat', 'Oro', 'u', '', D, serie, (D[-40:-1], [98.] * 39)); chk(n['ch'] == round((97 / 98 - 1) * 100, 2) and 'rol' not in n, 'di notte, a seduta appena aperta: si confronta con la chiusura dello stesso contratto')
chk(M.riga('HG=F', 'mat', 'Rame', 'u', '', D, C, (D, C[:-2] + [101.4, 100.8]))['ch'] < 0, 'rame: conta il segno del contratto vero'); chk(M.riga('^X', 'ind', 'X', 'u', '', D, C[:-1] + [80.])['ch'] < -19, 'un indice che crolla davvero resta un crollo')
chk(M.riga('^X', 'ind', 'X', 'u', '', D[:20], C[:20]) is None and M.aggiorna({'l': 1}, lambda: {}) == {'l': 1}, 'dati mancanti: restano quelli di prima')
def rotto(): raise RuntimeError('x')
chk(M.aggiorna({'l': 2}, rotto) == {'l': 2}, 'fonte rotta: restano quelli di prima'); MC = M.aggiorna(None, lambda: {x[0]: (D, [v * (k + 1) for v in C], (D, [v * (k + 1) for v in C])) for k, x in enumerate(M.LISTA)}); chk(len(MC['l']) == 15 and len(json.dumps(MC)) < 16000, f"tutti e quindici, {len(json.dumps(MC)) // 1000} KB")
Z = M.aggiorna({'k': {'GC=F': 'GCG27.CMX'}}, lambda: {x[0]: (D, C, (D, C), 'BZH27.NYM') if x[0] == 'BZ=F' else (D, C) for x in M.LISTA}); chk(Z['k'] == {'GC=F': 'GCG27.CMX', 'BZ=F': 'BZH27.NYM'} and not M.CONTRATTO.fullmatch('^X') and not M.CONTRATTO.fullmatch(''), 'il contratto in uso si ricorda')
sc = open(os.path.join(ROOT, 'scanner', 'scan.py'), encoding='utf-8').read(); chk(sc.index('mercati.aggiorna(') < sc.index('aziendemod.prepara(') < sc.index('series = download_all('), 'i mercati si leggono per primi, quando la fonte risponde ancora')
MC['l'][9].update(ch=None, rol=1); chk('mercati.json' in open(os.path.join(ROOT, '.github/workflows/scan.yml')).read(), 'si conserva tra una scansione e l\'altra')
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if 'mercati.json' in self.path: b = json.dumps(MC).encode(); self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        else: super().do_GET()
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start(); U = f'http://127.0.0.1:{srv.server_port}/index.html?nointro'
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2, timezone_id='Europe/Rome'); er = []; pg.on('pageerror', lambda e: er.append(str(e))); pg.goto(U); pg.wait_for_timeout(1500); ev = pg.evaluate
    t = pg.inner_text('#merCard'); chk('Mercati' in t and 'S&P 500' in t and 'FTSE MIB' in t and 'Oro' in t and 'Petrolio' in t and not ev("document.querySelector('#merCard details').open"), 'chiusa, con i quattro più guardati'); pg.click('#merCard summary'); chk(ev("document.querySelectorAll('#merCard [data-mer]').length") == 6, 'indici')
    pg.click('[data-mer="S&P 500"]'); t = pg.inner_text('#merCard'); chk('In un mese' in t and 'minimo e massimo di un anno' in t and ev("document.querySelector('#merCard details').open"), 'un tocco apre i dettagli senza chiudere la scheda')
    if F: pg.locator('#merCard').scroll_into_view_if_needed(); ev("$('merCard').scrollIntoView()"); pg.screenshot(path=F + '/m1.png')
    pg.click('[data-merg="mat"]'); pg.click('[data-mer="Gas naturale USA"]'); t = pg.inner_text('#merCard'); chk('lo stesso contratto' in t and ev("document.querySelectorAll('#merCard [data-mer]').length") == 5, 'gas: spiega perché manca la variazione'); pg.click('[data-merg="val"]'); chk(ev("document.querySelectorAll('#merCard [data-mer]').length") == 4, 'valute')
    chk(ev("[...document.querySelectorAll('#merCard [data-mer]')].every(e=>e.offsetHeight>=44)&&document.documentElement.scrollWidth<=360"), 'sta nello schermo')
    ev("state.mer={updated:'x',l:[{n:'<img src=x onerror=window.__p=1>',g:'ind',p:1,s:Array(20).fill(1),d:'2026-01-01'},{n:'Z',g:'<b>',p:1,s:[1]},null,7]};MER.g='ind';renderMer()"); chk(not ev("window.__p||document.querySelector('#merCard img')"), 'dati rovinati: niente codice, niente blocco'); ev("state.mer={l:'x'};renderMer()")
    # conto di pratica
    ev("goTab('diary');diaryView('paper');state.plan.paper=[];state.plan.paperCh=[];delete state.plan.praC;renderPaper()"); t = pg.inner_text('#praBox'); chk('10.000,00' in t and 'SOLDI FINTI' in t, 'si parte con 10.000 € finti')
    px = ev("(()=>{addPaper('NVDA',4000,0);return pxNow(paperItem('NVDA')).p})()"); chk('6.000,00' in pg.inner_text('#praLib'), 'compro 4.000: restano 6.000'); m = ev("addPaper('NVDA',6500,0)"); chk('finiti' in m and '6.000,00' in m and ev('paperList().length') == 1, 'più di quello che ho: non si può')
    ev(f"state.plan.paper[0].price={px}/1.1;renderPaper()"); V = "document.querySelector('[data-pra-vendi]')"
    if F: pg.wait_for_timeout(300); pg.screenshot(path=F + '/m2.png')
    ev(V + '.click()'); chk('Confermi' in ev(V + '.textContent') and ev('paperList().length') == 1, 'chiede conferma'); chk(not ev("$('sheet').classList.contains('on')"), 'il pulsante non apre la scheda'); ev(V + '.click()')
    cs = ev("ordCost(4000,'us')+ordCost(4400,'us')"); net = (400 - round(cs, 2)) * .74; lib = ev('pratica().lib'); chk(ev('paperList().length') == 0 and abs(lib - 10000 - net) < .02, f'venduta a +10%: 400 meno costi {cs:.2f} e 26% di tasse = {net:.2f}'); t = ev("$('vendBox').textContent"); chk('1 in guadagno' in t and 'NVDA' in t, 'resta fra le vendute')
    ev("addPaper('NVDA',1000,0);state.plan.paper[0].price*=1.25;renderPaper()"); ev("vendi(state.plan.paper[0].id)"); chk(ev("vendNet(vendList()[0]).tx") == 0 and '1 in perdita' in ev("$('vendBox').textContent"), 'in perdita: niente tasse')
    pg.click('#praBox summary'); pg.fill('#praC', '500'); pg.press('#praC', 'Tab'); chk(ev('pratica().c') == 500, 'cifra di partenza a scelta')
    if F: ev("$('vendBox').open=true"); pg.wait_for_timeout(200); pg.screenshot(path=F + '/m3.png')
    ev("state.plan.paperCh=[{id:'<img src=x onerror=window.__p=2>',t:'<img src=x onerror=window.__p=2>',amt:1,p0:1,p1:2,d0:'<i>',d1:{}},null,5,{id:1,t:'A',amt:-1}];state.plan.praC='<b>';renderPaper()"); chk(not ev('window.__p') and ev('vendList().length') == 1, 'dati rovinati ripuliti'); ev("state.plan.paperCh='x';state.plan.paper=[{id:'q',t:'NVDA',price:1,amt:25000,date:'2026-01-01'}];state.plan.praC=null;renderPaper()"); chk(ev('pratica().c') == 25000 and ev('pratica().lib') >= 0, 'chi aveva già più di 10.000 non finisce sotto zero')
    chk(ev("document.documentElement.scrollWidth<=360") and not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if not bad else f'{bad} ERRORI'); sys.exit(bool(bad))
