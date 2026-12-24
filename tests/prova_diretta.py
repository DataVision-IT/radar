"""Prezzi in diretta (Finnhub finto), etichette oneste sul prezzo, Milano da Borsa Italiana, titoli in evidenza."""
import sys, os, json, threading, http.server, functools, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scanner'))
import scan, gem
import pandas as pd
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
# --- scanner
L = ["Eni", "24,445", "+1,26%", "Fase:", "Continuous", "Ultimo Contratto:", "22/12/26  12.10.42", "Codice Isin", "IT0003132476", "Codice Alfanumerico", "ENI"]
page = "".join("<div>%s</div>" % x for x in L); seen = []
f = lambda i, k: seen.append((i, k)) or page
q = gem.milano("ENI.MI", "IT0003132476", False, f)
chk(q and q["p"] == 24.445 and q["at"] == "2026-12-22T11:10:42Z" and q["src"] == "bi" and seen == [("IT0003132476", "az")], "Milano: prezzo e ora dalla scheda azioni (%s)" % q)
chk(gem.milano("ENEL.MI", "IT0003132476", False, f) is None, "codice della scheda diverso dal titolo: scartato")
gem.milano("SWDA.MI", "IE00B4L5Y983", True, f); chk(seen[-1][1] == "etf", "ETF: usa la scheda ETF")
chk(all(scan.isin_ok(v) for v in gem.MI_ISIN.values()) and len(gem.MI_ISIN) == 40, "40 ISIN del FTSE MIB con cifra di controllo valida")
y = {"p": 24.3, "pc": 24.14, "at": "2026-12-22T11:55:00+01:00", "i": {"t": [1], "c": [2]}}
m = scan.fresher(y, q); chk(m["p"] == 24.445 and m["i"] == y["i"], "vince lo scambio più recente, il grafico del giorno resta")
chk(scan.fresher({**y, "at": "2026-12-22T12:15:00+01:00"}, q)["p"] == 24.3 and scan.fresher(y, None) is y and scan.fresher(None, q)["p"] == 24.445 and scan.fresher({"p": 1}, q) == {"p": 1}, "Yahoo più recente, dati mancanti o senza ora: nessun errore")
chk(len(scan.milano_targets(["%s.MI" % k for k in gem.MI_ISIN])) == 8, "massimo 8 schede di Milano per giro")
idx = pd.date_range("2026-12-21 09:30", periods=78, freq="5min", tz="America/New_York")
i5 = scan.quotes_from_df(pd.DataFrame({"Close": [100 + k for k in range(78)]}, index=idx), ["AAA"])["AAA"]
chk(len(i5["i"]["t"]) <= 60 and i5["i"]["c"][-1] == 177 and i5["p"] == 177, "barre da 5 minuti: grafico ridotto a %d punti, ultimo incluso" % len(i5["i"]["t"]))
M = {"price": 100.0, "chg1d": 1, "sma20": 98, "sma50": 95, "sma200": 80, "rsi": 60, "atr": 2, "high20": 99, "high52": 101, "volRatio": 2.0}
it = lambda t, s="Tech", **m: {"t": t, "n": t, "s": s, "fund": {"rev": 30, "gm": 60, "cash": 1}, "m": {**M, **m}, "x": {}}
D = {"items": [it("GIU", price=70.0), it("FORTE"), it("BUONO", volRatio=.5), it("SWDA.MI", "ETF"), {"t": "ROTTO"}, it("<b>")] + [it("T" + chr(65 + k // 26) + chr(65 + k % 26), price=70.0) for k in range(60)]}
hot = scan.pick_hot(D); chk(hot[0] == "FORTE" and "ROTTO" not in hot and "<b>" not in hot and len(hot) == 40 and hot.index("BUONO") < 4, "titoli in evidenza: dal file vero, che non contiene il punteggio (%s)" % hot[:4])
# giro completo: la watchlist privata non finisce negli avvisi dei titoli in evidenza e la cadenza verso Borsa Italiana è rispettata
db = {}; calls = {"mi": 0, "dl": []}
scan.cloud_ready = lambda: True; scan.rooms = lambda: ["R"]; scan.each_room = lambda fn: [fn()]
scan.load_watch_one = lambda: [{"t": "NVDA", "target": 100}]; scan.load_journal = lambda: []
scan.cloud_get = lambda c, d: {"paper": [{"t": "SWDA.MI"}]} if c == "settings" else db.get((c, d))
scan.cloud_put = lambda c, d, v: db.__setitem__((c, d), json.loads(json.dumps(v)))
scan.hot_list = lambda: ["NVDA", "HOTT", "ENI.MI"]; al = []
scan.quick_alerts = lambda q, *a: al.append(set(q)) or []
scan.download_quotes = lambda T: calls["dl"].append(list(T)) or {t: {"p": 10.0, "pc": 9.0, "at": "2026-12-22T10:00:00+00:00", "i": {"t": [1, 2, 3], "c": [1, 2, 3]}} for t in T}
def fm(t, i, e): calls["mi"] += 1; return {"p": 20.0, "pc": 19.0, "chg": 5.2, "at": "2026-12-22T11:10:42Z", "ccy": "EUR", "src": "bi"}
gem.milano = fm; scan.time.sleep = lambda s: None
class FD(dt.datetime):
    @classmethod
    def now(cls, tz=None): return dt.datetime(2026, 12, 22, 11, 11, tzinfo=dt.timezone.utc).astimezone(tz)
scan.datetime = FD
scan.notizie.update = lambda old, want, now, **k: ({'t': {}}, 0)      # niente rete nelle prove
scan.quick_main(); Q = db[("quotes", "latest")]["q"]
chk(set(Q) == {"NVDA", "SWDA.MI", "HOTT", "ENI.MI"} and "i" not in Q["HOTT"] and "i" in Q["NVDA"], "titoli seguiti e in evidenza salvati (%s)" % sorted(Q))
chk(Q["SWDA.MI"]["p"] == 20.0 and Q["ENI.MI"]["p"] == 20.0 and Q["NVDA"]["p"] == 10.0, "Milano dal sito della borsa, USA da Yahoo")
chk(al[0] == {"NVDA", "SWDA.MI"}, "avvisi solo sui titoli seguiti")
n = calls["mi"]; scan.quick_main(); chk(calls["mi"] == n and len(calls["dl"]) == 3 and db[("quotes", "latest")]["q"]["ENI.MI"]["p"] == 20.0, "giro dopo: niente letture ripetute troppo vicine, i prezzi restano")
# --- app
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8914), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
FAKE = """(()=>{const R=Date,off=R.UTC(2026,11,22,15,0,0)-R.now();class D extends R{constructor(...a){if(a.length)super(...a);else super(R.now()+off)}static now(){return R.now()+off}};window.Date=D;
window.__ws=[];window.WebSocket=class{constructor(u){this.u=u;this.readyState=0;this.sent=[];window.__ws.push(this);setTimeout(()=>{this.readyState=1;this.onopen&&this.onopen()},30)}send(m){this.sent.push(JSON.parse(m))}close(){this.readyState=3;this.onclose&&this.onclose()}}})()"""
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 844}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    st = {"code": 200, "n": 0}
    def route(r):
        st["n"] += 1
        r.fulfill(status=st["code"], content_type="application/json", headers={"Access-Control-Allow-Origin": "*"}, body=json.dumps({"c": 150.0, "pc": 148.5, "t": int(dt.datetime(2026, 12, 22, 14, 59, 50, tzinfo=dt.timezone.utc).timestamp())}))
    pg.route("https://finnhub.io/**", route); pg.add_init_script(FAKE)
    pg.goto('http://127.0.0.1:8914/index.html?nointro'); pg.wait_for_timeout(5500)
    ev = pg.evaluate
    ev("""()=>{const b=state.items[0];const mk=(t,as,p,c)=>Object.assign({},b,{t,n:t,asof:as,isin:'',dq:[],m:Object.assign({},b.m,{price:p,chg1d:c}),sc:Object.assign({},b.sc,{total:99,signal:'ENTRA'})});
      state.items.unshift(mk('ANT','2026-12-21',148.5,-4.24),mk('ENI.MI','2026-12-21',24.14,1.5),mk('SWDA.MI','2026-12-22',130.61,0.03));state.data.updated='2026-12-22T09:57:30Z';state.quotes={q:{}};state.sector='Tutti';state.sort='score';renderRadar();renderHighlights()}""")
    tx = lambda t: ev("t=>document.querySelector('#radarList [data-px=\"'+t+'\"]').textContent", t)
    chk('chiusura del 21/12' in tx('ENI.MI') and ev("document.querySelector('#radarList [data-px=\"ENI.MI\"] .num.note')!==null"), "borsa aperta senza prezzo recente: dice 'chiusura del 21/12' e la variazione è grigia (%s)" % tx('ENI.MI'))
    chk('scansione delle 10:57' in tx('SWDA.MI'), "prezzo di oggi preso dalla scansione: dice l'ora (%s)" % tx('SWDA.MI'))
    chk(ev("__ws.length") == 0 and st["n"] == 0, "senza chiave: nessun collegamento a Finnhub")
    ev("openSettings('fh')"); pg.fill('#fhK', 'corta'); pg.click('[data-fh-save]'); chk('non valida' in pg.inner_text('#fhMsg'), "chiave malformata: rifiutata senza inviarla")
    st["code"] = 401; pg.fill('#fhK', 'a' * 40); pg.click('[data-fh-save]'); pg.wait_for_timeout(300)
    chk('rifiutato' in pg.inner_text('#fhMsg'), "chiave rifiutata da Finnhub: lo dice"); pg.wait_for_timeout(1500); n1 = st["n"]; pg.wait_for_timeout(2600); chk(st["n"] == n1, "dopo un rifiuto non insiste")
    st["code"] = 200; pg.fill('#fhK', 'b' * 40); pg.click('[data-fh-save]'); pg.wait_for_timeout(300)
    chk('Funziona' in pg.inner_text('#fhMsg') and pg.input_value('#fhK') == '', "chiave buona: provata e tolta dal campo")
    chk('bbbb' not in ev("JSON.stringify([state.plan,outbox])"), "la chiave non entra nei dati sincronizzati")
    ev("openSheet('ANT')"); pg.wait_for_timeout(5000)
    sent = ev("__ws[__ws.length-1].sent.map(x=>x.type+':'+x.symbol)")
    chk('subscribe:ANT' in sent and not any('.MI' in x for x in sent) and len(sent) <= 45, "iscritto ai titoli USA visibili, mai a quelli di Milano (%d)" % len(sent))
    trade = "(a)=>__ws[__ws.length-1].onmessage({data:JSON.stringify({type:'trade',data:[{s:a[0],p:a[1],t:Date.now()-1000,v:5}]})})"
    ev(trade, ['ANT', 151.47]); pg.wait_for_timeout(1500)
    chk(ev("$('shPx').textContent") == '151,47' and ev("$('shChg').textContent") == '+2,97 (+2,00%)', "scambio ricevuto: la scheda cambia da sola (%s %s)" % (ev("$('shPx').textContent"), ev("$('shChg').textContent")))
    chk('in diretta' in ev("$('shSt').textContent") and 'in diretta' in tx('ANT') and '151,47' in tx('ANT'), "scheda ed elenco dicono 'in diretta'")
    pg.screenshot(path='/tmp/diretta_scheda.png')
    ev(trade, ['ANT', 9999]); ev(trade, ['ZZZZ', 5]); ev("__ws[__ws.length-1].onmessage({data:'{rotto'})"); ev(trade, ['ANT', '<b>x']); pg.wait_for_timeout(1400)
    chk(ev("$('shPx').textContent") == '151,47', "scambi anomali, non richiesti o rovinati: ignorati")
    ev("closeSheet();openSheet('ANT')"); pg.wait_for_timeout(200); body = ev("$('sheetBody').textContent")
    chk('chiusura del 21/12' in body and 'prezzo di oggi' not in body and 'si è già mosso del +2,00%' in body, "livelli: dice che partono dalla chiusura e avvisa se il prezzo si è già mosso")
    lv = ev("document.querySelector('[data-qa^=\"down|5\"] .num').textContent"); ev("document.querySelector('[data-qa^=\"down|5\"]').click()")
    chk(lv == '143,90' and ev("state.watch.find(w=>w.t==='ANT').target") == 143.9, "avviso rapido: il livello salvato è quello scritto sul pulsante (%s)" % lv)
    ev("$('shPx').textContent='140,00'"); ev(trade, ['ANT', 152]); pg.wait_for_timeout(1400)
    chk(ev("$('shPx').textContent") == '140,00' and ev("$('shPx').dataset.o") == '152,00', "mentre leggi il grafico col dito il prezzo non ti salta sotto")
    ev(trade, ['ANT', 151.9]); pg.wait_for_timeout(1300)
    chk(ev("document.querySelector('#radarList [data-px=\"ANT\"] .eco').className") == 'eco live eco-d', "elenco: eco rossa sul titolo che scende")
    ev("closeSheet()"); ev("document.querySelector('#radarList [data-px=\"ANT\"]').scrollIntoView({block:'center'})"); ev(trade, ['ANT', 152.3]); pg.wait_for_timeout(1350); pg.screenshot(path='/tmp/eco_2.png'); ev("openSheet('ANT')")
    k = ev("__ws.length"); ev("__ws[__ws.length-1].close()"); pg.wait_for_timeout(4200); chk(ev("__ws.length") == k + 1, "linea caduta: si ricollega da solo, una volta")
    ev("closeSheet()"); ev("window.scrollTo(0,document.querySelector('#radarList').offsetTop-330)"); pg.wait_for_timeout(300); pg.screenshot(path='/tmp/diretta_elenco.png')
    ev("openSettings('fh')"); pg.click('[data-fh-off]'); pg.wait_for_timeout(1500); chk(ev("localStorage.getItem('ar_fh')") is None and ev("Live.ws") is None, "chiave tolta: scollegato")
    # a mercato chiuso vale l'ultimo prezzo di oggi, non la chiusura del giorno prima
    ev("()=>{const R=Date,F=R.UTC(2026,11,22,17,0,0);window.Date=class extends R{constructor(...a){if(a.length)super(...a);else super(F)}static now(){return F}};state.quotes={q:{'ENI.MI':{p:24.5,pc:24.14,at:'2026-12-22T16:29:00Z'}}}}")
    r = ev("(()=>{const o=pxNow(state.items.find(i=>i.t==='ENI.MI'));return[o.p,o.lab,o.k]})()"); chk(r[0] == 24.5 and '22/12' in r[1], "Milano appena chiusa: mostra l'ultimo prezzo di oggi (%s)" % r)
    chk(ev("document.documentElement.scrollWidth") <= 390, "nessuno scorrimento laterale"); chk(not errs, 'nessun errore JS %s' % errs[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
