"""Notizie recenti sui titoli seguiti, da Google News (RSS, in italiano): solo titolo, fonte, ora e link. Uso personale.
Il risultato va nell'archivio privato. Qui non si giudica nulla: le etichette e gli avvisi li calcola l'app."""
import html, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

URL = "https://news.google.com/rss/search?q={}&hl=it&gl=IT&ceid=IT:it"
SUFFISSI = r"\b(incorporated|inc|corporation|corp|company|co|limited|ltd|plc|s\.?p\.?a|s\.?a|s\.?e|n\.?v|a\.?g|ab|oyj|a/s|holdings?|group|class [a-c]|common stock|adr|ordinary shares)\b\.?"
COMUNI = {"target", "visa", "gap", "snap", "block", "square", "ford", "shell", "best buy", "southern", "match", "unity", "progressive", "carnival", "hera", "terna", "fine", "oracle", "ball", "arch", "zoom", "generali", "stellantis"} - {"stellantis", "oracle"}
RUMORE = re.compile(r"\b(scont[oi]|offert[ae] (amazon|del giorno|lampo)|coupon|black friday|cyber monday|codice promo|recensione|oroscopo|dove (vedere|comprare)|migliori (smartphone|cuffie|tv|notebook)|unboxing|fantacalcio|cash collect|certificates?|covered warrant|turbo (long|short))\b", re.I)

def clean_name(n):
    """Nome da cercare: senza forma societaria, al massimo tre parole."""
    n = re.sub(r"\(.*?\)|[,;]", " ", str(n or "")); n = re.sub(SUFFISSI, " ", n, flags=re.I); n = re.sub(r"^the\s+", "", n.strip(), flags=re.I)
    return " ".join(re.sub(r"[^\w&.'\- ]", " ", n).split()[:3]).strip(" .&-").removesuffix(" and").strip()

GENERICHE = set("""banca banco monte poste italiane italia telecom general generale american america united first bank energy digital systems international global national advanced micro devices technologies technology
financial pharmaceuticals therapeutics motors electric industries resources services solutions software health healthcare medical capital partners trust royal texas southern northern western eastern pacific atlantic world brands foods water power micron interactive applied materials instruments""".split()) - {"micron"}

def mentions(h, name, ticker=""):
    """Il titolo della notizia nomina la società? Nome intero, una sua parola distintiva, oppure il ticker in maiuscolo."""
    w = lambda k, t: re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", t)
    if w(name.lower(), h.lower()): return True
    parts = name.lower().split()
    if len(parts) > 1 and any(len(k) >= 5 and k not in GENERICHE and w(k, h.lower()) for k in parts): return True
    b = ticker.split(".")[0]; return len(b) >= 3 and bool(w(b, h))

def query(name):
    q = f'"{name}"'
    if len(name) <= 5 or name.lower() in COMUNI: q += " (azioni OR titolo OR borsa OR conti OR azienda)"
    return q + " when:7d"

def fetch(name):
    req = urllib.request.Request(URL.format(urllib.parse.quote(query(name))), headers={"User-Agent": "Mozilla/5.0 (TradingRadar, uso personale)", "Accept-Language": "it"})
    with urllib.request.urlopen(req, timeout=20) as r: return r.read(1_500_000)

CRIPTO = re.compile(r"bitcoin|\bbtc\b|crypto|cripto|ethereum|blockchain|stablecoin|altcoin", re.I)   # non c'entrano con le notizie di borsa (@USA, @FED...)

def parse(raw, name, now=None, keep=6, ticker=""):
    """Titoli che nominano davvero la società, senza doppioni. c48 e c7 = quante notizie in 48 ore e in 7 giorni (None se la fonte ha tagliato l'elenco)."""
    now = now or datetime.now(timezone.utc)
    if b"<!DOCTYPE" in raw[:2000] or b"<!ENTITY" in raw: return None
    root = ET.fromstring(raw); items = root.findall(".//item"); L, seen = [], []
    for it in items:
        src = (it.findtext("source") or "").strip()[:40]; h = html.unescape(it.findtext("title") or "").strip().lstrip("* "); u = (it.findtext("link") or "").strip()
        if src and h.endswith(" - " + src): h = h[:-len(src) - 3].strip()
        try: at = parsedate_to_datetime(it.findtext("pubDate") or "").astimezone(timezone.utc)
        except (TypeError, ValueError): continue
        if not h or not u.startswith("https://") or not mentions(h, name, ticker) or RUMORE.search(h) or ticker.startswith("@") and CRIPTO.search(h + " " + src): continue
        if not timedelta(0) <= now - at + timedelta(minutes=10) <= timedelta(days=7, minutes=10): continue
        w = set(re.findall(r"\w{4,}", h.lower()))
        if any(len(w & s) >= .6 * max(1, min(len(w), len(s))) for s in seen): continue
        seen.append(w); L.append({"h": h[:180], "u": u[:700], "s": src, "at": at.strftime("%Y-%m-%dT%H:%M:%SZ")})
    L.sort(key=lambda a: a["at"], reverse=True); lim = (now - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"n": L[:keep], "c48": sum(1 for a in L if a["at"] >= lim), "c7": len(L) if len(items) < 95 else None}

MERCATO = (("@USA", "Wall Street"), ("@ITA", "Piazza Affari"), ("@FED", "Fed"), ("@BCE", "BCE"))      # notizie di mercato: servono soprattutto agli ETF

FERMO = {"fino": 0.0}      # dopo un rifiuto della fonte si aspetta: insistere ogni minuto allunga il blocco

def update(old, wanted, now=None, fetcher=None, every=1800, cap=25, pause=.6, riposo=1200):
    """wanted = [(ticker, nome)]. Rilegge ogni mezz'ora; un titolo nuovo viene letto subito. Se la fonte non risponde resta l'ultima lettura."""
    now = now or datetime.now(timezone.utc); T = dict((old or {}).get("t") or {}); wanted = list(dict(wanted).items())[:cap]; keep = {t for t, _ in wanted}; done = bad = 0
    if now.timestamp() < FERMO["fino"]: return {"updated": now.isoformat(), "t": {t: v for t, v in T.items() if t in keep}}, 0
    for t, n in wanted:
        cur = T.get(t) or {}
        try: age = (now - datetime.fromisoformat(cur["r"])).total_seconds()
        except (KeyError, TypeError, ValueError): age = 1e9
        nm = clean_name(n)
        if age < every or len(nm) < 2: continue
        try:
            p = parse((fetcher or fetch)(nm), nm, now, ticker=t)
            if p is not None: T[t] = {**p, "r": now.isoformat()}; done += 1
        except Exception as e:
            bad += 1; print(f"[notizie] lettura non riuscita: {type(e).__name__} {getattr(e, 'code', '')}", file=sys.stderr)
            if bad >= 3 or getattr(e, "code", 0) in (403, 429, 503):
                FERMO["fino"] = now.timestamp() + riposo; print(f"[notizie] pausa di {riposo // 60} minuti", file=sys.stderr); break
        time.sleep(pause)
    return {"updated": now.isoformat(), "t": {t: v for t, v in T.items() if t in keep}}, done
