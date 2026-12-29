"""Storico dei segnali: indice misurato negli stessi giorni dell'operazione, confronto con il titolo a caso, numeri all'italiana."""
import functools, http.server, os, sys, threading
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner'))
import backtest as B
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
N = 80; D = ['2026-%02d-%02d' % (1 + i // 28, 1 + i % 28) for i in range(N)]; base = lambda: {'c': [100.0] * N, 'h': [101.0] * N, 'l': [99.0] * N, 'o': [100.0] * N, 'd': D}
s = base(); s['h'][5] = 105; chk(B.outcome(s, 0, 1.0) == ((104 / 100 - 1) * 100, 2.0, False, 5), 'target colpito: esce quel giorno')
s = base(); s['l'][7] = 97; r = B.outcome(s, 0, 1.0); chk(r[1] == -1 and r[2] and r[3] == 7, 'stop colpito: perde 1 R')
s = base(); s['l'][7] = 90; s['o'][7] = 92; r = B.outcome(s, 0, 1.0); chk(r[1] == -4 and round(r[0], 6) == -8, 'apertura sotto lo stop: perde di piu, non finge 1 R'); s.pop('o'); chk(B.outcome(s, 0, 1.0)[1] == -1, 'senza aperture: come prima')
chk(B.outcome(base(), 0, 1.0)[3] == 61, 'senza stop ne target: esce dopo 60 sedute')
spy = {'d': D, 'c': [100.0 + i for i in range(N)]}; chk(round(B.spy_stesso_periodo(spy, D[1], D[5]), 4) == round((105 / 101 - 1) * 100, 4) and round(B.spy_stesso_periodo(spy, D[1], '2026-01-05x'), 4) == round((104 / 101 - 1) * 100, 4), 'indice negli stessi giorni, anche se manca una data')
o = [(g, r, 1 if k % 3 else -5, 0 if k % 3 else -3, R, False, y, y + '-%02d' % k) for g, r, R, y in (('all', 'rialzista', .1, '2025'), ('all', 'cauto', .3, '2026'), ('pullback', 'rialzista', .2, '2025')) for k in range(40)] + [('all', 'rialzista', 1, 0, 9, False, '2024', '2024-12-31')] * 40; z = B.summarize(o); chk(z['all']['yr'] == {'2025': .1, '2026': .3} and z['pullback']['yr'] == {'2025': .2} and z['breakout']['tot'] == {'n': 0}, 'R per anno'); chk(z['all']['tot']['excess'] == -.7, 'contro S&P e una media, non il valore di mezzo %s' % z['all']['tot']['excess'])
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8983), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2); er = []; pg.on('pageerror', lambda e: er.append(str(e))); pg.goto('http://127.0.0.1:8983/index.html?nointro'); pg.wait_for_timeout(1500); ev = pg.evaluate
    ev("""()=>{const m=(l,n,w,e,r,g,y)=>({label:l,tot:{n,win:w,excess:e,avgR:r},reg:{rialzista:{avgR:g[0]},cauto:{avgR:g[1]},ribassista:{avgR:g[2]}},yr:y});
      window.X={from:'2022-12-22',to:'2026-09-30',tickers:1319,obs:239777,horizon:60,v:3,setups:{all:m('Tutti i titoli (riferimento)',170515,38.7,-.94,.13,[.09,.12,.48],{2023:.1,2024:.1,2025:.2}),breakout:m('Breakout con volumi',4296,35.5,-1.09,.05,[.03,.13,.38],{2023:0,2024:.2,2025:.1}),pullback:m('Pullback in trend',10209,39.8,-.26,.17,[.17,.13,.37],{2023:.2,2024:.2,2025:.1}),base:m('Base stretta',17418,37,-.62,.09,[.1,.07,.05],{}),rs80:m('Forza relativa',33272,37.4,-1.4,.1,[.07,.09,.34],{}),rsbase:{label:'Pochi',tot:{n:12},reg:{}}}};
      state.plan.prof={bk:'tr'};state.rules={cap:1000,pos:2,risk:1,ven:'mi'};state.bt=X;renderBt();goTab('radar');document.querySelectorAll('#btCard details').forEach(d=>d.open=true)}""")
    t = ev("$('btCard').innerText"); L = ev("[...document.querySelectorAll('#btCard table:first-of-type')][0].innerText")
    chk('170.515' in t and '10.209' in t and '+0,10' in L and '37,0%' in L and '−0,26%' in L, 'migliaia, due decimali, segno meno'); chk('239.777' in t and '1.319' in t, 'anche nella nota')
    chk(ev("[...document.querySelectorAll('#btCard table')][0].rows[2].cells[4].className").endswith('bad') and ev("[...document.querySelectorAll('#btCard table')][0].rows[3].cells[4].innerText") == 'pari' and 'Nessuna di queste figure' in t and 'Peggio del caso: Breakout' in t, 'giudizio rispetto al caso, non rispetto a zero')
    chk('meglio 2 anni su 3' in t and 'meglio 1 anno su 3' in t and 'pochi casi (12)' in t, 'anni e casi scarsi'); chk('1,70' in t and f"{ev('rulesCalc(rulesVals()).rt'):.2f}".replace('.', ',') in t and ev('rulesCalc(rulesVals()).rt') >= 2 and 'si mangiano' in t, 'in euro: vantaggio contro costi'); chk(ev("document.documentElement.scrollWidth") <= 360 and ev("[...document.querySelectorAll('#btCard table')].every(e=>e.scrollWidth<=e.parentElement.clientWidth+1)"), 'sta in 360 px senza scorrere')
    pg.evaluate("radView('tit')"); pg.locator('#btCard').screenshot(path=sys.argv[1] if len(sys.argv) > 1 else '/tmp/storico.png')
    chk('S&P' not in ev("(()=>{delete X.v;X.setups.pullback.tot.avgR=.2;renderBt();return $('btCard').querySelector('table').innerText})()") and 'Meglio di un titolo preso a caso: Pullback' in ev("$('btCard').textContent"), 'dati vecchi: la colonna sbagliata non si mostra')
    d = ev("(()=>{const f=(g,r)=>({t:'Q1',s:'Tech',cal:'x',x:{},m:{price:100,atr:2},fund:{gm:g,rev:r}}),a=f(-10,5),b=f(40,-3),c=f(40,3);a.m.atr=6;c.x.er=new Date(Date.now()+5*864e5).toISOString().slice(0,10);return[deboli(a).join(),deboli(b).join(),deboli(c).join(),deboli(f(40,3)).join()]})()")
    chk(d[0] == 'vende in perdita,molto ballerino' and d[1] == 'ricavi in calo' and d[2].startswith('conti tra') and d[3] == '', 'punti deboli in vista %s' % d)
    n = ev("(()=>{const g=n=>({log:Array.from({length:n},(_,i)=>({t:'T'+i,d:new Date().toISOString().slice(0,10)}))});state.sig=g(3);const a=newSigSet().size;state.sig=g(60);return[a,newSigSet().size]})()"); chk(n == [3, 0], 'sessanta segnali insieme non sono novita')
    ev("renderHighlights()"); chk('primo filtro' in ev("$('hlCard').innerText") or 'Per punteggio' in ev("$('hlCard').innerText"), 'in evidenza'); chk('non "compralo"' in ev("$('hlCard').innerText"), 'dice che non e un consiglio'); ev("scrollTo(0,0)"); pg.screenshot(path='/tmp/evid.png')
    ev("(()=>{for(const q of [null,{},{setups:{}},{setups:{all:{tot:{}}},from:'2022',to:'2026'}]){state.bt=q;renderBt()}})()"); chk(not er, 'dati mancanti: nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
