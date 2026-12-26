#!/usr/bin/env python3
"""Ricava da index.html l'edizione pubblica: Piano, Calcola e Diario, senza segnali, senza dati di borsa e senza connessioni verso l'esterno.

- data-ed="pub" sulla pagina: il codice nasconde Radar e Candele e non scarica nulla.
- Archivio separato: le chiavi ar_* diventano tp_*, così sullo stesso telefono non si mescola con l'edizione personale.
- CSP: connect-src solo questo sito; niente Supabase, Finnhub, loghi o grafici esterni.
- Service worker con una memoria sua.
Uso: python tools/pubblica.py site/prova
"""
import json, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harden

QUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICONE = ["icon.svg", "icon-180.png", "icon-192.png", "icon-512.png", "icon-maskable-512.png", "badge.png"]

def cambia(s, a, b):
    if s.count(a) != 1: raise SystemExit(f"edizione pubblica: atteso una volta, trovato {s.count(a)}: {a[:70]}")
    return s.replace(a, b)

def pagina(h):
    h = cambia(h, '<html lang="it">', '<html lang="it" data-ed="pub">')
    h, n = re.subn(r"(['\"`])ar_(?=[a-zA-Z]|\1)", r"\1tp_", h)
    if n < 40 or re.search(r"['\"`]ar_[a-zA-Z]", h.replace("ar_docs", "")): raise SystemExit("edizione pubblica: chiavi dell'archivio non separate")
    h = re.sub(r'<meta name="claude:search"[^>]*>\n', "", h)
    h = h.replace("Dove guardare, quando agire", "I conti prima di comprare")
    h = harden.harden(h)
    return re.sub(r"connect-src [^;]+; frame-src [^;]+;", "connect-src 'self';", h, count=1).replace("img-src 'self' data: https://cdn.brandfetch.io", "img-src 'self' data:", 1)

def crea(dest):
    os.makedirs(dest, exist_ok=True); leggi = lambda f: open(os.path.join(QUI, f), encoding="utf-8").read()
    scrivi = lambda f, t: open(os.path.join(dest, f), "w", encoding="utf-8").write(t)
    h = pagina(leggi("index.html")); csp = re.search(r'Content-Security-Policy" content="([^"]+)"', h).group(1)
    if "https://" in csp: raise SystemExit("edizione pubblica: la CSP permette ancora un sito esterno")
    scrivi("index.html", h)
    m = json.loads(leggi("manifest.webmanifest")); m.update(id="./", name="TradingRadar · prova", short_name="TradingRadar", description="I conti da fare prima di comprare: costi, tasse, rischio e tempo")
    scrivi("manifest.webmanifest", json.dumps(m, ensure_ascii=False))
    w = leggi("sw.js"); w = cambia(w, '"tradingradar-v3"', '"tp-prova-v1"'); w = cambia(w, 'k.startsWith("tradingradar-v")', 'k.startsWith("tp-prova-v")'); scrivi("sw.js", w)
    for f in ICONE: shutil.copy(os.path.join(QUI, f), dest)
    return h

if __name__ == "__main__":
    if len(sys.argv) != 2: raise SystemExit(__doc__)
    crea(sys.argv[1]); print("edizione pubblica pronta:", sys.argv[1])
