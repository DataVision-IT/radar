import sys, types, threading, http.server, functools, os
import pandas as pd
sys.path.insert(0, "scanner")
ok = True
def chk(c, m):
    global ok; print(("ok   " if c else "FAIL ") + m); ok = ok and c
def fake(df):
    m = types.ModuleType("yfinance"); m.download = lambda *a, **k: df; sys.modules["yfinance"] = m
import scan
idx = pd.to_datetime(["2026-12-17", "2026-12-18"])
fake(pd.DataFrame({"Close": [1.07, 1.0672]}, index=idx))
r = scan.fx_eurusd(); chk(r == {"usd": 1.0672, "d": "2026-12-18"}, f"cambio letto da colonna semplice: {r}")
mi = pd.MultiIndex.from_tuples([("Close", "EURUSD=X")]); fake(pd.DataFrame([[1.0672]], index=pd.to_datetime(["2026-12-18"]), columns=mi))
r = scan.fx_eurusd(); chk(r and r["usd"] == 1.0672, f"cambio letto da colonne multiple: {r}")
fake(pd.DataFrame({"Close": [9.9]}, index=pd.to_datetime(["2026-12-18"]))); chk(scan.fx_eurusd() is None, "valore assurdo scartato")
fake(pd.DataFrame({"Close": []}, index=pd.to_datetime([]))); chk(scan.fx_eurusd() is None, "dati vuoti: nessun cambio")
def boom(*a, **k): raise RuntimeError("rete")
m = types.ModuleType("yfinance"); m.download = boom; sys.modules["yfinance"] = m
chk(scan.fx_eurusd() is None, "errore di rete: nessun cambio, nessun crash")
mi = pd.MultiIndex.from_tuples([("Close", "EURGBP=X"), ("Close", "EURCHF=X"), ("Close", "EURJPY=X")])
fake(pd.DataFrame([[.83, .93, 163.2], [.8301, float('nan'), 1e9]], index=idx, columns=mi)); r = scan.fx_altre(); chk(r == {"GBP": .8301, "CHF": .93}, f"altre valute: ultima chiusura buona, assurdi e mancanti scartati {r}")
sys.modules["yfinance"] = m; chk(scan.fx_altre() == {}, "altre valute: rete assente, nessun crash")
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8898), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8898/index.html?nointro'); pg.wait_for_timeout(500)
    ev = lambda js: pg.evaluate(js)
    ev("state.data.fx={usd:1.0672,d:'2026-12-18'}")
    t = ev("eurLine({t:'ANT',m:{price:155.07}})")
    chk('145,31' in t and '18/12' in t, 'ANT 155,07 dollari circa 145,31 euro: ' + t[:60])
    chk(ev("eurLine({t:'VNGA60.MI',m:{price:36.9}})") == '' and ev("eurLine({t:'BTC-USD',m:{price:9e4}})") == '', 'niente riga per titoli gia in euro o con simbolo strano')
    chk(ev("(state.data.fx={usd:'<b>',d:'x'},eurLine({t:'ANT',m:{price:155}}))") == '', 'cambio ostile scartato')
    chk(ev("(state.data.fx=null,eurLine({t:'ANT',m:{price:155}}))") == '', 'senza cambio nessuna riga')
    # calcolatore: il cambio arriva da solo, e senza cambio non si calcola
    ev("state.data.fx={usd:1.0675,d:'2026-12-24',r:{GBP:.83,SEK:'<b>'}};window.b0=state.items.find(i=>i.t==='NVDA');window.C=t=>{state.items=state.items.filter(i=>i.t!==t);state.items.unshift(Object.assign({},b0,{t,m:Object.assign({},b0.m,{price:141.83,atr:7})}));const e=document.createElement('button');e.dataset.calc=t;document.body.append(e);e.click();e.remove()};0")
    fx, note, out = "$('cFx').value", "$('cFxNote').textContent", "$('calcOut').textContent"
    ev("$('cCap').value=10000;$('cSat').value=10;C('NVDA')"); chk(ev(fx) == '1.0675' and 'dollari' in ev(note) and '24/12' in ev(note), 'titolo USA: cambio messo da solo (%s)' % ev(note))
    chk('7 azioni' in ev(out), '1.000 euro in dollari fanno 7 azioni da 141,83')
    ev("C('ENI.MI')"); chk(ev(fx) == '1' and 'in euro' in ev(note), 'poi un titolo di Milano: torna a 1'); ev("C('SAP.DE')"); chk(ev(fx) == '1', 'Francoforte: 1')
    ev("C('BP.L')"); chk(ev(fx) == '83', 'Londra: prezzi in pence'); ev("C('VOLV.ST')"); chk(ev(fx) == '' and 'Manca il cambio' in ev(out) and 'non ho il cambio' in ev(note) and '<b>SEK' not in ev("$('cFxNote').innerHTML"), 'cambio che manca o rovinato: lo chiede, non finge 1')
    ev("$('cFx').value=1;C('NVDA');$('cFx').value=1;renderCalc()"); chk('non è quello' in ev(note), 'cambio sbagliato scritto a mano: avvisa'); pg.click('#cFxNote [data-fx]') if ev("goTab('calc')") is None else None; chk(ev(fx) == '1.0675', 'un tocco rimette quello giusto')
    S = lambda s: ev("state.items.find(i=>i.t==='NVDA').sc=Object.assign({},b0.sc,{signal:'%s'});state.calcT='NVDA';renderCalc();0" % s)
    S('EVITA'); chk('TREND GIÙ' in ev(out) and 'non è il momento' in ev(out) and 'Parametri nelle regole' not in ev(out) and 'consigliata' not in ev(out), 'titolo in discesa: il calcolo non sembra un invito')
    S('ENTRA'); chk('non è il momento' not in ev(out), 'segnale valido: nessun avviso in più')
    ev("state.calcT='';$('cFx').value=1;renderCalc()"); chk('In dollari: 1,0675' in ev(note), 'senza titolo: tasto con il cambio del dollaro')
    ev("$('kFix').value=1;$('kPct').value=0;$('kFx').value=0;$('cEntry').value=100;$('cStop').value=99;renderCalc()"); chk('2,00' in ev(out) and 'costi scritti qui sotto' in ev(out), 'costi: quelli della scheda, non di una banca fissa')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
