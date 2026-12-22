"""Diagnosi temporanea: lettura vera di Google News per società note (nessun dato dell'utente)."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scanner"))
import notizie as N
for t, n in (("NVDA", "NVIDIA"), ("ANT", "Anthropic"), ("ENI.MI", "Eni"), ("BMED.MI", "Banca Mediolanum"), ("AMD", "Advanced Micro Devices"), ("LLY", "Eli Lilly and Company"), ("V", "Visa"), ("VRTX", "Vertex Pharmaceuticals")):
    try:
        nm = N.clean_name(n); raw = N.fetch(nm); p = N.parse(raw, nm, ticker=t)
        print("DIAG", t, nm, "byte", len(raw), "voci", raw.count(b"<item>"), "tenute", p and len(p["n"]), "c48", p and p["c48"], "c7", p and p["c7"])
        for a in (p or {}).get("n", [])[:4]: print("DIAG   ", a["at"][5:16], "|", a["s"][:18], "|", a["h"][:95], "|", len(a["u"]))
    except Exception as e: print("DIAG errore", t, type(e).__name__, str(e)[:120])
    time.sleep(1)
