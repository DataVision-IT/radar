#!/usr/bin/env python3
"""Studia l'ETF: composizione, doppioni, momento peggiore, chi l'ha tenuto cinque anni."""
import functools, http.server, os, sys, threading
from datetime import date, datetime, timedelta, timezone
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); bad = 0
import anni, dentro as D
def chk(c, m):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + m)
c = D.composizione([('AAPL', 'Apple Inc', .0509), ('MSFT', 'Microsoft Corp', .036), ('X', '<b>Strano</b>', float('nan'))], {'technology': .6, 'energy': .39, 'boh': .01}, {'stockPosition': .9994, 'bondPosition': 0, 'cashPosition': .0006})
chk(c['h'] == [['AAPL', 'Apple', 5.09], ['MSFT', 'Microsoft', 3.6]] and c['s'][0] == ['Tecnologia', 60.0] and c['a'] == [99.94, 0, .06], 'percentuali, nomi e settori; i valori rotti si saltano')
chk(D.composizione([('A', 'A', .9), ('B', 'B', .8)], {}, {'otherPosition': 1}) == {}, 'somme impossibili scartate'); chk('<' not in D.nome('<img src=x>'), 'niente codice nei nomi')
# storia costruita a mano: 100 -> 200 -> 130 (-35%) -> 260
oggi = date(2026, 12, 23); G = [d for d in (date(2016, 1, 4) + timedelta(i) for i in range(4100)) if d.weekday() < 5 and d <= oggi]
def px(d):
    k = lambda a, b, u, v: u + (v - u) * (d - a).days / (b - a).days; a, b, c_, e = date(2016, 1, 4), date(2020, 2, 19), date(2020, 3, 23), date(2026, 12, 23)
    return k(a, b, 100, 200) if d <= b else k(b, c_, 200, 130) if d <= c_ else k(c_, e, 130, 260)
S = D.storia([(d, px(d), px(d)) for d in G], oggi); chk(S['g'][:3] == [-35.0, '2020-02-19', '2020-03-23'] and S['g'][3][:4] == '2023' and px(date.fromisoformat(S['g'][3])) >= 200, 'calo più forte, fondo e giorno del recupero %s' % S['g'])
W = [((px(d.replace(year=d.year + 5)) / px(d)) ** .2 - 1) * 100 for d in G if d.replace(year=d.year + 5, day=min(d.day, 28)) <= oggi and not (d.month == 2 and d.day == 29) and d.replace(year=d.year + 5) <= oggi]
chk(abs(S['c'][1] - min(W)) < .15 and abs(S['c'][3] - max(W)) < .15 and abs(S['c'][0] - sum(w > 0 for w in W) / len(W) * 100) < .5, 'cinque anni: peggiore, migliore e quante volte in guadagno %s' % S['c'])
chk(D.storia([(d, 100 + i * .01, 100 + i * .01) for i, d in enumerate(G[-300:])], oggi).get('g') is None, 'mai sceso: nessun calo inventato'); chk(D.storia([(d, 1, 1) for d in G[:300]], oggi) == {}, 'prezzi vecchi: niente')
# aggiornamento
now = datetime(2026, 12, 27, 12, tzinfo=timezone.utc); let = []
def L(t):
    let.append(t)
    if t == 'VUOTO': raise anni.Vuoto(t)
    return {'g': [-1, '2020-01-01', '2020-01-02', None]} if t == 'SENZA' else {'h': [['A', 'A', 1.0]]}
