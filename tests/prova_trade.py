"""Trade Republic: lettura dell'elenco, codici di borsa, titoli aggiunti alla scansione, ricerca e filtro nell'app."""
import sys, os, io, json, threading, http.server, functools
from datetime import datetime, timezone
import pandas as pd
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
import scan as S, trade as T
P = ['TRADING UNIVERSE\nTRADING UNIVERSE -\nStocks\nISIN Name____\nUS67066G1040 NVIDIA\nNL0011585146 Ferrari\n', 'TRADING UNIVERSE\nJP3435000009 Sony\nUS67066G1040 NVIDIA\n', 'TRADING UNIVERSE -\nETFs\nISIN Name\nIE00BMVB5P51 LifeStrategy 60% Equity EUR (Acc)\n']
chk(T.righe(P) == [('US67066G1040', 'NVIDIA', 'A'), ('NL0011585146', 'Ferrari', 'A'), ('JP3435000009', 'Sony', 'A'), ('IE00BMVB5P51', 'LifeStrategy 60% Equity EUR (Acc)', 'E')], 'elenco: ISIN, nome e tipo, senza doppioni')
C = lambda i, k, *q, n=(): T.candidati(i, k, list(q), set(n))
chk(C('US67066G1040', 'A', 'US:NVDA', 'UW:NVDA', 'GY:NVD')[0] == 'NVDA' and C('NL0011585146', 'A', 'UN:RACE', 'IM:RACE')[0] == 'RACE.MI' and C('JP3435000009', 'A', 'JT:6758') == ['6758.T'] and C('KYG875721634', 'A', 'HK:700')[0] == '0700.HK', 'codici: USA, Milano, Tokyo, Hong Kong')
chk(C('DK0062498333', 'A', 'DC:NOVOB', 'UN:NVO')[0] == 'NOVO-B.CO' and C('GB0007980591', 'A', 'LN:BP/')[0] == 'BP.L' and C('US0846707026', 'A', 'UN:BRK/B') == ['BRK-B'] and C('IE00BMVB5P51', 'E', 'GY:V60A', 'IM:VNGA60')[0] == 'VNGA60.MI', 'codici con lettere di classe e ETF a Milano')
chk(C('US9286624021', 'A', 'US:VWAGY') == [] and C('NL0011585146', 'A', 'UN:RACE', 'IM:RACE', n=('RACE',))[0] == 'RACE', 'niente mercati secondari; vale prima il codice che l\'app usa già')
chk(T.scegli(['A.MI', 'B'], {'A.MI': 2, 'B': 400}) == ('B', 400) and T.scegli(['A.MI', 'B'], {'A.MI': 60, 'B': 900}) == ('A.MI', 60) and T.scegli(['A'], {}) == ('', 0), 'si sceglie la borsa dove si scambia davvero')
class R(io.BytesIO):
    headers = {'ratelimit-remaining': '9'}
    def __enter__(s): return s
    def __exit__(s, *a): pass
f = T.figi(['US67066G1040', 'XX'], aprire=lambda q, timeout: R(json.dumps([{'data': [{'exchCode': 'UW', 'ticker': 'NVDA'}, {'exchCode': 'ZZ', 'ticker': 'X'}]}, {'warning': 'No identifier found.'}]).encode())); chk(f == {'US67066G1040': ['UW:NVDA'], 'XX': []}, 'traduzione ISIN')
d = pd.bdate_range(end=datetime.now(timezone.utc).date(), periods=20); v = T.scambi(['A.T', 'B'], lambda b: pd.concat({k: pd.DataFrame({'A.T': [1000.] * 20}, index=d) for k in ('Close', 'Volume')}, axis=1), pausa=0); chk(v == {'A.T': 0.01, 'B': -1}, 'scambi in dollari, codici muti scartati %s' % v)
gir = {'n': 0}
def lento(b):
    gir['n'] += 1; k = ['A.T'] if gir['n'] > 1 else []; return pd.concat({c: pd.DataFrame({x: [1000.] * 20 for x in k}, index=d) for c in ('Close', 'Volume')}, axis=1) if k else pd.DataFrame()
