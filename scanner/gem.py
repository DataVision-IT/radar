"""Quotazione di Milano in euro (Euronext Global Equity Market) dalla scheda di Borsa Italiana, per ISIN."""
import re, sys, time, urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import btp

URL = "https://www.borsaitaliana.it/borsa/azioni/scheda/{}-BGEM.html?lang=it"

def fetch(isin):
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}\d", isin or ""): raise ValueError("ISIN non valido")
    req = urllib.request.Request(URL.format(isin), headers={"User-Agent": btp.UA, "Accept-Language": "it-IT,it;q=0.9"})
    with urllib.request.urlopen(req, timeout=25) as r:
        page = r.read().decode("utf-8", "replace")
    if isin not in page: raise RuntimeError("pagina senza l'ISIN")
    return page

def parse(page, isin):
    """Legge la scheda: prezzo in euro, variazione, ora dell'ultimo contratto. None se qualcosa non torna (mai un numero inventato)."""
    L = btp.lines(page)
    if btp.after(L, "Codice Isin") != isin: return None
    try: i = L.index("Fase:")
    except ValueError: return None
    if i < 2: return None
    p, chg = btp.num(L[i - 2]), btp.num(L[i - 1]) if L[i - 1].endswith("%") else None
    if p is None or not (0 < p < 1e6) or chg is None or not (-99 < chg < 1000): return None
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{2})\s+(\d{2})\.(\d{2})\.(\d{2})", btp.after(L, "Ultimo Contratto:") or "")
    if not m: return None
    try:
        d, mo, y, h, mi, s = (int(x) for x in m.groups())
        at = datetime(2000 + y, mo, d, h, mi, s, tzinfo=ZoneInfo("Europe/Rome")).astimezone(timezone.utc)
    except ValueError: return None
    return {"p": p, "pc": round(p / (1 + chg / 100), 4), "chg": chg, "at": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "ccy": "EUR", "src": "gem"}


def quote(isin, fetcher=fetch):
    """Quotazione di Milano per un ISIN, oppure None (titolo non quotato lì, pagina cambiata, rete assente)."""
    try: return parse(fetcher(isin), isin)
    except Exception as e:
        print(f"[gem] {isin}: {e}", file=sys.stderr); return None


if __name__ == "__main__":
    isin = sys.argv[1] if len(sys.argv) > 1 else "US03703U1079"
    print(quote(isin))
