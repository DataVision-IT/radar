"""Grafico: linea di protezione (SuperTrend), slancio (RSI) e lettura in parole semplici."""
import sys, os, json, math, random, threading, http.server, functools
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
import scan as S
R = random.Random(7); c = [100.0]
for i in range(259): c.append(c[-1] * math.exp(R.gauss(.0025 if i < 170 or i > 225 else -.009, .014)))
c = [round(x, 2) for x in c]; h = [round(x * (1 + abs(R.gauss(0, .007))), 2) for x in c]; l = [round(x * (1 - abs(R.gauss(0, .007))), 2) for x in c]
def st(h, l, c, n=10, k=3):   # riferimento scritto a parte
    a = fu = fl = None; d = 1; V, D = [None] * len(c), [0] * len(c)
    for i in range(1, len(c)):
        t = max(h[i] - l[i], abs(h[i] - c[i-1]), abs(l[i] - c[i-1])); a = t if a is None else a * (1 - 1/n) + t / n
        if i < n: continue
        u, b = (h[i] + l[i]) / 2 + k * a, (h[i] + l[i]) / 2 - k * a
        if fu is not None: u = u if u < fu or c[i-1] > fu else fu; b = b if b > fl or c[i-1] < fl else fl
        fu, fl = u, b
        if d == 1 and c[i] < fl: d = -1
        elif d == -1 and c[i] > fu: d = 1
        V[i] = fl if d == 1 else fu; D[i] = d
    return V, D
