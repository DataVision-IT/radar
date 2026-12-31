"""Le scelte del Radar: la regola è quella provata, i controlli scartano, i conti finali sono giusti, la gara non si fa ingannare dal caso."""
import copy, os, random, sys
from datetime import date, datetime, timedelta, timezone
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scanner')); import scelti as S
bad = 0
def chk(c, m):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + m)
R = random.Random(4); GG = []; g = date(2025, 11, 3)
while len(GG) < 330:
    if g.weekday() < 5: GG.append(g.isoformat())
    g += timedelta(days=1)
tutto = lambda t, d: True
def serie(der, vol, n=300, seme=None, salti={}):
    r = random.Random(seme); c = [100.]
    for i in range(1, n): c.append(c[-1] * (1 + salti.get(i, der + r.gauss(0, vol))))
    return c
def riga(t, c, **k): return dict({'t': t, 'n': k.pop('n', t + ' Spa'), 's': 'Tech', 'fund': {'rev': 12, 'gm': 50, 'cash': True}, 'm': {'rsi': 45, 'price': c[-1]}, 'ser': {'d': GG[:len(c)], 'c': c}, 'x': {}, 'sc': {'signal': 'WATCH', 'total': 60}}, **k)
def mondo(n=300):
    W = {'SPY': riga('SPY', serie(.0005, .008, n, 1), s='ETF')}
    for i in range(45): W['M%s%s' % (chr(65 + i // 26), chr(65 + i % 26))] = riga('M%s%s' % (chr(65 + i // 26), chr(65 + i % 26)), serie(.0001, .015, n, 100 + i))
    for j, t in enumerate(('SUA', 'SUB', 'SUC', 'SUD', 'SUE')): W[t] = riga(t, serie(.004 - j * .0002, .015, n, 50 + j), n='Salita%s Inc' % t)
    W['PAZ'] = riga('PAZ', serie(.008, .05, n, 7)); W['FER'] = riga('FER', serie(.003, .002, n, 8)); W['TOK.T'] = riga('TOK.T', serie(.006, .015, n, 9)); W['CRY-USD'] = riga('CRY-USD', serie(.006, .02, n, 10)); W['FON.MI'] = riga('FON.MI', serie(.005, .015, n, 11), s='ETF'); return W
W = mondo(); oggi = date.fromisoformat(GG[299]); now = datetime(oggi.year, oggi.month, oggi.day, 22, 0, tzinfo=timezone.utc)
C = [x['t'] for x in S.candidati(W, tutto, (), oggi)]; chk(set(C[:5]) == {'SUA', 'SUB', 'SUC', 'SUD', 'SUE'} and not {'PAZ', 'FER', 'TOK.T', 'CRY-USD', 'FON.MI', 'SPY'} & set(C), 'prima chi sale da un anno con regolarità; fuori chi balla troppo, i bloccati, Tokyo, cripto ed ETF (%s)' % C[:6])
q = S.misura(W['SUA']['ser']['c']); c = W['SUA']['ser']['c']; chk(abs(q['m'] - (c[-22] / c[-253] - 1)) < 1e-12, "l'ultimo mese non conta"); chk(S.misura(c[:200]) is None and S.misura(c[:-1] + [c[-2] * 3]) is None, 'poca storia o un salto da dato sbagliato: niente')
info = lambda t: {'m': W[t]['m']['price'] * 1.1, 'b': 10, 'h': 3, 's': 1, 'er': (oggi + timedelta(days=40)).isoformat()}; news = lambda t, n: []
d = S.aggiorna(None, copy.deepcopy(W), tutto, now, 'rialzista', info, news); chk(len(d['aperte']) == 3 and [p['t'] for p in d['aperte']] == C[:3] and d['giorno'] == GG[299] and all(p['g'] == 0 and p['r'] == 0 for p in d['aperte']), 'tre scelte, le prime tre')
d2 = S.aggiorna(copy.deepcopy(d), copy.deepcopy(W), tutto, now, 'rialzista', info, news); chk([p['t'] for p in d2['aperte']] == [p['t'] for p in d['aperte']] and len(d2['gatt']) == 1, 'stesso giorno: non cambia niente')
chk(S.aggiorna(None, copy.deepcopy(W), tutto, now, 'ribassista', info, news)['aperte'] == [], 'mercato in discesa: nessuna scelta')
a, b, e = C[0], C[1], C[2]
def info2(t): return {**info(t), **({'er': (oggi + timedelta(days=3)).isoformat()} if t == a else {}), **({'m': W[t]['m']['price'] * .7} if t == b else {})}
def news2(t, n): return [{'h': n + ', indagine per frode', 's': 'Ansa', 'u': 'https://x', 'at': '', 'voce': False}] if t == e else [{'h': n + ' supera le attese', 's': 'Sole', 'u': 'https://y', 'at': '', 'voce': True}]
d3 = S.aggiorna(None, copy.deepcopy(W), tutto, now, 'rialzista', info2, news2); no = {x['t']: x['no'] for x in d3['scarti']}; chk(no.get(a) == 'conti' and no.get(b) == 'analisti' and no.get(e) == 'notizia' and not {a, b, e} & {p['t'] for p in d3['aperte']}, 'scarta: conti vicini, analisti contrari, indagine (%s)' % no); chk({p['t'] for p in d3['ombra']} == {a, b, e}, 'gli scartati si seguono lo stesso'); chk(d3['aperte'][0]['si']['pos'][0]['voce'] == 1, 'la voce buona resta segnata come voce')
def rotto(t, n): raise RuntimeError('429')
d4 = S.aggiorna(None, copy.deepcopy(W), tutto, now, 'rialzista', info, rotto); chk(d4['aperte'] == [] and d4['rinvii'] == 1 and d4['giorno'] == '', 'notizie non lette: si aspetta, non si sceglie al buio')
for _ in range(6): d4 = S.aggiorna(d4, copy.deepcopy(W), tutto, now, 'rialzista', info, rotto)
chk(len(d4['aperte']) == 3 and d4['aperte'][0]['si'].get('nn') == 1, 'dopo sei giri si sceglie, dicendo che le notizie mancano')
ct = lambda f: S.controlla({'t': a}, {**W[a], 'fund': f}, {}, [], 100, oggi)[0]; chk(ct({'rev': 12, 'gm': 50, 'cash': False}) == [] and ct(None) == [] and ct({'rev': 5, 'gm': -3, 'cash': True}) == ['perdita'] and ct({'rev': -20, 'gm': 40, 'cash': True}) == ['ricavi'], 'avere debiti è normale e una banca non si scarta; ricavi in calo o vendite in perdita sì')
chk([S.tono(x) for x in ('Eni, indagine per frode', 'Prysmian evita una sanzione', 'Saipem, contratto da 3 miliardi', 'Nvidia supera le attese', 'Enel cambia sede', 'Micron misses estimates', 'Apple beats estimates')] == [-1, 0, 1, 1, 0, -1, 1], 'notizie buone e cattive')
W2 = copy.deepcopy(W); x = W2[a]['ser']; W2['DOP'] = riga('DOP', [v * 1.001 for v in x['c']], n='Doppione Spa'); d5 = S.aggiorna(None, W2, tutto, now, 'rialzista', info, news) if False else None
W2 = copy.deepcopy(W); W2['ZDP'] = riga('ZDP', list(W2[a]['ser']['c']), n='Altra Spa'); info_ = lambda t: {}; d5 = S.aggiorna(None, W2, tutto, now, 'rialzista', info_, news); chk(len({a, 'ZDP'} & {p['t'] for p in d5['aperte']}) == 1 and any(s['no'] == 'doppio' for s in d5['scarti']), 'due titoli che si muovono insieme: uno solo')
# avanti di 21 sedute, con una caduta in un giorno
def avanti(n, caduta=None):
    Z = mondo(330); O = copy.deepcopy(W)
    for t, r in O.items():
        k = random.Random(sum(map(ord, t))); c = list(r['ser']['c'])
        for i in range(n): c.append(c[-1] * (1 + (caduta if caduta and t == a and i == 4 else (.0 if t == a else .001) + k.gauss(0, .003))))
        r['ser'] = {'d': GG[:300 + n], 'c': c}
    return O
f = date.fromisoformat(GG[320]); fine = datetime(f.year, f.month, f.day, 22, 0, tzinfo=timezone.utc); V = avanti(21, -.15); z = S.aggiorna(copy.deepcopy(d), V, tutto, fine, 'rialzista', lambda t: {}, news); p = next(x for x in z['chiuse'] if x['t'] == a); c = V[a]['ser']['c']
chk(z['tot']['n'] == 3 and len(z['chiuse']) == 3 and abs(p['r'] - (c[320] / c[299] - 1) * 100) < .01 and p['g'] == 21, 'dopo 21 sedute si chiudono col conto giusto (%s)' % p['r']); chk(p['cau']['c'] == 'giorno' and p['cau']['pd'] == GG[304] and z['tot']['cau'] == {'giorno': 1}, 'trova il giorno che ha fatto il danno'); chk(not {x['t'] for x in z['chiuse']} & {x['t'] for x in z['aperte']}, 'lo stesso titolo non torna subito')
m = sorted((r['ser']['c'][320] / r['ser']['c'][299] - 1) * 100 for t, r in V.items() if r['s'] != 'ETF' and not t.endswith('-USD')); n = len(m); med = (m[n // 2] + m[(n - 1) // 2]) / 2; chk(abs(p['m'] - med) < .01, 'confronto col titolo di mezzo, rifatto a parte'); chk(z['tot']['bat'] == sum(x['r'] > x['m'] for x in z['chiuse']) and z['tot']['su'] == sum(x['r'] > 0 for x in z['chiuse']), 'la pagella conta anche le perdite')
chk(S.causa(-.06, -.05, ['a', 'b'], [100, 94])['c'] == 'mercato' and S.causa(-.06, .01, ['2026-01-01', '2026-01-02'], [100, 94], '2026-01-02')['c'] == 'conti' and S.causa(-.06, .01, list('abcdef'), [100, 99, 98, 97, 95.5, 94])['c'] == 'lento', 'cause: mercato, conti, discesa lenta')
V1 = avanti(5, -.15); f = date.fromisoformat(GG[304]); y = S.aggiorna(copy.deepcopy(d), V1, tutto, datetime(f.year, f.month, f.day, 22, 0, tzinfo=timezone.utc), 'rialzista', lambda t: {}, lambda t, n: [{'h': n + ', profit warning', 's': '', 'u': '', 'at': '', 'voce': False}]); L = y['diario'][0]; o = next(q for q in L['l'] if q['t'] == a); chk(L['d'] == GG[304] and o['k'] == 'forte' and abs(o['x'] + 15) < .01 and 'profit warning' in o['h'], 'diario della sera: caduta forte e la notizia che la spiega')
g = y['gara']; chk(set(g) >= {'regolari', 'forti', 'caso', 'calmi', 'massimi', 'caduti'} and all(k['1']['n'] == 1 for k in g.values()) and all(k['5']['n'] == 1 for k in g.values()) and all('21' not in k for k in g.values()) and len(y['gatt']) == 2, 'la gara misura una e cinque sedute; la terza aspetta')
chk(S.sfidante({'forti': {'1': {'n': 20, 's': 20, 'q': 21, 'b': 20}}}) is None and S.sfidante({'forti': {'1': {'n': 80, 's': 40, 'q': 60, 'b': 60}}, 'caso': {'1': {'n': 80, 's': 80, 'q': 90, 'b': 80}}}) == 'forti' and S.sfidante({'forti': {'1': {'n': 80, 's': 2, 'q': 80, 'b': 41}}}) is None, 'pochi giorni o vantaggio piccolo: nessuno sfida la regola')
K = {}
for _ in range(200):
    xs = [random.Random(_ * 1000 + i).gauss(0, 1) for i in range(60)]; K[_] = S.sfidante({'forti': {'1': {'n': 60, 's': sum(xs), 'q': sum(v * v for v in xs), 'b': 0}}})
chk(sum(v is not None for v in K.values()) <= 14, 'un metodo che va a caso quasi mai sembra bravo (%d su 200)' % sum(v is not None for v in K.values()))
I = S.prepara({'pross': ['A', 'B'], 'aperte': [], 'info': {'A': {'r': now.isoformat(), 'm': 5}}}, lambda t: {'m': 9}, lambda t: {'rev': 1}, now); chk(I['A']['m'] == 5 and I['B']['m'] == 9 and I['B']['fund'] == {'rev': 1}, 'dati dei candidati letti a inizio giro, una volta al giorno')
import json; chk(len(json.dumps(z)) < 60000, 'documento leggero (%d caratteri)' % len(json.dumps(z)))
# il trio della settimana
Z = copy.deepcopy(W)
for t, k in (('SUB', .95), ('SUD', .97)): cc = Z[t]['ser']['c']; Z[t]['ser']['c'] = cc[:-5] + [cc[-6] * (1 - (1 - k) * (i + 1) / 5) for i in range(5)]
cs = [x['t'] for x in S.candidati_sett(Z, tutto, (), oggi)]; chk(cs[:2] == ['SUB', 'SUD'] and not any(t.startswith('M') for t in cs[:2]), 'settimana: i forti che sono scesi di più (%s)' % cs[:4])
K = dict(regola=S.candidati_sett, durata=5, pausa=0, guarda=15, studio=False, insieme=True)
w = S.aggiorna(None, copy.deepcopy(Z), tutto, now, 'rialzista', info, news, esclusi={'SUD'}, **K); chk('SUB' == w['aperte'][0]['t'] and 'SUD' not in [p['t'] for p in w['aperte']] and w['aperte'][0]['r5'] < -4 and 'gara' not in w, 'non ripete le scelte del mese')
def dopo(n):
    O = copy.deepcopy(Z)
    for t, r in O.items(): c = list(r['ser']['c']); c += [c[-1] * 1.01 ** (i + 1) if t == 'SUB' else c[-1] * 1.001 ** (i + 1) for i in range(n)]; r['ser'] = {'d': GG[:300 + n], 'c': c}
    return O
def quando(i): f = date.fromisoformat(GG[i]); return datetime(f.year, f.month, f.day, 22, 0, tzinfo=timezone.utc)
w3 = S.aggiorna(copy.deepcopy(w), dopo(3), tutto, quando(302), 'rialzista', info, news, **K); chk([p['t'] for p in w3['aperte']] == [p['t'] for p in w['aperte']] and w3['aperte'][0]['g'] == 3, 'a metà settimana non cambia'); w5 = S.aggiorna(copy.deepcopy(w), dopo(5), tutto, quando(304), 'rialzista', info, news, **K); p = next(x for x in w5['chiuse'] if x['t'] == 'SUB'); chk(w5['tot']['n'] == len(w['aperte']) and abs(p['r'] - (1.01 ** 5 - 1) * 100) < .01 and abs(p['m'] - (1.001 ** 5 - 1) * 100) < .01, 'dopo 5 sedute si chiude col conto giusto (%s contro %s)' % (p['r'], p['m']))
# --- app
import functools, http.server, threading
from playwright.sync_api import sync_playwright
# --- il numero del rischio ---
v2 = [100.]
for i in range(300): v2.append(v2[-1] * (1.02 if i % 2 else 1 / 1.02))
import math; sd = __import__('statistics').stdev([1.02 if i % 2 else 1 / 1.02 for i in range(252)]); att = 100 / (1 + math.exp(-(4.9791 + (.4993 + .5498 + .6312) * math.log(sd))))
chk(abs(S.rischio(v2) - att) <= 1 and 14 <= S.rischio(v2) <= 20, f'si muove del 2% al giorno: {S.rischio(v2)} su 100 (nello studio 17)'); chk(S.rischio(v2[:200]) is None and S.rischio([5.] * 300) is None and S.rischio([0.] + [5.] * 252) is None, 'poca storia o prezzo fermo: nessun numero')
# --- stime degli analisti ---
E = {'lst': ['L%s%s' % (chr(65 + i // 26), chr(65 + i % 26)) for i in range(200)]}; qui = datetime(2026, 12, 31, 22, tzinfo=timezone.utc); n = [0]
def finto(t): n[0] += 1; return None if n[0] % 10 == 0 else [5 + n[0] * .01, 5.]
chk(S.leggi_stime(E, finto, qui) == 180 and E['st']['d'] == '2026-12-31' and S.leggi_stime(E, finto, qui) == 0 and n[0] == 200, 'le legge una volta al giorno'); E2 = {'lst': E['lst'], 'st': {'d': '2026-12-30', 'v': {'A': [1, 1]}}}
def rotto(t): raise RuntimeError
chk(S.leggi_stime(E2, rotto, qui) == 0 and E2['st']['d'] == '2026-12-30' and S.leggi_stime(None, finto, qui) == 0, 'se la fonte non risponde tiene quelle di prima')
# --- da cui stare lontani ---
L = {'SPY': riga('SPY', serie(.0005, .008, 330, 1), s='ETF')}
for i in range(90): t = 'L%s%s' % (chr(65 + i // 26), chr(65 + i % 26)); L[t] = riga(t, serie(0, .005 + i * .0005, 330, 500 + i))
L['PIC'] = riga('PIC', serie(0, .09, 330, 9)); L['TKY.T'] = riga('TKY.T', serie(0, .09, 330, 9)); L['LON.L'] = riga('LON.L', serie(0, .08, 330, 9))
for t, r in L.items(): r['ser']['v'] = [1000 if t == 'PIC' else 1000000] * 330; r['m']['atr'] = r['m']['price'] * .05
fin = lambda n: {t: {**r, 'ser': {k: v[:n] for k, v in r['ser'].items()}} for t, r in L.items()}; og = lambda n: date.fromisoformat(GG[n - 1])
T = S.turbolenti(fin(300), tutto, og(300)); TN = [x[0] for x in T]; chk(set(TN[:2]) == {'PIC', 'LON.L'} and 'TKY.T' not in TN and 'SPY' not in TN and [x[2] for x in T] == sorted((x[2] for x in T), reverse=True) and T[0][2] > 50 > 10 > T[-1][2], 'in testa chi balla di più, solo fra le borse dello studio')
S.LON_N = 91; chk('PIC' not in [x[0] for x in S.turbolenti(fin(300), tutto, og(300))], 'fuori i titoli poco scambiati'); S.LON_N = 500
D = {}; S.allerta(D, fin(300), tutto, og(300), GG[299], lambda t: t != 'LON.L'); Z = D['lon']; chk(len(Z['l']) == 5 and Z['l'][0]['t'] != 'LON.L' and len(Z['att']) == 1 and len(Z['att'][0]['r']) == 20 and not set(Z['att'][0]['r']) & set(Z['att'][0]['c']), 'cinque da mostrare (comprabili), venti per parte da verificare')
S.allerta(D, fin(300), tutto, og(300), GG[299]); chk(len(D['lon']['att']) == 1, 'stesso giorno: non si ripete'); venti = Z['att'][0]; S.allerta(D, fin(320), tutto, og(320), GG[319]); chk(D['lon']['tot'] == {} and len(D['lon']['att']) == 2, 'prima di un mese non si giudica')
S.allerta(D, fin(322), tutto, og(322), GG[321]); Q = D['lon']['tot']; giusto = lambda ks: sum(min(L[t]['ser']['c'][300:321]) / L[t]['ser']['c'][299] - 1 <= -.1 for t in ks); chk(Q['r'][:2] == [20, giusto(venti['r'])] and Q['c'][:2] == [20, giusto(venti['c'])] and Q['r'][2] / 20 > 30 > 10 > Q['c'][2] / 20 and Q['r'][1] > Q['c'][1], f'dopo un mese conta chi è sceso davvero {Q}')
St = {'d': GG[299], 'v': {t: [5 + (i - 45) * .02, 5.] for i, t in enumerate(sorted(x for x in L if len(x) == 3 and x != 'PIC'))}}; S.ST_MIN = 60; H = S.stime_scelte(fin(300), tutto, og(300), St); chk(len(H['stime']) == 20 and not set(H['stime']) & set(H['stime_giu']) and all(St['v'][t][0] > 5 for t in H['stime']) and all(St['v'][t][0] < 5 for t in H['stime_giu']) and S.stime_scelte(fin(300), tutto, og(320), St) == {}, 'venti alzate, venti tagliate; dati vecchi: non gareggiano')
chk(S.sfidante({'stime_giu': {'1': {'n': 100, 's': 200., 'q': 500., 'b': 90}}}) is None, 'le stime tagliate non possono diventare la regola')
chk(S.aggiorna(None, fin(300), tutto, datetime(og(300).year, og(300).month, og(300).day, 22, tzinfo=timezone.utc), 'ribassista', info, news)['lon']['l'] != [], 'si aggiorna anche col mercato in discesa')
F = sys.argv[1] if len(sys.argv) > 1 else ''; h = functools.partial(type('Q', (http.server.SimpleHTTPRequestHandler,), {'log_message': lambda *a: None}), directory=os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2, timezone_id='Europe/Rome'); er = []; pg.on('pageerror', lambda e: er.append(str(e))); pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html?nointro'); pg.wait_for_timeout(1500); ev = pg.evaluate
    ev("document.querySelector('[data-ack]')&&document.querySelector('[data-ack]').click()"); chk(ev("$('sceCard').innerHTML") == '', 'senza dati il riquadro non c\'è')
    ev("""()=>{const A=state.items.filter(i=>i.s!=='ETF').slice(0,3),f=n=>new Date(Date.now()+n*864e5).toISOString().slice(0,10);state.sce={v:1,updated:'1',reg:'rialzista',giorno:f(-1),aperte:A.map((x,i)=>({t:x.t,n:x.n,d:f(-5),mom:62-i*8,vol:1.8,g:3,p0:pxNow(x).p/(1+[.04,-.03,0][i]),r:1,m:.8,si:{ob:8.5,er:f(30),gi:[10,2,0],pos:i?[]:[{h:'Contratto da 3 miliardi <img src=x onerror=window.__p=1>',s:'Sole',voce:1}]}})),
      diario:[{d:f(-1),m:-.4,l:[{t:A[0].t,x:1.2,k:'ok'},{t:A[1].t,x:-5.1,k:'forte',h:'Profit warning'},{t:A[2].t,x:-.5,k:'mercato'}]}],chiuse:[{t:'AAA',n:'Alfa',r:-4.2,m:1,cau:{c:'conti'}},{t:'BBB',n:'Beta',r:6,m:1,cau:{c:'lento'}}],tot:{n:2,su:1,bat:1,r:1.8,m:2,cau:{conti:1}},scarti:[{t:'CCC',n:'Gamma',no:'notizia',h:'Indagine per frode'},{t:'DDD',n:'Delta',no:'conti'}],omb:{conti:{n:12,e:-18}},gara:{regolari:{'1':{n:12,s:1.2,q:3,b:7}},caso:{'1':{n:12,s:-.6,q:4,b:5}}},cand:80};renderScelte()}""")
    t = ev("$('sceCard').innerText"); chk('Le scelte del Radar' in t and 'IN PROVA' in t and '+4,00%' in t and '−3,00%' in t and 'giorno 3 di 21' in t and 'possono anche perdere' in t.lower(), 'tre scelte col risultato vero, anche in perdita')
    chk('balla nella media: 1,8% al giorno' in t and 'senza sbalzi' not in t, 'dice quanto balla, non «senza sbalzi» (RingCentral, 30/12/2026: +34% e −12% in un giorno)'); ev("state.sce.aperte[0].vol=2.8;renderScelte()"); chk('balla molto: 2,8% al giorno' in ev("$('sceCard').innerText"), 'e quando balla molto lo dice')
    if F: pg.screenshot(path=F + '/s1.png')
    ev("document.querySelectorAll('#sceCard details').forEach(d=>d.open=true)"); t = ev("$('sceCard').innerText"); chk('i conti non sono piaciuti' in t and '1 in guadagno' in t and 'ancora poche' in t and 'Indagine per frode' in t and 'scartarle è servito' in t and 'decide quasi solo il caso' in t and 'Profit warning' in t and '55 volte su 100' in t, 'dietro le quinte: giornata, pagella, scartate, gara'); chk('consigl' not in t.lower() and not ev('window.__p') and ev("document.querySelectorAll('#sceCard img[src=x]').length") == 0, 'nessun «consiglio», testo ostile innocuo')
    if F: ev("scrollTo(0,$('sceCard').getBoundingClientRect().top+scrollY+300)"); pg.wait_for_timeout(200); pg.screenshot(path=F + '/s2.png')
    ev("renderScelte()"); chk(ev("[...document.querySelectorAll('#sceCard details')].every(d=>d.open)"), 'un aggiornamento non richiude quello che stai leggendo'); chk(ev("document.documentElement.scrollWidth") <= 360 and 'undefined' not in t and 'NaN' not in t, 'sta nello schermo')
    n = ev("state.sce.aperte[0].t"); ev("scrollTo(0,0)"); pg.click('#sceCard [data-sce]'); pg.wait_for_timeout(300); chk(ev("state.openT") == n, 'un tocco apre la scheda del titolo'); ev("closeSheet()")
    ev("state.items.slice(0,40).forEach(i=>{if(!i.isin)i.isin='US67066G1040'});state.sce.aperte.forEach((p,i)=>p.k=[1,3,2][i]);state.sce.sett={v:1,updated:'1',reg:'rialzista',aperte:[{t:state.items.filter(i=>i.s!=='ETF')[4].t,n:'Prova',d:'2026-12-29',y1:80,r5:-6.2,vol:2,g:0,p0:0,r:0,k:3,si:{}}],chiuse:[],tot:{n:0},scarti:[]};renderScelte()"); t = ev("$('sceCard').innerText"); L = ev("[...document.querySelectorAll('#sceCard [data-sce]')].map(b=>b.dataset.sce)"); K0 = ev("state.sce.aperte.map(p=>p.t)"); chk(L == [K0[1], K0[2], K0[0]] and all(z in t for z in ('1ª', '2ª', '3ª')), 'in ordine di forza: prima, seconda, terza')
    chk(ev("(()=>{const b=document.querySelector('#sceCard [data-copy]');return b.dataset.copy==='US67066G1040'&&b.offsetHeight>=44})()") and t.count('Copia ISIN') == 3, 'ISIN da copiare sotto ogni titolo'); pg.click('#sceCard [data-copy]'); pg.wait_for_timeout(150); chk(ev("$('sheet').className") == 'sheet', "copiare l'ISIN non apre la scheda")
    if F: ev("document.querySelectorAll('#sceCard details').forEach(d=>d.open=false);scrollTo(0,330)"); pg.wait_for_timeout(1700); pg.screenshot(path=F + '/s3.png')
    pg.click('[data-scv=sett]'); t = ev("$('sceCard').innerText"); chk('−6,20% nei 5 giorni' in t and 'È un test' in t and len(ev("[...document.querySelectorAll('#sceCard [data-sce]')]")) == 1 and '5 giorni di borsa' in ev("$('sceCard').textContent") and '53 volte su 100' in ev("$('sceCard').textContent"), 'il trio della settimana'); chk(ev("document.documentElement.scrollWidth") <= 360, 'sta nello schermo anche così')
    if F: pg.screenshot(path=F + '/s4.png')
    chk(ev("!document.querySelector('[data-scv=lon]')"), 'senza dati sul rischio niente terza voce')
    ev("""state.sce.lon={d:'2026-12-30',l:state.items.filter(i=>i.s!=='ETF').slice(5,10).map((x,i)=>({t:x.t,n:x.n+' con un nome molto lungo',v:6.2-i*.3,rk:52-i*3,p0:1,y1:i?-35:null,giu:-42})),att:[],tot:{}};renderScelte()"""); chk(ev("[...document.querySelectorAll('#sceCard [data-scv]')].every(b=>b.scrollWidth<=b.clientWidth+1&&b.offsetHeight>=44)"), 'le tre voci stanno in una riga')
    pg.click('[data-scv=lon]'); t = ev("$('sceCard').innerText"); chk('Da tenere a distanza' in t and 'Le scelte del Radar' not in t and t.count('su 100') >= 5 and '52 su 100' in t and 'Non vuol dire che scenderanno' in t and '6,2% al giorno' in t and len(ev("[...document.querySelectorAll('#sceCard [data-sce]')]")) == 5, 'da cui stare lontani: quanto rischi, senza dire che scenderanno'); chk('fra circa un mese' in ev("$('sceCard').textContent"), 'finché non ci sono verifiche lo dice')
    if F: ev("scrollTo(0,0)"); pg.wait_for_timeout(200); pg.screenshot(path=F + '/s5.png')
    ev("state.sce.lon.tot={r:[200,81,9000],m:[200,30,3600],c:[200,9,900]};renderScelte()"); t = ev("$('sceCard').textContent"); chk('41 su 100' in t and 'il calcolo diceva 45' in t and 'Quando diceva' in t and 'titoli a caso 15' in t and 'più tranquilli 5.' in t and ev("document.documentElement.scrollWidth") <= 360, 'poi mostra le verifiche vere')
    ev("state.sce.lon={l:[{t:'<img src=x onerror=window.__q=1>',n:null}],tot:'x'};renderScelte()"); chk(not ev("window.__q") and not er, 'dati strani: niente danni'); ev("state.sceV='mese'")
    ev("radView('tit')"); chk(ev("[...document.querySelectorAll('#radarList .item')].filter(e=>/Rischio (alto|medio|basso)/.test(e.innerText)).length") > 3 and ev("[...document.querySelectorAll('#hlCard .hlc')].every(e=>/rischio (alto|medio|basso)/.test(e.innerText))"), 'il rischio si vede già nella lista e in evidenza')
    if F: ev("scrollTo(0,$('radarList').getBoundingClientRect().top+scrollY-120)"); pg.wait_for_timeout(300); pg.screenshot(path=F + '/s6.png')
    ev("radView('oggi')"); pg.evaluate("scrollTo(0,$('hlCard').getBoundingClientRect().top+scrollY-120)"); pg.wait_for_timeout(200)
    if F: pg.screenshot(path=F + '/s7.png')
    ev("state.sce={v:1,updated:'2',reg:'ribassista',aperte:[],chiuse:'x',tot:null,scarti:{},gara:null};renderScelte()"); t = ev("$('sceCard').innerText"); chk('il mercato è in discesa' in t, 'mercato in discesa: lo dice'); ev("state.sce={aperte:'x'};renderScelte()"); chk(ev("$('sceCard').innerHTML") == '' and not er, 'dati rovinati: nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if not bad else '%d ERRORI' % bad); sys.exit(bool(bad))
