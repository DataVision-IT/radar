#!/usr/bin/env python3
"""I CONTI RIFATTI DA ZERO. Ogni calcolatore dell'app a confronto con un secondo calcolo scritto qui, in un altro linguaggio e con altri metodi, su centinaia di casi a sorte.
Se qualcuno cambia una formula nell'app, questo test la confronta con la regola scritta sotto in chiaro."""
import calendar, datetime as dt, math, os, random, sys, tempfile, threading, functools, http.server
from playwright.sync_api import sync_playwright
QUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(QUI, 'tools'))
import pubblica
bad = 0; R = random.Random(20261227)
def chk(ok, t):
    global bad; bad += not ok; print(('ok   ' if ok else 'FAIL ') + t)
def vic(a, b, e=1e-6): return a is None and b is None or a is not None and b is not None and abs(a - b) <= e * max(1, abs(a), abs(b))
D = tempfile.mkdtemp(); H = pubblica.crea(os.path.join(D, 'p')); open(os.path.join(D, 'p', 'index.html'), 'w', encoding='utf-8').write(H.replace('; upgrade-insecure-requests', ''))
class S(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(S, directory=D)); threading.Thread(target=srv.serve_forever, daemon=True).start()

# ---------- le regole, scritte da capo ----------
def tobin(g): return .001 if g.year <= 2025 else .002 if g.year == 2026 else .004
OGGI = dt.date.today()
def ordine(a, ven, b):
    com = b['pct'] / 100 * a
    if com < b['min']: com = b['min']
    if b['max'] and com > b['max']: com = b['max']
    tot = b['fix'] + com
    if ven != 'mi': tot += b['est']
    if ven == 'us': tot += a * b['fx'] / 100
    return tot
def mesi_prima(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 - n, 12); return dt.date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))
def btp(pr, cp, mat, N, fee, oggi):
    date = []; d = mat
    while d > oggi: date.append(d); d = mesi_prima(d, 6)
    date.sort(); rateo = cp / 2 * (oggi - d).days / (date[0] - d).days; ced = cp / 2 * len(date); speso = N * (pr + rateo) / 100 + fee
    tassa = .125 * N / 100 * ((ced - rateo if ced > rateo else 0) + (100 - pr if pr < 100 else 0)); netto = N * (ced + 100) / 100 - speso - tassa
    def tasso(t, P):   # si cerca z = 1/(1+y) partendo da 1: metodo di Newton, l'app usa la bisezione
        z = 1.
        for _ in range(200): z -= (sum(c * z ** k for k, c in t) - P) / sum(k * c * z ** (k - 1) for k, c in t)
        return (1 / z - 1) * 100
    tl = [((x - oggi).days / 365, cp / 2 + (100 if x == mat else 0)) for x in date]
    tn = [(k, c - .125 * ((max(0, cp / 2 - rateo) if i == 0 else cp / 2) + (max(0, 100 - pr) if i == len(tl) - 1 else 0))) for i, (k, c) in enumerate(tl)]
    y, yn = tasso(tl, pr + rateo), tasso(tn, pr + rateo + fee / N * 100)
    return dict(acc=rateo, cost=speso, cpns=ced, tax=tassa, net=netto, ytm=y, ann=yn, minus=max(0, N * (pr - 100) / 100))
def quota(n, w):   # probabilita' esatte di vincere k volte su n
    return [math.comb(n, k) * w ** k * (1 - w) ** (n - k) for k in range(n + 1)]

