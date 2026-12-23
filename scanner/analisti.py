"""Obiettivi e giudizi degli analisti e data dei prossimi conti (Yahoo Finance) per i soli titoli seguiti o aperti di recente.
Dati privati: vanno solo su Supabase (extras/analisti). Pochi titoli per giro, una lettura al giorno per titolo."""
import sys, time
from datetime import datetime, timezone, date

FERMO = {"fino": 0.0}

def _num(v, lo=0.0, hi=1e7):
    try: v = float(v)
    except (TypeError, ValueError): return None
    return round(v, 4) if lo < v < hi else None

def pulisci(tg, rac, cal, n_op=None, today=None):
    """Mette insieme le tre risposte, scartando quello che non torna (minimo sopra il medio, date passate, meno di 3 analisti)."""
    today = today or datetime.now(timezone.utc).date(); out = {}
    tg = tg if isinstance(tg, dict) else {}; m, lo, hi, md = (_num(tg.get(k)) for k in ("mean", "low", "high", "median"))
    n = int(n_op) if _num(n_op) else 0
    r = rac[0] if isinstance(rac, list) and rac and isinstance(rac[0], dict) else {}
    g = lambda *k: sum(int(_num(r.get(x), -1, 1000) or 0) for x in k); b, h, s = g("strongBuy", "buy"), g("hold"), g("sell", "strongSell")
    if m and lo and hi and lo <= m <= hi and max(n, b + h + s) >= 3: out.update(m=m, lo=lo, hi=hi, n=n or b + h + s, **({"md": md} if md and lo <= md <= hi else {}))
    if b + h + s >= 3: out.update(b=b, h=h, s=s)
    cal = cal if isinstance(cal, dict) else {}; D = cal.get("Earnings Date") or []
    for d in D if isinstance(D, (list, tuple)) else [D]:
        try: d = d if type(d) is date else datetime.fromisoformat(str(d)[:10]).date()
        except ValueError: continue
        if 0 <= (d - today).days <= 200: out["er"] = d.isoformat(); out["st"] = bool(cal.get("Is Earnings Date Estimate")); break
    return out

def leggi(t):
    import yfinance as yf
    k = yf.Ticker(t); info = k.info or {}
    if not info.get("symbol") and not info.get("regularMarketPrice"): raise RuntimeError("risposta vuota")
    df = k.recommendations_summary
    rac = df[df["period"] == "0m"].to_dict("records") if df is not None and len(df) and "period" in df else []
    return pulisci({"mean": info.get("targetMeanPrice"), "low": info.get("targetLowPrice"), "high": info.get("targetHighPrice"), "median": info.get("targetMedianPrice")}, rac, k.calendar, info.get("numberOfAnalystOpinions"))

def update(old, wanted, now=None, lettore=None, every=86400, cap=3, tieni=60, riposo=1800):
    now = now or datetime.now(timezone.utc); wanted = list(dict.fromkeys(wanted))[:tieni]; T = {t: v for t, v in ((old or {}).get("t") or {}).items() if t in set(wanted)}; done = tent = 0
    if now.timestamp() < FERMO["fino"]: return {"updated": now.isoformat(), "t": T}, 0
    for t in wanted:
        try: age = (now - datetime.fromisoformat(T[t]["r"])).total_seconds()
        except (KeyError, TypeError, ValueError): age = 1e9
        if age < every: continue
        if tent >= cap: break
        tent += 1
        try: T[t] = {**(lettore or leggi)(t), "r": now.isoformat()}; done += 1
        except Exception as e:
            print(f"[analisti] lettura non riuscita: {type(e).__name__}", file=sys.stderr)
            if T.get(t): T[t]["r2"] = now.isoformat()
            FERMO["fino"] = now.timestamp() + riposo; break
        if lettore is None: time.sleep(.5)
    return {"updated": now.isoformat(), "t": T}, done
