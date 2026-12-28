import sys, threading, http.server, functools, os, math, datetime as dt
sys.path.insert(0, "scanner")
import pandas as pd
import scan
ok = True
def chk(c, m):
    global ok; print(("ok   " if c else "FAIL ") + m); ok = ok and c
# --- scanner: barre a 15 minuti in fuso New York, con fuori orario
idx = pd.date_range("2026-12-17 09:30", "2026-12-17 15:45", freq="15min", tz="America/New_York").append(
      pd.date_range("2026-12-18 04:00", "2026-12-18 19:45", freq="15min", tz="America/New_York"))
close = [100 + i * 0.1 for i in range(len(idx))]
df = pd.DataFrame({"Close": close, "Open": close, "High": close, "Low": close, "Volume": 1.0}, index=idx)
q = scan.quotes_from_df(df, ["ANT"])["ANT"]
reg18 = [c for c, d in zip(close, idx) if d.date().isoformat() == "2026-12-18" and 570 <= d.hour * 60 + d.minute < 960][-1]
chk(abs(q["p"] - round(reg18, 2)) < 0.011, f"prezzo = ultima barra della seduta ordinaria ({q['p']} vs {reg18:.2f})")
chk(q["i"]["d"] == "2026-12-18" and len(q["i"]["t"]) == len(q["i"]["c"]) == 26, f"26 barre della seduta ordinaria: {len(q['i']['t'])}")
chk(q["ah"]["k"] == "post" and q["ah"]["p"] > q["p"], f"dopo la chiusura: {q['ah']}")
chk(q["pc"] is not None and abs(q["pc"] - [c for c, d in zip(close, idx) if d.date().isoformat() == "2026-12-17"][-1]) < 0.011, "chiusura precedente del 17")
idx2 = pd.date_range("2026-12-18 04:00", "2026-12-18 09:15", freq="15min", tz="America/New_York")
df2 = pd.DataFrame({"Close": [10.0] * len(idx2)}, index=idx2)
q2 = scan.quotes_from_df(df2, ["ZZZ"])
chk("ZZZ" in q2 and "ah" not in q2["ZZZ"] or q2["ZZZ"].get("ah", {}).get("k") in (None, "pre"), "solo premercato: nessun errore")
dfn = pd.DataFrame({"Close": [1.0, 2.0, 3.0, 4.0]}, index=pd.date_range("2026-12-18 10:00", periods=4, freq="15min"))
qn = scan.quotes_from_df(dfn, ["XYZ.MI"])["XYZ.MI"]
chk(qn["p"] == 4.0 and "ah" not in qn, "indice senza fuso: tutte barre ordinarie")
chk(scan.session_rule("VNGA60.MI") == (540, 1050) and scan.session_rule("^GSPC") is None and scan.session_rule("BTC-USD") is None, "regole di seduta")
chk(scan.TK_PAPER.match("VNGA60.MI") and not scan.TK_PAPER.match("<img>"), "ticker del portafoglio di prova validati")
# --- app
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8901), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 800}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8901/index.html'); pg.wait_for_timeout(500)
    t0 = int(dt.datetime(2026, 12, 18, 14, 30, tzinfo=dt.timezone.utc).timestamp())
    pg.evaluate("""(t0)=>{const c=[];for(let i=0;i<260;i++)c.push(100+i*.1);
      state.items.push({t:'ANT',n:'Anthropic',s:'Tech',c:c,m:{price:155},sc:{total:50},x:{}});
      state.quotes={q:{ANT:{p:155.07,pc:137.5,at:'2026-12-18T21:00:00+00:00',i:{d:'2026-12-18',t:Array.from({length:26},(_,k)=>t0+k*900),c:Array.from({length:26},(_,k)=>138+k*.65)},ah:{p:150.98,at:'2026-12-18T23:45:00+00:00',k:'post'}}}};
      state.ich={r:'1G',sma:true,vol:false};
      const h=document.createElement('div');h.id='tstH';document.body.appendChild(h);ichMount(h,state.items.find(i=>i.t==='ANT'),false)}""", t0)
    html = pg.inner_html('#tstH')
    chk('data-ich-r="1G"' in html, 'pulsante 1G presente quando ci sono i dati del giorno')
    chk(pg.evaluate("document.querySelector('#tstH [data-ich-r=\"1G\"]').className") == 'on', '1G selezionato')
    if len(sys.argv) > 1: pg.locator('#tstH').screenshot(path=sys.argv[1])
    pc = pg.evaluate("(document.querySelector('#tstH [data-ichpc]')||{}).textContent||''"); chk(pc == '' or pc.startswith('chiusura precedente '), 'la linea di riferimento ha il suo nome: %r' % pc)
    ah = pg.inner_text('#tstH [data-icha]')
    chk('Dopo la chiusura' in ah and '150,98' in ah and '00:45' in ah, 'prezzo dopo la chiusura con orario italiano: ' + ah[:90])
    head = pg.inner_text('#tstH [data-ichd]')
    chk('Seduta del' in head and 'ora italiana' in head, 'intestazione: ' + head)
    pg.evaluate("ichMove(document.querySelector('#tstH .ich'), document.querySelector('#tstH .ichsvg').getBoundingClientRect().left+5)")
    head2 = pg.inner_text('#tstH [data-ichd]')
    import re
    chk(re.search(r'\d{2}:\d{2}', head2) is not None and 'ven' in head2.lower(), 'toccando un punto: giorno e orario: ' + head2)
    axis = pg.evaluate("[...document.querySelectorAll('#tstH .ichsvg text')].map(t=>t.textContent).filter(t=>/^\\d\\d:\\d\\d$/.test(t))")
    chk(len(axis) >= 3, 'asse con orari: %s' % axis)
    chk('SMA50' not in pg.inner_html('#tstH'), 'nessuna legenda SMA nella vista del giorno')
    pg.evaluate("state.quotes.q.ANT.i.c[3]='<x>';ichMount(document.getElementById('tstH'),state.items.find(i=>i.t==='ANT'),false)")
    h3 = pg.inner_html('#tstH')
    chk('data-ich-r="1G"' not in h3 and 'on">3M' in h3.replace('class="on"', 'on"').replace(' on"', 'on"'), 'dati ostili: nessuna vista 1G, ricade su 3M')
    pg.evaluate("state.quotes={q:{}};ichMount(document.getElementById('tstH'),state.items.find(i=>i.t==='ANT'),false)")
    chk('data-ich-r="1G"' not in pg.inner_html('#tstH'), 'senza dati intraday il pulsante 1G non appare')
    chk(not errs, 'nessun errore JS %s' % errs[:2])
    b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
