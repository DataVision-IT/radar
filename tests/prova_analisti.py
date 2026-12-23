"""Scheda «Per decidere»: obiettivi degli analisti, prossimi conti, quanto può costare in euro."""
import sys, os, threading, http.server, functools
from datetime import date, datetime, timedelta, timezone
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); ok = True
import analisti as A
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
T = date(2026, 12, 23); RAC = [{'period': '0m', 'strongBuy': 11, 'buy': 31, 'hold': 4, 'sell': 0, 'strongSell': 1}]
r = A.pulisci({'mean': 149.07689, 'low': 90, 'high': 300, 'median': 150}, RAC, {'Earnings Date': [date(2027, 2, 24)], 'Is Earnings Date Estimate': True}, 45, T)
chk(r == {'m': 149.0769, 'lo': 90.0, 'hi': 300.0, 'n': 45, 'md': 150.0, 'b': 42, 'h': 4, 's': 1, 'er': '2027-02-24', 'st': True}, 'lettura completa %s' % r)
chk(A.pulisci({'mean': 50, 'low': 60, 'high': 70}, RAC, {}, 9, T).get('m') is None, 'medio sotto il minimo: scartato')
chk(A.pulisci({'mean': 50, 'low': 40, 'high': 70}, [], {}, 2, T) == {}, 'meno di 3 analisti: non si mostra')
chk('er' not in A.pulisci({}, [], {'Earnings Date': [date(2026, 11, 10)]}, None, T) and A.pulisci(None, None, None, None, T) == {}, 'conti passati e risposte vuote: niente')
n0 = datetime(2026, 12, 23, 20, tzinfo=timezone.utc); V = []
f = lambda t: V.append(t) or {'m': 1.0}
d, k = A.update(None, ['A', 'B', 'C', 'D', 'A'], n0, f); chk(k == 3 and V == ['A', 'B', 'C'], 'tre titoli per giro, senza doppioni')
d, k = A.update(d, ['A', 'B', 'C', 'D'], n0 + timedelta(minutes=1), f); chk(k == 1 and V[-1] == 'D', 'poi quelli che mancano'); d2, k = A.update(d, ['A', 'B'], n0 + timedelta(hours=2), f); chk(k == 0 and set(d2['t']) == {'A', 'B'}, 'una lettura al giorno; i titoli tolti spariscono')
def ko(t): raise RuntimeError('401')
d3, k = A.update(d, ['A', 'B'], n0 + timedelta(days=2), ko); chk(k == 0 and d3['t']['A']['m'] == 1.0, 'fonte ferma: resta l\'ultima lettura'); V.clear(); A.update(d, ['A'], n0 + timedelta(days=2, minutes=5), f); chk(not V, 'e non si insiste per mezz\'ora'); A.FERMO['fino'] = 0
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8942), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 705}, device_scale_factor=1.5); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto('http://127.0.0.1:8942/index.html?nointro'); pg.wait_for_timeout(1800); ev = pg.evaluate; fu = (date.today() + timedelta(days=9)).isoformat()
    ev("(fu)=>{const p=pxNow(state.items.find(i=>i.t==='NVDA')).p;state.an={updated:'x',t:{NVDA:{m:p*.975,lo:p*.6,hi:p*1.9,n:45,b:42,h:4,s:1,er:fu,st:true},AMD:{m:'<img src=x>',lo:-1,hi:0,b:'x',er:'boh'}}};openSheet('NVDA')}", fu); t = ev("$('decBox').innerText")
    for a, m in (('−2,50%', 'distanza dall\'obiettivo'), ('ha già superato', 'compra ma prezzo sopra l\'obiettivo: lo dice'), ('Poco accordo', 'obiettivi troppo distanti'), ('42 compra, 4 tieni, 1 vendi', 'giudizi'), ('tra 9 giorni', 'prossimi conti'), ('data stimata', 'data stimata'), ('Su 1.000 €', 'rischio in euro')): chk(a in t, m)
    chk('Conti tra 9 giorni' in ev("$('moveBox').innerText"), 'conti vicini anche in «Cosa può muoverlo»'); ev("$('decBox').scrollIntoView({block:'start'})"); pg.wait_for_timeout(200); pg.screenshot(path='/tmp/dec.png')
    ev("closeSheet();openSheet('AMD')"); t = ev("$('decBox')?$('decBox').innerHTML:''"); chk('<img' not in t and 'Obiettivo' not in t and 'NaN' not in t and 'Su 1.000' in t, 'dati rovinati: ignorati')
    e = ev("(()=>{const i=state.items.find(i=>i.s==='ETF');openSheet(i.t);return $('decBox').innerText})()"); chk('Su 1.000' in e and 'nalist' not in e, 'ETF: solo il rischio, niente analisti')
    chk(ev("caloMax([...Array(200).fill(100),50,80])") == -50, 'calo peggiore'); chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