v = T.scambi(['A.T', 'B'], lento, lambda: gir['n'] == 1, attesa=0, pausa=0); chk(v == {'A.T': 0.01, 'B': -1} and gir['n'] == 2, 'fonte che chiede di rallentare: si riprova, senza segnare titoli buoni come senza prezzi %s' % v)
import logging; sp = T.Spia(); lg = logging.getLogger('yfinance'); lg.addHandler(sp); lg.error("['X']: YFRateLimitError('Too Many Requests')"); chk(sp.scattata() and not sp.scattata(), 'si accorge del limite di richieste'); lg.error('possibly delisted'); chk(not sp.scattata(), 'e non lo confonde con altri errori'); lg.removeHandler(sp)
v = T.scambi(['A.T'], lambda b: None, attesa=0, pausa=0); chk(v == {}, 'fonte ferma: il codice resta da leggere')
chk(S.load_trade({'at': 'x', 'i': [['US67066G1040', 'NVIDIA', 'A', 'NVDA', 20000]]}) == 0, 'elenco costruito a metà: ignorato')
doc = {'v': 2, 'at': '2026-12-25T15:00:00+00:00', 'i': [['US67066G1040', 'NVIDIA', 'A', 'NVDA', 20000], ['JP3435000009', 'Sony', 'A', '6758.T', 150], ['JP3633400001', 'Toyota', 'A', '7203.T', 1], ['IE00B4L5Y983', 'iShares Core MSCI World USD (Acc)', 'E', 'SWDA.MI', 60], ['IE00B579F325', 'Invesco Physical Gold', 'E', 'SGLD.MI', 9],
     ['IE00BYTYHS72', 'Lev MSCI USA Daily 2x Leveraged', 'E', 'CL2X.MI', 9], ['US0378331005', 'Apple', 'A', '', 0], ['XX', 'rotto', 'A', 'ZZ', 1], ['corto']]}