V, D = st(h, l, c)
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); H.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8948), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto('http://127.0.0.1:8948/index.html?nointro'); pg.wait_for_timeout(1400); ev = pg.evaluate
    ev("""([c,h,l])=>{const x=state.items.find(i=>i.t==='NVDA');Object.assign(x,{c,h,l,v:c.map(()=>1e6)});let t=Date.UTC(2025,11,12),d=[];for(let i=0;i<c.length-1;i++)d.push([1,3,1][i%3]);x.d0='2025-12-12';x.dg=d.map(()=>1);x.asof='2026-12-23';
      const a=(n)=>c.slice(-n).reduce((s,v)=>s+v,0)/n;Object.assign(x.m,{price:c[c.length-1],sma50:a(50),sma200:a(200),atr:c[c.length-1]*.02});window.X=x;state.ich=ichClean({r:'1A'});state.quotes={q:{}}}""", [c, h, l])
    P = ev("protSerie(X)"); chk(all(x is None or abs(x - y) < 1e-6 for x, y in zip(P['v'], V)) and P['d'] == D and D.count(1) > 40 and D.count(-1) > 20, 'linea di protezione: uguale al calcolo di riferimento, nei due versi')
    chk(abs(ev("rsiSerie(X.c)[X.c.length-1]") - S.rsi(c)) < 1e-6, 'slancio: uguale a quello dello scanner'); k = next(i for i in range(len(D) - 1, 30, -1) if D[i-1] != D[-1]); chk(P['at'] == k, 'giorno in cui ha cambiato lato')
    chk(ev("rsiSerie([1,2,3])").count(None) == 3 and ev("[protSerie({}),protSerie({c:[1]}),protSerie({c:X.c,h:X.h.slice(1),l:X.l}),protSerie({c:X.c.map((v,i)=>i===9?'<b>':v),h:X.h,l:X.l})]") == [None] * 4, 'storia corta o dati rovinati: niente linea')
    ev("openSheet('NVDA')"); pg.wait_for_timeout(300); t = ev("$('grBox').innerText"); print(t[:700])
    fl = sum(1 for i in range(8, 260) if V[i-1] is not None and i > 30 and D[i] != D[i-1] and D[i-1]); chk(ev("document.querySelectorAll('#ichHost .flip').length") == fl, 'un triangolo per ogni cambio (%d)' % fl); chk(ev("!!document.querySelector('#ichHost [data-ich-rsi].on')&&!!document.querySelector('#ichHost [data-ich-st].on')"), 'accesi di partenza')
    chk(ev("(()=>{const s=document.querySelector('#ichHost svg.ichsvg'),v=s.viewBox.baseVal;return[...s.querySelectorAll('path,text,rect,line')].filter(e=>!e.closest('[data-ichx]')).every(e=>{const b=e.getBBox();return b.x>=-1&&b.y>=-1&&b.y+b.height<=v.height+1&&b.x+b.width<=v.width+3})})()"), 'tutto dentro il riquadro')
    chk(ev("(()=>{const s=document.querySelector('#ichHost svg.ichsvg');return !!s.querySelector('.rsnow')&&[...s.querySelectorAll('text')].some(e=>e.textContent==String(Math.round(rsiSerie(X.c)[X.c.length-1])))})()"), 'slancio: il valore di oggi si legge accanto alla linea')
    if len(sys.argv) > 1: ev("document.querySelector('#ichHost').scrollIntoView()"); pg.wait_for_timeout(200); pg.screenshot(path=sys.argv[1])
    ev("ichMove(document.querySelector('#ichHost .ich'),200)"); chk('RSI' in ev("document.querySelector('#ichHost [data-ichd]').textContent") and 'prot.' in ev("document.querySelector('#ichHost [data-ichd]').textContent"), 'con il dito leggo anche protezione e slancio')
    pg.click('#ichHost [data-ich-st]'); pg.click('#ichHost [data-ich-rsi]'); chk(ev("!document.querySelector('#ichHost .flip')&&!document.querySelector('#ichHost svg.ichsvg').textContent.includes('Slancio')&&lsGet('ar_ich2',{}).st===false"), 'si spengono e se lo ricorda'); chk(ev("document.documentElement.scrollWidth<=innerWidth"), 'ci sta su 360 px')
    G = lambda js: ev("(()=>{const x=JSON.parse(JSON.stringify(X));%s;const d=document.createElement('div');d.innerHTML=grafRead(x);return d.innerText||d.textContent})()" % js)
    a, z = G("x.m.sma200=x.c[259]*.8"), G("x.c[259]*=.7;x.l[259]*=.7;x.m.price=x.c[259];x.m.sma200=x.c[0]*3;x.m.atr=x.m.price*.032")
    chk('In discesa' in z and 'Alto · 26 su 100' in z and 'Tornerebbe sopra' in z and '3,2%' in z, 'sotto le due linee e oscillazione alta: in discesa, rischio alto')
    chk('16 volte su 100' in G("x.t='ENI.MI';x.m.atr=x.m.price*.022") and '41 titoli di Milano' in G("x.t='ENI.MI'"), 'Milano: numeri suoi'); e = G("x.s='ETF';x.m.atr=x.m.price*.011"); chk('piano di accumulo' in e and '45 ETF' in e and '4 su 100' in e and 'gli ETF che' in e, 'ETF: numeri suoi, e ricorda che non serve per vendere')
    chk('Basso · 5 su 100' in G("x.m.atr=x.m.price*.012") and 'Alto · 52 su 100' in G("x.m.atr=x.m.price*.07"), 'il rischio segue l\'oscillazione del titolo')
    q = G("x.t='BTC-USD';x.dom='CRYPTO'"); chk('volte su 100' not in q and 'non li abbiamo misurati' in q, 'cripto: nessuna percentuale inventata'); chk('pochissimo' in G("x.m.atr=x.c[259]*.0005"), 'monetario: dice che non servono'); chk(G("x.c=x.c.slice(0,20);x.h=x.h.slice(0,20);x.l=x.l.slice(0,20)") == '', 'quotato da poco: niente riquadro')
    hi = G("for(let i=235;i<260;i++){x.c[i]=x.c[i-1]*1.02;x.h[i]=x.c[i]*1.001;x.l[i]=x.c[i]*.999}"); chk('non è un motivo per vendere' in hi and '56 volte su 100' in hi, 'slancio alto: spiegato con i dati'); chk('NaN' not in a + z + q + hi + e and 'undefined' not in a + z + q + hi + e, 'nessun valore rotto'); chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
