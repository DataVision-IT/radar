"""Notizie e rischio di oscillazione: raccolta, etichette, livelli, avviso prima di comprare. Regola del breakout."""
import sys, os, json, threading, http.server, functools, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scanner'))
import scan, notizie as N, gem
from email.utils import format_datetime
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
# --- regola
M = {"price": 100.0, "chg1d": 1, "sma20": 98, "sma50": 95, "sma200": 80, "rsi": 60, "atr": 2, "high20": 99, "high52": 101, "volRatio": 2.0}; F = {"rev": 30, "gm": 60, "cash": 1}
a = scan.score({"s": "Tech", "fund": F}, M); b = scan.score({"s": "Tech", "fund": F}, {**M, "price": 96.0, "rsi": 45, "volRatio": 1})
chk(a["breakout"] and a["total"] >= 70 and a["signal"] == "WATCH", "breakout da solo: ATTENDI, anche con punteggio %d" % a["total"]); chk(b["pullback"] and b["signal"] == "ENTRA", "ritorno sulla media: resta ENTRA")
# --- raccolta
now = dt.datetime(2026, 12, 22, 19, 0, tzinfo=dt.timezone.utc)
def rss(L): return ("<rss><channel>" + "".join("<item><title>%s - %s</title><link>%s</link><pubDate>%s</pubDate><source url='x'>%s</source></item>" % (h, s, u, format_datetime(now - dt.timedelta(hours=o)), s) for h, s, u, o in L) + "</channel></rss>").encode()
U = "https://news.google.com/rss/articles/x"
P = N.parse(rss([("Nvidia, indagine antitrust sui chip", "Ansa", U, 5), ("Antitrust, indagine su Nvidia per i chip", "Sole", U, 6), ("Nvidia lancia un nuovo chip", "Wired", U, 60), ("Il mercato dei semiconduttori corre", "X", U, 2), ("GeForce Nvidia in sconto su Amazon", "Y", U, 3), ("Cash collect su Nvidia e Tesla: il certificate", "Y", U, 3), ("Nvidia vecchia", "Z", U, 24 * 9), ("Nvidia link cattivo", "Z", "javascript:alert(1)", 1)]), "Nvidia", now, ticker="NVDA")
chk([x["h"][:14] for x in P["n"]] == ["Nvidia, indagi", "Nvidia lancia "] and P["c48"] == 1 and P["c7"] == 2, "tiene solo notizie sulla società, senza doppioni, sconti, vecchie o link cattivi (%s)" % [x["h"] for x in P["n"]])
chk(N.parse(b"<!DOCTYPE x [<!ENTITY a 'b'>]><rss/>", "Nvidia", now) is None, "file con entità: rifiutato")
chk(not N.mentions("La banca centrale alza i tassi", "Banca Mediolanum") and N.mentions("Mediolanum, utili in crescita", "Banca Mediolanum") and N.mentions("Accordo tra AMD e OpenAI", "Advanced Micro Devices", "AMD") and not N.mentions("Generalità e titoli", "Generali", "G.MI"), "nomi generici: non si confondono")
chk(all(N.CRONACA.search(h) for h in ("Casale: Unicredit vende la sua filiale dopo l'esplosione del bancomat", "Assalto al bancomat Intesa nella notte", "Rapina in filiale Bper, due arresti", "Colpo allo sportello Poste")) and not any(N.CRONACA.search(h) for h in ("Antitrust, commissioni bancomat: istruttoria su Intesa", "UniCredit chiude 200 filiali e taglia i costi", "Leonardo, elicotteri ai Carabinieri: contratto da 300 milioni", "Bper apre una nuova filiale digitale")), "cronaca locale fuori, notizie sull'azienda dentro")
chk(N.clean_name("Eli Lilly and Company") == "Eli Lilly" and N.clean_name("Alphabet Inc. (Class A)") == "Alphabet" and len(gem.MI_NAME) == 40, "nomi puliti")
seen = []; ft = lambda n: seen.append(n) or rss([(n + " annuncia un accordo", "Ansa", U, 1)])
o1, n1 = N.update({}, [("NVDA", "Nvidia"), ("AAPL", "Apple")], now, ft, pause=0); o2, n2 = N.update(o1, [("NVDA", "Nvidia"), ("ENI.MI", "Eni")], now + dt.timedelta(minutes=5), ft, pause=0)
chk(n1 == 2 and n2 == 1 and seen == ["Nvidia", "Apple", "Eni"] and set(o2["t"]) == {"NVDA", "ENI.MI"}, "mezz'ora tra una lettura e l'altra, i titoli nuovi subito, quelli non seguiti spariscono")
def boom(n): raise RuntimeError("rete")
o3, n3 = N.update(o1, [("NVDA", "Nvidia"), ("AAPL", "Apple")], now + dt.timedelta(hours=2), boom, pause=0); chk(n3 == 0 and o3["t"] == o1["t"], "fonte ferma: resta l'ultima lettura")
import urllib.error as _ue
_c = []
def _no(n): _c.append(n); raise _ue.HTTPError("u", 503, "no", {}, None)
_t = now + dt.timedelta(hours=5); _W = [("NVDA", "Nvidia"), ("AAPL", "Apple"), ("ENI.MI", "Eni")]
for _k in range(15): N.update(o1, _W, _t + dt.timedelta(minutes=_k), _no, pause=0)
chk(len(_c) == 1, "la fonte rifiuta: una sola richiesta in 15 minuti, non una al minuto (%d)" % len(_c)); N.update(o1, _W, _t + dt.timedelta(minutes=21), _no, pause=0); chk(len(_c) == 2, "dopo 20 minuti si riprova"); N.FERMO["fino"] = 0.0
scan.HOT["names"] = {"NVDA": "Nvidia", "ZZZ": "ZZZ"}; chk(scan.news_wanted(["NVDA", "ENI.MI", "SWDA.MI", "BTC-USD", "ZZZ"]) == [("NVDA", "Nvidia"), ("ENI.MI", "Eni")], "niente ETF, cripto o nomi sconosciuti (%s)" % scan.news_wanted(["NVDA", "ENI.MI", "SWDA.MI", "BTC-USD", "ZZZ"]))
# --- app
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8917), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
CLK = "(()=>{const R=Date,off=R.UTC(2026,11,22,16,0,0)-R.now();class D extends R{constructor(...a){if(a.length)super(...a);else super(R.now()+off)}static now(){return R.now()+off}};window.Date=D})()"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 1250}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); pg.add_init_script(CLK)
    pg.goto('http://127.0.0.1:8917/index.html?nointro'); pg.wait_for_timeout(5500); ev = pg.evaluate
    tag = lambda t: ev("h=>{const a=newsTag(h);return[a.cat,a.w,a.rum]}", t)
    T = [("Nvidia, trimestrale sopra le attese", "Conti e previsioni"), ("Nvidia sued over chip patents", "Cause e indagini"), ("Tesla richiama 200 mila auto", "Problemi e ritardi"), ("Anthropic presenta un nuovo modello", "Prodotti e lanci"), ("Eni, accordo con l'Algeria", "Contratti e accordi"), ("Usa, nuovi dazi sui chip", "Dazi e divieti"), ("S&P taglia il rating di Nvidia a “AA-”, outlook negativo", "Giudizio sul credito"), ("S&P 500 in rialzo, Goldman alza il rating su Nvidia", "Analisti"), ("AMD Sinks 8% as Chip Export Bill Clears House: Export Control Legislation", "Dazi e divieti"), ("Truist alza il target price su Eli Lilly", "Analisti"), ("Nvidia vende le sue azioni in 60 sec", ""), ("Borsa giù a causa di Nvidia", ""), ("Nvidia chiude in rialzo a fine seduta", "")]
    bad = [(t, tag(t)[0]) for t, c in T if tag(t)[0] != c]; chk(not bad, "etichette giuste, trappole evitate %s" % bad)
    chk(tag("Anthropic, trapelano indiscrezioni sul nuovo modello")[2] and tag("Apple reportedly in talks to buy startup")[2] and not tag("Il titolo potrebbe salire")[2], "indiscrezioni riconosciute")
    ev("""()=>{const b=state.items.find(i=>i.s!=='ETF'&&i.c),iso=h=>new Date(Date.now()-h*36e5).toISOString();const mk=(t,n,s,x)=>Object.assign({},b,{t,n,s,isin:'',asof:'2026-12-21',dq:[],x:x||{},m:Object.assign({},b.m,{price:100,atr:2,chg1d:.5}),sc:Object.assign({},b.sc,{signal:'ENTRA'})});
      state.items.unshift(mk('NVDA','Nvidia','Tech/AI'),mk('CALM','Calmissima','Tech/AI'),mk('CONT','Contiprossimi','Tech/AI',{er:'2026-12-24'}),mk('SWDA.MI','MSCI World','ETF'));state.events=[{d:'2026-12-23',t:'Inflazione USA',n:''}];window.iso=iso;
      state.news={updated:'1',t:{NVDA:{c48:9,c7:12,n:[{h:'Nvidia, indagine antitrust negli Stati Uniti <img src=x onerror=window.__p=1>',u:'https://news.google.com/a',s:'Ansa',at:iso(3)},{h:'Secondo indiscrezioni Nvidia prepara un nuovo chip',u:'https://news.google.com/b',s:'Wired',at:iso(20)},{h:'Nvidia firma un contratto miliardario',u:'https://news.google.com/c',s:'Sole',at:iso(30)},{h:'Gli analisti alzano il prezzo obiettivo di Nvidia',u:'https://news.google.com/d',s:'MF',at:iso(50)},{h:'cattiva',u:'javascript:alert(1)',s:'x',at:iso(1)}]},CALM:{c48:0,c7:0,n:[]}}};
      state.quotes={q:{NVDA:{p:95,pc:100,at:iso(.1)},CALM:{p:100.4,pc:100,at:iso(.1)}}};state.watch=[{id:'1',t:'NVDA'},{id:'2',t:'CALM'}]}""")
    L = lambda t: ev("t=>{const r=moveRisk(state.items.find(i=>i.t===t));return[r.lv,r.R.map(a=>a[1]).join(' | ')]}", t)
    r = L('NVDA'); chk(r[0] == 2 and '2,5 volte' in r[1] and 'Cause e indagini' in r[1] and '9 notizie' in r[1], 'livello alto con motivi (%s)' % r[1][:150])
    chk(L('CALM') == [0, ''] and L('CONT')[0] == 2 and 'tra 2 giorni' in L('CONT')[1] and L('SWDA.MI')[0] == 1 and 'Inflazione' in L('SWDA.MI')[1], 'titolo calmo, conti vicini, ETF con dato macro')
    ev("state.quotes.q.NVDA.p=99.5;state.news.t.NVDA.c48=2"); chk(L('NVDA')[0] == 1, 'solo una notizia pesante, senza movimento: livello medio, non alto'); ev("state.quotes.q.NVDA.p=95;state.news.t.NVDA.c48=9")
    S = [('denuncia una frode, con un danno di 500.000 euro e 1,5 milioni di lei da UniCredit Bank', 5e5), ('Multa da 2,5 miliardi di euro', 2.5e9), ('fined $5 million by SEC', 5e6), ('causa contro la banca, titolo a 45 euro', 0), ('sued for $1.2 billion', 1.2e9), ('indagine su 300 mila euro', 3e5), ('multa di 340 mln €', 3.4e8), ('indagine antitrust', 0), ('sanzione da 170 milioni di yen', 1e6), ('sanzione da 12.500.000 euro', 1.25e7)]
    m = [(h, v, ev("h=>newsSoldi(h)", h)) for h, v in S]; chk(all(abs(a - b) <= .02 * max(b, 1) for _, b, a in m), 'cifre lette dai titoli %s' % [z for z in m if abs(z[2] - z[1]) > .02 * max(z[1], 1)])
    ev("""()=>{const b=state.items.find(i=>i.t==='NVDA');const mk=(t,n,vol)=>Object.assign({},b,{t,n,m:Object.assign({},b.m,{price:80}),v:Array(80).fill(vol)});state.items.unshift(mk('UCG.MI','UniCredit',4e6),mk('PICC.MI','UniCredit Piccola',1e4));const N={c48:30,c7:31,n:[{h:'Commerzbank dice no al piano UniCredit sul consiglio',u:'https://news.google.com/1',s:'C',at:iso(3)},{h:'Lucian Becali denuncia una frode, con un danno di 500.000 euro e 1,5 milioni di lei da UniCredit Bank',u:'https://news.google.com/2',s:'I',at:iso(8)}]};state.news.t['UCG.MI']=N;state.news.t['PICC.MI']=N}""")
    r = L('UCG.MI'); chk(r[0] == 1 and 'Cause' not in r[1] and '30 notizie' in r[1], 'UniCredit, denuncia da 500 mila euro (vista dall\'utente il 29/12/2026): niente allarme rosso'); chk('Cause e indagini' in L('PICC.MI')[1], 'la stessa cifra per una società piccola conta')
    ev("openSheet('UCG.MI')"); t = ev("$('moveBox').textContent"); chk('Cifra piccola per questa società' in t and 'Può muoversi molto' not in t, 'e lo dice accanto alla notizia'); ev("closeSheet()")
    ev("state.news.t['UCG.MI'].n.push({h:'UniCredit, indagine antitrust in Germania',u:'https://news.google.com/3',s:'R',at:iso(9)})"); a = L('UCG.MI'); ev("state.news.t['UCG.MI'].n.push({h:'Tribunale di Berlino blocca la scalata: sanzioni per UniCredit',u:'https://news.google.com/4',s:'R',at:iso(12)})"); z = L('UCG.MI'); chk(a[0] == 1 and 'una notizia' in a[1] and z[0] == 2 and '2 notizie' in z[1], 'una notizia pesante: in ballo; due sullo stesso argomento: può muoversi molto'); ev("openSheet('UCG.MI')"); chk('antitrust' in ev("document.querySelector('#moveBox a').textContent"), 'in cima le notizie che spiegano l\'etichetta'); ev("closeSheet()")
    ev("openSheet('NVDA')"); pg.wait_for_timeout(300); t = ev("$('sheetBody').textContent"); ev("$('moveBox').scrollIntoView()"); pg.wait_for_timeout(150); pg.screenshot(path='/tmp/notizie.png')
    chk('Cosa può muoverlo adesso' in t and 'Può muoversi molto' in t and 'Prima di comprare' in t and t.index('Cosa può muoverlo') < t.index('Quando vendere') < t.index('Prima di comprare'), 'riquadro sopra i livelli e avviso vicino ai pulsanti')
    chk('Indiscrezione' in t and 'cattiva' not in t and not ev("window.__p") and ev("document.querySelectorAll('#shNews img').length") == 0 and ev("[...document.querySelectorAll('#shNews a')].every(a=>a.href.startsWith('https://')&&a.rel.includes('noopener'))"), 'link sicuri, testo ostile neutralizzato')
    ev("openSheet('CALM')"); t = ev("$('sheetBody').textContent"); chk('Nessun evento' in t and 'Nessuna notizia di rilievo' in t and 'Prima di comprare' not in t, 'titolo calmo: nessun allarme')
    ev("closeSheet();renderToday()"); t = ev("$('todayCard').textContent"); chk('Notizie e movimenti sui tuoi titoli' in t and 'NVDA' in t and 'CALM' not in t.split('I tuoi titoli')[0] and 'CALM' in t.split('tranquillo')[1], 'Per te oggi: in alto solo i titoli con qualcosa in ballo, il titolo calmo tra i tranquilli')
    ev("()=>{const s=state.items.find(i=>i.t==='SWDA.MI');state.items.unshift(Object.assign({},s,{t:'VWCE.MI',n:'All-World'}));state.watch.push({id:'3',t:'SWDA.MI'},{id:'4',t:'VWCE.MI'});renderToday()}"); t = ev("$('todayCard').textContent"); chk(t.count('Inflazione USA domani') == 1 and '2 ETF che segui' in t and 'SWDA.MI, VWCE.MI' in t, 'stesso motivo per più ETF: una riga sola')
    ev("state.events=[{d:'2026-12-17',t:'Riunione BCE',n:''}];state.items.find(i=>i.t==='CONT').x.er='2026-12-18'"); chk(L('SWDA.MI')[0] == 0 and L('CONT')[0] == 0, 'riunione e conti già passati: non risultano oggi (%s)' % L('SWDA.MI')); chk(ev("[dayDiff('2026-12-22'),dayDiff('2026-12-21'),dayDiff('2026-12-23'),daysTo('2026-12-01')]") == [0, -1, 1, 0], 'giorni di calendario giusti')
    ev("state.news={t:{NVDA:{n:'x',c48:{},c7:'a'}}};state.quotes={q:{}}"); chk(L('NVDA')[0] == 0, 'dati rovinati: nessun errore')
    s1 = ev("score({s:'Tech',fund:{rev:30,gm:60,cash:1}},{price:100,sma50:95,sma200:80,rsi:60,high20:99,volRatio:2}).signal"); chk(s1 == 'WATCH', "app e scanner usano la stessa regola")
    chk(ev("document.documentElement.scrollWidth") <= 390 and not errs, 'nessuno scorrimento, nessun errore %s' % errs[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
