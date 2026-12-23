"""Salute dei dati: nessun avviso se va tutto bene, avviso chiaro in cima al Radar se manca qualcosa; analisi nuova caricata da sola."""
import sys, os, io, json, threading, http.server, functools, contextlib, datetime as dt
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner'))
from playwright.sync_api import sync_playwright
import scan
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
D = [(dt.date(2026, 12, 21) - dt.timedelta(days=k)).isoformat() for k in range(40) if (dt.date(2026, 12, 21) - dt.timedelta(days=k)).weekday() < 5][::-1]
S = {t: {'o': [5.] * len(D), 'h': [5.] * len(D), 'l': [5.] * len(D), 'c': [5.] * len(D), 'v': [9] * len(D), 'd': [x for x in D if x != '2026-11-26']} for t in ('AAA', 'BBB', 'CCC')}
for s in S.values():
    for k in 'ohlcv': s[k] = s[k][:len(s['d'])]
def boom(p, per='1mo'): raise RuntimeError('rete')
with contextlib.redirect_stderr(io.StringIO()): scan.repair_days(S, now=dt.datetime(2026, 12, 23, 12, tzinfo=dt.timezone.utc), loader=boom)
chk(scan.SALUTE.get('miss') == 3 and scan.SALUTE.get('tot') == 3, 'lo scanner conta i titoli rimasti senza chiusura (%s)' % scan.SALUTE)
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8933), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 705}); er = []; pg.on('pageerror', lambda e: er.append(str(e))); pg.goto('http://127.0.0.1:8933/index.html?nointro'); pg.wait_for_timeout(900); ev = pg.evaluate
    chk(ev("$('saluteBar').hidden"), 'dati demo: nessun avviso')
    # mercoledi 23/12/2026 17:00 italiane, borse aperte
    ev("""()=>{window.NW=new Date('2026-12-23T16:00:00Z');window.set=(o)=>{const i=m=>new Date(NW-m*6e4).toISOString();Cloud.on=()=>true;state.data=Object.assign({},state.data,{source:'live',updated:i(o.up??60),salute:o.h===undefined?{miss:6,tot:3500,vn:47,vd:0}:o.h});state.quotes={updated:i(o.q??2),q:{}};state.news={updated:i(1),t:{ENI:{r:i(o.n??40),n:[]}}};return dataHealth(NW)}}""")
    chk(ev("set({})") == [], 'tutto regolare: nessun avviso')
    r = ev("set({h:{miss:2707,tot:3570,vn:46,vd:0}})"); chk(len(r) == 1 and '2.707' in r[0] and 'possono essere sbagliati' in r[0], 'manca la chiusura a mezzo listino: lo dice (%s)' % r)
    chk('fermi da 50 minuti' in ''.join(ev("set({q:50})")) and ev("set({q:20})") == [], 'prezzi recenti fermi: avvisa dopo 35 minuti')
    chk('Notizie ferme da 7 ore' in ''.join(ev("set({n:430})")), 'notizie ferme'); chk('ferma da 6 ore' in ''.join(ev("set({up:380})")), 'analisi ferma')
    chk('2 prezzi' not in ''.join(ev("set({h:{miss:0,tot:3500,vn:47,vd:1}})")) and '5 prezzi' in ''.join(ev("set({h:{miss:0,tot:3500,vn:47,vd:5}})")), 'due fonti in disaccordo')
    chk(ev("set({h:'<img src=x onerror=alert(1)>'})") == [] and ev("set({h:{miss:'<b>',tot:9}})") == [], 'dati rovinati: ignorati')
    ev("()=>{set({q:900,n:900,up:700});NW=new Date('2026-12-26T09:00:00Z')}"); chk(ev("dataHealth(new Date('2026-12-26T09:00:00Z'))") == [], 'di sabato a borse chiuse: nessun falso allarme')
    ev("()=>{const f=dataHealth;NW=new Date();window.dataHealth=()=>['<b>Manca una chiusura recente per 2.707 titoli su 3.570.</b> Variazioni, punteggi e segnali di oggi possono essere sbagliati: meglio non basarci una scelta.'];renderSalute()}"); chk(pg.locator('#saluteBar').is_visible() and ev("document.documentElement.scrollWidth<=innerWidth"), 'avviso visibile in cima al Radar'); pg.screenshot(path='/tmp/salute.png')
    # analisi nuova con l'app aperta
    ev("()=>{window.N0=state.data;state.data=Object.assign({},state.data,{updated:'2026-12-23T08:00:00Z'});window.J=o=>{const n=Object.assign({},state.data,o);window.preJ=u=>{PRE[u]=Promise.resolve(u.endsWith('market.json')?(o?JSON.stringify(n):null):null)}}}")
    chk(ev("(J(null),refreshData(true))") is False and ev("state.data.source") == 'live', 'rete assente: resta la vecchia analisi, mai la demo')
    chk(ev("(J({updated:'2026-12-23T07:00:00Z'}),refreshData(true))") is False, 'analisi più vecchia: ignorata')
    chk(ev("(J({updated:'2026-12-23T12:00:00Z'}),refreshData(true))") is True and ev("state.data.updated") == '2026-12-23T12:00:00Z' and ev("state.items.length>5"), 'analisi nuova: caricata da sola')
    ev("openSettings()"); chk(ev("refreshData(true)") is False, 'scheda aperta: non tocca nulla'); chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
