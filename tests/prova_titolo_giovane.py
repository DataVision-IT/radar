"""Titolo quotato da poco, a borsa chiusa: etichetta massimo, pulsanti che disegnano davvero qualcosa, notizie uscite a borsa chiusa, numeri grandi."""
import sys, os, threading, http.server, functools
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); H.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8951), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
CLK = "(()=>{const R=Date,off=R.UTC(2026,11,26,9,26,0)-R.now();class D extends R{constructor(...a){if(a.length)super(...a);else super(R.now()+off)}static now(){return R.now()+off}};window.Date=D})()"
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.add_init_script(CLK); pg.goto('http://127.0.0.1:8951/index.html?nointro'); pg.wait_for_timeout(2500); ev = pg.evaluate
    ev("""()=>{const b=state.items.find(i=>i.s!=='ETF'&&i.c&&i.c.length>200),N=25,c=[...Array(N)].map((_,i)=>+(81.91+(157.05-81.91)*i/(N-1)+(i%5===2&&i<N-1?-3:0)).toFixed(2));
      window.mk=(c)=>Object.assign({},b,{t:'ANT',n:'Anthropic',s:'Tech/AI',ac:undefined,c,h:c.map(v=>v+1),l:c.map(v=>v-1),v:c.map(()=>1e6),d0:'2026-11-19',dg:Array(c.length-1).fill(1).map((_,i)=>i%5===1?3:1),asof:'2026-12-24',dq:[],m:Object.assign({},b.m,{price:c[c.length-1],atr:5}),x:{}});
      window.put=o=>{state.items=state.items.filter(i=>i.t!=='ANT');state.items.unshift(o)};window.C=c;put(mk(c));INFO.ANT={cap:2098765,cur:'$',at:Date.now()};
      const n=(h,k,ms)=>({h,u:'https://news.google.com/'+k,s:'Yahoo',at:new Date(ms).toISOString()});state.news={updated:'1',t:{ANT:{c48:2,c7:3,n:[n('A borsa chiusa','a',Date.now()-15*36e5),n('Prima della chiusura','b',Date.UTC(2026,11,24,16,0))]}}};
      state.quotes={q:{}};state.ich=ichClean({r:'1M',vol:true});openSheet('ANT')}""")
    pg.wait_for_timeout(500); bt = "[...document.querySelectorAll('#ichHost .ichbar button')].map(b=>b.textContent.trim()).filter(Boolean)"; mm = "(document.querySelector('#ichHost [data-ichmm]')||{}).textContent||''"
    chk(ev(mm) == 'massimo' and '157,05' in ev("document.querySelector('#ichHost svg.ichsvg').textContent"), 'prezzo al massimo del periodo: lo dice')
    r = ev("(()=>{const a=document.querySelector('#ichHost [data-ichmm]').getBoundingClientRect(),s=document.querySelector('#ichHost svg.ichsvg').getBoundingClientRect();return a.top>=s.top-1&&a.right<=s.right+1})()"); chk(r, 'etichetta dentro il grafico')
    B = ev(bt); chk('Medie' not in B and 'Slancio' not in B and 'Volumi' in B, 'storia corta: niente pulsanti che non disegnano nulla (%s)' % B); chk('41 e 50 sedute' in ev("document.querySelector('#ichHost [data-ichyoung]').textContent"), 'e spiega quando arrivano')
    pg.screenshot(path='/tmp/gio1.png')
    t = ev("$('sheetBody').textContent"); chk('2.099 miliardi $' in t and 'mila miliardi' not in t, 'capitalizzazione in miliardi')
    chk(t.count('borsa chiusa da allora') == 1 and t.count('prezzo da prima della notizia') == 1 and '+0,00%' not in t[t.find('A borsa chiusa'):t.find('A borsa chiusa') + 90], 'notizia uscita a borsa chiusa: niente zero finto')
    ev("$('moveBox').scrollIntoView()"); pg.wait_for_timeout(200); pg.screenshot(path='/tmp/gio2.png')
    ev("put(mk(C.slice().reverse()));openSheet('ANT')"); pg.wait_for_timeout(300); chk(ev(mm) == 'minimo', 'prezzo al minimo del periodo: lo dice')
    ev("put(mk(C.slice(0,-1).concat(120)));openSheet('ANT')"); pg.wait_for_timeout(300); chk(ev(mm) == '' and 'massimo' in ev("document.querySelector('#ichHost svg.ichsvg').textContent"), 'prezzo in mezzo: come prima')
    ev("put(mk([...Array(45)].map((_,i)=>100+i%7)));openSheet('ANT')"); pg.wait_for_timeout(300); B = ev(bt); chk('Slancio' in B and 'Medie' not in B and 'le medie arrivano' in ev("document.querySelector('#ichHost [data-ichyoung]').textContent"), '45 sedute: slancio si, medie no')
    ev("put(mk([...Array(60)].map((_,i)=>100+i%7)));openSheet('ANT')"); pg.wait_for_timeout(300); B = ev(bt); chk('Slancio' in B and 'Medie' in B and not ev("!!document.querySelector('#ichHost [data-ichyoung]')"), '60 sedute: tutto come gli altri titoli')
    chk(ev("newsShut('ANT',Date.UTC(2026,11,25,18))") and not ev("newsShut('ANT',Date.UTC(2026,11,24,17,55))") and not ev("newsShut('BTC-USD',Date.UTC(2026,11,25,18))"), 'borsa chiusa da allora: confine alla chiusura anticipata, cripto mai')
    chk(not er, 'nessun errore (%s)' % er)
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
