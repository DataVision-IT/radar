import sys, threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8895), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
ok = True; errs = []
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
# all'avvio Android disegna l'icona sopra lo sfondo del manifest: se i due neri sono diversi si vede il riquadro
import json, struct, zlib
def angolo(f):
    b = open(os.path.join(ROOT, f), 'rb').read(); i, d, ct = 8, b'', b[25]
    while i < len(b):
        n = struct.unpack('>I', b[i:i+4])[0]
        if b[i+4:i+8] == b'IDAT': d += b[i+8:i+8+n]
        i += 12 + n
    r = zlib.decompress(d)[1:4]; return '#' + r.hex() if ct in (2, 6) else 'tipo %d' % ct
mf = json.load(open(os.path.join(ROOT, 'manifest.webmanifest'))); bg = mf['background_color']; fi = [i['src'] for i in mf['icons'] if i['src'].endswith('.png')] + ['icon-180.png']
chk(all(angolo(f) == bg for f in fi) and 'fill="%s"' % bg in open(os.path.join(ROOT, 'icon.svg')).read(), 'icone e sfondo di avvio dello stesso nero %s' % [angolo(f) for f in fi])
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 800}); pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8895/index.html?nointro'); pg.wait_for_timeout(600)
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
    # loghi facoltativi (Brandfetch simulato)
    reqs = []
    def bf(route):
        reqs.append(route.request.url)
        if '/isin/US0378331005/' in route.request.url or '/ticker/ANT/' in route.request.url:
            route.fulfill(status=200, content_type='image/png', body=bytes.fromhex('89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8ffff3f0005fe02fea7d9a2e30000000049454e44ae426082'))
        else: route.fulfill(status=404, body='')
    pg.route('https://cdn.brandfetch.io/**', bf)
    chk(pg.evaluate("bfUrl({t:'ANT',s:'Tech/AI'})") == '', 'senza ID cliente: nessun logo richiesto')
    pg.evaluate("localStorage.setItem('ar_bf','TESTID1234')")
    u = pg.evaluate("[bfUrl({t:'ANT',s:'Tech/AI'}),bfUrl({t:'VNGA60.MI',s:'ETF',isin:'IE00BMVB5P51'}),bfUrl({t:'VNGA60.MI',s:'ETF'}),bfUrl({t:'AAPL',s:'x',isin:'US0378331005'}),bfUrl({t:'G.MI',s:'Milano'}),bfUrl({t:'a/../b',s:'x'})]")
    chk(u[0].startswith('https://cdn.brandfetch.io/ticker/ANT/') and u[0].endswith('c=TESTID1234'), 'azione USA: ricerca per ticker')
    chk('/isin/IE00BMVB5P51/' in u[1] and u[2] == '' and '/isin/US0378331005/' in u[3], 'con ISIN valido: ricerca per ISIN; ETF senza ISIN: niente')
    chk(u[4] == '' and u[5] == '', 'ticker non adatti o ostili: nessuna richiesta')
    pg.evaluate("localStorage.setItem('ar_bf','x y<z')"); chk(pg.evaluate("bfId()") == '', 'ID non valido ignorato')
    pg.evaluate("localStorage.setItem('ar_bf','TESTID1234')")
    pg.evaluate("document.body.insertAdjacentHTML('afterbegin','<div id=lg style=\\'position:fixed;top:0;left:0;z-index:9\\'>'+av({t:'ANT',s:'Tech/AI'})+av({t:'ZZZ',s:'Tech/AI'})+'</div>')"); pg.wait_for_timeout(600)
    vis = pg.evaluate("[...document.querySelectorAll('#lg .av')].map(a=>a.querySelector('img.avl')?getComputedStyle(a.querySelector('img.avl')).opacity:'rimosso')")
    chk(vis == ['1', 'rimosso'], 'logo trovato mostrato, logo mancante (404) sostituito dalle iniziali: %s' % vis)
    pg.evaluate("openSettings('loghi')"); pg.wait_for_timeout(200)
    pg.fill('#bfId', 'ID non valido!'); pg.click('[data-bf-save]'); chk('non valido' in pg.inner_text('#bfMsg'), 'impostazioni: ID non valido rifiutato')
    pg.fill('#bfId', 'ABCDEF123456'); pg.click('[data-bf-save]'); chk(pg.evaluate("localStorage.getItem('ar_bf')") == 'ABCDEF123456', 'impostazioni: ID salvato')
    pg.click('[data-bf-off]'); chk(pg.evaluate("localStorage.getItem('ar_bf')") is None, 'impostazioni: loghi disattivati')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
