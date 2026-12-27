"""Ordine delle liste del Diario: criteri, spostamento a mano con dito e frecce, salvataggio, dati rovinati."""
import functools, http.server, os, sys, threading
from playwright.sync_api import sync_playwright
QUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); bad = 0
def chk(ok, t):
    global bad; bad += not ok; print(('ok   ' if ok else 'FAIL ') + t)
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=QUI); H.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8987), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); er = []; pg = b.new_context(viewport={'width': 360, 'height': 780}, device_scale_factor=2, has_touch=True, service_workers='block').new_page(); pg.on('pageerror', lambda e: er.append(str(e))); pg.goto('http://127.0.0.1:8987/index.html?nointro'); pg.wait_for_timeout(1500); ev = pg.evaluate
    N = ev("""()=>{const L=state.items.filter(i=>i.s!=='ETF').slice(0,5);state.watch=L.map((x,i)=>({t:x.t,target:i===3?pxNow(x).p*1.01:i===1?pxNow(x).p*1.2:0,addedAt:'2026-12-0'+(i+1)}));state.plan.paper=L.map((x,i)=>({id:'p'+i,t:x.t,price:pxNow(x).p/(1+[5,-3,9,0,1][i]/100),amt:1000,date:'2026-12-0'+(i+1)}));state.journal=[['a','open'],['b','closed'],['c','open']].map((v,i)=>({id:v[0],t:L[i].t,status:v[1],entry:10,stop:9,exit:11,shares:1,openedAt:'2026-12-0'+(i+1)}));goTab('diary');renderDiary();renderPaper();return L.map(x=>x.t)}""")
    pg.wait_for_timeout(400); W = lambda: ev("[...document.querySelectorAll('#watchList [data-wdel]')].map(e=>e.dataset.wdel)"); R = lambda s='watchList': ev("s=>[...document.querySelectorAll('#'+s+' .ordr')].map(e=>e.dataset.oid)", s)
    chk(W() == N[::-1], 'di partenza: aggiunti di recente, come prima'); sel = lambda v, k='w': (pg.select_option('#ord_' + k, v), pg.wait_for_timeout(120))
    sel('nome'); chk(W() == sorted(N), 'per nome'); sel('avv'); chk(W()[:2] == [N[3], N[1]], "piu' vicini all'avviso prima, chi non ce l'ha in fondo"); sel('var'); c = ev("L=>L.map(t=>num(pxNow(state.items.find(i=>i.t===t)).chg))", W()); chk(c == sorted(c, reverse=True), 'per variazione di oggi %s' % c)
    chk(ev("state.plan.ord.w.m") == 'var' and ev("JSON.parse(localStorage.getItem('ar_plan')).ord.w.m") == 'var', 'la scelta resta salvata'); sel('nome'); sel('mano'); chk(R() == sorted(N) and ev("$('ordW').innerText").find('Fatto') > 0, 'a mano: si parte dall\'ordine che avevi davanti')
    pg.click('#watchList .ordr:nth-child(3) [data-ord-su]'); s = sorted(N); s[1], s[2] = s[2], s[1]; chk(R() == s, 'freccia su')
    r = ev("[1,4].map(n=>{const e=document.querySelector('#watchList .ordr:nth-child('+n+') .ordh').getBoundingClientRect();return[e.x+e.width/2,e.y+e.height/2,e.width,e.height]})"); chk(min(r[0][2:]) >= 44, 'maniglia grande abbastanza')
    ev("document.querySelector('#watchList').scrollIntoView({block:'center'})"); r = ev("[1,4].map(n=>{const e=document.querySelector('#watchList .ordr:nth-child('+n+') .ordh').getBoundingClientRect();return[e.x+e.width/2,e.y+e.height/2]})")
    pg.mouse.move(*r[0]); pg.mouse.down(); [pg.mouse.move(r[0][0], r[0][1] + (r[1][1] - r[0][1]) * k / 8) or pg.wait_for_timeout(20) for k in range(1, 9)]; ev("renderDiary()"); pg.screenshot(path='/tmp/ordine.png'); pg.mouse.up(); s = s[1:4] + s[:1] + s[4:]; chk(R() == s, 'trascinato dal primo al quarto posto, anche se nel mezzo arrivano dati nuovi %s' % R())
    pg.click('[data-ord-ok]'); chk(W() == s and not R(), 'fatto: tornano le schede nel tuo ordine'); ev("t=>{state.watch.push({t,target:0,addedAt:'2026-12-20'});renderDiary()}", 'ZZZ'); chk(W() == ['ZZZ'] + s, 'un titolo nuovo entra in cima'); ev("renderToday()")
    chk(ev("document.documentElement.scrollWidth") <= 360, 'niente scorrimento di lato')
    ev("document.querySelector('#ordP').closest('[id^=dv-]').hidden=false;document.querySelector('#ordJ').closest('[id^=dv-]').hidden=false;renderPaper()"); sel('ris', 'p'); chk(ev("[...document.querySelectorAll('#paperList [data-paper-del]')].map(e=>e.dataset.paperDel).join()") == 'p2,p0,p4,p3,p1', 'prova: dal risultato migliore'); sel('ap', 'j'); chk(ev("[...document.querySelectorAll('#tradeList [data-jdel]')].map(e=>e.dataset.jdel).join()") == 'c,a,b', 'operazioni: prima le aperte')
    sel('mano', 'p'); pg.click('#paperList .ordr:nth-child(1) [data-ord-giu]'); pg.click('[data-ord-ok]'); chk(ev("[...document.querySelectorAll('#paperList [data-paper-del]')].map(e=>e.dataset.paperDel).join()") == 'p0,p2,p4,p3,p1', 'prova: a mano')
    for v in ("null", "'x'", "{w:{m:'<img src=x onerror=1>',l:[1,null,'<b>']}}", "{w:{m:'mano',l:'no'}}"): ev("()=>{state.plan.ord=%s;ORDS=null;renderDiary();renderPaper()}" % v)
    chk(len(W()) == 6, 'ordine salvato rovinato: la lista resta intera'); ev("()=>{state.watch=state.watch.slice(0,1);renderDiary()}"); chk(ev("$('ordW').hidden"), 'un solo titolo: niente da ordinare'); chk(not er, 'nessun errore %s' % er[:2])
print('TUTTO OK' if not bad else 'ERRORI'); sys.exit(1 if bad else 0)
