"""Scheda ETF: prima gli anni, indicatori di breve spenti; etichette massimo/minimo; date attese per borsa; asta di chiusura."""
import sys, os, threading, http.server, functools
from datetime import date
import pandas as pd
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
import scan as S
chk([S.pasqua(y) for y in (2025, 2026, 2027, 2028)] == [date(2025, 4, 20), date(2026, 4, 5), date(2027, 3, 28), date(2028, 4, 16)], 'Pasqua')
chk(S.data_attesa('VNGA60.MI', '2026-12-24') == '2026-12-23' and S.data_attesa('NVDA', '2026-12-24') == '2026-12-24' and S.data_attesa('X.L', '2026-12-24') == '2026-12-24', 'il 24 dicembre Milano è chiusa: nessun falso allarme')
chk(S.data_attesa('ENI.MI', '2027-03-29') == '2027-03-25' and S.data_attesa('ENI.MI', '2026-12-28') == '2026-12-28', 'Pasquetta, venerdì santo e giorni normali')
def df(g, tz, p): i = pd.DatetimeIndex([pd.Timestamp(x, tz=tz) for x in g]); return pd.DataFrame({'Open': p, 'High': p, 'Low': p, 'Close': p, 'Volume': 1}, index=i)
q = S.quotes_from_df(df(['2026-12-22 17:15', '2026-12-23 17:00', '2026-12-23 17:15', '2026-12-23 17:30'], 'Europe/Rome', [44.4, 44.55, 44.59, 44.63]), ['VNGA80.MI'])['VNGA80.MI']
chk(q['p'] == 44.63 and 'ah' not in q and q['pc'] == 44.4, "Milano: l'asta delle 17:30 è il prezzo ufficiale %s" % q)
q = S.quotes_from_df(df(['2026-12-22 15:45', '2026-12-23 15:45', '2026-12-23 16:00', '2026-12-23 18:00'], 'America/New_York', [10., 11., 11.1, 11.5]), ['NVDA'])['NVDA']
chk(q['p'] == 11 and q['ah']['p'] == 11.5, 'New York: il dopo borsa resta a parte')
q = S.quotes_from_df(df(['2026-12-23 15:45', '2026-12-24 12:45', '2026-12-24 13:15', '2026-12-24 15:45', '2026-12-24 16:55'], 'America/New_York', [10., 11., 10.9, 10.7, 10.8]), ['NVDA'])['NVDA']
chk(q['p'] == 11 and q['ah']['p'] == 10.8, 'vigilia di Natale: New York chiude alle 13, dopo è fuori orario %s' % q)
chk([S.usa_mezza_giornata(date(*d)) for d in ((2026, 12, 24), (2027, 12, 24), (2026, 11, 27), (2026, 11, 20), (2028, 7, 3), (2026, 7, 3), (2026, 12, 23))] == [True, False, True, False, True, False, False], 'mezze giornate USA')
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); H.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8951), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto('http://127.0.0.1:8951/index.html?nointro'); pg.wait_for_timeout(1300); ev = pg.evaluate
    ev("""()=>{const w=i=>100+12*Math.sin(i/17)+i*.05,x=state.items.find(i=>i.s!=='ETF'),mk=(t,s,ac)=>({...x,t,n:t,s,ac,c:[...Array(260)].map((_,i)=>w(i)),h:[...Array(260)].map((_,i)=>w(i)+1),l:[...Array(260)].map((_,i)=>w(i)-1),v:Array(260).fill(1e6),m:{...x.m,price:w(259),sma200:100,atr:2}});
      state.items.push(mk('VNGA60.MI','ETF','Bilanciati'),mk('ZZZ','Tech'));openSheet('VNGA60.MI')}"""); pg.wait_for_timeout(500)
    sv = "document.querySelector('#ichHost svg.ichsvg').textContent"
    t = ev(sv); chk('Slancio' not in t and not ev("!!document.querySelector('#ichHost .flip')"), 'ETF bilanciato: niente indicatori di breve in primo piano')
    chk('massimo' in t and 'minimo' in t, 'massimo e minimo sono scritti'); chk(ev("[...document.querySelectorAll('#ichHost .chipl')].every(e=>{const a=e.getBoundingClientRect(),s=e.ownerSVGElement.getBoundingClientRect();return a.right<=s.right+.5&&a.top>=s.top-.5&&a.bottom<=s.bottom+.5})"), 'e stanno dentro il grafico')
    chk(ev("$('shVer').compareDocumentPosition($('grLg'))===4&&!$('grLg').open&&!!$('etfBox')"), 'prima il riquadro sugli anni, poi il breve, chiuso')
    chk(not ev("!!document.querySelector('#sheetBody .rgw')"), 'ETF da tenere anni: nessun punteggio in cima')
    # la SMA200 sotto i prezzi allarga la scala, ma non è il minimo
    lab = "[...document.querySelectorAll('#ichHost .chipt')].map(e=>e.textContent)"; vv = ev("(()=>{const x=state.items.find(i=>i.t==='VNGA60.MI');x.c=x.c.map((_,i)=>i<150?60+i*.2:110+6*Math.sin((i-150)/9)+(i-150)*.02);x.h=x.c.map(v=>v+1);x.l=x.c.map(v=>v-1);x.m.price=x.c[259];state.ich.r='3M';openSheet(x.t);const v=x.c.slice(-64);return [f2(Math.max(...v)),f2(Math.min(...v)),Math.min(...smaSeries(x.c,200).slice(-64).filter(q=>q!=null))<Math.min(...v)]})()"); pg.wait_for_timeout(400)
    g = ev(lab); chk(vv[2] and len(g) == 2 and g == vv[:2], 'massimo e minimo sono quelli del prezzo, non delle medie %s %s' % (g, vv))
    o = ev("[...document.querySelectorAll('#ichHost .ichbar button')].map(b=>b.textContent.trim()).filter(z=>/^[A-Z][a-z]{4,}$/.test(z)&&z!=='Tutto')"); chk(o == ['Medie', 'Protezione', 'Volumi', 'Slancio'], 'ETF: volumi prima dello slancio %s' % o)
    ev("(()=>{const x=state.items.find(i=>i.t==='VNGA60.MI');x.ter=.25;openSheet(x.t)})()"); pg.wait_for_timeout(300); chk('0,25%' in ev("document.querySelector('#sheetBody .rgw').innerText") and "costo l'anno" in ev("document.querySelector('#sheetBody .rgw').innerText"), 'costo annuo in cima, al posto del punteggio')
    ev("state.news={t:{'@USA':{n:[{h:'Bitcoin 2027: Fed e rischio',u:'https://a.it/1',s:'X',at:new Date().toISOString()},{h:'Trump contro la Fed',u:'https://a.it/2',s:'Bitcoin News',at:new Date().toISOString()},{h:'Wall Street chiude in rialzo',u:'https://a.it/3',s:'Ansa',at:new Date().toISOString()}]}}}"); n = ev("newsOf(state.items.find(i=>i.t==='VNGA60.MI')).map(a=>a.h)"); chk(n == ['Wall Street chiude in rialzo'], 'ETF: niente notizie sulle cripto %s' % n)
    ev("openSheet('ZZZ')"); chk('punteggio' in ev("document.querySelector('#sheetBody .rgw').innerText"), 'azioni: il punteggio resta'); ev("openSheet('VNGA60.MI')"); pg.wait_for_timeout(300)
    if len(sys.argv) > 1: ev("$('sheetBody').parentElement.scrollTop=0"); pg.screenshot(path=sys.argv[1])
    pg.click('#ichHost [data-ich-rsi]'); chk('Slancio' in ev(sv) and ev("lsGet('ar_ich2',{}).ersi===true&&lsGet('ar_ich2',{}).rsi===true"), 'si accendono con un tocco e se lo ricorda')
    ev("closeSheet?closeSheet():0") if ev("typeof closeSheet==='function'") else None; ev("openSheet('ZZZ')"); pg.wait_for_timeout(400); chk('Slancio' in ev(sv) and ev("!!$('grBox')&&!$('grLg')&&document.querySelectorAll('#shVer').length===1"), 'titolo singolo: tutto come prima')
    # prezzo molto sotto le medie: comanda il prezzo
    z = ev("(()=>{const x=state.items.find(i=>i.t==='ZZZ');x.c=x.c.map((_,i)=>i<220?190-(i%7):150-(i-220)*.5+4*Math.sin(i/2));x.h=x.c.map(v=>v+2);x.l=x.c.map(v=>v-2);x.m.price=x.c[259];x.m.sma200=183;state.ich.r='1M';openSheet('ZZZ');const s=document.querySelector('#ichHost svg.ichsvg'),p=[...s.querySelectorAll('path')].find(e=>e.getAttribute('stroke-width')==='1.9').getBBox();return[p.height,$('ichHost').querySelector('[data-sma=\"200\"]').textContent,s.querySelectorAll('g[clip-path]').length]})()")
    chk(z[0] > 95 and 'più in alto' in z[1] and z[2] == 1, 'la linea del prezzo non resta schiacciata %s' % z)
    if len(sys.argv) > 1: pg.wait_for_timeout(300); pg.screenshot(path=sys.argv[1].replace('.png', '2.png'))
    r = ev("(()=>{const x=state.items.find(i=>i.t==='ZZZ'),t0=new Date(Date.now()-864e5).toISOString().slice(0,10);x.t='NVDA';x.asof=t0;x.m.price=100;state.items=state.items.filter(i=>i===x||i.t!=='NVDA');state.quotes={q:{NVDA:{p:98,pc:97,at:t0+'T18:00:00Z',ah:{p:101,at:t0+'T21:55:00Z',k:'post'}}}};state.data.updated=new Date().toISOString();const a=ahOf('NVDA');return a?[pxNow(x).p,a.chg]:mktStatus('NVDA')})()")
    chk(isinstance(r, dict) or abs(r[1] - (101 / r[0] - 1) * 100) < .01, 'fuori orario: percentuale sul prezzo mostrato in alto %s' % r)
    chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
