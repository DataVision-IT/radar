"""Andamento dei titoli seguiti: calcolo dello scanner, avvisi, watchlist e «Per te oggi»."""
import sys, os, json, re, math, random, threading, http.server, functools
from datetime import date, timedelta, datetime, timezone
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
import scan as S, notifiche as N
def ser(mv, vol=.012, seme=3, fine=date(2026, 12, 23)):
    R = random.Random(seme); c = [100.]
    for m in mv: c.append(c[-1] * math.exp(m + R.gauss(0, vol)))
    ds, d = [], fine
    while len(ds) < len(c):
        if d.weekday() < 5: ds.append(d.isoformat())
        d -= timedelta(days=1)
    return dict(c=c, h=[x * (1 + abs(R.gauss(0, vol/2))) for x in c], l=[x * (1 - abs(R.gauss(0, vol/2))) for x in c], v=[1e6] * len(c), d=ds[::-1])
now = datetime(2026, 12, 24, 3, tzinfo=timezone.utc)
su, giu = ser([.002] * 259), ser([.002] * 200 + [-.012] * 59); a, b = S.andamento('NVDA', su, now), S.andamento('NVDA', giu, now)
chk(a['k'] == 0 and b['k'] == 2, 'riconosce salita e discesa')
def aperta(s):   # confronto con il calcolo ingenuo, giorno per giorno
    D = S.supertrend(s['h'], s['l'], s['c']); K = [(lambda u, d: 0 if u and d > 0 else 2 if not u and d < 0 else 1)(s['c'][i] > sum(s['c'][i-199:i+1]) / 200, D[i]) for i in range(199, len(s['c']))]; j = len(K) - 1
    while j > 0 and K[j-1] == K[-1]: j -= 1
    return K[-1], s['d'][199 + j] if j else None
