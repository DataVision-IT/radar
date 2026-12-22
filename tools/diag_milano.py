"""Diagnosi: struttura delle schede di Borsa Italiana per azioni ed ETF (solo dati pubblici, stampa nel log)."""
import re, sys, time, urllib.request, os
from datetime import datetime, timezone
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scanner"))
import btp
B = "https://www.borsaitaliana.it/borsa/"
def get(u):
    r = urllib.request.Request(u, headers={"User-Agent": btp.UA, "Accept-Language": "it-IT,it;q=0.9"})
    with urllib.request.urlopen(r, timeout=25) as f: return f.read().decode("utf-8", "replace")
for u, i in ((B+"azioni/scheda/IT0003132476.html?lang=it", "IT0003132476"), (B+"etf/scheda/IE00B4L5Y983.html?lang=it", "IE00B4L5Y983"), (B+"azioni/scheda/US03703U1079-BGEM.html?lang=it", "US03703U1079")):
    try:
        L = btp.lines(get(u)); print("DIAG ==", i, len(L), "ora UTC", datetime.now(timezone.utc).strftime("%H:%M:%S"))
        k = next((n for n, x in enumerate(L) if x.lower().startswith("fase")), 25)
        for n, x in enumerate(L[max(0, k-8):k+45]): print("DIAG %03d|%s" % (n, x[:80]))
    except Exception as e: print("DIAG errore", i, e)
    time.sleep(1.5)
for p in ("azioni/ftse-mib/lista.html?lang=it", "azioni/all-share/lista.html?&page=1&lang=it"):
    try:
        h = get(B+p); m = re.findall(r'scheda/([A-Z]{2}[A-Z0-9]{9}\d)[^"\']*["\'][^>]*>(.{0,120})', h, re.S)
        print("DIAG lista", p, len(h), len({a for a, _ in m}))
        for a, b in m[:6]: print("DIAG L|", a, re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", b))[:80])
    except Exception as e: print("DIAG errore lista", p, e)
    time.sleep(1.5)
