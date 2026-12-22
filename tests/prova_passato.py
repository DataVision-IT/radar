"""Legenda: risultati storici degli stati, mostrati solo se i dati sono buoni."""
import sys, os, threading, http.server, functools
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); ok = True
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8916), h); threading.Thread(target=srv.serve_forever, daemon=True).start()
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 390, 'height': 900}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto('http://127.0.0.1:8916/index.html?nointro'); pg.wait_for_timeout(5500); ev = pg.evaluate
    ev("""()=>{const r=(a,b,y)=>({'60':{avg:a,beat:b,yr:y}});window.B={tickers:1319,from:'2022-12-22',states:{rules:{entra:r(.47,52.9,{2023:-.16,2024:1.1,2025:-.27,2026:1.52}),attendi:r(.24,51.2,{2023:-.19,2024:.65,2025:.64,2026:-.15}),neutro:r(.67,50.9,{2023:-.07,2024:.75,2025:1.91,2026:.09}),evita:r(-1.14,48,{2023:-.43,2024:-1.56,2025:-1.98,2026:-.51})}}};$('legPast').innerHTML=legPastHTML(B);$('legCard').open=true;$('legCard').scrollIntoView()}""")
    pg.wait_for_timeout(200); t = ev("$('legPast').textContent"); pg.screenshot(path='/tmp/passato.png')
    chk('+0,47 punti' in t and '−1,14 punti' in t and '0 su 4' in t and '2 su 4' in t, 'tabella dei quattro stati'); chk('non bastano per decidere' in t, 'conclusione prudente')
    chk(ev("legPastHTML(null)+legPastHTML({states:{}})+legPastHTML({states:{rules:{entra:{'60':{avg:'<b>',beat:null}}}}})") == '', 'dati assenti o rovinati: niente tabella')
    chk('servono' not in t, 'senza la prova dei bilanci la seconda tabella non compare')
    ev("()=>{const y={2018:-1.76,2019:.89,2020:-1.49,2021:1.08,2022:.82,2023:2.56,2024:1.41,2025:-.06,2026:2.56},r=(a,b)=>({'60':{avg:a,beat:b,yr:y}});state.btF={tickers:814,from:'2017-12-22',rules:{entra:r(.68,51.9),entra_f:r(.23,50.6),cresce_u:r(1.06,51.2),marg_a:r(.02,48.9),evita:r(-.16,49.6)}};$('legPast').innerHTML=legPastHTML(B)}")
    t = ev("$('legPast').textContent"); pg.locator('#legPast').scroll_into_view_if_needed() if pg.locator('#legPast').is_visible() else None; pg.locator('#legPast').screenshot(path='/tmp/bilanci.png') if pg.locator('#legPast').is_visible() else None
    chk('servono?' in t and '+0,68 punti' in t and '6 su 9' in t and 'già depositati' in t, 'prova dei bilanci in legenda'); chk(ev("legFundHTML({rules:{entra:{'60':{avg:'<b>',beat:1}}}})") == '', 'bilanci rovinati: niente tabella')
    chk(ev("document.documentElement.scrollWidth") <= 390 and not errs, 'nessuno scorrimento, nessun errore'); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