chk(all((x['k'], x['d']) == aperta(s) for s in (ser([R] * 200 + [-R] * 59, v, k) for R in (.001, .004, .01) for v in (.01, .025) for k in range(12)) for x in [S.andamento('NVDA', s, now)]), 'giorno del cambio uguale al calcolo di riferimento')
g = dict(giu, c=su['c'][:-1] + [su['c'][-1] * .4], h=su['h'], l=su['l'][:-1] + [su['c'][-1] * .4], d=su['d']); chk(S.andamento('NVDA', g, now)['k'] == 2 and S.andamento('NVDA', g, datetime(2026, 12, 23, 17, tzinfo=timezone.utc))['k'] == 0, 'a borsa aperta la seduta di oggi non conta')
chk(S.andamento('NVDA', {k: v[-100:] for k, v in su.items()}, now) is None, 'storia corta: niente')
row = lambda s, k='Tech': {'ser': s, 's': k}; st = {}
chk(S.trend_alerts({'NVDA': row(su)}, ['NVDA'], st, now) == [] and st['and']['NVDA']['k'] == 0, 'la prima volta prende nota e basta')
m = S.trend_alerts({'NVDA': row(giu)}, ['NVDA'], st, now); print(m); chk(len(m) == 2 and 'passa in discesa' in m[0] and 'non prevede' in m[1], 'da salita a discesa: un avviso'); chk(S.trend_alerts({'NVDA': row(giu)}, ['NVDA'], st, now) == [], 'e non lo ripete')
m = S.trend_alerts({'NVDA': row(su)}, ['NVDA'], st, now); chk('passa in salita' in m[0], 'e il ritorno')
st = {}; S.trend_alerts({'X': row(ser([.002] * 259, .010))}, ['X'], st, now); m = S.trend_alerts({'X': row(ser([.002] * 259, .035))}, ['X'], st, now); print(m); chk(any('si muove di più' in x and 'volte su 100' in x for x in m), 'oscillazione in forte aumento: avviso')
st = {'and': {'NVDA': {'k': 0, 'n': False, 'a': 1.2}, 'VIA': {'k': 0}}}; chk(S.trend_alerts({'NVDA': row(giu, 'ETF')}, ['NVDA', 'MANCA'], st, now) == [] and 'VIA' not in st['and'], 'niente ETF, titoli mancanti saltati, tolti quelli non più seguiti')
q = N.messaggi('NVDA passa in discesa.\n\nDescrive.', 'andamento'); chk(len(q) == 1 and q[0]['t'] == 'Andamento dei tuoi titoli' and N.scelti(q, ['andamento']) == [] and N.scelti(q, []), 'notifica con il suo nome, e si può spegnere')
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); H.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8949), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    br = p.chromium.launch(); pg = br.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto('http://127.0.0.1:8949/index.html?nointro'); pg.wait_for_timeout(1400); ev = pg.evaluate
    T = ev("({US:RISK.US,MI:RISK.MI,ETF:RISK.ETF})"); chk(all((tuple(T[k]['B']), tuple(T[k]['p'])) == S.RISK[k] for k in T), 'stessa tabella del rischio in app e scanner')
    casi = [(t, s, x / 20) for t, s in (('NVDA', 'Tech'), ('ENI.MI', 'Energia'), ('SPY', 'ETF'), ('BTC-USD', 'CRYPTO')) for x in range(1, 160)]
    t = ev("[8,15,30,45].map(rk=>{const d=document.createElement('div');d.innerHTML=risLine({t:'A',s:'Tech',rk,m:{price:100,atr:2}});return d.innerText})"); chk('Rischio basso' in t[0] and '4 su 100' in t[0] and '17 su 100' in t[0] and 'Rischio medio' in t[1] and '8 su 100' in t[1] and 'Rischio alto' in t[2] and '15 su 100' in t[2] and '26 su 100' in t[3], 'riga del rischio: un anno dopo, nel bene e nel male')
    chk(ev("[risLine({t:'A',s:'ETF',rk:30,m:{price:100,atr:2}}),risLine({t:'BTC-USD',s:'x',rk:30,m:{price:100,atr:2}}),risLine({t:'A',s:'Tech',m:{price:100,atr:2}}),risLine(null)]") == [''] * 4, 'ETF, cripto e titoli senza numero: nessuna riga')
    chk(ev("[RIS_12.map(z=>z[1]),RIS_12.map(z=>z[2])].every(a=>a.every((v,i)=>!i||v>a[i-1]))"), 'più rischio, più perdite grosse e più guadagni grossi')
    chk(ev("[riskOf({t:'A',s:'Tech',rk:37,m:{price:100,atr:1}}),riskOf({t:'A',s:'Tech',rk:'<b>',m:{price:100,atr:1}}),riskOf({t:'A',s:'Tech',rk:8,m:{price:100,atr:9}})].map(r=>[r.p,r.l])") == [[37, 'Alto'], [5, 'Basso'], [8, 'Basso']], 'usa il numero nuovo quando c\'è, se no la tabella')
    chk(ev("L=>L.map(([t,s,a])=>{const r=riskOf({t,s,m:{price:100,atr:a}});return r?r.p:null})", casi) == [S.risk_pct(*z) for z in casi], 'stesso risultato su tutte le fasce')
    ev("""()=>{const d=n=>new Date(Date.now()-n*864e5).toISOString().slice(0,10),f=(t,k,n,p)=>{const x=state.items.find(i=>i.t===t)||state.items.find(i=>i.s!=='ETF'&&!i.an);x.t=t;x.an={k,d:n==null?null:d(n),a:2};x.m.atr=x.m.price*p;return t};
      const L=[f('NVDA',2,1,.034),f('MSFT',0,40,.013),f('AAPL',1,null,.022)];state.watch=L.map(t=>({t,target:0,note:'',addedAt:new Date().toISOString()}));state.journal=[];state.plan.paper=[];state.extras={};renderDiary()}""")
    w = ev("$('watchList').innerText"); print(w); chk('In discesa dal' in w and '26 su 100' in w and 'In salita dal' in w and '5 su 100' in w and 'Incerto da più di due mesi' in w, 'watchlist: andamento e rischio di ogni titolo')
    d = ev("$('todayCard').innerText"); chk('Andamento appena cambiato'.lower() in d.lower() and 'NVDA' in d and d.lower().count('la media a 200 giorni dal') == 1, '«Per te oggi» mostra solo chi è cambiato adesso')
    chk(ev("[{},{an:5},{an:{k:9}},{an:{k:'<b>',d:'x'}}].map(andLine).join('')") == '' and '<img' not in ev("andLine({t:'A',m:{price:1,atr:.02},an:{k:1,d:'<img src=x>'}})"), 'dati rovinati: niente')
    chk(ev("document.documentElement.scrollWidth<=innerWidth"), 'niente fuori schermo'); chk(ev("Push.CAT.some(c=>c[0]==='andamento')"), 'scelta nelle notifiche')
    if len(sys.argv) > 1: ev("document.querySelectorAll('.tab').forEach(e=>e.classList.toggle('on',e.id==='t-diary'))"); ev('window.scrollTo(0,0)'); pg.wait_for_timeout(300); pg.screenshot(path=sys.argv[1]); ev("$('watchList').scrollIntoView()"); pg.wait_for_timeout(300); pg.screenshot(path=sys.argv[1].replace('.png','2.png'))
    chk(not er, 'nessun errore %s' % er[:2]); br.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
