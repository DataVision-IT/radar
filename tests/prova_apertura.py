"""Apertura con rete lenta: si entra subito con l'ultima analisi salvata, quella nuova la sostituisce da sola. Prezzi USA letti nel fuso giusto."""
import sys, os, json, time, threading, http.server, datetime as dt
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
S = {'lento': 0, 'market': None, 'cloud': 0}
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def log_message(self, *a): pass
    def _j(self, b):
        self.send_response(200); self.send_header('content-type', 'application/json'); self.send_header('content-length', str(len(b))); self.end_headers()
        try: self.wfile.write(b)
        except OSError: pass
    def do_GET(self):
        if '/rest/v1/' in self.path:
            S['cloud'] += 1; time.sleep(S['lento']); n = dt.datetime.now(dt.timezone.utc).isoformat()
            return self._j(json.dumps([{'col': 'extras', 'id': 'news', 'data': {'updated': n, 't': {'@USA': {'n': [{'h': '*Wall Street sale', 'u': 'https://e.it/a', 's': 'Prova', 'at': n}], 'r': n}}}}]).encode())
        if '/data/' in self.path: time.sleep(S['lento'])
        if 'data/market.json' in self.path and S['market']: return self._j(S['market'])
        super().do_GET()
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8941), H); srv.daemon_threads = True; threading.Thread(target=srv.serve_forever, daemon=True).start()
U = 'http://127.0.0.1:8941/index.html'
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(viewport={'width': 360, 'height': 705}, service_workers='allow'); pg = c.new_page(); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto(U + '?nointro'); pg.wait_for_timeout(1500); d = json.loads(pg.evaluate("JSON.stringify(demoData())")); d['source'] = 'yfinance'; now = dt.datetime.now(dt.timezone.utc)
    def pubblica(h, n): d['updated'] = (now - dt.timedelta(hours=h)).isoformat(); d['items'][0]['n'] = n; S['market'] = json.dumps(d).encode()
    pubblica(2, 'Versione vecchia'); pg.reload(); pg.wait_for_timeout(2500); chk(pg.evaluate("state.items.some(i=>i.n==='Versione vecchia')"), 'prima apertura: analisi letta e salvata')
    pubblica(0.1, 'Versione nuova'); S['lento'] = 9
    pg.evaluate("localStorage.setItem('ar_introv','rapida');localStorage.setItem('ar_cloud',JSON.stringify({url:'http://127.0.0.1:8941',key:'k',room:'x'.repeat(24)}))")
    t = time.time(); pg.goto(U); pg.wait_for_function("!document.getElementById('intro')", polling=50); dv = time.time() - t
    chk(dv < 5, 'rete ferma per 9 secondi: si entra lo stesso (%.1f s)' % dv); r = pg.evaluate("[state.items.some(i=>i.n==='Versione vecchia'),$('srcTxt').textContent,$('todayCard').textContent,$('saluteBar').hidden]")
    chk(r[0] and r[1].startswith('Aggiorno') and r[3], 'intanto mostra l\'ultima analisi e lo dice (%s)' % r[1]); chk('Controllo notizie' in r[2] and 'Niente di urgente' not in r[2], 'non dice «niente di urgente» prima di aver controllato')
    pg.wait_for_function("state.items.some(i=>i.n==='Versione nuova')", timeout=20000); pg.wait_for_timeout(1500); r = pg.evaluate("[$('srcTxt').textContent,$('todayCard').textContent]")
    chk(r[0].startswith('Dati delle'), 'arriva la nuova e la sostituisce (%s)' % r[0]); chk('Wall Street sale' in r[1] and '*' not in r[1] and 'Controllo' not in r[1], 'notizie arrivate, senza asterisco')
    S['lento'] = 0; pg.evaluate("()=>{state.watch=[{t:state.items[0].t,target:5,dir:'down',addedAt:'2026-12-16T10:00:00Z',note:'nota'}];renderDiary()}"); w = pg.evaluate("$('watchList').textContent")
    chk('Avviso se scende a 5,00 · nota · seguito dal 16/12' in w, 'watchlist compatta (%s)' % w[:120])
    pg.evaluate("document.querySelector('#srcTxt').textContent='Dati vecchi · 23/12, 20:53'"); g = pg.evaluate("[$('cfgBtn').getBoundingClientRect().right,innerWidth]"); chk(g[0] <= g[1] - 10, 'ingranaggio dentro lo schermo %s' % g)
    chk(pg.evaluate("[nfmt(1234.5),eur(-5000).replace(/\\s/g,' '),nfmt(-1.5)]") == ['1.234,50', '−5.000,00 €', '−1,50'], 'numeri: punto delle migliaia e segno meno')
    # borse chiuse prima delle feste: la prossima apertura si calcolava per ogni titolo e bloccava il telefono per 7-9 secondi
    ms = pg.evaluate("""()=>{const T=Date.parse('2026-12-23T21:10:00Z'),D=Date;window.Date=class extends D{constructor(...a){a.length?super(...a):super(T)}static now(){return T}};MKS={};state.watch=state.items.slice(0,15).map(x=>({t:x.t,target:1,dir:'down'}));
      const a=performance.now();renderToday();renderRadar();renderDiary();const r=performance.now()-a,n=[mktStatus('AAPL').next,mktStatus('ENI.MI').next];window.Date=D;MKS={};return[Math.round(r),n]}""")
    chk(ms[0] < 250, 'borse chiuse: titoli e diario pronti subito (%s ms)' % ms[0]); chk('gioved' in ms[1][0] and '15:30' in ms[1][0] and 'luned' in ms[1][1] and '09:00' in ms[1][1], 'prossima apertura giusta %s' % ms[1])
    v = pg.evaluate("""async()=>{state.news=null;renderToday();const c=[...document.querySelectorAll('#radarList [data-t]')][4],t=c.dataset.t;c.scrollIntoView();scrollBy(0,-150);await new Promise(r=>setTimeout(r,300));const y=()=>Math.round(document.querySelector('#radarList [data-t="'+t+'"]').getBoundingClientRect().top),A=y(),H=document.body.scrollHeight;
      fermaVista(()=>{state.news={updated:'x',t:{'@USA':{n:[1,2,3].map(i=>({h:'Titolo '+i,u:'https://e.it/'+i,s:'P',at:new Date().toISOString()}))},'@ITA':{n:[{h:'Altro titolo',u:'https://e.it/9',s:'P',at:new Date().toISOString()}]}}};renderToday();renderRadar()});await new Promise(r=>setTimeout(r,300));return[A,y(),document.body.scrollHeight-H]}""")
    chk(abs(v[0] - v[1]) <= 2 and v[2] > 20, 'arrivano notizie in alto: quello che leggi resta fermo %s' % v)
    r = pg.evaluate("""()=>{const D=Date,V=iso=>{const T=D.parse(iso);window.Date=class extends D{constructor(...a){a.length?super(...a):super(T)}static now(){return T}};MKS={}},o=[];const t=state.items.find(i=>/^[A-Z]{2,5}$/.test(i.t)&&i.s!=='ETF').t;
      state.watch=[{t}];state.quotes={updated:'x',q:{[t]:{p:152.91,pc:137.85,at:'2026-12-23T20:55:00Z',ah:{p:154.05,at:'2026-12-23T21:49:00Z',k:'post'}}}};
      V('2026-12-23T21:50:00Z');o.push(ahLine(t).replace(/<[^>]*>/g,' ').replace(/ +/g,' '));renderDiary();o.push($('watchList').textContent.includes('Fuori orario 154,05'));openSheet(t);o.push($('shAh').textContent.includes('154,05'));closeSheet();
      V('2026-12-24T15:00:00Z');o.push(ahLine(t));V('2026-12-24T08:00:00Z');o.push(ahLine(t).includes('del 23/12'));o.push(priceOf(t));window.Date=D;MKS={};return o}""")
    chk('Dopo la chiusura 154,05 +0,7' in r[0] and '22:49' in r[0] and r[1] and r[2], 'fuori orario: prezzo a parte in scheda e watchlist (%s)' % r[0].strip()); chk(r[3] == '' and r[4] and r[5] == 152.91, 'a borsa aperta sparisce, il giorno dopo dice la data, avvisi sul prezzo di chiusura %s' % r[3:])
    chk(not er, 'nessun errore %s' % er[:2]); b.close()
try: import pandas as pd
except ImportError: pd = None
if pd is not None:
    import scan
    ix = pd.date_range('2026-12-23 08:00', '2026-12-23 20:05', freq='5min', tz='UTC')
    for fuso in ('Europe/Rome', 'UTC', 'America/New_York'):
        f = lambda a: pd.DataFrame({'Close': [100 + i * .01 for i in range(len(ix))], 'High': 200., 'Low': 50.}, index=ix).where(pd.Series([a[0] <= h.hour * 60 + h.minute <= a[1] for h in ix], index=ix))
        df = pd.concat({'NVDA': f((870, 1205)), 'ENI.MI': f((480, 985))}, axis=1); df.index = df.index.tz_convert(fuso); q = scan.quotes_from_df(df, ['NVDA', 'ENI.MI'])
        at = {t: pd.Timestamp(v['at']).tz_convert('UTC').strftime('%H:%M') for t, v in q.items()}; chk(at == {'NVDA': '20:05', 'ENI.MI': '16:25'}, 'indice in %s: ultimo scambio giusto %s' % (fuso, at))
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
