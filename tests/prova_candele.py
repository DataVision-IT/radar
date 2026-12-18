"""Schermata Candele: funziona con dati validi, resiste a dati ostili e riconosce le figure come lo scanner Python."""
import asyncio, subprocess, time, shutil, sys, json
from pathlib import Path
from playwright.async_api import async_playwright
ROOT = Path(__file__).resolve().parent.parent
PAY = '<img src=x onerror="window.__xss=1">'
async def main():
    d = Path('/tmp/site_cand'); shutil.rmtree(d, ignore_errors=True); d.mkdir()
    shutil.copy(ROOT / 'index.html', d / 'index.html'); (d / 'data').mkdir()
    for f in (ROOT / 'tests' / 'fixtures').glob('*.json'): shutil.copy(f, d / 'data' / f.name)
    web = subprocess.Popen(['python3', '-m', 'http.server', '8892', '-d', str(d)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    fails = []
    def check(name, ok):
        print(('OK   ' if ok else 'FAIL ') + name)
        if not ok: fails.append(name)
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(); ctx = await b.new_context(viewport={'width': 390, 'height': 844}); pg = await ctx.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)[:150]))
            await pg.goto('http://localhost:8892/index.html?nointro'); await pg.wait_for_timeout(1000)
            # 1) parità con lo scanner
            par = json.load(open(ROOT / 'tests' / 'fixtures' / 'parita_candele.json'))
            res = await pg.evaluate("""(par)=>par.map(x=>{const s=x.s,a=[];for(let i=14;i<s.c.length;i++){const p=candPat(s.o,s.h,s.l,s.c,i);if(p)a.push([i,p])}
                const cx=x.p.filter(q=>q[0]>=20).map(q=>[q[0],candCtx(s.o,s.h,s.l,s.c,s.v,q[0],CD_PAT[q[1]].d)]);return{p:a,c:cx}})""", par)
            okp = all(r['p'] == x['p'] for r, x in zip(res, par)); n = sum(len(x['p']) for x in par)
            check(f'figure uguali a Python su {n} casi', okp)
            okc = all([list(q) for q in r['c']] == [list(q) for q in x['c']] for r, x in zip(res, par)); check('contesto uguale a Python', okc)
            # 2) uso normale
            await pg.click('[data-tab=candles]'); await pg.wait_for_timeout(600)
            check('lista con righe', await pg.evaluate("document.querySelectorAll('#cdList .cdrow').length") > 3)
            await pg.click('#cdList .cdtop'); await pg.wait_for_timeout(200)
            check('grafico aperto con candele', await pg.evaluate("document.querySelectorAll('.cdd svg.cdsvg rect').length") > 40)
            for v, sel in [('guida', '.cdg'), ('stat', '.cdt tbody tr'), ('allena', '[data-cd-a]')]:
                await pg.click(f'[data-cd-view={v}]'); await pg.wait_for_timeout(150)
                check('vista ' + v, await pg.evaluate(f"document.querySelectorAll('{sel}').length") > 0)
            await pg.click('[data-cd-a=up]'); await pg.wait_for_timeout(150)
            st = json.loads(await pg.evaluate("localStorage.getItem('ar_qz')")); check('risposta salvata', st['n'] == 1)
            # 3) dati ostili: candles.json e punteggio
            bad = {'updated': PAY, 'hits': [{'t': 'AAA', 'n': PAY, 'p': 'ham', 'x': 99, 'w': [PAY, 5], 'd': PAY, 'chg': 'x', 'sc': PAY}, {'t': PAY, 'p': 'ham'}, {'t': 'BBB', 'p': PAY}, 5, None],
                   'bars': {'AAA': {'o': [PAY] * 30, 'h': [1] * 30, 'l': [1] * 30, 'c': [1] * 30, 'd': ['x'] * 30}, 'BBB': {'o': [1] * 30, 'h': [2] * 30, 'l': [0] * 30, 'c': [1.5] * 30, 'd': [PAY] * 30, 'v': [PAY] * 30}, PAY: {}},
                   'names': {'AAA': PAY, 'BBB': PAY}, 'stats': {'h': PAY, 'base': {'n': PAY, 'up': 1, 'avg': 1}, 'p': {'ham': PAY}},
                   'quiz': [{'t': 'AAA', 'o': PAY, 'c': PAY}, 7, {'t': 'BBB', 'd': PAY, 'o': [1] * 30, 'h': [1] * 30, 'l': [1] * 30, 'c': [1] * 30, 'f': [PAY] * 5, 'fo': [1] * 5, 'fh': [1] * 5, 'fl': [1] * 5, 'r': PAY, 'th': 1}]}
            (d / 'data' / 'candles.json').write_text(json.dumps(bad))
            await pg.evaluate("""()=>{const P='<img src=x onerror="window.__xss=1">';localStorage.setItem('ar_qz',JSON.stringify({n:P,ok:P,by:{ham:P,nes:[P,P]},seen:[P,5]}))}""")
            await pg.reload(); await pg.wait_for_timeout(900); await pg.click('[data-tab=candles]'); await pg.wait_for_timeout(500)
            for v in ['oggi', 'guida', 'stat', 'allena']:
                await pg.click(f'[data-cd-view={v}]'); await pg.wait_for_timeout(120)
            check('dati ostili: nessun codice eseguito', not await pg.evaluate("!!window.__xss"))
            check('dati ostili: nessun tag iniettato', await pg.evaluate("document.querySelectorAll('#cdBox img').length") == 0)
            # 4) candles.json assente
            (d / 'data' / 'candles.json').unlink()
            await pg.reload(); await pg.wait_for_timeout(800); await pg.click('[data-tab=candles]'); await pg.wait_for_timeout(500)
            check('senza candles.json messaggio chiaro', 'non disponibili' in (await pg.evaluate("document.getElementById('cdBox').textContent")))
            await pg.click('[data-cd-view=guida]'); check('la guida funziona anche senza dati', await pg.evaluate("document.querySelectorAll('.cdg').length") == 6)
            check('nessun errore JS', not errs)
            if errs: print(errs)
            await b.close()
    finally: web.terminate()
    print('TUTTO OK' if not fails else 'FALLITI: ' + ', '.join(fails)); sys.exit(1 if fails else 0)
asyncio.run(main())
