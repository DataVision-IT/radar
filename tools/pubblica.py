#!/usr/bin/env python3
"""Ricava da index.html l'edizione pubblica: Piano, Calcola e Diario, senza segnali, senza dati di borsa e senza connessioni verso l'esterno.

- data-ed="pub" sulla pagina: il codice nasconde Radar e Candele e non scarica nulla.
- Archivio separato: le chiavi ar_* diventano tp_*, così sullo stesso telefono non si mescola con l'edizione personale.
- CSP: connect-src solo questo sito; niente Supabase, Finnhub, loghi o grafici esterni.
- Service worker con una memoria sua.
Uso: python tools/pubblica.py site/prova
     python tools/pubblica.py site/demo marchi/esempio     # copia con il marchio di un cliente

Marchio: marchi/NOME/marchio.json (nome, motto, colori, logo) e le icone nella stessa cartella, fatte con tools/icone_marchio.py.
"""
import json, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harden

QUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ICONE = ["icon.svg", "icon-180.png", "icon-192.png", "icon-512.png", "icon-maskable-512.png", "badge.png"]

def cambia(s, a, b):
    if s.count(a) != 1: raise SystemExit(f"edizione pubblica: atteso una volta, trovato {s.count(a)}: {a[:70]}")
    return s.replace(a, b)

def leggi_marchio(cartella):
    m = json.load(open(os.path.join(QUI, cartella, "marchio.json"), encoding="utf-8"))
    if not re.fullmatch(r"[a-z]{2,8}", m["prefisso"]) or m["prefisso"] in ("ar", "tp"): raise SystemExit("marchio: prefisso di 2-8 lettere minuscole, diverso da ar e tp")
    ct = m.get("contatti") or {}
    if set(ct) - {"whatsapp", "telefono", "email", "orari"} or not re.fullmatch(r"(\d{8,15})?", ct.get("whatsapp", "")) or not re.fullmatch(r"(\+?\d{6,15})?", ct.get("telefono", "")) or not re.fullmatch(r"([\w.+-]+@[\w-]+(\.[\w-]+)+)?", ct.get("email", "")) or re.search(r'[<>"&\\]', ct.get("orari", "")): raise SystemExit("marchio: contatti non validi (whatsapp e telefono solo cifre)")
    if re.search(r'[<>"&\\]', m["nome"] + m["motto"] + m["stato"]) or re.search(r"<\s*(script|image|foreignObject|use|a)\b|\bon\w+\s*=|https?:|url\(", m["logo"], re.I): raise SystemExit("marchio: nome o logo con parti non ammesse")
    for a, b in m["colori"].items():
        if not all(re.fullmatch(r"#[0-9a-f]{6}|\d{1,3},\d{1,3},\d{1,3}", x) for x in (a, b)): raise SystemExit(f"marchio: colore non valido {a} {b}")
    return m

def vesti(h, m):
    """Nome, logo, colori e carattere del cliente al posto dei nostri."""
    dati = {k: m[k] for k in ("nome", "motto", "stato", "dimostrativa", "logo")}; dati["contatti"] = m.get("contatti") or {}
    h = cambia(h, "var MK=null;", "var MK=" + json.dumps(dati, ensure_ascii=False).replace("</", "<\\/") + ";")
    h, n = re.subn(r'(<div class="logo">\s*<svg viewBox="0 0 32 32" aria-hidden="true">).*?(</svg>)', lambda x: x.group(1) + m["logo"] + x.group(2), h, count=1, flags=re.S)
    if n != 1: raise SystemExit("marchio: logo in alto non trovato")
    h = cambia(h, '--serif:ui-serif,"Iowan Old Style","Palatino Linotype",Georgia,serif', "--serif:" + m["carattere"])
    h = re.sub(r'<div id="intro" aria-hidden="true">.*?</div>\n</div>\n', '<div id="intro" aria-hidden="true"></div>\n', h, count=1, flags=re.S)
    h = h.replace("TradingRadar", m["nome"])
    unico = re.compile("|".join(re.escape(a) for a in sorted(m["colori"], key=len, reverse=True)))
    return unico.sub(lambda x: m["colori"][x.group(0)], h)

def pagina(h, m=None):
    h = cambia(h, '<html lang="it">', '<html lang="it" data-ed="pub">')
    h, n = re.subn(r"(['\"`])ar_(?=[a-zA-Z]|\1)", r"\1" + (m["prefisso"] if m else "tp") + "_", h)
    if n < 40 or re.search(r"['\"`]ar_[a-zA-Z]", h.replace("ar_docs", "")): raise SystemExit("edizione pubblica: chiavi dell'archivio non separate")
    h = re.sub(r'<meta name="claude:search"[^>]*>\n', "", h)
    h = h.replace("Dove guardare, quando agire", "I conti prima di comprare")
    if m: h = vesti(h, m)
    h = harden.harden(h)
    return re.sub(r"connect-src [^;]+; frame-src [^;]+;", "connect-src 'self';", h, count=1).replace("img-src 'self' data: https://cdn.brandfetch.io", "img-src 'self' data:", 1)

def crea(dest, marchio=None):
    mk = leggi_marchio(marchio) if marchio else None
    os.makedirs(dest, exist_ok=True); leggi = lambda f: open(os.path.join(QUI, f), encoding="utf-8").read()
    scrivi = lambda f, t: open(os.path.join(dest, f), "w", encoding="utf-8").write(t)
    h = pagina(leggi("index.html"), mk); csp = re.search(r'Content-Security-Policy" content="([^"]+)"', h).group(1)
    if "https://" in csp: raise SystemExit("edizione pubblica: la CSP permette ancora un sito esterno")
    scrivi("index.html", h)
    m = json.loads(leggi("manifest.webmanifest")); m.update(id="./", name="TradingRadar · prova", short_name="TradingRadar", description="I conti da fare prima di comprare: costi, tasse, rischio e tempo")
    if mk: m.update(name=mk["nome"], short_name=mk["nome"][:16], description=mk["motto"], background_color=mk["colori"].get("#0b0b0d", "#0b0b0d"), theme_color=mk["colori"].get("#0b0b0d", "#0b0b0d"))
    scrivi("manifest.webmanifest", json.dumps(m, ensure_ascii=False))
    nome = f"{mk['prefisso']}-marchio-v" if mk else "tp-prova-v"
    w = leggi("sw.js"); w = cambia(w, '"tradingradar-v3"', f'"{nome}1"'); w = cambia(w, 'k.startsWith("tradingradar-v")', f'k.startsWith("{nome}")'); scrivi("sw.js", w)
    for f in ICONE: shutil.copy(os.path.join(QUI, marchio or '', f), dest)
    return h

if __name__ == "__main__":
    if len(sys.argv) not in (2, 3): raise SystemExit(__doc__)
    crea(*sys.argv[1:]); print("edizione pubblica pronta:", sys.argv[1])
