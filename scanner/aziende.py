"""Bilanci e date dei conti da Yahoo, letti ALL'INIZIO dell'analisi. Dopo migliaia di prezzi scaricati la fonte chiude queste pagine (HTTP 401) e
l'app restava senza bilanci e senza date dei conti senza dirlo (scoperto il 26/12/2026: 460 azioni su 483). A freddo risponde quasi sempre."""
import contextlib, io, sys, time
from datetime import datetime, timezone

FRESCO = 20 * 3600      # una lettura vale 20 ore

def _date(cal, chiave, oggi, giorni=45):
    raw = cal.get(chiave)
    for d in (raw if isinstance(raw, (list, tuple)) else [raw]) if raw else []:
        try: d = d if hasattr(d, "year") else datetime.fromisoformat(str(d)[:10]).date()
        except ValueError: continue
        if 0 <= (d - oggi).days <= giorni: return d.isoformat()[:10]
    return None

def pulisci(info, cal, oggi):
    """fund: come prima, servono crescita dei ricavi e margine lordo. cal: vero solo se il calendario è stato letto davvero."""
    out = {}; n = lambda k: float(info[k]) if isinstance(info.get(k), (int, float)) and info[k] == info[k] else None
    rev, gm = n("revenueGrowth"), n("grossMargins")
    if rev is not None and gm is not None: out["fund"] = {"rev": round(rev * 100, 1), "gm": round(gm * 100, 1), "cash": bool((n("totalCash") or 0) > (n("totalDebt") or 0)), "src": "yahoo"}
    nome = str(info.get("longName") or info.get("shortName") or "").strip()
    if nome: out["n"] = nome[:60]
    if isinstance(cal, dict) and cal:
        out["cal"] = True; er, ex = _date(cal, "Earnings Date", oggi), _date(cal, "Ex-Dividend Date", oggi)
        if er: out["er"] = er
        if ex: out["ex"] = ex
    return out

def leggi(t):
    import yfinance as yf
    with contextlib.redirect_stderr(io.StringIO()):
        k = yf.Ticker(t); info = k.info or {}
        if len(info) < 5: raise RuntimeError("risposta vuota")
        return pulisci(info, k.calendar, datetime.now(timezone.utc).date())

def prepara(prev, privati=(), now=None, lettore=None, budget=420, tetto=700):
    """prev = titoli pubblicati l'ultima volta (ordine pubblico). I titoli solo dell'utente vengono dopo e sono segnati a parte (priv), così il file pubblico non li rivela."""
    now = now or datetime.now(timezone.utc); t0 = time.time(); out = {}; fila = 0; letti = 0
    def vecchio(i):
        try: return (now - datetime.fromisoformat(i["cal"])).total_seconds() > FRESCO
        except (KeyError, TypeError, ValueError): return True
    pub = [t for t, i in prev.items() if i.get("s") != "ETF" and vecchio(i)]; tutti = [(t, False) for t in pub] + [(t, True) for t in privati if t not in prev]
    for t, priv in tutti[:tetto]:
        if time.time() - t0 > budget or fila >= 6: break
        try: r = (lettore or leggi)(t); fila = 0; letti += 1
        except Exception: fila += 1; continue
        out[t] = {**r, "priv": priv}
    print(f"[aziende] letti {letti} su {len(tutti)}: bilanci {sum(1 for a in out.values() if a.get('fund'))}, date dei conti {sum(1 for a in out.values() if a.get('cal'))}" + (" · la fonte ha smesso di rispondere" if fila >= 6 else ""), file=sys.stderr)
    return out

def _serie(d, riga):
    if d is None or not hasattr(d, "index") or riga not in d.index: return []
    return [(c, float(v)) for c, v in d.loc[riga].items() if v == v and v is not None]

def da_prospetti(trim, anno, patr):
    """Gli stessi tre numeri dai prospetti (non hanno bisogno della chiave di Yahoo): ultimo trimestre contro un anno prima, o anno su anno se i trimestri non ci sono."""
    r = _serie(trim, "Total Revenue"); rev = None
    if r:
        for d, v in r[1:]:
            if 350 <= (r[0][0] - d).days <= 380 and v > 0: rev = r[0][1] / v - 1; break
    a = _serie(anno, "Total Revenue")
    if rev is None and len(a) > 1 and a[1][1] > 0: rev = a[0][1] / a[1][1] - 1
    g = dict(_serie(trim, "Gross Profit")); q = [(v, g[d]) for d, v in r[:4] if d in g]; gm = None
    if len(q) == 4 and sum(x for x, _ in q) > 0: gm = sum(y for _, y in q) / sum(x for x, _ in q)
    if gm is None and a and a[0][1] > 0:
        ga = dict(_serie(anno, "Gross Profit")); gm = ga[a[0][0]] / a[0][1] if a[0][0] in ga else None
    if rev is None or gm is None or not (-1 <= gm <= 1): return None
    c, d = _serie(patr, "Cash Cash Equivalents And Short Term Investments"), _serie(patr, "Total Debt")
    return {"rev": round(rev * 100, 1), "gm": round(gm * 100, 1), "cash": bool((c[0][1] if c else 0) > (d[0][1] if d else 0)), "src": "yahoo"}

def prospetti(t):
    import yfinance as yf
    with contextlib.redirect_stderr(io.StringIO()):
        k = yf.Ticker(t); return da_prospetti(k.quarterly_income_stmt, k.income_stmt, k.quarterly_balance_sheet)
