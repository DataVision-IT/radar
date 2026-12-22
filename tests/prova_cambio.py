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
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
