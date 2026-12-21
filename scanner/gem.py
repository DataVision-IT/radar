"""Quotazione di Milano in euro (Euronext Global Equity Market) dalla scheda di Borsa Italiana, per ISIN."""
import re, sys, time, urllib.request
import btp

URL = "https://www.borsaitaliana.it/borsa/azioni/scheda/{}-BGEM.html?lang=it"

def fetch(isin):
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}\d", isin or ""): raise ValueError("ISIN non valido")
    req = urllib.request.Request(URL.format(isin), headers={"User-Agent": btp.UA, "Accept-Language": "it-IT,it;q=0.9"})
    with urllib.request.urlopen(req, timeout=25) as r:
        page = r.read().decode("utf-8", "replace")
    if isin not in page: raise RuntimeError("pagina senza l'ISIN")
    return page

if __name__ == "__main__":
    # prova diagnostica: stampa le righe di testo della pagina, per scrivere il lettore sulle etichette vere
    isin = sys.argv[1] if len(sys.argv) > 1 else "US03703U1079"
    L = btp.lines(fetch(isin))
    print(f"righe: {len(L)}")
    for i, x in enumerate(L[:400]): print(f"{i:03d}|{x[:90]}")
