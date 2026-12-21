"""Quotazione di Milano (GEM): lettura della scheda di Borsa Italiana, mai numeri inventati; collegamento con l'app."""
import sys, os, threading, http.server, functools, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scanner'))
import gem, scan
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
# righe vere della scheda 1ANT (21/12/2026, dal registro della prova su GitHub)
L = ["Azioni Anthropic: quotazioni in tempo reale | US03703U1079 - Borsa Italiana", "Global Equity Market", "›", "Anthropic", "Anthropic", "130,98", "-2,06%", "Fase:", "Inaccessible",
     "Ultimo Contratto:", "21/12/26  17.36.15", "Dati Mercato", "Serale", "Apertura", "141,18", "Codice Isin", "US03703U1079", "Codice Alfanumerico", "1ANT"]
page = "<html><body>" + "".join("<div>%s</div>" % x for x in L) + "<script>var x=1;</script></body></html>"
q = gem.parse(page, "US03703U1079")
chk(q and q['p'] == 130.98 and q['chg'] == -2.06 and q['ccy'] == 'EUR', 'prezzo 130,98 € e variazione -2,06%% (%s)' % q)
chk(q and q['at'] == '2026-12-21T16:36:15Z', "ora dell'ultimo contratto: 17:36 italiane = 16:36 UTC (%s)" % (q and q['at']))
chk(q and abs(q['pc'] - 130.98 / (1 - 0.0206)) < 1e-3, 'chiusura precedente ricavata dal prezzo e dalla variazione')
chk(gem.parse(page, "US0378331005") is None, "ISIN diverso da quello della pagina: scartato")
chk(gem.parse(page.replace("130,98", "n.d."), "US03703U1079") is None, 'prezzo illeggibile: scartato')
chk(gem.parse(page.replace("-2,06%", "-2,06"), "US03703U1079") is None, 'variazione senza %: scartata')
chk(gem.parse(page.replace("21/12/26  17.36.15", "domani"), "US03703U1079") is None, 'data illeggibile: scartata')
chk(gem.parse(page.replace("21/12/26  17.36.15", "31/02/26  17.36.15"), "US03703U1079") is None, 'data impossibile: scartata')
chk(gem.parse(page.replace("Fase:", "Stato:"), "US03703U1079") is None and gem.parse("<html></html>", "US03703U1079") is None, 'pagina cambiata o vuota: scartata')
chk(gem.quote("US03703U1079", fetcher=lambda i: (_ for _ in ()).throw(RuntimeError('rete'))) is None, 'rete assente: None, nessun errore')
try: gem.fetch("../etc"); bad = True
except ValueError: bad = False
chk(not bad, 'ISIN non valido: rifiutato prima della richiesta')
good = "US03703U1079"
plan = {"recent": ["NVDA", "ANT", "ANT", "XYZ", 7], "recentIsin": {"ANT": good, "NVDA": "US67066G1040", "XYZ": "XX123"}}
gt = scan.gem_targets(plan)
chk(gt == [("NVDA", "US67066G1040"), ("ANT", good)] or gt == [("ANT", good), ("NVDA", "US67066G1040")] or gt == [("ANT", good)], 'ticker da cercare a Milano: solo con ISIN valido (%s)' % gt)
chk(len(scan.gem_targets({"recent": ["A%d" % i for i in range(20)], "recentIsin": {"A%d" % i: good for i in range(20)}})) <= 6 and scan.gem_targets({"recent": "x", "recentIsin": 3}) == [], 'massimo 6 titoli; dati corrotti: nessuno')
# app
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8913), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 800}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script("(()=>{const R=Date;const fixed=R.UTC(2026,11,21,16,40,0);class D extends R{constructor(...a){if(a.length)super(...a);else super(fixed)}static now(){return fixed}};window.Date=D})()")
    pg.goto('http://127.0.0.1:8913/index.html?nointro'); pg.wait_for_timeout(800)
    ev = lambda js: pg.evaluate(js)
    ev("state.plan.recent=[];state.plan.recentIsin={}")
    ev("state.items.unshift({t:'ANT',n:'Anthropic',isin:'US03703U1079',asof:'2026-12-18',sc:state.items[0].sc,m:Object.assign({},state.items[0].m,{price:155.07,chg1d:12.78}),dq:[]})")
    ev("state.quotes={q:{'ANT@GEM':{p:130.98,pc:133.74,chg:-2.06,at:'2026-12-21T16:36:15Z',ccy:'EUR'}}}")
    ev("openSheet('ANT')"); pg.wait_for_timeout(150)
    t = ev("$('sheetBody').textContent")
    chk('Milano in euro' in t and '130,98 €' in t and '−2,06%' in t and '−2,06%%' not in t and '17:36' in t, 'scheda: riga Milano in euro con ora (%s)' % t[t.find('Milano in euro'):t.find('Milano in euro') + 80])
    chk(ev("state.plan.recentIsin.ANT") == 'US03703U1079' and ev("state.plan.recent")[0] == 'ANT', "l'ISIN del titolo aperto viene ricordato")
    ev("closeSheet()")
    ev("state.quotes={q:{'ANT@GEM':{p:130.98,pc:133.74,chg:-2.06,at:'2026-12-21T10:00:00Z',ccy:'EUR'}}}")
    ev("openSheet('ANT')"); pg.wait_for_timeout(100)
    chk('Milano in euro' not in ev("$('sheetBody').textContent"), 'quotazione di Milano vecchia (oltre 3 ore): non mostrata')
    ev("closeSheet()")
    ev("state.quotes={q:{'ANT@GEM':{p:'x',at:'2026-12-21T16:36:15Z'}}}"); ev("openSheet('ANT')"); pg.wait_for_timeout(100)
    chk('Milano in euro' not in ev("$('sheetBody').textContent") and not ev("/NaN|undefined/.test($('sheetBody').textContent)"), 'dato corrotto: niente riga, niente NaN')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