with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_context(service_workers='block', timezone_id='Europe/Rome').new_page(); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto(f'http://127.0.0.1:{srv.server_port}/p/index.html?nointro'); pg.wait_for_timeout(900); ev = pg.evaluate
    fuori = lambda nome, L: chk(not L, f'{nome}{"" if not L else ": " + str(L[:2])}')
    # 1. ordini
    BR = ev('BRK'); L = []; n = 0
    for k, x in BR.items():
        for ven in ('mi', 'ue', 'us'):
            for a in (1, 99.5, 500, 1000, 1552.63, 9999, 10001, 250000): n += 1; q = ordine(a, ven, x); w = ev(f"ordCost({a},'{ven}',BRK['{k}'])"); L += [] if vic(q, w) else [(k, ven, a, q, w)]
    fuori(f'costo di un ordine: {n} casi, cinque broker', L)
    chk([ev(f"tobP('{d}')") for d in ('2025-12-31', '2026-01-01', '2026-12-31', '2027-01-01')] == [.1, .2, .2, .4], 'tassa sugli acquisti: 0,1% nel 2025, 0,2% nel 2026, 0,4% dal 2027')
    # 2. costi e tasse
    L = []
    for _ in range(300):
        x = dict(etf=R.choice([0, round(R.uniform(50, 2e4), 2)]), az=round(R.uniform(50, 2e4), 2), fix=R.choice([0, 1, 5]), pct=R.choice([0, .19, .24]), min=R.choice([0, 2.95]), max=R.choice([0, 19]), est=R.choice([0, 4, 10]), fx=R.choice([0, .25, .3]), ven=R.choice(['us', 'it', 'mi', 'ue']), gE=round(R.uniform(-30, 40), 2), gA=round(R.uniform(-30, 60), 2), tax=26); w = ev('x=>costiCalc(x)', x)
        cE = 2 * ordine(x['etf'], 'mi', x) if x['etf'] else 0; cA = 2 * ordine(x['az'], 'mi' if x['ven'] == 'it' else x['ven'], x); tb = x['az'] * tobin(OGGI) if x['ven'] == 'it' else 0; lE = x['etf'] * x['gE'] / 100; lA = x['az'] * x['gA'] / 100
        tE = max(0, lE) * .26; tA = max(0, lA - cA) * .26; net = lE + lA - cE - cA - tb - tE - tA; inv = x['etf'] + x['az']
        if not (vic(net, w['net']) and vic(tE + tA, w['E']['tax'] + w['A']['tax']) and vic(cE + cA + tb, w['round']) and vic((cA + tb) / x['az'] * 100, w['beA'])): L.append((x, net, w['net']))
        # la soglia «per chiudere a +10%»: rimettendola nel calcolo deve dare davvero +10%
        if x['etf'] == 0: z = ev('x=>costiCalc(x)', {**x, 'gA': w['need10']}); L += [] if vic(z['netPct'], 10, 1e-6) else [('need10', x, z['netPct'])]
        else: z = ev('x=>costiCalc(x)', {**x, 'gE': w['need10'], 'gA': w['need10']}); L += [] if z['A']['tax'] == 0 or vic(z['netPct'], 10, 1e-6) else [('need10', x, z['netPct'])]
    fuori('costi e tasse: 300 casi, e la soglia per +10% torna davvero al 10%', L)
    # 3. BTP
    L = []
    for _ in range(300):
        og = OGGI - dt.timedelta(R.randint(0, 900)); mat = OGGI + dt.timedelta(R.randint(20, 11000)); pr, cp, N, fee = round(R.uniform(60, 130), 2), R.choice([0.001, .5, 1.65, 3, 3.35, 5, 7.25]), R.choice([1000, 4000, 25000]), R.choice([0, 3.5, 19])
        q = btp(pr, cp, mat, N, fee, og); w = ev(f"btpMath({pr},{cp},'{mat}',{N},{fee},new Date('{og}T12:00:00'))")
        for k in q:
            if not vic(q[k], w[k], 1e-6): L.append((k, pr, cp, str(mat), str(og), q[k], w[k]))
    fuori('BTP: 300 casi, rateo, cedole, tassa, netto e rendimento', L)
    w = ev("btpMath(106.4999,5,'2040-09-01',10000,0,new Date('2026-09-01T12:00:00'))"); chk(vic(w['cpns'] * 100, 7000) and vic(w['tax'], 875) and vic(w['minus'], 649.99, 1e-4), 'BTP sopra la pari: esempio pubblicato, 28 cedole, tassa 875 €, la perdita non la riduce')
    w = ev("btpMath(100,4,'2036-09-01',1000,0,new Date('2026-09-01T12:00:00'))"); chk(vic(w['ytm'], ((1 + .02) ** 2 - 1) * 100, 1e-3), 'BTP alla pari 4%: rendimento 4,04% (due cedole l\'anno)')
    # 4. crollo
    L = []
    for _ in range(200):
        v = dict(az=R.uniform(0, 5e4), bil=R.uniform(0, 5e4), btp=R.uniform(0, 5e4), liq=R.uniform(0, 5e4), sing=R.uniform(0, 5e4), mult=R.uniform(.5, 3), dur=R.uniform(0, 20), durB=R.uniform(0, 10)); E, T = R.choice([0, -.1, -.2, -.3]), R.choice([0, .01]); w = ev('([v,e,t])=>stressCalc(v,e,t)', [v, E, T])
        dopo = v['az'] * (1 + E) + v['bil'] * .6 * (1 + E) + v['bil'] * .4 * (1 - v['durB'] * T) + v['btp'] * (1 - v['dur'] * T) + v['liq'] + v['sing'] * max(0, 1 + E * v['mult']); tot = sum(v[k] for k in ('az', 'bil', 'btp', 'liq', 'sing')); L += [] if vic(tot - dopo, w['loss']) else [(v, tot - dopo, w['loss'])]
    fuori('prova di crollo: 200 casi', L)
    # 5. obiettivo
    L = []
    for _ in range(200):
        g = dict(saved=R.randint(0, 9000), target=R.randint(10000, 90000), monthly=R.randint(0, 900), rate=R.choice([0, 1, 2.5, 4, 6]), tax=R.choice([0, 12.5, 26]), name=''); w = ev('g=>goalCalc(g)', g); r = (1 + g['rate'] / 100 * (1 - g['tax'] / 100)) ** (1 / 12) - 1
        val = lambda m: g['saved'] * (1 + r) ** m + (g['monthly'] * ((1 + r) ** m - 1) / r if r else g['monthly'] * m)   # formula chiusa, l'app va mese per mese
        m = next((m for m in range(1, 601) if val(m) >= g['target'] - 1e-7), None); L += [] if m == w['reach'] and vic(val(12), w['y1']) else [(g, m, w['reach'])]
    fuori('obiettivo: 200 casi, mesi e interessi', L)
    # tasse sugli acquisti degli altri Paesi: conta la sede (ISIN), non la Borsa
    T = [('MC.PA', 'FR0000121014', '', 'FR'), ('AIR.PA', 'NL0000235190', '', ''), ('ITX.MC', 'ES0148396007', '', 'ES'), ('NG.L', 'GB00BDR05C01', '', 'GB'), ('BP.L', '', '', 'GB'), ('RYA.IR', '', '', 'IE'), ('ENI.MI', 'IT0003132476', '', 'IT'), ('RACE.MI', '', '', ''), ('AIR.PA', '', '', ''), ('NVDA', 'US67066G1040', '', ''), ('ANT', '', '', ''), ('MDT', 'IE00BTN1Y115', '', ''), ('SAP.DE', 'DE0007164600', '', ''), ('VWCE.MI', 'IE00BK5BQT80', 'ETF', ''), ('BTC-USD', '', '', '')]
    chk([ev('([t,isin,s])=>tob({t,isin,s})', list(x[:3])) for x in T] == [x[3] for x in T], 'ogni titolo paga la tassa del Paese giusto, americani ed ETF niente')
    chk([round(ev(f"giro(1000,'ue','{k}',{{fix:1,pct:0,min:0,max:0,est:0,fx:0}})"), 6) for k in ('FR', 'ES', 'GB', 'IE', '')] == [6, 4, 7, 12, 2] and ev("[tobP('2025-03-31','FR'),tobP('2025-04-01','FR')].join()") == '0.3,0.4', '1.000 € di una francese: 6 € fra comprare e rivendere, non 2')
    ev("state.plan.prof=profClean({bk:'tr',fix:1,pct:0,min:0,max:0,est:0,fx:0});state.plan.capital=20000"); w = ev("(()=>{const x={...state.items.find(i=>i.s!=='ETF'),t:'MC.PA',isin:'FR0000121014',m:{price:600,sma50:590,sma200:560,rsi:55,atr:9}};return JSON.stringify(chkCalc({amt:1000,h:'lungo',ris:'si'},x))})()"); chk('tassa francese sugli acquisti di azioni, 0,4%' in w and '4,00' in w and '1 miliardo' in w, 'il controllo prima di comprare la mostra')
    # 6. regole e importo minimo sotto l'1%
    ev("state.plan.prof=profClean({bk:'tr',fix:1,pct:0,min:0,max:0,est:0,fx:0})"); L = []; t = tobin(OGGI)
    for _ in range(100):
        v = dict(cap=R.randint(500, 50000), pos=R.randint(1, 10), risk=R.choice([.5, 1, 2, 3]), ven=R.choice(['mi', 'ue'])); w = ev('v=>rulesCalc(v)', v); per = v['cap'] / v['pos']; c = 2 + (per * t if v['ven'] == 'mi' else 0); mn = 2 / (.01 - (t if v['ven'] == 'mi' else 0))
        L += [] if vic(w['rt'], c) and vic(w['maxLoss'], v['cap'] * v['risk'] / 100) and vic(w['stopMax'], v['risk'] * v['pos']) and vic(w['minPos'], mn, 1e-4) else [(v, w, c, mn)]
    fuori('regole: 100 casi, costi, perdita massima, stop e importo minimo', L)
    # 7. posizione
    L = []; pg.click('.tabbar [data-tab="calc"]')
    for cap, rk, en, st, fx, att in ((10000, 1, 10, 9.9, 1, 1000), (10000, 1, 1.1, 1, 1, 1000), (5000, 1, 50, 45, 1, 10), (5000, 2, 200, 180, 1.17, 5), (1000, .5, 300, 290, 1, 0), (20000, 1.5, 7.77, 7.11, 1, 454)):
        w = ev("([a,b,c,d,e])=>{[['cCap',a],['cRisk',b],['cEntry',c],['cStop',d],['cFx',e],['cSat',''],['cTarget','']].forEach(([i,v])=>$(i).value=v);renderCalc();return document.querySelector('#calcOut .big').textContent}", [cap, rk, en, st, fx]); L += [] if int(w.split()[0].replace('.', '')) == att else [(cap, rk, en, st, w, att)]
    fuori('quante azioni: 6 casi rifatti a mano', L)
    # 8. simulazione contro le probabilita' esatte
    L = []
    for n, w_, g, pe, c in ((20, .5, 2, 1, 0), (40, .45, 2, 1, 4), (30, .4, 1.5, 1, 2), (100, .55, 1, 1, 1)):
        q = quota(n, w_); es = [k * g * 100 - (n - k) * pe * 100 - n * c for k in range(n + 1)]; pl = sum(x for x, e in zip(q, es) if e < 0); ac = 0; med = None
        for x, e in zip(q, es):
            ac += x
            if med is None and ac >= .5: med = e
        s = ev(f"(()=>{{const s=simulate(r=>r()<{w_}?{g}:-{pe},{n},100,{c},3000);return[s.loss,s.p50]}})()"); passo = (g + pe) * 100; L += [] if abs(s[0] - pl) < .035 and abs(s[1] - med) <= passo + 1e-6 else [(n, w_, pl, s, med)]
    fuori('simulazione: probabilità di perdita e caso tipico contro il calcolo esatto', L)
    # 9. controllo prima di comprare: la tassa sugli acquisti c'e' solo per le azioni di Milano
    T = lambda tipo, ven: ev("([a,b])=>{const c=chkClean({amt:1000,h:'lungo',ris:'si',need:'no',tipo:a,ven:b,mot:'studio'});return chkCalc(c,chkMano(c))[0]}", [tipo, ven]); x = T('az', 'mi'); att = 2 + 1000 * t
    y, z = T('etf', 'mi'), T('az', 'ue'); num = lambda q: float(q[3].split()[0].replace('.', '').replace(',', '.'))
    chk(vic(num(x), att) and '500 milioni' in x[4], f'controllo: comprare e vendere 1.000 € di azioni italiane costa {att:.2f} €, tassa compresa'); chk(num(y) == num(z) == 2 and 'tassa sugli acquisti' not in y[4] + z[4], 'ETF e azioni estere: nessuna tassa sugli acquisti')
    chk(not er, 'nessun errore %s' % er[:1]); b.close()
print('TUTTO OK' if not bad else f'{bad} ERRORI'); sys.exit(bool(bad))
