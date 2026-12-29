#!/usr/bin/env python3
"""Prove di sicurezza automatiche di TradingRadar (girano ad ogni modifica, vedi .github/workflows/sicurezza.yml).

1. Sito indurito: costruisce il sito come il workflow di pubblicazione e controlla la CSP (impronte degli script, niente script
   esterni, niente 'unsafe-inline' per gli script, connessioni solo al sito e a Supabase), l'anti-iframe e l'assenza di segreti.
2. Dati ostili: riempie OGNI campo dei dati (testi e numeri) e lo stato locale con codice malevolo, apre tutte le schede e controlla
   che nella pagina non compaia nessun elemento o attributo eseguibile e che nulla venga eseguito. La prova gira SENZA la CSP,
   quindi verifica il primo livello di difesa (l'escape), non solo il secondo.
3. Indirizzi: un link d'invito non può puntare l'app verso un server diverso da Supabase.
4. Segreti: nessuna chiave o token nel repository.
Uso: python tests/prova_sicurezza.py        (serve: pip install playwright && playwright install chromium)
"""
import asyncio, base64, json, os, re, shutil, subprocess, sys, tempfile, time, urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
FAIL = []
def check(ok, msg):
    print(("  ok   " if ok else "  FAIL ") + msg)
    if not ok: FAIL.append(msg)

# ---------- 1. sito indurito ----------
def prova_csp():
    print("1. Sito indurito (CSP, anti-iframe)")
    sys.path.insert(0, str(ROOT / "tools"))
    import harden
    src = (ROOT / "index.html").read_text(encoding="utf-8")
    out = harden.harden(src)
    csp = re.search(r'Content-Security-Policy" content="([^"]+)"', out).group(1)
    d = dict(x.strip().split(" ", 1) if " " in x.strip() else (x.strip(), "") for x in csp.split(";") if x.strip())
    check(d.get("default-src") == "'none'", "default-src 'none'")
    check("'unsafe-inline'" not in d["script-src"] and "'unsafe-eval'" not in d["script-src"] and "*" not in d["script-src"], "script-src senza unsafe-inline/unsafe-eval/jolly")
    check(not re.search(r"<script[^>]*\bsrc=", out), "nessuno script esterno")
    check(set(d["connect-src"].split()) == {"'self'", "https://*.supabase.co", "https://finnhub.io", "wss://ws.finnhub.io"}, "connessioni solo a questo sito, Supabase e Finnhub (diretta facoltativa)")
    check(set(d.get("img-src","").split()) == {"'self'", "data:", "https://cdn.brandfetch.io"}, "img-src solo questo sito, data: e Brandfetch (loghi facoltativi)")
    check(d.get("frame-src") == "https://s.tradingview.com", "frame-src solo TradingView (grafico dal vivo)")
    check(d.get("object-src") == "'none'" and d.get("base-uri") == "'none'" and d.get("form-action") == "'none'", "object-src, base-uri, form-action chiusi")
    check("upgrade-insecure-requests" in d, "upgrade-insecure-requests")
    check("self!==top" in out, "anti-iframe presente")
    inline = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", out, re.S)
    hashes = set(re.findall(r"'sha256-([^']+)'", d["script-src"]))
    ok = all(base64.b64encode(__import__("hashlib").sha256(s.encode()).digest()).decode() in hashes for s in inline)
    check(ok and len(inline) >= 2, f"ogni script in pagina ({len(inline)}) ha la sua impronta")
    check(not re.search(r'\son[a-z]+\s*=\s*["\']', src, re.I), "nessun gestore on...= scritto a mano nella pagina (la CSP li bloccherebbe)")

# ---------- 2. dati ostili ----------
PAY = '<img src=x onerror="window.__pwn=1"><svg onload="window.__pwn=2">"\'></script><script>window.__pwn=3</script>'
def mut(o, mode):
    if isinstance(o, dict): return {k: mut(v, mode) for k, v in o.items()}
    if isinstance(o, list): return [mut(v, mode) for v in o]
    if isinstance(o, str): return PAY + o[:6] if mode in ("s", "sn") else o
    if isinstance(o, (int, float)) and not isinstance(o, bool): return PAY if mode in ("n", "sn") else o
    return o

