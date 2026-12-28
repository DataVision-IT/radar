#!/usr/bin/env python3
"""Storico completo (5 anni e tutta la vita in borsa) e grafico di oggi per ogni titolo che si apre."""
import functools, http.server, json, os, sys, threading
from datetime import date, datetime, timedelta, timezone
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); bad = 0; F = sys.argv[1] if len(sys.argv) > 1 else ''
import anni, lungo as G
def chk(c, m):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + m)
oggi = date.today(); GG = [d for d in (oggi - timedelta(k) for k in range(9500, -1, -1)) if d.weekday() < 5]
def px(d):   # sale piano, con due crolli messi a mano
    b = 20 * 1.0002 ** (d - GG[0]).days; return b * (.45 if date(2009, 3, 2) <= d <= date(2009, 3, 6) else .7 if date(2020, 3, 18) <= d <= date(2020, 3, 23) else 1)
R = [(d, px(d), px(d)) for d in GG]; S = G.calcola(R, oggi); apri = lambda a: [date.fromisoformat(a['d0']) + timedelta(sum(a['g'][:i])) for i in range(len(a['c']))]
DA, DW = apri(S['a']), apri(S['w']); chk(len(DA) <= 521 and DA[0] <= GG[6] and DA[-1] == GG[-1], f'tutta la vita: {len(DA)} punti, dal primo giorno a oggi')
chk(all(abs(c / px(d) - 1) < 1e-4 for a, D in ((S['a'], DA), (S['w'], DW)) for c, d in zip(a['c'], D)), 'ogni punto è il prezzo vero del suo giorno')
sett = {}
for d in GG: sett[d.isocalendar()[:2]] = px(d)
chk(abs(max(S['a']['c']) - max(sett.values())) < .01 and abs(min(S['a']['c']) - min(sett.values())) < .001, 'massimo e minimo non si perdono per strada'); chk(255 <= len(DW) <= 263 and (oggi - DW[0]).days <= 1830, f'cinque anni: {len(DW)} settimane'); chk(len(json.dumps(S)) < 16000, f'leggero: {len(json.dumps(S)) // 1000} KB')
Y = G.calcola(R[-500:], oggi); chk('w' not in Y and 'a' in Y, 'quotato da due anni: solo la sua vita intera'); chk(G.calcola(R[-40:], oggi) == {} and G.calcola(R[:-60], oggi) == {}, 'troppo corto o fermo: niente')
# chi si legge e quando
sal = {}; let = []
def L(t):
    let.append(t)
    if t == 'VUOTO': raise anni.Vuoto(t)
    return {'a': 1}
