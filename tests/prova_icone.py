import sys, threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8895), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True; errs = []
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 800}); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8895/index.html'); pg.wait_for_timeout(600)
    r = pg.evaluate("""()=>[av({t:'ANT',s:'Tech/AI'}),av({t:'VNGA60.MI',s:'ETF'}),av({t:'BRK-B'}),av({t:'<img src=x onerror=alert(1)>'}),av(null),av({t:'ANT'},'lg')]""")
    chk('>AN<' in r[0] and 'etf' not in r[0], 'azione: due iniziali, cerchio')
    chk('>VNG<' in r[1] and 'etf' in r[1], 'ETF: tre iniziali, quadrato arrotondato')
    chk('>BR<' in r[2], 'ticker con trattino')
    chk('<img' not in r[3] and 'onerror' not in r[3].replace('&', ''), 'ticker ostile: nessun HTML iniettato')
    chk('class="av"' in r[4] or 'av' in r[4], 'input nullo: nessun errore')
    chk('lg' in r[5], 'versione grande')
    c1 = pg.evaluate("av({t:'ANT'})") == pg.evaluate("av({t:'ANT'})")
    chk(c1, 'stesso ticker, stesso colore')
    pg.evaluate("""()=>{const m=p=>({price:p,chg1d:1,atr:1,sma50:p,sma200:p,rsi:50,high52:p,high20:p,volRatio:1,sma20:p});
      state.items=[{t:'ANT',n:'Anthropic',s:'Tech/AI',m:m(89),sc:{signal:'WATCH',total:60},c:[80,81,82,85,89]},{t:'VNGA60.MI',n:'Vanguard',s:'ETF',m:m(34),sc:{signal:'NEUTRO',total:50},spark:[1,2,3]}];
      state.plan.paper=[{id:'a1',t:'ANT',price:83,amt:1000,date:'2026-12-01'}];if(typeof renderRadar==='function')renderRadar();renderPaper()}""")
    chk(pg.evaluate("document.querySelectorAll('#paperList .av').length")==1, 'icona nella carta del portafoglio di prova')
    pg.evaluate("openSheet('ANT')"); pg.wait_for_timeout(200)
    chk(pg.evaluate("!!document.querySelector('#sheetBody .av.lg')"), 'icona nell\'intestazione della scheda')
    chk(pg.evaluate("ichClean(null).sma===true&&ichClean({sma:false}).sma===false&&ichClean({sma:'x'}).sma===true"), 'medie SMA accese di default, spente solo se scelto')
    pg.evaluate("state.items[0].c=Array.from({length:260},(_,i)=>80+i*.1);ichMount(document.body.appendChild(document.createElement('div')),state.items[0],false)")
    chk(pg.evaluate("document.body.lastChild.innerHTML.includes('SMA200')&&document.body.lastChild.querySelectorAll('path[stroke=\"var(--dn)\"]').length>=1"), 'grafico: linea SMA200 e legenda presenti')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
