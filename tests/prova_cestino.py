#!/usr/bin/env python3
"""Togliere qualcosa: si chiede sempre conferma, resta 30 giorni in «Tolti di recente», si rimette uguale. E gli acquisti di prova con la data di un altro giorno."""
import functools, http.server, os, re, sys, threading
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); bad = 0; F = sys.argv[1] if len(sys.argv) > 1 else ''
def chk(c, m):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + m)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
src = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
# ogni pulsante che toglie qualcosa deve passare dalla conferma: uno nuovo dimenticato fa fallire questa prova
tolgono = set(re.findall(r'data-([a-z-]*(?:del|togli|rm))="\$', src)) | {'pra-ann', 'qa-off'}; coperti = set(re.findall(r'\[data-([a-z-]+)\]', re.search(r"DEL_S='([^']+)'", src).group(1)))
chk(tolgono <= coperti, f'tutti i pulsanti che tolgono chiedono conferma ({sorted(tolgono - coperti)})')
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2, timezone_id='Europe/Rome'); er = []; pg.on('pageerror', lambda e: er.append(str(e))); pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html?nointro'); pg.wait_for_function("typeof state==='object'&&state.items&&state.items.length>3"); ev = pg.evaluate
    ev("""()=>{if(!$('legalBar').hidden)document.querySelector('[data-ack]').click();const k=JSON.parse(JSON.stringify(state.items.find(i=>i.m)));k.c=Array(60).fill(1);k.dg=Array(59).fill(1);k.d0=new Date(Date.now()-60*864e5).toISOString().slice(0,10);
      for(const [t,p] of [['XEON.MI',151],['VNGA40.MI',31],['VNGA60.MI',37],['VNGA80.MI',44],['VWCE.MI',160]]){state.items=state.items.filter(i=>i.t!==t);const x=JSON.parse(JSON.stringify(k));x.t=t;x.n='Fondo '+t;x.s='ETF';x.isin='';x.m.price=p;x.c=x.c.map((_,i)=>p-(x.c.length-1-i)*.1);state.items.push(x)}
      const D=seriesDates(k);window.G=new Date(D[D.length-9]).toISOString().slice(0,10);window.PX=t=>chiusuraDel(paperItem(t),G);
      state.plan.praC=0;state.plan.cest=[];state.plan.paperCh=[];state.plan.paperAtt=[{id:'at1',t:'ZZZ',n:'In attesa',amt:100}];state.plan.paper=[['a','XEON.MI',151],['b','VNGA40.MI',30.76],['c','VNGA60.MI',36.38],['d','VNGA80.MI',42.8],['e','VWCE.MI',161]].map(r=>({id:r[0],t:r[1],price:r[2],amt:1000,date:G}));
      state.watch=[{t:'VNGA60.MI',note:'nota',target:35,dir:'down',addedAt:'2026-12-16T10:00:00Z'}];state.journal=[{id:'j1',t:'ENEL.MI',shares:10,entry:9,stop:8,target:11,note:'tesi',status:'open',openedAt:'2026-12-01T10:00:00Z',ctx:{setup:'altro',regime:'n/d'}}];
      state.plan.btp=[{id:'b1',name:'BTP prova',price:99,cpn:3,mat:'2030-09-15',nom:1000,fee:0,date:'2026-12-01'}];goTab('diary');renderDiary();renderBtpDiary();diaryView('paper');renderPaper()}""")
    su = lambda: not ev("$('delBox').hidden"); prima = ev("JSON.stringify(state.plan.paper)")
    pg.click('[data-paper-del="c"]'); chk(su() and 'VNGA60.MI' in pg.inner_text('#delBox') and '1.000 €' in pg.inner_text('#delBox') and '36,38' in pg.inner_text('#delBox') and 'Vendi' in pg.inner_text('#delBox'), 'la × chiede conferma e dice cosa stai togliendo')
    if F: pg.wait_for_timeout(200); pg.screenshot(path=F + '/c1.png')
    chk(ev("document.activeElement.id") == 'delNo' and ev("Math.min(...[...document.querySelectorAll('#delBox button')].map(b=>b.getBoundingClientRect().height))") >= 44, 'il tasto già pronto è «Tieni», tasti comodi')
    chk(ev("JSON.stringify(state.plan.paper)") == prima, 'finché non confermi non cambia niente'); pg.click('#delNo'); chk(not su() and ev("JSON.stringify(state.plan.paper)") == prima, '«Tieni» lascia tutto')
    for via, nome in ((lambda: pg.go_back(), 'tasto indietro'), (lambda: pg.keyboard.press('Escape'), 'Esc'), (lambda: pg.mouse.click(5, 5), 'tocco fuori')):
        pg.click('[data-paper-del="c"]'); via(); pg.wait_for_timeout(200); chk(not su() and ev("JSON.stringify(state.plan.paper)") == prima and ev("$('exitBox').hidden&&!$('dv-paper').hidden&&$('t-diary').classList.contains('on')"), f'{nome}: chiude la domanda e non toglie niente')
    pg.click('[data-paper-del="c"]'); ev('renderPaper()'); pg.click('#delSi'); chk(ev("paperList().length") == 4 and not ev("$('sheet').classList.contains('on')"), 'confermato: tolto, anche se intanto i prezzi si sono aggiornati')
    chk('Rimetti VNGA60 dal' in pg.inner_text('#pSet'), 'il pulsante del confronto propone di rimettere quello che manca')
    box = '[data-cest="pa"]'; pg.click(box + ' summary'); chk('VNGA60.MI' in pg.inner_text(box) and '36,38' in pg.inner_text(box), 'resta in «Tolti di recente»')
    ev('renderPaper()'); chk(ev(f"document.querySelector('{box} details').open"), 'resta aperto quando i prezzi si aggiornano')
    if F: pg.locator(box).scroll_into_view_if_needed(); pg.wait_for_timeout(200); pg.screenshot(path=F + '/c2.png')
    pg.click(box + ' [data-cest-ok]'); chk(sorted(map(str, ev("state.plan.paper"))) == sorted(map(str, __import__('json').loads(prima))) and ev("document.querySelector('[data-cest=\"pa\"]').innerHTML") == '', 'rimesso uguale: stessa data, prezzo e importo')
    # senza cestino: il set di confronto riparte dallo stesso giorno
    ev("state.plan.paper=paperList().filter(p=>p.id!=='c');state.plan.cest=[];renderPaper()"); pg.click('#pSet'); chk(ev("(p=>p&&p.date===G&&p.amt===1000&&Math.abs(p.price-PX('VNGA60.MI'))<1e-9)(paperList().find(p=>p.t==='VNGA60.MI'))") and 'dal ' in pg.inner_text('#pSetMsg'), 'un tocco: torna con la data e la chiusura di quel giorno')
    # acquisto con data scelta
    ev("state.plan.paper=paperList().filter(p=>p.t!=='VNGA60.MI');renderPaper()"); pg.fill('#pQ', 'VNGA60'); pg.wait_for_timeout(300); pg.click('#pRis [data-pra-sel]'); pg.click('#pAltro summary'); pg.fill('#pGg', ev('G')); chk(abs(float(pg.input_value('#pPx')) - ev("PX('VNGA60.MI')")) < 1e-3, 'scegli il giorno: il prezzo arriva da solo'); ev('renderPaper()'); chk(pg.input_value('#pGg') == ev('G') and ev("$('pAltro').open"), 'il giorno resta scritto quando i prezzi si aggiornano')
    if F: pg.locator('#pAltro').scroll_into_view_if_needed(); pg.wait_for_timeout(200); pg.screenshot(path=F + '/c3.png')
    pg.fill('#pPx', '36.4'); pg.click('#pAdd'); chk(ev("(p=>p.date===G&&p.price===36.4)(paperList().find(p=>p.t==='VNGA60.MI'))"), 'vale il prezzo che scrivi tu'); chk(ev("addPaper('VNGA60.MI',10,30,'2099-01-01')").startswith('Controlla') and ev("addPaper('VNGA60.MI',10,30,'x')").startswith('Controlla'), 'giorni futuri o sbagliati: no')
    pg.fill('#pQ', 'VNGA60'); pg.wait_for_timeout(300); pg.click('#pRis [data-pra-sel]'); pg.click('#pAltro summary'); pg.fill('#pGg', '2010-01-04'); chk(pg.input_value('#pPx') == '' and 'scrivi tu' in pg.inner_text('#pGgN'), 'giorno troppo lontano: chiede il prezzo'); n = ev('paperList().length'); pg.click('#pAdd'); chk(ev('paperList().length') == n and 'prezzo di quel giorno' in pg.inner_text('#pMsg'), 'senza prezzo non compra'); pg.click('[data-pra-no]'); pg.fill('#pQ', '')
    # le altre liste
    for sel, vista, conta, cest in (('[data-pra-ann="at1"]', 'paper', 'attList().length', 'pa'), ('#watchList [data-wdel]', 'watch', 'state.watch.length', 'w'), ('[data-jdel="j1"]', 'ops', 'state.journal.length', 'j'), ('[data-btp-del="b1"]', 'btp', 'btpList().length', 'b')):
        ev(f"diaryView('{vista}')"); ev('state.plan.cest=[];renderCest()'); q = ev(conta); foto = ev("JSON.stringify([state.watch,state.journal,state.plan.btp,state.plan.paperAtt])"); pg.click(sel); chk(su() and ev(conta) == q, f'{vista}: chiede prima'); pg.click('#delSi'); chk(ev(conta) == q - 1, f'{vista}: tolto'); pg.click(f'[data-cest="{cest}"] summary'); pg.click(f'[data-cest="{cest}"] [data-cest-ok]'); chk(ev(conta) == q and ev("JSON.stringify([state.watch,state.journal,state.plan.btp,state.plan.paperAtt])") == foto and ev('cestList().length') == 0, f'{vista}: rimesso uguale')
    ev("diaryView('paper');state.plan.praC=500;state.plan.cest=[{id:'q',k:'p',d:new Date().toISOString(),x:{id:'zz',t:'ENEL.MI',price:9,amt:5000,date:'2026-12-01'}}];renderPaper()"); pg.click(box + ' summary'); n = ev('paperList().length'); pg.click(box + ' [data-cest-ok]'); chk(ev('paperList().length') == n and 'liberi' in pg.inner_text(box), 'senza soldi finti liberi lo dice')
    ev("""state.plan.cest=[null,5,{id:'<b>',k:'p',d:new Date().toISOString(),x:{id:1,t:'<img src=x onerror=window.__p=1>',amt:'<i>',price:2}},{id:'v',k:'p',d:'2020-01-01',x:{id:'v',t:'VECCHIO'}},{id:'k',k:'pa',d:new Date().toISOString(),x:{}}];renderCest()"""); chk(not ev('window.__p') and ev('cestList().length') == 1 and 'VECCHIO' not in pg.inner_text(box), 'dati rovinati o vecchi: niente danni'); ev("state.plan.cest='x';renderCest()")
    # la scheda del fondo: parole chiare, niente righe spezzate
    ev("state.plan.paper=[{id:'m',t:'VNGA40.MI',price:30.7,amt:1000,date:G},{id:'x',t:'XEON.MI',price:150.8,amt:1000,date:G}];window.eqShare=x=>({'VNGA40.MI':40,'XEON.MI':0})[x.t];refMix=()=>2.83;renderPaper()"); t = pg.inner_text('#paperList')
    chk('un mix semplice (40% azioni del mondo, 60% monetario) ha reso +2,83%' in t and '0%, monetario' in t and t.count('mix semplice') == 1 and 'Vs mix' not in t, 'confronto col mix in una frase; il monetario non si confronta')
    chk(ev("[...document.querySelectorAll('#paperList .kv>span:nth-child(odd)')].every(e=>e.offsetHeight<30)"), 'le voci della scheda stanno su una riga')
    chk(ev('document.documentElement.scrollWidth<=innerWidth') and not er, f'niente fuori schermo, nessun errore {er[:2]}'); b.close()
print('FAIL' if bad else 'OK'); sys.exit(bool(bad))
