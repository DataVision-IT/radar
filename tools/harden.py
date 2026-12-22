#!/usr/bin/env python3
"""Indurisce index.html per la pubblicazione su GitHub Pages.

GitHub Pages non permette di impostare intestazioni HTTP, quindi la protezione va nella pagina stessa:
- Content-Security-Policy (meta): solo gli script con l'impronta (hash) esatta di quelli in pagina possono girare,
  quindi un'iniezione di codice non viene eseguita; le connessioni sono limitate a questo sito, a Supabase e a Finnhub (prezzi in diretta, solo se l'utente li attiva).
- Referrer-Policy: nessun referrer inviato.
- Anti-incorniciamento: se la pagina viene aperta dentro un iframe di un altro sito, si svuota (anti clickjacking).
Uso: python tools/harden.py site/index.html [--connect https://altro.dominio]
"""
import base64, hashlib, re, sys

def sha(txt): return "'sha256-" + base64.b64encode(hashlib.sha256(txt.encode("utf-8")).digest()).decode() + "'"

def harden(html, extra=()):
    guard = "if(self!==top){document.documentElement.innerHTML=''}"
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
    if not scripts: raise SystemExit("nessuno script inline trovato: niente da proteggere")
    if re.search(r"<script[^>]*\bsrc=", html): raise SystemExit("trovato uno script esterno: non previsto, controlla il file")
    hashes = " ".join(sorted({sha(s) for s in scripts} | {sha(guard)}))
    connect = " ".join(["'self'", "https://*.supabase.co", "https://finnhub.io", "wss://ws.finnhub.io", *extra])
    csp = ("default-src 'none'; script-src " + hashes + "; style-src 'unsafe-inline'; img-src 'self' data: https://cdn.brandfetch.io; connect-src " + connect +
           "; frame-src https://s.tradingview.com; manifest-src 'self'; worker-src 'self'; base-uri 'none'; form-action 'none'; object-src 'none'; upgrade-insecure-requests")
    head = (f'<meta http-equiv="Content-Security-Policy" content="{csp}">\n<meta name="referrer" content="no-referrer">\n'
            f"<script>{guard}</script>\n")
    m = re.search(r"<head[^>]*>", html)
    if not m: raise SystemExit("manca <head>")
    return html[:m.end()] + "\n" + head + html[m.end():]

if __name__ == "__main__":
    args = sys.argv[1:]
    if not args: raise SystemExit(__doc__)
    path, extra = args[0], [args[i + 1] for i, a in enumerate(args) if a == "--connect"]
    out = harden(open(path, encoding="utf-8").read(), extra)
    open(path, "w", encoding="utf-8").write(out)
    print(f"indurito: {path} ({len(re.findall('sha256-', out))} impronte)")
