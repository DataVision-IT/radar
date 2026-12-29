"""Sedute saltate dalla fonte (variazione del giorno falsa), confronto dei segnali con tutti i titoli, festività, scheda in stile quotazione."""
import sys, os, json, threading, http.server, functools, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scanner'))
import pandas as pd, scan, gem
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
U = lambda d, h, mi=0: dt.datetime(2026, 12, d, h, mi, tzinfo=dt.timezone.utc)
bd = [d.strftime('%Y-%m-%d') for d in pd.bdate_range('2026-01-05', '2026-12-22') if d.strftime('%Y-%m-%d') not in scan.CHIUSO['MI'] | scan.CHIUSO['US']]
def ser(days, last): c = [100.0] * (len(days) - len(last)) + last; return {k: list(c) for k in 'ohlc'} | {'v': [1000] * len(c), 'd': list(days)}
# il caso vero: SWDA 127,70 (17/12), manca il 18 (130,16), 130,57 il 21
full = bd[:bd.index('2026-12-21') + 1]; hole = [d for d in full if d != '2026-12-18']
S = {'SWDA.MI': ser(hole, [127.70, 130.57]), 'ENI.MI': ser(full, [24.0, 24.1, 24.2]), 'NVDA': ser(full, [137.0, 141.22, 141.44])}
chk(scan.missing_days(S, U(22, 9)) == {'SWDA.MI': ['2026-12-18']}, 'trova la seduta mancante, solo dove manca (%s)' % scan.missing_days(S, U(22, 9)))
chk('2026-12-22' not in str(scan.missing_days(S, U(22, 9))) and scan.missing_days({'ENI.MI': S['ENI.MI']}, U(22, 17)) == {'ENI.MI': ['2026-12-22']}, 'la seduta di oggi conta solo a borsa chiusa')
chk(scan.missing_days({'ENI.MI': S['ENI.MI']}, U(25, 12)).get('ENI.MI') == ['2026-12-22', '2026-12-23'], '24 e 25 dicembre a Milano: festivi, non mancanti')
def hours(day, last):
    i = pd.date_range(day + ' 09:00', periods=9, freq='60min', tz='Europe/Rome'); c = [last - 1 + k / 8 for k in range(9)]
    return pd.DataFrame({'Open': c, 'High': [x + .1 for x in c], 'Low': [x - .1 for x in c], 'Close': c, 'Volume': [10.0] * 9}, index=i)
