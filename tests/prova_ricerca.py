#!/usr/bin/env python3
"""Un utente qualsiasi apre l'app e cerca un titolo: la ricerca si vede subito, i risultati compaiono lì sotto, i filtri accesi non li nascondono, e si torna indietro facilmente."""
import functools, http.server, os, sys, threading
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); bad = 0; F = sys.argv[1] if len(sys.argv) > 1 else ''
def chk(c, m):
    global bad; bad += not c; print(('ok   ' if c else 'FAIL ') + m)
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(type('Q', (http.server.SimpleHTTPRequestHandler,), {'log_message': lambda *a: None}), directory=ROOT)); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2, has_touch=True, timezone_id='Europe/Rome'); er = []; pg.on('pageerror', lambda e: er.append(str(e))); pg.goto(f'http://127.0.0.1:{srv.server_port}/index.html?nointro'); pg.wait_for_timeout(1300); ev = pg.evaluate
    if ev("!$('legalBar').hidden&&!!document.querySelector('[data-ack]')"): pg.click('[data-ack]')
    ev("scrollTo(0,0)"); r = ev("(()=>{const a=$('q').getBoundingClientRect(),h=$('hlCard').getBoundingClientRect();return[a.top,a.height,a.right,h.top]})()")
    chk(r[1] >= 48 and r[2] <= 346 and r[0] < r[3], 'ricerca sopra a tutto il resto %s' % [round(x) for x in r]); w = ev("(()=>{const i=$('q'),c=document.createElement('canvas').getContext('2d');c.font=getComputedStyle(i).font;return[c.measureText(i.placeholder).width,i.getBoundingClientRect().width-99]})()"); chk(w[0] <= w[1], 'il testo di invito non è tagliato %s' % w)
    if F: pg.screenshot(path=F + '/r1.png')
    n = ev("(()=>{const x=state.items.find(i=>i.s!=='ETF'&&i.t.length>=3&&!EARLY(i))||state.items[0];return x.t})()"); ev("state.sector='Precoci';state.flt={rsi:'low',vol:'hi'};renderRadar()")
    pg.fill('#q', n.lower()); pg.wait_for_timeout(250); q = ev("(()=>{const e=document.querySelector('#radarList .item');return e&&[e.dataset.t,e.getBoundingClientRect().top]})()")
    chk(q and q[0] == n and q[1] < 330, f'{n}: primo risultato, subito sotto, anche con i filtri accesi {q}'); chk(ev("['hlCard','todayCard','mktCard','legCard','fltBox','secChips'].every(i=>getComputedStyle($(i)).display==='none')"), 'il resto della pagina si toglie di mezzo')
    chk('risultat' in ev("$('radarSum').textContent") and ev("!$('qX').hidden&&$('qX').getBoundingClientRect().height>=44"), 'quanti risultati e pulsante per cancellare')
    if F: pg.screenshot(path=F + '/r2.png')
    pg.click('#radarList .item'); pg.wait_for_timeout(300); chk(ev("$('sheet').classList.contains('on')"), 'un tocco apre la scheda'); pg.go_back(); pg.wait_for_timeout(200); chk(ev("!$('sheet').classList.contains('on')&&$('q').value") == n.lower(), 'indietro chiude la scheda, la ricerca resta')
    pg.go_back(); pg.wait_for_timeout(200); chk(ev("$('q').value===''&&$('exitBox').hidden&&getComputedStyle($('hlCard')).display!=='none'"), 'indietro ancora: cancella la ricerca, non esce'); pg.fill('#q', 'zzzz'); pg.wait_for_timeout(200); pg.click('#qX'); chk(ev("$('q').value===''&&$('qX').hidden&&state.sector==='Precoci'"), 'la ✕ riporta alla pagina com\'era')
    ev("state.sector='Tutti';state.flt={};renderRadar()"); t = ev("$('t-radar').innerText"); chk(not any(w in t for w in ("Score", "setup d'ingresso", "momentum")), 'niente parole da addetti ai lavori'); chk('da valutare' in t, 'riassunto in parole semplici')
    chk([ev(f"sedPrima('ENI.MI','{d}')") for d in ('2026-12-28', '2026-12-29', '2027-01-04')] == ['2026-12-23', '2026-12-28', '2026-12-30'] and ev("sedPrima('NVDA','2026-12-28')") == '2026-12-24', 'seduta precedente: Milano 23/12, New York 24/12')
    g = ev("(()=>{const x=state.items[0];state.quotes={q:{[x.t+'@GEM']:{p:145,chg:2.65,at:new Date().toISOString()}}};return[gemLine(x),sedPrima('ENI.MI',mktIso('Europe/Rome',new Date()))]})()"); chk(f"(+2,65% dal {g[1][8:]}/{g[1][5:7]})" in g[0], 'Milano in euro: si dice da quando parte la percentuale')
    ev(f"state.quotes=null;openSheet('{n}')"); pg.wait_for_timeout(400); L = []
    for k in ('1S', '1M', '3M', '1A'): pg.evaluate("k=>{const b=[...document.querySelectorAll('#sheetBody [data-ich] button,#sheetBody button')].find(e=>e.textContent.trim()===k);b&&b.click()}", k); pg.wait_for_timeout(120); L.append(ev("(document.querySelector('#sheetBody [data-ichd]')||{}).textContent"))
    chk(L[0].startswith('Ultima settimana') and L[1].startswith('Ultimo mese') and L[2].startswith('Ultimi 3 mesi') and L[3].startswith('Ultimo anno'), 'periodi scritti per esteso %s' % L[:2]); s = ev("$('sheetBody').innerText"); chk('score' not in s.lower() and 'Setup' not in s, 'scheda senza parole inglesi inutili')
    chk(ev("document.documentElement.scrollWidth") <= 360 and not er, 'sta nello schermo, nessun errore %s' % er[:1]); b.close()
print('TUTTO OK' if not bad else f'{bad} ERRORI'); sys.exit(bool(bad))
