#!/usr/bin/env python3
"""Conto di pratica: si cerca come nel Radar e si trova tutto, anche i titoli fuori dai migliori e quelli mai letti."""
import functools, http.server, json, os, sys, threading
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); bad = 0; F = sys.argv[1] if len(sys.argv) > 1 else ''
def chk(c, m):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + m)
IX = {'i': [['PINCO', 'Pinco Pallino Industries', 'Altro', 40, 20.5, 1.25], ['GLDX', 'Physical Gold Trust', 'ETF', 40, 50, -1]]}
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if 'index.json' in self.path: b = json.dumps(IX).encode(); self.send_response(200); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
        else: super().do_GET()
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Q, directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2, timezone_id='Europe/Rome'); er = []; pg.on('pageerror', lambda e: er.append(str(e))); pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html?nointro'); pg.wait_for_timeout(1300); ev = pg.evaluate
    ev("""(()=>{if(!$('legalBar').hidden)document.querySelector('[data-ack]').click();const k=state.items[3];const mk=(t,n,s,p)=>state.items.push({...JSON.parse(JSON.stringify(k)),t,n,s,isin:'',dom:/USD/.test(t)?'CRYPTO':'',ac:s==='ETF'?(/USD/.test(t)?'Cripto':'ETF azionari'):'',m:{...k.m,price:p}});mk('BTC-USD','Bitcoin','ETF',88000);mk('ETH-USD','Ethereum','ETF',3000);mk('SGLN.MI','iShares Physical Gold (ETC)','ETF',70);
      state.trade=[['US0000000001','Mai Letta Corp','A','MAIL',3],['US0000000002','Senza Codice','A','',1]];goTab('diary');diaryView('paper');state.plan.paper=[];state.plan.paperCh=[];state.plan.paperAtt=[];renderPaper()})()""")
    chk(ev("$('pQ').getBoundingClientRect().height") >= 50 and ev("getComputedStyle($('pQ')).borderColor") == ev("getComputedStyle($('q')).borderColor"), 'stesso riquadro della ricerca del Radar')
    if F: pg.screenshot(path=F + '/p1.png')
    primo = lambda q: (pg.fill('#pQ', q), pg.wait_for_timeout(350), ev("(document.querySelector('#pRis button')||{}).textContent||''"))[2]
    for q, a in (('bitcoin', 'Bitcoin'), ('btc', 'Bitcoin'), ('Bit', 'Bitcoin'), ('nvidia', 'NVDA'), ('oro', 'Oro'), ('pinco', 'PINCO'), ('industries pinco', 'PINCO'), ('mai letta', 'MAIL'), ('US0000000001', 'MAIL')): x = primo(q); chk(a in x, f'«{q}» trova {a} ({x[:46]})')
    primo('cripto'); chk(ev("document.querySelectorAll('#pRis button').length") == 2, 'cripto: le mostra tutte'); primo('senza codice'); chk(ev("document.querySelector('#pRis button').disabled") and 'senza prezzi' in ev("$('pRis').textContent"), 'senza prezzi: lo dice e non si compra'); primo('zzzz'); chk('Non trovo niente' in ev("$('pRis').textContent"), 'niente: lo dice')
    for q in ('bitcoin', 'nvda', 'oro', 'cripto', 'v60a', 'etf'): chk(ev("q=>{state.q=q;state.sector='Tutti';renderRadar();const a=[...document.querySelectorAll('#radarList .item')].map(e=>e.dataset.t);state.q='';renderRadar();const b=praTrova(q).filter(r=>r.x&&!r.x.fuori).map(r=>r.t).slice(0,a.length);return a.slice(0,b.length).join()===b.slice(0,a.length).join()&&(a.length>0||q==='v60a')}", q), f'«{q}»: stessi risultati e stesso ordine del Radar')
    pg.fill('#pQ', ''); pg.click('[data-pra-q="bitcoin"]'); pg.wait_for_timeout(200)
    if F: pg.screenshot(path=F + '/p2.png')
    chk(ev("getComputedStyle($('pIdee')).display") == 'none', 'mentre cerchi i suggerimenti spariscono'); pg.click('#pRis [data-pra-sel]'); chk('Quanto metti' in pg.inner_text('#pRis') and ev("$('pAmt').value") == '1000', 'scelto: chiede quanto'); pg.click('[data-pra-a="500"]')
    if F: pg.screenshot(path=F + '/p3.png')
    pg.click('#pAdd'); chk('Comprato: 500 € di Bitcoin' in pg.inner_text('#pMsg') and ev("paperList()[0].t") == 'BTC-USD' and '9.500,00' in pg.inner_text('#praLib') and ev("$('pQ').value") == '', 'comprato, soldi scalati, ricerca pulita')
    primo('pinco'); pg.click('#pRis [data-pra-sel]'); pg.click('#pAdd'); t = pg.inner_text('#paperList'); chk('Pinco Pallino' in t and 'Segui, per il grafico' in t and ev("paperList().find(p=>p.t==='PINCO').price") == 20.5, 'fuori dai migliori: si compra lo stesso')
    ev("state.index.find(a=>a[0]==='PINCO')[4]=41;renderPaper()"); chk('+100,00%' in pg.inner_text('#paperList'), 'e il risultato si aggiorna'); ev("vendi(paperList().find(p=>p.t==='PINCO').id)"); chk(ev("vendList()[0].p1") == 41, 'e si vende')
    primo('mai letta'); pg.click('#pRis [data-pra-sel]'); chk('primo prezzo che arriva' in pg.inner_text('#pRis'), 'mai letto: lo dice prima'); pg.fill('#pAmt', '99999'); pg.click('#pAdd'); chk('finiti' in pg.inner_text('#pMsg'), 'non oltre i soldi che ho'); pg.fill('#pAmt', '300'); lib = ev('pratica().lib'); pg.click('#pAdd'); chk('In attesa del prezzo' in pg.inner_text('#paperList') and abs(ev('pratica().lib') - lib + 300) < .01, 'in attesa, soldi messi da parte')
    ev("state.quotes={updated:'z',q:{MAIL:{p:12,pc:10,at:new Date().toISOString()}}};praAttesa()"); chk(ev("paperList().find(p=>p.t==='MAIL').price") == 12 and not ev("attList().length") and abs(ev('pratica().lib') - lib + 300) < .01, 'arriva il prezzo: comprato una volta sola'); ev('praAttesa()'); chk(ev("paperList().filter(p=>p.t==='MAIL').length") == 1, 'nessun doppione')
    ev("state.plan.paperAtt=[{id:1,t:'<img src=x>',amt:5},null,{id:'k',t:'ABC',n:'<img src=x onerror=window.__p=1>',amt:5}];renderPaper()"); chk(not ev('window.__p') and ev('attList().length') == 1, 'dati rovinati ripuliti'); pg.click('[data-pra-ann]'); pg.click('#delSi'); chk(ev('attList().length') == 0, 'si può annullare')
    chk(ev('document.documentElement.scrollWidth<=360') and not er, 'sta nello schermo, nessun errore %s' % er[:2]); b.close()
import scan
scan.cloud_get = lambda c, d: {'paper': [{'t': 'NVDA'}], 'paperAtt': [{'t': 'mail'}, {'t': '<x>'}], 'recent': []}; chk(scan.paper_tickers() == ['MAIL', 'NVDA'], 'il programma legge anche i titoli in attesa')
print('TUTTO OK' if not bad else f'{bad} ERRORI'); sys.exit(bool(bad))
