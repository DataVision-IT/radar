"""Riquadro dei livelli: in evidenza solo con un segnale valido, altrimenti chiuso e in grigio. Medie fuori scala: non schiacciano il prezzo."""
import sys, os, threading, http.server, functools
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); H.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8952), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto('http://127.0.0.1:8952/index.html?nointro'); pg.wait_for_timeout(2000); ev = pg.evaluate
    ev("""()=>{const b=state.items.find(i=>i.t==='NVDA');window.go=(sg,a50,a200,reg,s)=>{const c=[...Array(260)].map((_,i)=>i<235?190-i*.1:141.83+(i-259)*.3+(i%4));c[259]=141.83;
      state.market=Object.assign({},state.market,{regime:reg||'cauto'});state.quotes={q:{}};state.ich=ichClean({r:'1M',st:false});
      const x=Object.assign({},b,{t:'TST',s:s||'Tech/AI',ac:s?'ETF azionari':undefined,c,h:c.map(v=>v+2),l:c.map(v=>v-2),v:c.map(()=>1e6),asof:'2026-12-24',dq:[],m:Object.assign({},b.m,{price:141.83,sma50:a50,sma200:a200,atr:7.05}),sc:Object.assign({},b.sc,{signal:sg,breakout:false,dist:1})});
      state.items=state.items.filter(i=>i.t!=='TST');state.items.unshift(x);openSheet('TST')}}""")
    T = "$('verdBox').innerText"; IP = "!!$('ipo')&&!$('ipo').open"
    ev("go('EVITA',167.02,197.56)"); pg.wait_for_timeout(300); t = ev(T)
    chk('Il trend è in discesa' in t and 'Obiettivo' not in t and '170,0' not in t and 'Stop' not in t and ev(IP), 'TREND GIÙ: niente entrata e obiettivo in vista')
    chk('197,56' in t and '39,3% più su' in t and "Se ce l'hai già" in t, 'TREND GIÙ: dice cosa aspettare')
    chk(ev("(()=>{const y=document.querySelector('#ichHost .ich')._g;return Math.min(...y.v.map(y.Y))})()") < 40 and 'più in alto' in ev("document.querySelector('#ichHost [data-sma=\"50\"]').textContent"), 'media lontana: il prezzo usa tutto il grafico e la legenda dice dove sta')
    ev("$('verdBox').scrollIntoView()"); pg.wait_for_timeout(150); pg.screenshot(path='/tmp/liv1.png'); pg.click('#ipo summary'); pg.wait_for_timeout(150); t = ev(T); pg.screenshot(path='/tmp/liv2.png')
    chk('Se entrassi a' in t and 'non è il momento di entrare' in t and 'già sotto la media a 200' in t and 'Entri\n' not in t, 'livelli ipotetici: si aprono con un tocco, con le parole giuste')
    chk(ev("[...$('ipo').querySelectorAll('.num')].every(e=>!/--up|--dn/.test(e.getAttribute('style')||''))"), 'livelli ipotetici: grigi')
    B = lambda: ev("[document.querySelector('[data-calc]').className,document.querySelector('[data-watch]').className].map(c=>c.includes('ghost'))")
    chk(B()[0] is True, 'TREND GIÙ: il pulsante per calcolare non è quello in evidenza')
    for s in ('WATCH', 'NEUTRO'):
        ev("go('%s',145,130)" % s); pg.wait_for_timeout(200); chk(ev(IP) and 'Cosa aspettare' not in ev(T) and 'già sotto la media a 50' in ev("$('ipo').textContent"), s + ': chiusi, e la media già rotta è detta')
    ev("go('ENTRA',138,130)"); pg.wait_for_timeout(200); t = ev(T); chk(not ev("!!$('ipo')") and 'Entri' in t and 'Obiettivo' in t and 'Se entrassi' not in t and 'il trend si indebolisce' in t, 'DA VALUTARE: livelli in vista come prima'); chk(B() == [False, True], 'DA VALUTARE: pulsanti come prima')
    ev("go('ENTRA',138,130,'ribassista')"); pg.wait_for_timeout(200); chk(ev(IP) and 'mercato è ribassista' in ev(T), 'DA VALUTARE con mercato ribassista: chiusi')
    chk(ev("document.documentElement.scrollWidth<=innerWidth") and not er, 'ci sta su 360 px e nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