w, n = D.update({'t': {'SENZA': {'h': [['V', 'Vecchia', 2.0]], 'q': '2026-12-01', 'r': '2026-12-01T00:00:00+00:00'}, 'FRESCO': {'a': [99, 0, 1], 'r': '2026-12-26T00:00:00+00:00'}}}, ['A', 'FRESCO', 'VUOTO', 'SENZA', 'A'], now, L)
chk(let == ['A', 'VUOTO', 'SENZA'] and n == 2 and w['t']['A']['q'] == '2026-12-27' and w['t']['SENZA']['h'][0][1] == 'Vecchia' and w['t']['SENZA']['q'] == '2026-12-01' and w['t']['SENZA']['g'][0] == -1, 'si rilegge solo quando serve; se manca la composizione resta quella di prima, con la sua data')
z = datetime(2026, 12, 29, tzinfo=timezone.utc); let.clear(); D.update({'t': {'C': {'h': [['A', 'A', 1.0]], 'r': '2026-12-27T00:00:00+00:00'}, 'S': {'g': [-1, 'a', 'b', None], 'r': '2026-12-27T00:00:00+00:00'}}}, ['C', 'S'], z, L); chk(let == ['S'], 'senza composizione si riprova il giorno dopo')
w2, n2 = D.update(w, ['Z1', 'Z2', 'Z3'], now, lambda t: (_ for _ in ()).throw(anni.Vuoto(t))); chk(n2 == 0 and 'Z1' not in w2['t'] and 'A' in w2['t'], 'fonte muta: si ferma e non perde niente')
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(type('Q', (http.server.SimpleHTTPRequestHandler,), {'log_message': lambda *a: None}), directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 1500}, device_scale_factor=2); er = []; pg.on('pageerror', lambda e: er.append(str(e))); pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html?nointro'); pg.wait_for_timeout(1300); ev = pg.evaluate
    ev("""()=>{const x=state.items.find(i=>i.s!=='ETF'&&i.c)||state.items[0],mk=(t,ac)=>({...x,t,n:t,s:'ETF',ac,dom:'IE'});state.items.push(mk('AAA.MI','ETF azionari'),mk('BBB.MI','ETF azionari'),mk('MIX.MI','Bilanciati'),mk('LIQ.MI','Monetario'));
      const N=['Apple','Microsoft','NVIDIA','Amazon.com','Alphabet','Broadcom','Meta Platforms','Tesla','JPMorgan Chase','Eli Lilly'],h=k=>N.map((n,i)=>[i<k?'S'+i:'Z'+i,n,+(6-i*.5).toFixed(2)]),s=[['Tecnologia',31.2],['Banche e finanza',16.4],['Industria',11],['Salute',9],['Consumi non essenziali',10],['Media e telefonia',8.4],['Energia',14]];
      state.watch.push({t:'BBB.MI'});state.den={updated:'a',t:{'AAA.MI':{h:h(10),s,a:[99.9,0,.1],g:[-33.6,'2020-02-19','2020-03-23','2020-12-08'],c:[100,3.1,9.8,16.2],da:'2009-09-25',q:'2026-12-27'},'BBB.MI':{h:h(8),s,a:[99.9,0,.1]},
        'MIX.MI':{h:[['V1','Vanguard FTSE All-World UCITS',19.28],['V2','Vanguard Global Aggregate Bond',19.1]],s,a:[60.4,39.5,0],g:[-17.9,'2022-01-04','2022-10-12',null],da:'2020-12-10',q:'2026-12-27'},'LIQ.MI':{a:[0,0,0],h:'rotto',s:7,g:['x']}}}}""")
    T = lambda t: (ev(f"openSheet('{t}')"), pg.wait_for_timeout(250), ev("$('shIn').textContent.replace(/\\s+/g,' ')"))[2]; t = T('AAA.MI')
    chk('Quasi tutto in azioni' in t and 'primi 10 titoli pesano il 38%' in t and '60 vanno in Apple' in t and 'Settori: Tecnologia 31%' in t and 'letta il 27/12/2026' in t, 'cosa c\'è dentro, in euro')
    chk('Somiglia a BBB' in t and '8 dei primi 10' in t, 'avvisa se è quasi un doppione di uno che segui'); chk('−33,6%' in t and 'febbraio 2020 a marzo 2020' in t and '1.000 € erano diventati 664' in t and '9 mesi dal fondo' in t and 'ha guadagnato sempre' in t and '+3,1%' in t and 'manca la crisi del 2008' in t, 'momento peggiore e cinque anni')
    chk(ev("document.documentElement.scrollWidth") <= 360 and ev("[...document.querySelectorAll('#shIn *')].every(e=>e.getBoundingClientRect().right<=361)"), 'sta in 360 px')
    if len(sys.argv) > 1: ev("$('denBox').scrollIntoView()"); pg.wait_for_timeout(300); pg.screenshot(path=sys.argv[1])
    t = T('MIX.MI'); chk('60% azioni e 40% obbligazioni' in t and 'fatto di altri fondi' in t and 'Somiglia' not in t and 'Non è ancora tornato' in t and 'storia corta' in t, 'bilanciato fatto di fondi'); chk(T('LIQ.MI') == '', 'dati rotti: non mostra niente')
    chk(ev("(()=>{const x=state.items.find(i=>i.s!=='ETF');return denBlock(x)})()") == '' and ev("denBlock({...state.items.find(i=>i.t==='AAA.MI'),t:'NIENTE'})") == '', 'solo ETF e solo se ci sono i dati'); ev("state.cmp={a:'AAA.MI',b:'BBB.MI',amt:1000};renderCompare()"); t = ev("$('cmpOut').textContent"); chk('8 dei primi 10 titoli sono uguali' in t and 'Primo titolo' in t, 'confronto fra due ETF: titoli in comune'); chk(not er, 'nessun errore %s' % er[:1]); b.close()
print('TUTTO OK' if not bad else f'{bad} ERRORI'); sys.exit(bool(bad))
