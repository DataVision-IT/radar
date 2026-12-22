import sys, threading, http.server, functools, os, json
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, os.path.join(ROOT, 'scanner'))
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8905), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
# --- scanner: calendario privato e testo Telegram
import types, datetime as dt
fake = types.ModuleType('yfinance')
tom = (dt.datetime.now(dt.timezone.utc).date() + dt.timedelta(days=1)); far = tom + dt.timedelta(days=60)
class T:
    def __init__(s, t): s.t = t
    @property
    def calendar(s):
        if s.t == 'NVDA': return {'Earnings Date': [tom], 'Ex-Dividend Date': tom + dt.timedelta(days=5)}
        if s.t == 'LATE': return {'Earnings Date': [far]}
        raise RuntimeError('rete')
fake.Ticker = T; sys.modules['yfinance'] = fake
import scan
cal = scan.own_calendar(['NVDA', 'LATE', 'BOOM', 'BTC-USD', 'VWCE.MI', 'NVDA'], {'VWCE.MI': {'s': 'ETF'}})
chk(cal == [{'t': 'NVDA', 'er': tom.isoformat(), 'ex': (tom + dt.timedelta(days=5)).isoformat()}], 'calendario: solo titoli con date entro 45 giorni, niente ETF/cripto/errori: %s' % cal)
import mattina
txt = mattina.build(tom - dt.timedelta(days=1), None, [], [], [], [], {}, {}, [], '', [('NVDA', 'conti', tom.isoformat()), ('AAPL', 'conti', (tom + dt.timedelta(days=3)).isoformat())])
chk('SUI TUOI TITOLI' in txt and 'NVDA: conti domani' in txt and 'AAPL' not in txt, 'Telegram: avviso solo per oggi/domani')
chk('Niente di urgente' not in txt, 'con un avviso non dice "niente di urgente"')
# --- app
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 800}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8905/index.html'); pg.wait_for_timeout(500)
    ev = lambda js: pg.evaluate(js)
    ev("state.extras={cal:[{t:'NVDA',er:'2999-01-05',ex:'2999-01-02'},{t:'<img src=x onerror=alert(1)>',er:'2999-01-01'},{t:'OLD',er:'2000-01-01'},{t:'ZZ',er:'bad'}]}; renderCal()")
    h = ev("$('calCard').innerHTML")
    chk('NVDA' in h and 'Conti' in h and 'Stacco dividendo' in h and h.index('Stacco') < h.index('Conti'), 'righe ordinate per data')
    chk('<img' not in h and 'OLD' not in h and 'ZZ' not in h, 'ticker ostili, date passate o non valide scartati')
    ev("state.extras=null; renderCal()")
    chk('Nessun conto' in ev("$('calCard').innerHTML"), 'senza dati: messaggio vuoto')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
