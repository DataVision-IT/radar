import sys, threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8900), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8900/index.html'); pg.wait_for_timeout(500)
    st = lambda t, iso: pg.evaluate("(()=>{const m=mktStatus('%s',new Date('%s'));return m?{o:m.open,n:m.next||''}:null})()" % (t, iso))
    r = st('ANT', '2026-12-21T03:44:00Z'); chk(r and r['o'] is False and 'lunedì' in r['n'] and '15:30' in r['n'], 'lunedi 04:44 Roma: USA chiuso, riapre lunedi 15:30 (%s)' % r)
    r = st('ANT', '2026-12-21T15:00:00Z'); chk(r and r['o'] is True, 'lunedi 16:00 Roma: USA aperto')
    r = st('ANT', '2026-12-19T15:00:00Z'); chk(r and r['o'] is False and 'lunedì' in r['n'], 'sabato: USA chiuso, riapre lunedi')
    r = st('VNGA60.MI', '2026-12-21T03:44:00Z'); chk(r and r['o'] is False and '09:00' in r['n'], 'lunedi 04:44: Milano chiusa, riapre alle 09:00 (%s)' % r)
    r = st('VNGA60.MI', '2026-12-21T10:00:00Z'); chk(r and r['o'] is True, 'lunedi 11:00 Roma: Milano aperta')
    r = st('VNGA60.MI', '2026-12-21T16:45:00Z'); chk(r and r['o'] is False, 'lunedi 17:45 Roma: Milano chiusa (dopo 17:30)')
    r = st('VNGA60.MI', '2026-12-21T08:00:00Z'); chk(r and r['o'] is True, 'lunedi 09:00 Roma: Milano aperta')
    chk(pg.evaluate("mktStatus('BTC-USD')") is None and pg.evaluate("mktStatus('^GSPC')") is None and pg.evaluate("mktStatus('<img>')") is None, 'simboli strani o cripto: nessuna etichetta')
    chk('chiuso' in pg.evaluate("mktLine('ANT')") or 'aperto' in pg.evaluate("mktLine('ANT')"), 'riga mercato mostrata')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
