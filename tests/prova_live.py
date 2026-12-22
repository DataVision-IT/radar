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
      state.items=[{t:'VNGA60.MI',n:'Vanguard LifeStrategy 60',s:'ETF',m:m(34),sc:{signal:'ATTENDI',total:50}},{t:'ZZ.XX',n:'Strano',s:'Azione',m:m(10),sc:{signal:'ATTENDI',total:50}}];
      state.plan.paper=[{id:'a1',t:'VNGA60.MI',price:33,amt:1000,date:'2026-12-01'},{id:'a2',t:'ZZ.XX',price:9,amt:1000,date:'2026-12-01'}];renderPaper();goTab($('paperList').closest('.tab').id.slice(2))}""")
    chk(pg.locator('#paperList [data-live]').count() == 2, 'le carte del portafoglio di prova sono cliccabili')
    pg.locator('#paperList [data-live="VNGA60.MI"]').click(); pg.wait_for_timeout(300)
    src = pg.evaluate("document.querySelector('#sheetBody iframe')&&document.querySelector('#sheetBody iframe').src")
    chk(bool(src) and src.startswith('https://s.tradingview.com/widgetembed/?symbol=MIL%3AVNGA60'), 'tocco sulla carta: grafico TradingView aperto (%s)' % (src or '')[:70])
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
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