H = pd.concat({'SWDA.MI': hours('2026-12-18', 130.16)}, axis=1)
R = scan.repair_days({'SWDA.MI': json.loads(json.dumps(S['SWDA.MI']))}, now=U(22, 9), loader=lambda p: H)['SWDA.MI']
chk(R['d'] == full and R['c'][-2:] == [130.16, 130.57] and 'dq' not in R and len({len(R[k]) for k in 'ohlcvd'}) == 1, 'seduta ricostruita al posto giusto: ora lunedi fa %+.2f%% invece di +2,25%%' % ((R['c'][-1] / R['c'][-2] - 1) * 100))
B = scan.repair_days({'SWDA.MI': json.loads(json.dumps(S['SWDA.MI']))}, now=U(22, 9), loader=lambda p: H * 3)['SWDA.MI']
chk(B['d'] == hole and '18/12' in B['dq'][0], 'dato di riparazione assurdo: rifiutato, e la scheda lo dichiara (%s)' % B['dq'])
def boom(p): raise RuntimeError('rete')
chk('dq' in scan.repair_days({'SWDA.MI': json.loads(json.dumps(S['SWDA.MI']))}, now=U(22, 9), loader=boom)['SWDA.MI'], 'rete assente: nessun errore, avviso nella scheda')
i = pd.DatetimeIndex(pd.to_datetime(full)); df = pd.DataFrame({k: [100.0] * len(full) for k in ('Open', 'High', 'Low', 'Close', 'Volume')}, index=i); df.iloc[-2, 4] = float('nan')
scan.STALE_DAYS = 9999      # le date finte di questa prova sono ferme a dicembre 2026
chk(scan.series_from_df(df, ['SWDA.MI'])['SWDA.MI']['d'][-2] == '2026-12-18', 'seduta senza volume: non viene piu buttata')
# confronto con tutti
def stock(k, up): s = ser(full, [100.0, 100, 100, 100, 100, 100 + k]); s['c'][:-6] = [80.0 if up else 130.0] * (len(full) - 6); s['l'] = list(s['c']); return s
rows = {'S%d' % k: {'t': 'S%d' % k, 's': 'Tech', 'sc': {'signal': 'NO', 'total': 1}, 'm': {}, 'ser': stock(k % 11, k % 2 == 0)} for k in range(300)}
rows = {('A' + chr(65 + k // 26) + chr(65 + k % 26)): {**v, 't': 'A' + chr(65 + k // 26) + chr(65 + k % 26)} for k, v in enumerate(rows.values())}
rows['SPY'] = {'t': 'SPY', 's': 'ETF', 'sc': {'signal': 'NO', 'total': 1}, 'm': {}, 'ser': ser(full, [100.0] * 6)}
T = list(rows)[:22]; log = [{'t': t, 'd': '2026-12-14', 'p': 100, 'sc': 80, 'ac': 'Azioni', 'rg': 'x', 'r': .05, 'res': {}} for t in T]
g = scan.signals_update({'log': log}, rows, 'x', now=U(21, 22, 7)); v = g['vsAll']['5']; b = g['base']['2026-12-14']['5']
chk(b['n'] == 300 and b['med'] == 5.0 and b['nu'] and b['nd'], 'titolo mediano fra 300 azioni: %s' % b)
chk(v['n'] == 22 and v['diff'] == 0.0 and v['beat'] == round(100 * 10 / 22), 'segnali scelti a caso: circa meta batte la mediana (%s)' % v)
g2 = scan.signals_update(json.loads(json.dumps(g)), {k: x for k, x in list(rows.items())[:50]} | {'SPY': rows['SPY']}, 'x', now=U(21, 22, 7))
chk(g2['base'] == g['base'], 'confronto gia calcolato: resta fisso'); chk(scan.signals_update({'log': log[:2]}, dict(list(rows.items())[:50]) | {'SPY': rows['SPY']}, 'x', now=U(21, 22, 7))['vsAll']['5'] is None, 'meno di 200 titoli: nessun confronto')
P = "".join("<div>%s</div>" % x for x in ["Eni", "24,445", "+1,26%", "Fase:", "Continuous", "Ultimo Contratto:", "22/12/26  12.10.42", "Max oggi", "24,58", "Min oggi", "24,245", "Codice Isin", "IT0003132476", "Codice Alfanumerico", "ENI"])
q = gem.parse(P, "IT0003132476"); chk(q['hi'] == 24.58 and q['lo'] == 24.245, 'Milano: minimo e massimo di oggi')
# --- app
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8915), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
CLK = """(()=>{const R=Date,off=R.UTC(2026,11,22,15,30,0)-R.now();class D extends R{constructor(...a){if(a.length)super(...a);else super(R.now()+off)}static now(){return R.now()+off}};window.Date=D;localStorage.setItem('ar_fh','k'.repeat(40));
window.WebSocket=class{constructor(){this.readyState=1;window.__w=this;this.sent=[]}send(m){this.sent.push(m)}close(){}}})()"""
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 1000}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    now = int(dt.datetime(2026, 12, 22, 15, 29, 50, tzinfo=dt.timezone.utc).timestamp())
    def route(r):
        u = r.request.url
        d = {"c": 150.0, "pc": 148.5, "h": 151.2, "l": 146.1, "t": now} if '/quote' in u else {"marketCapitalization": 2125000.0, "currency": "USD"} if 'profile2' in u else [
            {"headline": "Anthropic, prima <img src=x onerror=window.__pwn=1>", "url": "https://example.com/a", "source": "Fonte", "datetime": now - 600}, {"headline": "Cattiva", "url": "javascript:alert(1)", "source": "x", "datetime": now}, {"headline": "Anthropic, seconda notizia", "url": "https://example.com/b", "source": "Altra", "datetime": now - 7200}]
        r.fulfill(status=200, content_type="application/json", headers={"Access-Control-Allow-Origin": "*"}, body=json.dumps(d))
    pg.route("https://finnhub.io/**", route); pg.add_init_script(CLK); pg.goto('http://127.0.0.1:8915/index.html?nointro'); pg.wait_for_timeout(5500); ev = pg.evaluate
    ev("""(n)=>{const b=state.items.find(i=>i.c&&i.c.length>200),c=b.c.map(v=>v/b.c[b.c.length-1]*148.5);state.items.unshift(Object.assign({},b,{t:'ANT',n:'Anthropic',asof:'2026-12-21',dq:[],c,m:Object.assign({},b.m,{price:148.5,chg1d:-4.24})}));
      const t=[],k=[];for(let i=0;i<12;i++){t.push(n-3600+i*300-300);k.push(147+Math.sin(i)*1.4)}state.quotes={q:{ANT:{p:k[11],pc:148.5,at:new Date((n-600)*1000).toISOString(),hi:151,lo:146.4,i:{d:'2026-12-22',t,c:k}}}};state.ich={r:'1G',sma:false,vol:false};openSheet('ANT')}""", now)
    pg.wait_for_timeout(3500); tx = ev("$('sheetBody').textContent")
    chk('+1,50 (+1,01%)' in ev("$('shChg').textContent") and '$' in tx, 'intestazione: variazione in valore, in percentuale e valuta (%s)' % ev("$('shChg').textContent"))
    chk('minimo e massimo di oggi' in tx and '146,10' in tx and '151,20' in tx and '52 settimane' in tx, 'minimo e massimo di oggi e 52 settimane')
    chk('2.125 miliardi $' in tx, 'capitalizzazione'); chk('seconda notizia' in tx and 'Cattiva' not in tx and not ev("window.__pwn") and ev("document.querySelectorAll('#shNews img').length") == 0, 'notizie mostrate, link e testi ostili neutralizzati')
    chk(ev("(()=>{const g=document.querySelector('#ichHost .ich')._g;return g.v[g.n-1]})()") == 150, 'grafico: arriva al prezzo in alto')
    ev("__w.onmessage({data:JSON.stringify({type:'trade',data:[{s:'ANT',p:151.5,t:Date.now()}]})})"); pg.wait_for_timeout(1300)
    chk(ev("(()=>{const g=document.querySelector('#ichHost .ich')._g;return g.v[g.n-1]})()") == 151.5 and '151,50' in ev("$('shRg').textContent") and ev("$('shEco').classList.contains('eco-u')&&document.querySelectorAll('#ichHost .ecor').length===2"), 'nuovo scambio in salita: grafico e massimo si aggiornano, eco verde accanto al prezzo e sul grafico')
    pg.wait_for_timeout(150); pg.screenshot(path='/tmp/eco_1.png')
    ev("__w.onmessage({data:JSON.stringify({type:'trade',data:[{s:'ANT',p:151.2,t:Date.now()}]})})"); pg.wait_for_timeout(1300)
    chk(ev("$('shEco').classList.contains('eco-d')&&!$('shEco').classList.contains('eco-u')"), 'scambio in discesa: eco rossa')
    n0 = ev("document.querySelector('#ichHost .ecor')&&(document.querySelector('#ichHost .ecor').__m=1)"); ev("paintPx()"); chk(ev("document.querySelector('#ichHost .ecor').__m") == 1, 'prezzo fermo: nessuna eco nuova')
    ev("__w.onmessage({data:JSON.stringify({type:'trade',data:[{s:'ANT',p:151.5,t:Date.now()}]})})"); pg.wait_for_timeout(1300)
    pg.screenshot(path='/tmp/inv_1.png'); ev("state.ich.r='1M';ichRender(document.querySelector('#ichHost .ich'))")
    chk(ev("(()=>{const g=document.querySelector('#ichHost .ich')._g;return g.v[g.n-1]})()") == 151.5, 'anche 1M arriva al prezzo di adesso')
    # orari speciali
    op = lambda t, d, hh, mm: ev("a=>mktStatus(a[0],new Date(Date.UTC(2026,11,a[1],a[2],a[3]))).open", [t, d, hh, mm])
    chk(not op('ENI.MI', 24, 10, 0) and op('ENI.MI', 23, 10, 0) and op('NVDA', 24, 17, 30) and not op('NVDA', 24, 18, 5) and not op('NVDA', 25, 16, 0) and not op('SAP.DE', 25, 10, 0), 'festivi: Milano chiusa il 24, Wall Street fino alle 19 italiane, tutti chiusi a Natale')
    chk('alle 19:00' in ev("mktSoon('NVDA')") and 'gio 24/12 chiusa per festività' in ev("mktSoon('ENI.MI')"), 'avviso in anticipo (%s)' % ev("mktSoon('NVDA')"))
    ev("closeSheet();state.sig={since:'2026-12-14',total:373,horizons:[5,20,60],summary:{'5':{n:106,pos:59,med:.89,exc:-4.46,stop:13}},byClass:{},log:[{t:'ABBV',d:'2026-12-14',sc:80,res:{'5':[.26,-4.96,0]}}],vsAll:{'5':{n:92,diff:-1.2,beat:41,days:1,med:2.1,up:1.4,dn:3.9,nall:4300}}};renderLive();document.querySelector('#liveCard details').open=true;document.querySelector('#liveCard').scrollIntoView()"); pg.wait_for_timeout(300); pg.screenshot(path='/tmp/inv_2.png')
    chk('sceglie meglio del caso?' in ev("$('liveCard').textContent") and '41%' in ev("$('liveCard').textContent") and 'ancora presto' in ev("$('liveCard').textContent"), 'prova dal vivo: confronto con tutti i titoli')
    # guadagno medio per segnale: 6 su 8 riusciti (+1) ma due perdite da -5 = media negativa
    ev("""state.sig.log=[1,1,1,1,1,1,-5,-5].map((r,i)=>({t:'A'+i,d:'2026-12-'+(22+i%2),sc:80,ac:'Azioni',v:2,res:{'5':[r,r-1,0]}})).concat([2,2,2,-1,-1].map((r,i)=>({t:'B'+i,d:'2026-12-14',sc:80,ac:'Azioni',res:{'5':[r,null,0]}})),[{t:'E',d:'2026-12-22',sc:80,ac:'ETF',v:2,res:{'5':[99,99,0]}},{t:'X',d:'2026-12-22',sc:1,ac:'Azioni',v:2,res:{'5':['<b>',{},0]}},null].filter(Boolean));renderLive()""")
    m = ev("mediaCalc(state.sig.log,2,5)"); chk(m['n'] == 8 and m['win'] == 75 and m['avg'] == -.5 and m['ex'] == -1.5 and round(m['be'], 1) == 83.3 and m['days'] == 2, 'media per segnale: solo azioni, regola nuova, valori rovinati ignorati (%s)' % m)
    q = ev("$('liveCard').textContent"); chk('Quanto resta in media' in q and '\u22120,5%' in q and '83%' in q and '\u22120,9%' in q and 'Regola vecchia' in q and '8 casi in 2 giorni' in q and '500 ha fatto meglio di 1,5 punti' in q, 'media per segnale: tabella, pareggio e costi')
    ev("document.querySelector('#liveCard details').open=true"); chk(ev("(()=>{const t=$('mbT');return !t||t.scrollWidth<=t.parentElement.clientWidth+1})()"), 'la tabella ci sta nello schermo')
    ev("state.sig.log=state.sig.log.slice(0,4);renderLive()"); chk('Quanto resta in media' not in ev("$('liveCard').textContent"), 'meno di 5 casi: nessuna media')
    ev("state.sig.vsAll={'5':{n:'<b>',diff:null,beat:{}}};renderLive()"); chk('sceglie meglio' not in ev("$('liveCard').textContent"), 'confronto rovinato: nascosto')
    chk(ev("document.documentElement.scrollWidth") <= 390, 'nessuno scorrimento laterale'); chk(not errs, 'nessun errore JS %s' % errs[:2]); b.close()
# tutta la borsa senza la chiusura di ieri: si ricostruiscono tutti i titoli, non solo i primi 400
import datetime as _dt, pandas as _pd, string as _s
_now = _dt.datetime(2026, 12, 23, 14, 0, tzinfo=_dt.timezone.utc); _D = [x.strftime('%Y-%m-%d') for x in _pd.bdate_range('2026-11-27', '2026-12-21')]
_N = [a + b + c for a in 'BCDFG' for b in _s.ascii_uppercase for c in 'QRSTUV'][:700]; _S = {t: {'o': [50.0] * len(_D), 'h': [51.0] * len(_D), 'l': [49.0] * len(_D), 'c': [50.0] * len(_D), 'v': [1000] * len(_D), 'd': list(_D)} for t in _N}; _P = []
def _ld(p, per='1mo'):
    _P.append((len(p), per)); ix = _pd.date_range('2026-12-22 09:30', periods=7, freq='60min', tz='America/New_York'); one = _pd.DataFrame({'Open': 50.0, 'High': 52.0, 'Low': 50.0, 'Close': 51.5, 'Volume': 100.0}, index=ix)
    return _pd.concat({t: one for t in p}, axis=1)
_R = scan.repair_days(_S, now=_now, loader=_ld); _ok = all(s['d'][-1] == '2026-12-22' and s['c'][-1] == 51.5 and not s.get('dq') for s in _R.values()) and all(k == '5d' for _, k in _P)
print(('ok   ' if _ok else 'FAIL ') + 'ieri manca a tutta la borsa: ricostruiti %d titoli su %d in %d letture' % (sum(s['d'][-1] == '2026-12-22' for s in _R.values()), len(_N), len(_P)))
if not _ok: sys.exit(1)
# tutta una borsa con gli scambi ma senza prezzo (Tokyo e Hong Kong il 28/12/2026): nessun titolo ha la seduta, ma il volume dice che c'è stata
_n2 = _dt.datetime(2026, 12, 28, 20, 0, tzinfo=_dt.timezone.utc); _I = _pd.bdate_range(end='2026-12-28', periods=260); _T2 = ['7203.T', '4684.T', '0700.HK']; _na = float('nan')
def _g(t):
    d = _pd.DataFrame({'Open': 100.0, 'High': 101.0, 'Low': 99.0, 'Close': 100.0, 'Volume': 5e6}, index=_I); d.iloc[-1, :4] = _na
    if t.endswith('HK'): d.iloc[-2] = _na      # Natale: né prezzo né scambi, non è una seduta
    return d
_S2 = scan.series_from_df(_pd.concat({t: _g(t) for t in _T2}, axis=1), _T2); _m = scan.missing_days(_S2, _n2); _p = scan.missing_days(_S2, _dt.datetime(2026, 12, 28, 5, 0, tzinfo=_dt.timezone.utc))
def _l2(p, per='1mo'): return _pd.concat({t: _pd.DataFrame({'Open': 100.0, 'High': 100.0, 'Low': 85.0, 'Close': 85.0, 'Volume': 9.0}, index=_pd.date_range('2026-12-28 01:30', periods=6, freq='60min', tz='UTC')) for t in p}, axis=1)
_R2 = scan.repair_days(_S2, now=_n2, loader=_l2); _ok = _m == {t: ['2026-12-28'] for t in _T2} and _p == {} and all(s['d'][-1] == '2026-12-28' and s['c'][-1] == 85 and not s.get('dq') for s in _R2.values()) and '2026-12-25' not in _R2['0700.HK']['d']
print(('ok   ' if _ok else 'FAIL ') + "borsa intera senza prezzo ma con scambi: seduta ricostruita, feste e sedute in corso no %s %s" % (_m, _p))
if not _ok: sys.exit(1)
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
