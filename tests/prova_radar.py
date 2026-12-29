"""Radar in tre pagine: Oggi, Mercato, Titoli. La ricerca resta in cima e niente si perde per strada."""
import functools, http.server, os, sys, threading
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); bad = 0; F = sys.argv[1] if len(sys.argv) > 1 else ''
def chk(c, m):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + m)
h = functools.partial(type('Q', (http.server.SimpleHTTPRequestHandler,), {'log_message': lambda *a: None}), directory=ROOT)
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2, has_touch=True, timezone_id='Europe/Rome'); er = []; pg.on('pageerror', lambda e: er.append(str(e))); pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html?nointro'); pg.wait_for_timeout(1500); ev = pg.evaluate
    ev("document.querySelector('[data-ack]')&&document.querySelector('[data-ack]').click()"); V = "['hlCard','todayCard','mktCard','radarList'].map(i=>$(i).offsetHeight>0)"
    chk(ev(V) == [True, True, False, False], 'si apre su Oggi: in evidenza e per te')
    if F: pg.screenshot(path=F + '/o.png')
    pg.click('[data-rv=merc]'); chk(ev(V) == [False, False, True, False] and ev("document.querySelector('#radPick .on').textContent") == 'Mercato', 'Mercato: solo il mercato')
    if F: pg.screenshot(path=F + '/m.png')
    pg.click('[data-rv=tit]'); y = ev("document.querySelector('#radarList .item').getBoundingClientRect().top"); chk(ev(V) == [False, False, False, True] and y < 600, f'Titoli: il primo si vede senza scorrere ({y:.0f} px)')
    if F: pg.screenshot(path=F + '/t.png')
    ev("scrollTo(0,1500)"); pg.wait_for_timeout(150); chk(ev("Math.abs($('radPick').getBoundingClientRect().top)<=1"), 'i pulsanti restano in alto mentre si scorre'); pg.click('[data-rv=oggi]'); pg.wait_for_timeout(150); chk(ev("$('hlCard').getBoundingClientRect().top>=0&&$('hlCard').getBoundingClientRect().top<330"), 'cambiando pagina si parte dal suo inizio')
    pg.click('[data-rv=merc]'); n = ev("state.items.find(i=>i.s!=='ETF').t"); pg.fill('#q', n); pg.wait_for_timeout(300); chk(ev("[$('radPick'),$('mktCard'),$('radarList')].map(e=>e.offsetHeight>0)") == [False, False, True], 'la ricerca funziona da ogni pagina')
    pg.click('#qX'); pg.wait_for_timeout(200); chk(ev(V) == [False, False, True, False], 'e poi si torna dov\'eri'); pg.go_back(); pg.wait_for_timeout(200); chk(ev(V)[0] and ev("$('exitBox').hidden"), 'indietro: prima Oggi'); pg.go_back(); pg.wait_for_timeout(200); chk(not ev("$('exitBox').hidden"), 'poi chiede se uscire'); pg.click('#exitStay')
    ev("(()=>{radView('merc');const x=document.createElement('button');x.dataset.sec='Precoci';x.id='zz';$('mktCard').appendChild(x);x.click();x.remove()})()"); chk(ev("state.rad==='tit'&&state.sector==='Precoci'"), 'un settore toccato nel Mercato apre i suoi titoli')
    ev("state.market={regime:'cauto',vix:15,breadth200:1,breadth50:1,highs:1};state.temi=null;state.merV=null;renderMarket();renderTemi()"); chk('Nervosismo' in ev("$('mktCard').textContent"), 'senza termometro il VIX resta nella scheda borsa'); ev("state.temi={vix:{p:15,pc:15,at:new Date().toISOString()},t:[]};renderTemi()"); chk('Nervosismo' not in ev("$('mktCard').textContent") and 'VIX' not in ev("$('mktCard').textContent") and 'Termometro' in ev("$('temCard').textContent"), 'col termometro sta in un posto solo')
    chk(ev("(()=>{radView('<img>');return state.rad})()") == 'oggi' and ev("[...document.querySelectorAll('#radPick button')].every(e=>e.offsetHeight>=44)&&document.documentElement.scrollWidth<=360") and not er, 'sta nello schermo, nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if not bad else f'{bad} ERRORI'); sys.exit(bool(bad))