chk(S.load_trade(doc) == 6 and S.TRADE['NVDA'][0] == 'US67066G1040', 'elenco letto, righe rotte ignorate'); uni = {'NVDA': 1, 'SWDA.MI': 1}; S.add_trade(lambda t, n, s: uni.setdefault(t, (t, n, s)), uni)
chk(set(uni) == {'NVDA', 'SWDA.MI', '6758.T', 'SGLD.MI'} and S.TRADE_NEW == {'6758.T'} and S.ETF_CLASS['SGLD.MI'] == 'Materie prime', 'entrano azioni ed ETF scambiati, non quelli a leva o fermi: %s' % sorted(uni))
chk([S.classe_etf(n) for n in ('LifeStrategy 60% Equity', 'EUR Overnight Rate Swap', 'EUR Corp Bond Short Duration', 'S&P 500 2x Inverse', 'Gold Miners', 'Physical Gold', 'Bitcoin ETP', 'Rare Earth & Strategic Metals', 'CMCI Composite')] == ['Bilanciati', 'Monetario', 'Obbligazioni', None, 'ETF azionari', 'Materie prime', 'Cripto', 'ETF azionari', 'Materie prime'], 'classe dal nome')
S.load_trade({**doc, 'alias': {'STLAM.MI': 'NL00150001Q9', 'NVDA': 'US67066G1040', 'X': 'rotto'}, 'i': doc['i'] + [['NL00150001Q9', 'Stellantis', 'A', 'STLA', 500]]}); u2 = {'STLAM.MI': 1}; S.add_trade(lambda t, n, s: u2.setdefault(t, n), u2); chk(S.TRADE_ALIAS == {'STLAM.MI': 'NL00150001Q9'} and 'STLA' not in u2, 'stesso ISIN con altro codice: riconosciuto e non aggiunto due volte')
S.EXTRA.add('PICC.MI'); chk(S.storia_minima('PICC.MI', pd.DataFrame({'Close': [1.] * 50, 'Volume': [1.] * 50})) == 40, 'un titolo che segui si analizza anche se poco scambiato'); S.EXTRA.clear(); S.load_trade({'v': 2, 'i': []})
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); H.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8952), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto('http://127.0.0.1:8952/index.html?nointro'); pg.wait_for_timeout(1300); ev = pg.evaluate; ev("radView('tit')")
    chk(ev("$('trOnly').hidden") and ev("document.querySelectorAll('#radarList .item').length") > 5, 'senza elenco: nessun filtro, tutto come prima')
    chk(ev("(()=>{state.items.forEach((x,i)=>{if(i%2)x.tr=1});state.plan.prof={bk:'fi'};state.shown=400;renderRadar();return $('trOnly').hidden&&document.querySelectorAll('#radarList .item').length===state.items.length&&!$('fltSum').textContent.includes('Republic')&&!idBlock(state.items[2]).includes('Republic')})()"), 'con un altro broker: niente filtro e niente titoli nascosti'); ev("(()=>{$('pBk').value='tr';profBk()})()"); chk('solo Trade Republic' in ev("$('fltSum').textContent"), 'filtro acceso: lo si legge anche a riquadro chiuso'); ev("$('fltBox').open=true")
    n = ev("(()=>{state.items.forEach((x,i)=>{if(i%2)x.tr=1});state.items.find(x=>!x.tr).dom='CRYPTO';state.shown=400;renderRadar();return[state.items.filter(x=>x.tr||x.dom==='CRYPTO').length,document.querySelectorAll('#radarList .item').length,$('trOnly').innerText]})()"); chk(n[0] == n[1] and 'nascosti' in n[2], 'di base si vedono solo i titoli di Trade Republic %s' % n)
    chk(ev("[...document.querySelectorAll('#radarList .item')].every(e=>{const l=e.querySelector('.badge').className.match(/b-([A-Z]+)/)[1],c=e.className.match(/s-([A-Z]+)/)[1];return l===c})"), 'bordo dello stesso colore dell\'etichetta')
    if len(sys.argv) > 1: ev("$('trOnly').scrollIntoView()"); pg.wait_for_timeout(200); pg.screenshot(path=sys.argv[1])
    pg.click('#trOnly'); chk(ev("(state.shown=999,renderRadar(),document.querySelectorAll('#radarList .item').length)===state.items.length&&lsGet('ar_tr',true)===false"), 'un tocco e tornano tutti, se lo ricorda')
    ev("""()=>{state.index=[];state.tradeAt='2026-12-25';state.trade=[['JP3633400001','Toyota','A','7203.T',300],['US8923313071','Toyota Motor (ADR)','A','TM',50],['JP3635400009','Toyota Boshoku','A','',0],['IE00B579F325','Invesco Physical Gold','E','SGLD.MI',9],['US0000000000','<img src=x onerror=1>','A','XX',1]];state.watch=[];$('q').value='toyota';$('q').dispatchEvent(new Event('input'))}"""); pg.wait_for_timeout(200)
    t = ev("$('idxBox').innerText"); chk('Su Trade Republic' in t and t.index('7203.T') < t.index('TM\\n' if 'TM\\n' in t else 'TM') and 'senza prezzi' in t and '25/12' in t, 'ricerca: trova i titoli di Trade Republic')
    if len(sys.argv) > 1: pg.screenshot(path=sys.argv[1].replace('.png', '2.png'))
    pg.click('[data-idx-follow="7203.T"]'); chk(ev("state.watch.some(w=>w.t==='7203.T')") and 'Seguito' in ev("$('idxBox').innerText"), 'Segui lo mette in watchlist')
    ev("$('q').value='img src';$('q').dispatchEvent(new Event('input'))"); chk(ev("!document.querySelector('#idxBox img')"), 'nomi strani: solo testo')
    ev("$('q').value='JP3635400009';$('q').dispatchEvent(new Event('input'))"); chk('Toyota Boshoku' in ev("$('idxBox').innerText"), 'si cerca anche per ISIN')
    chk(ev("idBlock(Object.assign({},state.items[1],{tr:1})).includes('Si trova su Trade Republic')&&idBlock(Object.assign({},state.items[2],{tr:0,dom:''})).includes('Non risulta')&&idBlock(Object.assign({},state.items[2],{tr:0,dom:'CRYPTO'})).includes('a parte')"), 'scheda: dice se c\'è')
    ev("(()=>{const y=state.items.find(i=>i.s==='ETF'&&i.c),x=Object.assign({},y,{t:'SGLD.MI',n:'Oro',tr:1,spark:y.c.slice(-60)});delete x.c;delete x.h;delete x.l;delete x.v;state.items.push(x);openSheet('SGLD.MI')})()"); pg.wait_for_timeout(300); chk('undefined' not in ev("$('sheetBody').innerText") and 'NaN' not in ev("$('sheetBody').innerText"), 'ETF con scheda leggera: si apre bene')
    chk(ev("mktRule('7203.T')[4]==='Tokyo'&&curOf('0700.HK')==='HK$'&&tvSymbol('7203.T')==='TSE:7203'"), 'borse nuove: orari, valuta, grafico'); chk(ev("document.documentElement.scrollWidth<=innerWidth"), 'niente fuori schermo'); chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
