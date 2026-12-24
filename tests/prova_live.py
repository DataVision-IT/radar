import sys, threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=os.environ.get('SITE_DIR', ROOT)); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8894), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True; errs = []
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 800}); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.route('https://s.tradingview.com/**', lambda r: r.fulfill(status=200, content_type='text/html', body='<p>finto grafico</p>'))
    pg.goto('http://127.0.0.1:8894/index.html?nointro'); pg.wait_for_timeout(700)
    sy = pg.evaluate("['AAPL','BRK-B','G.MI','VNGA60.MI','SAP.DE','X.XX','','a\"><b>','AAPL.MI/../x',null].map(tvSymbol)")
    chk(sy == ['AAPL','BRK.B','MIL:G','MIL:VNGA60','XETR:SAP',None,None,None,None,None], 'simboli TradingView corretti, borse ignote e input ostili scartati: %s' % sy)
    pg.evaluate("""()=>{const m=p=>({price:p,chg1d:0,atr:1,sma50:p,sma200:p});
      state.items=[{t:'VNGA60.MI',n:'Vanguard LifeStrategy 60',s:'ETF',isin:'IE00BMVB5P51',m:m(34),sc:{signal:'ATTENDI',total:50}},{t:'ZZ.XX',n:'Strano',s:'Azione',m:m(10),sc:{signal:'ATTENDI',total:50}}];
      state.plan.paper=[{id:'a1',t:'VNGA60.MI',price:33,amt:1000,date:'2026-12-01'},{id:'a2',t:'ZZ.XX',price:9,amt:1000,date:'2026-12-01'}];renderPaper();goTab($('paperList').closest('.tab').id.slice(2))}""")
    chk(pg.locator('#paperList [data-live]').count() == 2, 'le carte del portafoglio di prova sono cliccabili')
    chk(pg.evaluate("[{t:'VWCE.MI',s:'ETF'},{t:'ENI.MI',s:'Energia'},{t:'AAPL',s:'Tech'},{t:'ZZ.XX',s:'ETF'}].map(x=>tvList(x).join())") == ['EURONEXT:VWCE,MIL:VWCE', 'MIL:ENI,EURONEXT:ENI', 'AAPL', ''], 'Milano: ETF sotto EURONEXT, azioni sotto MIL')
    pg.evaluate("Object.defineProperty(navigator,'clipboard',{configurable:true,value:{writeText:async t=>{window.CP=t}}})"); cp = pg.locator('#paperList [data-copy]')
    chk(cp.count() == 1 and 'IE00BMVB5P51' in cp.inner_text(), 'ISIN nel riquadro, solo dove si conosce'); cp.click(); cp.click(); pg.wait_for_timeout(200)
    chk(pg.evaluate("window.CP") == 'IE00BMVB5P51' and cp.inner_text() == 'Copiato' and not pg.evaluate("$('sheet').classList.contains('on')"), 'un tocco lo copia e non apre il grafico'); pg.wait_for_timeout(1700); chk('IE00BMVB5P51' in cp.inner_text(), 'poi torna il codice')
    pg.evaluate("state.watch=[{t:'VNGA60.MI',note:'',target:0},{t:'NVDA'}];state.plan.recentIsin={NVDA:'US67066G1040','X':'<b>'};renderDiary()"); chk(pg.evaluate("[...document.querySelectorAll('#watchList [data-copy]')].map(b=>b.dataset.copy).sort().join()") == 'IE00BMVB5P51,US67066G1040', 'ISIN anche nella watchlist')
    pg.locator('#watchList [data-copy]').first.click(); chk(not pg.evaluate("$('sheet').classList.contains('on')"), 'copiare dalla watchlist non apre la scheda')
    if len(sys.argv) > 1: pg.wait_for_timeout(1700); pg.locator('#watchList').screenshot(path=sys.argv[1] + '-w.png'); pg.locator('#paperList .card').nth(1).screenshot(path=sys.argv[1] + '-p.png')
    pg.locator('#paperList [data-live="VNGA60.MI"]').click(); pg.wait_for_timeout(300)
    src = pg.evaluate("document.querySelector('#sheetBody iframe')&&document.querySelector('#sheetBody iframe').src")
    chk(bool(src) and src.startswith('https://s.tradingview.com/widgetembed/?symbol=EURONEXT%3AVNGA60'), 'tocco sulla carta: grafico TradingView aperto (%s)' % (src or '')[:70])
    pg.click('[data-tv-alt]'); pg.wait_for_timeout(200); chk('symbol=MIL%3AVNGA60' in pg.evaluate("document.querySelector('#sheetBody iframe').src") and 'MIL%3AVNGA60' in pg.evaluate("document.querySelector('#sheetBody a[href^=\"https://www.tradingview.com/chart/\"]').href"), 'pulsante: prova l\'altro codice')
    fr = pg.evaluate("document.querySelector('#sheetBody iframe').getAttribute('sandbox')+'|'+document.querySelector('#sheetBody iframe').getAttribute('referrerpolicy')")
    chk('allow-top-navigation' not in fr and 'no-referrer' in fr, 'riquadro con sandbox senza navigazione della pagina e senza referrer')
    chk(pg.evaluate("document.querySelector('#sheetBody a[href^=\"https://www.tradingview.com/chart/\"]')!==null"), 'link di riserva a TradingView')
    pg.click('[data-open-full]'); pg.wait_for_timeout(300)
    chk(pg.evaluate("!!document.querySelector('#sheetBody [data-calc]')"), 'Scheda completa apre il dettaglio dell\'app')
    chk(pg.evaluate("!!document.querySelector('#sheetBody button[data-live]')"), 'la scheda ha il pulsante Grafico dal vivo')
    pg.keyboard.press('Escape'); pg.locator('#paperList [data-live="ZZ.XX"]').click(); pg.wait_for_timeout(200)
    chk(pg.evaluate("!document.querySelector('#sheetBody iframe')&&document.querySelector('#sheetBody').textContent.includes('non conosco il simbolo')"), 'borsa ignota: nessun riquadro, messaggio chiaro')
    pg.keyboard.press('Escape')
    pg.locator('#paperList [data-paper-del="a2"]').click(); pg.wait_for_timeout(200)
    chk(pg.locator('#paperList [data-live]').count() == 1 and not pg.evaluate("$('sheet').classList.contains('on')"), '× elimina la posizione senza aprire il grafico')
    pg.locator('#paperList [data-live]').focus(); pg.keyboard.press('Enter'); pg.wait_for_timeout(200)
    chk(pg.evaluate("!!document.querySelector('#sheetBody iframe')"), 'anche da tastiera (Invio)')
    pg.set_viewport_size({'width': 360, 'height': 780}); pg.evaluate("()=>{const i=state.items[0];i.n='Vanguard FTSE Developed Europe con un nome lunghissimo (dist)';closeSheet();openSheet(i.t)}")
    chk(pg.evaluate("(()=>{const r=document.querySelector('#sheetBody .x').getBoundingClientRect();return r.right<=innerWidth&&r.width>=34})()"), 'nome lungo: la × resta sullo schermo'); pg.evaluate("openLive(state.items[0].t)"); chk(pg.evaluate("document.querySelector('#sheetBody .x').getBoundingClientRect().right<=innerWidth"), 'anche nel grafico dal vivo')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
