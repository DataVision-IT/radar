"""Con tutti i dati salvati nel telefono in forma valida l'app deve avviarsi senza errori (protegge da costanti usate prima di essere definite)."""
import asyncio, subprocess, time, shutil, sys
from pathlib import Path
from playwright.async_api import async_playwright
ROOT = Path(__file__).resolve().parent.parent
async def main():
    d = Path('/tmp/site_stato'); shutil.rmtree(d, ignore_errors=True); d.mkdir()
    shutil.copy(ROOT / 'index.html', d / 'index.html'); (d / 'data').mkdir()
    for f in (ROOT / 'tests' / 'fixtures').glob('*.json'): shutil.copy(f, d / 'data' / f.name)
    web = subprocess.Popen(['python3', '-m', 'http.server', '8890', '-d', str(d)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as pw:
            b = await pw.chromium.launch(); pg = await b.new_page(); errs = []
            pg.on('pageerror', lambda e: errs.append(str(e)[:150]))
            await pg.goto('http://localhost:8890/index.html?nointro')
            await pg.evaluate("""()=>{localStorage.setItem('ar_rules',JSON.stringify({cap:2000,pos:2,risk:1,ven:'mi'}));
              localStorage.setItem('ar_stress',JSON.stringify({az:500,bil:500,btp:500,liq:500,sing:0,mult:1.5,dur:3,durB:6}));
              localStorage.setItem('ar_cmp',JSON.stringify({a:'VWCE.MI',b:'SWDA.MI',amt:5000}));localStorage.setItem('ar_ich2',JSON.stringify({r:'1M',sma:true,vol:true}));localStorage.setItem('ar_qz',JSON.stringify({n:5,ok:2,by:{ham:[2,1],nes:[3,1]},seen:['AAPL2026-01-02']}))}""")
            await pg.reload(); await pg.wait_for_timeout(1200)
            await pg.click('[data-tab=candles]'); await pg.wait_for_timeout(500); await pg.click('[data-cd-view=allena]'); await pg.wait_for_timeout(300)
            await b.close()
        print('ERRORI:', errs if errs else 'nessuno'); sys.exit(1 if errs else 0)
    finally: web.terminate()
asyncio.run(main())
