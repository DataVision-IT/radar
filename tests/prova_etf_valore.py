"""ETF con verdetto proprio, termometro del prezzo, analisti, effetto della notizia, notizie di mercato."""
import sys, os, json, threading, http.server, functools, datetime as dt
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); ok = True
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8918), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
CLK = "(()=>{const R=Date,off=R.UTC(2026,11,22,16,0,0)-R.now();class D extends R{constructor(...a){if(a.length)super(...a);else super(R.now()+off)}static now(){return R.now()+off}};window.Date=D;localStorage.setItem('ar_fh','k'.repeat(40));window.WebSocket=class{constructor(){this.readyState=0}send(){}close(){}}})()"
BT = {"az": {"label": "Azionari", "n": 12, "from": "1993-01-29", "hold": {"1": {"n": 12, "pos": 78, "med": 12.6, "bad": -16.0, "min": -69.1}, "2": {"n": 12, "pos": 86, "med": 23.2, "bad": -12.3, "min": -77.7}, "3": {"n": 12, "pos": 91, "med": 33.6, "bad": -3.4, "min": -78.4}}, "st": {"su": {"avg": 2.48, "drop": 11.7}, "giu": {"avg": 3.55, "drop": 23.1}}, "str": {"n": 12, "hr": 10.1, "hd": -45.7, "sr": 6.4, "sd": -30.3, "sw": 3.6, "win": 0}}}
MET = {"metric": {"peTTM": 30.2, "psTTM": 12, "revenueGrowthTTMYoy": 65.4}, "series": {"annual": {"pe": [{"period": str(2026 - i), "v": v} for i, v in enumerate([40, 55, 60, 35, 80, 45])]}}}
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 1000}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e))); pg.add_init_script(CLK); mode = {"bad": False}
    def route(r):
        u = r.request.url; d = {}
        if 'stock/metric' in u: d = "x" if mode["bad"] else MET
        elif 'recommendation' in u: d = [{"period": "2026-11-01", "buy": 20, "strongBuy": 20, "hold": 6, "sell": 1, "strongSell": 0}, {"period": "2026-12-01", "buy": 18, "strongBuy": 19, "hold": 8, "sell": 1, "strongSell": 0}] if not mode["bad"] else {"a": 1}
        elif 'company-news' in u: d = []
        r.fulfill(status=200, content_type="application/json", headers={"Access-Control-Allow-Origin": "*"}, body=json.dumps(d))
    pg.route("https://finnhub.io/**", route); pg.goto('http://127.0.0.1:8918/index.html?nointro'); pg.wait_for_timeout(5500); ev = pg.evaluate
    ev("""(B)=>{const b=state.items.find(i=>i.s!=='ETF'&&i.c),iso=h=>new Date(Date.now()-h*36e5).toISOString();const n=b.c.length,d0=new Date(Date.parse('2026-12-21T12:00:00Z')-(n-1)*864e5).toISOString().slice(0,10),mk=(t,nm,s,o)=>Object.assign({},b,{t,n:nm,s,isin:'',asof:'2026-12-21',d0,dg:Array(n-1).fill(1),dq:[],x:{},c:b.c.map(v=>v/b.c[n-1]*100),m:Object.assign({},b.m,{price:100,sma50:101,sma200:o.a200,atr:2,chg1d:0}),sc:Object.assign({},b.sc,{signal:o.sg})},o.ac?{ac:o.ac}:{});
      state.items.unshift(mk('NVDA','Nvidia','Tech/AI',{a200:90,sg:'WATCH'}),mk('SWDA.MI','MSCI World','ETF',{a200:110,sg:'EVITA',ac:'ETF azionari'}),mk('XEON.MI','Overnight','ETF',{a200:90,sg:'WATCH',ac:'Monetario'}));state.bt={etf:B};
      const N=(h,k)=>({c48:1,c7:3,n:[{h,u:'https://news.google.com/'+k,s:'Ansa',at:iso(4)}]});state.news={updated:'2',t:{NVDA:N('S&P taglia il rating di Nvidia','a'),'@USA':N('Wall Street in calo sui chip','b'),'@BCE':N('La Bce lascia i tassi fermi','c'),'@ITA':N('Piazza Affari chiude in rialzo','d')}};
      state.quotes={q:{NVDA:{p:95.6,pc:100,at:iso(.1)}}};renderRadar()}""", BT)
    ev("openSheet('SWDA.MI')"); pg.wait_for_timeout(300); t = ev("$('sheetBody').textContent"); ev("$('etfBox').scrollIntoView()"); pg.wait_for_timeout(150); pg.screenshot(path='/tmp/ev1.png')
    chk('TREND GIÙ' in t and 'EVITA' not in t and 'Per un ETF contano gli anni' in t and 'Quando vendere' not in t, "ETF sotto la media: 'TREND GIÙ', niente EVITA né stop")
    chk('in utile 91%' in t and '+6,4%' in t and '+10,1%' in t and '−45,7%' in t and '23% dei casi' in t and '12%)' in t, 'numeri del test storico')
    chk('Wall Street in calo' in t and 'Bce lascia' in t and 'su tutto il mercato' in t and 'prezzo da prima' not in t, 'ETF: notizie di mercato')
    ev("openSheet('XEON.MI')"); chk('TREND' not in ev("$('sheetBody').querySelector('.badge').textContent"), 'monetario: resta come prima')
    ev("state.bt=null;openSheet('SWDA.MI')"); t = ev("$('etfBox').textContent"); chk('prossima sincronizzazione' in t and 'NaN' not in t and 'undefined' not in t, 'senza test storico: nessun numero inventato')
    ev("mktStatus=()=>({open:true,name:'USA'})")   # prezzo di 6 minuti fa: borsa aperta, in qualunque giorno giri la prova
    ev("openSheet('NVDA')"); pg.wait_for_timeout(1200); t = ev("$('sheetBody').textContent"); ev("$('valBox').scrollIntoView()"); pg.wait_for_timeout(150); pg.screenshot(path='/tmp/ev2.png')
    chk('Termometro del prezzo' in t and 'Meno caro del suo solito' in t and '30,2' in t and 'crescono del 65%' in t, 'termometro: confronto con la sua storia'); chk('37 compra, 8 tieni, 1 vendi' in t and '−3 compra' in t, 'analisti e variazione nel mese')
    chk('prezzo da prima della notizia −4,40%' in t and 'Giudizio sul credito' in t, "effetto dalla vigilia della notizia (%s)" % t[t.find('prezzo da prima'):][:45])
    ev("closeSheet();renderToday()"); t = ev("$('todayCard').textContent"); chk('Dal mercato' in t and 'Piazza Affari chiude' in t, 'Per te oggi: notizie dal mercato')
    f = lambda m: ev("m=>{const v=valOf(m);return v&&[v.k,v.now,v.n]}", m); chk(f({"metric": {"peTTM": -5, "psTTM": 8}}) == ['ps', 8, 0] and f({}) is None and f(None) is None and f({"metric": {"peTTM": "x"}, "series": 3}) is None, 'in perdita usa i ricavi; dati assenti o rovinati: niente')
    mode["bad"] = True; ev("INFO={};openSheet('NVDA')"); pg.wait_for_timeout(1000); chk(ev("$('shVal').textContent") == '', 'risposta strana di Finnhub: riquadro nascosto')
    chk(ev("document.documentElement.scrollWidth") <= 390 and not errs, 'nessuno scorrimento, nessun errore %s' % errs[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
