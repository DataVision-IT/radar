"""Feste delle Borse uguali tra app e programma, nome giusto della Borsa, storia completa a richiesta, squadre di calcio, notizie di omonimi, candele minuscole."""
import functools, http.server, json, os, re, shutil, sys, threading
from pathlib import Path
from playwright.sync_api import sync_playwright
QUI = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(QUI / 'scanner'))
import candele as C, notizie as N, scan as S
bad = 0
def chk(ok, t):
    global bad; bad += not ok; print(('ok   ' if ok else 'FAIL ') + t)
# --- omonimi: i tre titoli veri comparsi sulla scheda di Leonardo il 26/12/2026
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
now = datetime(2026, 12, 26, 22, tzinfo=timezone.utc)
def rss(L): return ('<rss><channel>' + ''.join('<item><title>%s - %s</title><link>https://news.google.com/x</link><pubDate>%s</pubDate><source url="x">%s</source></item>' % (h, s, format_datetime(now - timedelta(hours=i + 1)), s) for i, (h, s) in enumerate(L)) + '</channel></rss>').encode()
def tiene(nome, t, *L): return [a['h'] for a in N.parse(rss(L), nome, now, ticker=t)['n']]
r = tiene('Leonardo', 'LDO.MI', ('La follia della libertà: Maria Cassi e Leonardo Brizzi al Nuovo Rifredi', 'Comune'), ('Morto a 19 anni Leonardo Frosi, campione di paracanoa', 'Nuova Venezia'), ('Perché Leonardo Bonucci ha detto no al Lecce', 'Fanpage'), ('Leonardo Maria Del Vecchio offre 1 miliardo', 'Ansa'), ('Leonardo, firmato il contratto per il sesto cacciamine', 'Ansa'), ('Borsa Milano, corre Leonardo', 'Ansa'))
chk(r == ['Leonardo, firmato il contratto per il sesto cacciamine', 'Borsa Milano, corre Leonardo'], 'Leonardo: solo la società %s' % r)
chk(tiene('Intesa Sanpaolo', 'ISP.MI', ('Intesa tra governo e sindacati sul contratto', 'Ansa'), ('Intesa Sanpaolo, utile in crescita', 'Ansa')) == ['Intesa Sanpaolo, utile in crescita'], 'Intesa: non ogni accordo')
chk(tiene('Lazio', 'SSL.MI', ('Regione Lazio, bilancio approvato', 'Ansa'), ('Lazio, Lotito e lo stadio: il titolo corre', 'Ansa')) == ['Lazio, Lotito e lo stadio: il titolo corre'], 'Lazio: la squadra, non la regione')
r = tiene('Nomenuovo', 'X.MI', *[('Nomenuovo %s sul campo numero %d %s' % (a, i, b), 'Gazzetta') for i, (a, b) in enumerate((('vince', 'rosso'), ('perde', 'giallo'), ('pareggia', 'verdissimo'), ('festeggia', 'azzurro'), ('allenamento', 'mattutino'), ('trasferta', 'lunghissima')))], ('Nomenuovo, ricavi in calo nel trimestre', 'Ansa'))
chk(r == ['Nomenuovo, ricavi in calo nel trimestre'], 'nome ambiguo mai visto: se ne accorge da solo %s' % r)
chk(not tiene('Moncler', 'MONC.MI', ('BPA CW CALL Moncler SpA 30 E 230327', 'Borsa Italiana'), ('Moncler S.p.A.: prezzo obiettivo e consensus degli analisti', 'MarketScreener')), 'pagine fisse e certificati: non sono notizie')
# --- candele
base = [(100 + i, 102 + i, 99 + i, 101 + i) for i in range(20)]; mk = lambda B: [[b[k] for b in B] for k in range(4)]
chk(C.pattern_at(*mk(base + [(120, 126, 119.9, 120.4)]), 20) == 'star' and C.pattern_at(*mk(base + [(120, 120.6, 119.99, 120.05)]), 20) != 'star', 'stella cadente: dopo un rialzo sì, su una seduta minuscola no')
giu = [(200 - i, 201 - i, 198 - i, 199 - i) for i in range(20)]; chk(C.pattern_at(*mk(giu + [(180, 186, 179.9, 180.4)]), 20) != 'star', 'dopo un ribasso la stessa forma non è una stella cadente')
chk(C.nome_corto('Vanguard LifeStrategy 40% azioni (accumulazione)') == 'Vanguard LifeStrategy 40% azioni' and C.nome_corto('iShares Euro Inflation Linked Govt Bond UCITS') == 'iShares Euro Inflation Linked Govt', 'nomi tagliati a parola intera')
# --- memoria dei bilanci: il giro a vuoto del 26/12/2026
import aziende as A
iso = now.isoformat(); vec = (now - timedelta(days=20)).isoformat(); F = {'rev': 5, 'gm': 40, 'cash': True}; rw = lambda t, f=None, tot=60: {'t': t, 's': 'Tech', 'n': t, 'fund': f, 'fundAt': iso if f else None, 'x': {}, 'sc': {'total': tot}, 'm': {'price': 10, 'sma200': 5}}
RW = {t: rw(t, f, k) for t, f, k in (('IN', F, 80), ('USCITO', F, 30), ('NUOVO', None, 70), ('MIO', F, 90), ('MIO2', None, 95))}; me = A.memoria(RW, {'IN', 'NUOVO'}, {}, {'USCITO': {'fund': F}, 'MIO': {'fund': F, 'priv': True}}, {'MIO2'}, now)
chk(set(me['t']) == {'IN', 'USCITO'} and me['next'] == ['NUOVO'], 'chi esce dall\'elenco resta in memoria, i titoli solo tuoi mai %s' % me)
cm = A.con_memoria({'IN': {'t': 'IN', 's': 'Tech'}}, {'t': {**me['t'], 'VECCHIO': {'fund': F, 'fundAt': vec}}}, now); chk(cm['IN']['fund'] == F and cm['USCITO']['fund'] == F and 'VECCHIO' not in cm, 'la memoria riempie i vuoti e scade dopo 12 giorni')
V = []; A.prepara({'IN': {'s': 'Tech'}}, ['MIO'], now, lambda t: V.append(t) or {'cal': True}, prossimi=['NUOVO', 'IN', 'MIO']); chk(V == ['IN', 'MIO', 'NUOVO'], 'prima l\'elenco, poi i tuoi, poi i prossimi')
# --- storia a parte
S.STORIA.clear(); S.STORIA.update({'EXO.AS': {'c': [1]}, 'PRIVATO': {'c': [1]}}); d = Path('/tmp/prova_s'); n = S.storia_scrivi([{'t': 'EXO.AS', 'spark': [1]}, {'t': 'ENI.MI', 'c': [1]}], d); chk(n == 1 and [f.name for f in d.iterdir()] == ['EXO.AS.json'], 'solo i titoli già pubblici: la lista privata non esce')
W = Path('/tmp/prova_borse'); shutil.rmtree(W, ignore_errors=True); W.mkdir(); [shutil.copy(QUI / f, W) for f in ('index.html', 'sw.js', 'manifest.webmanifest', 'icon.svg')]; (W / 'data/s').mkdir(parents=True)
P = [round(60 + i * .05 + (i % 7) * .3, 2) for i in range(300)]; (W / 'data/s/EXO.AS.json').write_text(json.dumps({'c': P, 'h': [p + 1 for p in P], 'l': [p - 1 for p in P], 'v': [1000] * 300, 'd0': '2025-10-29', 'dg': [1] * 299}))
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(W)); H.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8986), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
CLK = "(()=>{const R=Date,off=R.UTC(2026,11,26,22,40,0)-R.now();class D extends R{constructor(...a){if(a.length)super(...a);else super(R.now()+off)}static now(){return R.now()+off}};window.Date=D})()"
with sync_playwright() as p:
    b = p.chromium.launch(); er = []; pg = b.new_context(viewport={'width': 360, 'height': 780}, device_scale_factor=2, service_workers='block').new_page(); pg.on('pageerror', lambda e: er.append(str(e))); pg.add_init_script(CLK); pg.goto('http://127.0.0.1:8986/index.html?nointro'); pg.wait_for_timeout(1500); ev = pg.evaluate
    M = ev("Object.fromEntries(Object.entries(MKT_DAYS).map(([k,v])=>[k,Object.keys(v).filter(d=>v[d]===0).sort()]))"); NM = ev("Object.fromEntries(MKT_RULES.map(r=>[r[4],String(r[0])]))")
    suf = {v: ('US' if v == 'USA' else re.search(r'\\.([A-Z]{1,2})', k).group(1)) for v, k in NM.items()}; diff = [v for v, s in suf.items() if s in S.CHIUSO and sorted(S.CHIUSO[s]) != [x for x in M.get(v, []) if x >= min(S.CHIUSO[s])] and sorted(x for x in S.CHIUSO[s] if x >= '2026-12-24') != M.get(v)]
    chk(not diff and len(S.CHIUSO) >= 16, 'feste uguali tra app e programma %s' % diff); chk(ev("['A.AS','A.PA','A.MI','A.L','A.T','A.DE'].map(t=>mktStatus(t).name).join()") == 'Amsterdam,Parigi,Milano,Londra,Tokyo,Francoforte', 'nome della Borsa')
    chk(ev("['EXO.AS','ENI.MI','SAP.DE','SHEL.L','7203.T','AAPL'].map(lastSessionOf).join()") == '2026-12-24,2026-12-23,2026-12-23,2026-12-24,2026-12-25,2026-12-24', 'ultima seduta: %s' % ev("['EXO.AS','ENI.MI','SAP.DE','SHEL.L','7203.T','AAPL'].map(lastSessionOf).join()")); chk('mar' in ev("mktStatus('SHEL.L').next"), 'Londra lunedì 28 è chiusa: riapre martedì')
    ev("P=>{const b=state.items.find(i=>i.s!=='ETF'&&i.c),x=Object.assign({},b,{t:'EXO.AS',n:'Exor',s:'Europa',asof:'2026-12-24',spark:P.slice(-60),m:Object.assign({},b.m,{price:P[299]})});['c','h','l','v','d0','dg','dq'].forEach(k=>delete x[k]);state.items.unshift(x,Object.assign({},x,{t:'SSL.MI',n:'Lazio',asof:'2026-12-23'}));openSheet('EXO.AS')}", P); pg.wait_for_timeout(900)
    t = ev("$('sheetBody').innerText"); chk('Mercato Amsterdam' in t and 'più vecchia' not in t and ev("!!document.querySelector('#ichHost svg,#ichHost canvas')") and ev("state.items[0].c.length") == 300 and '1A' in t, 'Exor: Amsterdam, nessun falso allarme, grafico intero'); pg.screenshot(path='/tmp/exor.png')
    chk('squadra di calcio' not in t, 'nessun avviso calcio su Exor'); ev("openSheet('SSL.MI')"); pg.wait_for_timeout(500); t = ev("$('sheetBody').innerText"); chk('squadra di calcio' in t and 'prezzo limite' in t and 'Ultimi 60 giorni' in t, 'Lazio: avviso; storia assente: resta il grafico breve'); chk(ev("Object.keys(CALCIO).sort().join()") == ','.join(sorted(S.CALCIO)), 'squadre uguali tra app e programma'); chk(ev("(()=>{const m={price:100,sma50:99,sma200:80,rsi:45,high20:105,volRatio:1,atr:2},f={rev:30,gm:70,cash:true};return[prepItem({t:'JUVE.MI',s:'Milano',m,fund:f}).sc.signal,prepItem({t:'ENI.MI',s:'Milano',m,fund:f}).sc.signal]})()") == ['WATCH', 'ENTRA'], 'squadre: mai DA VALUTARE'); chk(not er, 'nessun errore %s' % er[:2])
print('TUTTO OK' if not bad else 'ERRORI'); sys.exit(1 if bad else 0)