def W(t, d): sal[t] = d; return t != 'NOSALVA'
pr = datetime(2026, 12, 28, 18, tzinfo=timezone.utc); I, n = G.update({'t': {'FRESCO': '2026-12-27T00:00:00+00:00', 'VECCHIO': '2026-12-20T00:00:00+00:00'}}, ['A', 'FRESCO', 'VUOTO', 'VECCHIO', 'A'], ['ALTRO'], W, pr, L)
chk(let == ['A', 'VUOTO', 'VECCHIO'] and n == 2 and 'ALTRO' not in sal and sal['A']['q'] == '2026-12-28', 'prima i titoli aperti; si riprova solo se serve; gli altri dal 30/12'); let.clear(); G.update(I, ['A'], [f'T{i}' for i in range(30)], W, datetime(2026, 12, 30, 9, tzinfo=timezone.utc), L); chk(len(let) == 8 and let[0] == 'T0', 'poi tutti gli altri, pochi per volta')
let.clear(); q = datetime(2026, 12, 30, 10, tzinfo=timezone.utc); J, n = G.update({}, ['NOSALVA', 'B'], [], W, q, L); G.update({}, ['B'], [], W, q + timedelta(minutes=5), L); chk(let == ['NOSALVA'] and n == 0 and not J['t'], 'archivio che rifiuta: ci si ferma mezz\'ora invece di rileggere a ogni giro'); G.FERMO['fino'] = 0
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(type('Q', (http.server.SimpleHTTPRequestHandler,), {'log_message': lambda *a: None}), directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2, timezone_id='Europe/Rome'); er = []; pg.on('pageerror', lambda e: er.append(str(e))); pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html?nointro'); pg.wait_for_timeout(1300); ev = pg.evaluate
    fat = lambda S, ult: {k: {**v, 'c': [round(c * ult / v['c'][-1], 2) for c in v['c']]} for k, v in S.items()}
    U = ev("(()=>{const x=state.items.find(i=>i.t==='NVDA');const N=x.c.length;x.d0=new Date(Date.now()-1.45*N*864e5).toISOString().slice(0,10);window._r=[];Cloud.on=()=>true;Cloud.u=q=>'http://127.0.0.1:1/x'+q;Cloud.h=()=>({});const f0=fetch;window.LG=null;window.fetch=(u,o)=>String(u).includes('id=eq.lungo-')?(_r.push(String(u)),Promise.resolve(new Response(JSON.stringify(LG?[{data:LG}]:[])))):f0(u,o);return[x.m.price,N]})()")
    B = "[...document.querySelectorAll('#ichHost [data-ich-r]')].map(b=>b.textContent)"; T = "document.querySelector('#ichHost').innerText"
    ev("state.ich={r:'Tutto',sma:true,st:true,rsi:true,vol:true};openSheet('NVDA')"); pg.wait_for_timeout(300); c0 = ev(B)
    chk(len(ev('_r')) == 1 and ev('_r')[0].endswith('col=eq.extras&id=eq.lungo-NVDA') and '5A' not in c0, f'si chiede solo il titolo aperto {c0}')
    if U[1] > 252: chk('Tutto' not in c0 and 'Gli anni passati arrivano' in ev(T) and 'Ultimo anno' in ev(T), 'finché manca non si finge: niente «Tutto», e si dice che sta arrivando')
    ev("d=>{LG=d;const x=state.items.find(i=>i.t==='NVDA');x._lgAt=0;return lungo(x)}", fat(S, U[0])); pg.wait_for_timeout(300); c1 = ev(B); t = ev(T)
    chk(c1[-2:] == ['5A', 'Tutto'] and 'Tutto lo storico · dal' in t and ev("[...document.querySelectorAll('#ichHost [data-ich-r].on')].map(b=>b.textContent)[0]") == 'Tutto', f'arriva da solo nella scheda aperta {c1}'); a0 = str(GG[0].year)[2:]
    chk(f' {a0}' in t.split('\n')[0] and ev("[...document.querySelectorAll('#ichHost [data-crisi]')].map(e=>e.dataset.crisi).join()") == '2008,Covid,2022' and 'grandi cali' in t and 'Dividendi inclusi' in t, 'parte dal primo anno, con i grandi cali segnati')
    chk(not ev("!!document.querySelector('#ichHost [data-ich-sma],#ichHost [data-ich-st],#ichHost [data-ich-rsi],#ichHost [data-ich-vol]')"), 'medie, protezione, slancio e volumi: spenti, valgono solo sui giorni')
    if F: pg.screenshot(path=F + '/l1.png')
    ev("document.querySelector('#ichHost [data-ich-r=\"5A\"]').click()"); t = ev(T); chk('Ultimi 5 anni' in t and ev("[...document.querySelectorAll('#ichHost [data-crisi]')].map(e=>e.dataset.crisi).join()") == '2022', 'cinque anni')
    if F: pg.screenshot(path=F + '/l2.png')
    ev("document.querySelector('#ichHost [data-ich-r=\"3M\"]').click()"); chk(ev("!!document.querySelector('#ichHost [data-ich-sma]')&&!document.querySelector('[data-crisi]')"), 'tornando ai mesi le linee tornano')
    # la giornata arriva a scheda aperta
    ev("(()=>{const x=state.items.find(i=>i.t==='NVDA'),t0=Math.floor(Date.now()/1000)-3000;state.quotes={updated:'z',q:{NVDA:{p:x.m.price,pc:x.m.price*1.01,at:new Date().toISOString(),i:{d:'x',t:Array.from({length:10},(_,k)=>t0+k*300),c:Array.from({length:10},(_,k)=>x.m.price*(1+k/900))}}}};ichRifai(x)})()"); c2 = ev(B); chk(c2[0] == '1G', f'«1G» compare a scheda aperta {c2}')
    r = ev("[...document.querySelectorAll('#ichHost [data-ich-r],#ichHost [data-ich-full]')].map(b=>{const r=b.getBoundingClientRect();return[Math.round(r.top),Math.round(r.right),Math.round(r.width)]})"); chk(max(a[0] for a in r) - min(a[0] for a in r) < 10 and max(a[1] for a in r) <= 346, f'tutti i periodi su una riga sola {r}')
    if F: pg.screenshot(path=F + '/l3.png')
    for d in ({'a': {'d0': 'x'}}, {'a': {**fat(S, 9)['a'], 'c': [0] * len(S['a']['c'])}}, None, {'a': {**S['a'], 'd0': '1950-01-01'}}): chk(ev("d=>lgClean(d)", d) is None, 'dati rotti o vecchi scartati')
    chk(not er, 'nessun errore %s' % er[:1]); b.close()
s = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read(); chk(s.count('&id=not.like.lungo-*') == 2, 'gli storici non si scaricano tutti insieme')
print('TUTTO OK' if not bad else f'{bad} ERRORI'); sys.exit(bool(bad))