async def prova_dati(mode, port):
    from playwright.async_api import async_playwright
    d = Path(tempfile.mkdtemp()); (d / "data").mkdir()
    shutil.copy(ROOT / "index.html", d / "index.html")
    for f in ("market", "signals"):
        json.dump(mut(json.load(open(FIX / f"{f}.json")), mode), open(d / "data" / f"{f}.json", "w"))
    json.dump({"events": [{"d": "2026-12-17", "t": PAY, "k": PAY}]}, open(d / "data" / "events.json", "w"))
    json.dump({"items": {"IT0005716839": {"p": 99.2, "d": "2026-12-16", "y": PAY, "chg": PAY, "h": PAY, "md": PAY, "acc": PAY, "yn": PAY}}}, open(d / "data" / "btp.json", "w"))
    web = subprocess.Popen([sys.executable, "-m", "http.server", str(port), "-d", str(d)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(); pg = await (await b.new_context(viewport={"width": 390, "height": 844})).new_page()
            dialogs, errs = [], []
            pg.on("dialog", lambda x: (dialogs.append(x.message), asyncio.ensure_future(x.dismiss()))); pg.on("pageerror", lambda e: errs.append(str(e)[:100]))
            await pg.goto(f"http://localhost:{port}/index.html?nointro"); await pg.wait_for_timeout(800)
            await pg.evaluate("""(P)=>{const j={id:P,t:P,shares:P,entry:P,stop:P,target:P,note:P,status:'open',ctx:{setup:P,regime:P,rs:P},openedAt:P,cool:P};
              localStorage.setItem('ar_journal',JSON.stringify([j,{...j,id:'z',status:'closed',exit:P,closedAt:P}]));
              localStorage.setItem('ar_watch',JSON.stringify([{t:P,note:P,target:P,dir:P,addedAt:P}]));
              localStorage.setItem('ar_paper',JSON.stringify([{t:P,n:P,amt:P,p0:P,d:P}]));
              localStorage.setItem('ar_plan',JSON.stringify({btp:[{name:P,isin:P,amt:P,price:P,rate:P,end:P,d:P}],checks:[P],cap:P}));
              localStorage.setItem('ar_stress',JSON.stringify({az:P,bil:P,btp:P,liq:P,sing:P,mult:P,dur:P,durB:P}));localStorage.setItem('ar_rules',JSON.stringify({cap:P,pos:P,risk:P,ven:P}));localStorage.setItem('ar_cmp',JSON.stringify({a:P,b:P,amt:P}));localStorage.setItem('ar_ich',JSON.stringify({r:P,sma:P,vol:P}));localStorage.setItem('ar_qz',JSON.stringify({n:P,ok:P,by:{ham:P,nes:[P,P]},seen:[P]}))}""", PAY)
            await pg.reload(); await pg.wait_for_timeout(1000)
            probe = """()=>[...document.querySelectorAll('*')].filter(e=>[...e.attributes].some(a=>/^on/i.test(a.name))||(e.tagName==='SCRIPT'&&/__pwn/.test(e.textContent))||(e.tagName==='IMG'&&e.getAttribute('src')==='x')).length"""
            bad = 0
            for tab in ("radar", "plan", "calc", "diary", "radar"):
                await pg.click(f"[data-tab={tab}]"); await pg.wait_for_timeout(250); bad += await pg.evaluate(probe)
            for v in ("oggi", "merc", "tit"):      # le tre pagine del Radar
                await pg.click(f"[data-rv={v}]"); await pg.wait_for_timeout(200); bad += await pg.evaluate(probe)
            opened = 0
            n = await pg.locator("[data-t]").count()
            for i in range(min(n, 30)):
                try:
                    await pg.click("[data-tab=radar]"); q = pg.locator("[data-t]").nth(i); await pg.evaluate("v=>radView(v)", "oggi" if await q.evaluate("e=>!!e.closest('#rv-oggi')") else "tit"); await q.click(timeout=1500); await pg.wait_for_timeout(200)
                    opened += await pg.evaluate("document.getElementById('sheet').classList.contains('on')?1:0"); bad += await pg.evaluate(probe); await pg.evaluate("closeSheet()")
                except Exception: pass
            try:
                await pg.click("#cfgBtn"); await pg.wait_for_timeout(200); bad += await pg.evaluate(probe); await pg.evaluate("closeSheet()")
            except Exception: pass
            pwn = await pg.evaluate("window.__pwn||0")
            await b.close()
        check(opened >= 10, f"[{mode}] schede titolo aperte nella prova: {opened}")
        check(bad == 0 and pwn == 0 and not dialogs, f"[{mode}] nessun elemento eseguibile iniettato (trovati {bad}), nulla eseguito (pwn={pwn}), nessun dialog {dialogs[:1]}")
    finally:
        web.terminate(); shutil.rmtree(d, ignore_errors=True)

# ---------- 3. indirizzi ----------
async def prova_url():
    from playwright.async_api import async_playwright
    d = Path(tempfile.mkdtemp()); shutil.copy(ROOT / "index.html", d / "index.html")
    web = subprocess.Popen([sys.executable, "-m", "http.server", "8841", "-d", str(d)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1)
    try:
        async with async_playwright() as p:
            b = await p.chromium.launch(); pg = await b.new_page()
            await pg.goto("http://localhost:8841/index.html?nointro"); await pg.wait_for_timeout(500)
            res = await pg.evaluate("""()=>({ok:['https://abcdefgh.supabase.co','https://abcdefgh.supabase.co/','http://localhost:8787'].map(okUrl),
              no:['https://evil.example','https://abcdefgh.supabase.co.evil.com','https://evil.com/?x=.supabase.co','javascript:alert(1)','http://abcdefgh.supabase.co','https://a.b.supabase.co','https://supabase.co','https://-x.supabase.co'].map(okUrl)})""")
            await b.close()
        check(all(res["ok"]) and not any(res["no"]), f"indirizzi: accettati {res['ok']}, rifiutati (devono essere tutti false) {res['no']}")
    finally:
        web.terminate(); shutil.rmtree(d, ignore_errors=True)

# ---------- 4. segreti ----------
def prova_segreti():
    print("4. Segreti nel repository")
    pats = [r"sb_secret_[A-Za-z0-9_-]{10,}", r"service_role", r"eyJ[A-Za-z0-9_-]{30,}\.[A-Za-z0-9_-]{10,}", r"\b\d{8,10}:AA[A-Za-z0-9_-]{30,}", r"ghp_[A-Za-z0-9]{30,}", r"github_pat_[A-Za-z0-9_]{30,}", r"AKIA[0-9A-Z]{16}", r"-----BEGIN [A-Z ]*PRIVATE KEY-----"]
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    hits = []
    for f in files:
        if f.startswith("tests/") or f.endswith((".png", ".jpg", ".ico")) or f in ("SECURITY.md", "GUIDA.md", "README.md"): continue
        try: t = (ROOT / f).read_text(encoding="utf-8", errors="ignore")
        except Exception: continue
        for pat in pats:
            if re.search(pat, t): hits.append((f, pat))
    check(not hits, f"nessuna chiave, token o JWT nei file ({len(files)} controllati) {hits[:3]}")

if __name__ == "__main__":
    prova_csp()
    print("2. Dati ostili in ogni campo (senza CSP)")
    for i, m in enumerate(("s", "n", "sn")): asyncio.run(prova_dati(m, 8830 + i))
    print("3. Indirizzi del cloud")
    asyncio.run(prova_url())
    prova_segreti()
    print("\nRISULTATO:", "TUTTO OK" if not FAIL else f"{len(FAIL)} PROBLEMI")
    sys.exit(1 if FAIL else 0)
