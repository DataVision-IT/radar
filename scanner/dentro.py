"""Cosa c'è dentro un ETF e com'è andata nei momenti peggiori: primi dieci titoli, settori, azioni/obbligazioni, calo più forte, chi l'ha tenuto cinque anni.
Dati privati: vanno solo su Supabase (extras/dentro). La composizione cambia piano: ogni ETF si rilegge ogni due settimane, pochi per giro."""
import re, sys, time
from datetime import datetime, timezone, timedelta
import anni

FERMO = {"fino": 0.0}
SETTORI = {"technology": "Tecnologia", "financial_services": "Banche e finanza", "healthcare": "Salute", "consumer_cyclical": "Consumi non essenziali", "consumer_defensive": "Consumi di base", "industrials": "Industria",
           "communication_services": "Media e telefonia", "energy": "Energia", "utilities": "Luce, gas e acqua", "basic_materials": "Materie prime", "realestate": "Immobili"}
CODA = re.compile(r"(,? (inc|corp|corporation|co|ltd|limited|plc|sa|se|nv|ag|spa|s\.p\.a|company|holdings?|group|class [a-c]|ordinary shares.*|registered shares.*|shs.*|adr)\.?)+$", re.I)

def nome(n):
    n = re.sub(r"[<>\"]", "", re.sub(r"\s+", " ", str(n or ""))).strip(); k = CODA.sub("", n).strip(" ,.-&") or n
    return k if len(k) <= 34 else k[:34].rsplit(" ", 1)[0]

def pct(v):
    try: v = float(v) * 100
    except (TypeError, ValueError): return None
    return round(v, 2) if 0 < v <= 100.5 else None

def composizione(tit, sett, cl):
    h = [[str(s)[:14], nome(n), p] for s, n, p in ((s, n, pct(w)) for s, n, w in tit or []) if p][:10]
    if sum(x[2] for x in h) > 100.5: h = []
    h.sort(key=lambda x: -x[2]); out = {"h": h} if h else {}
    s = sorted([[SETTORI[k], pct(v)] for k, v in (sett or {}).items() if k in SETTORI and pct(v)], key=lambda x: -x[1])
    if s and 90 <= sum(x[1] for x in s) <= 101: out["s"] = s
    c = cl or {}; az, ob, liq = (pct(c.get(k)) or 0 for k in ("stockPosition", "bondPosition", "cashPosition"))
    if 50 <= az + ob + liq <= 101.5: out["a"] = [az, ob, liq]
    return out

def storia(rows, today=None):
    """Calo più forte dal massimo precedente, con dividendi; e chi l'ha tenuto cinque anni, per ogni giorno d'ingresso possibile."""
    today = today or datetime.now(timezone.utc).date(); R = [(d, a) for d, _, a in anni.pulisci(rows)]
    if len(R) < 250 or (today - R[-1][0]).days > 15: return {}
    best, top, td = (0, None, None, 0), R[0][1], R[0][0]
    for d, a in R:
        if a >= top: top, td = a, d
        elif a / top - 1 < best[0]: best = (a / top - 1, td, d, top)
    out = {"da": R[0][0].isoformat()}
    if best[1]:
        rec = next((d for d, a in R if d > best[2] and a >= best[3]), None)
        out["g"] = [round(best[0] * 100, 1), best[1].isoformat(), best[2].isoformat(), rec.isoformat() if rec else None]
    fine = R[-1][0]; j = 0; W = []
    for i, (d, a) in enumerate(R):
        try: t = d.replace(year=d.year + 5)
        except ValueError: t = d.replace(year=d.year + 5, day=28)
        if t > fine: break
        while R[j][0] < t: j += 1
        W.append(((R[j][1] / a) ** .2 - 1) * 100)
    if len(W) >= 500:
        S = sorted(W); out["c"] = [round(sum(w > 0 for w in W) / len(W) * 100, 1), round(S[0], 1), round(S[len(S) // 2], 1), round(S[-1], 1)]
    return out

def leggi(t):
    import yfinance as yf
    k = yf.Ticker(t); df = k.history(period="max", interval="1d", auto_adjust=False).dropna(subset=["Close"])
    if not len(df): raise anni.Vuoto(t)
    adj = df["Adj Close"] if "Adj Close" in df else df["Close"]; out = storia([(i.date(), c, a) for i, c, a in zip(df.index, df["Close"], adj)])
    try:
        f = k.funds_data; h = f.top_holdings
        out.update(composizione([(i, r.iloc[0], r.iloc[1]) for i, r in h.iterrows()] if h is not None else [], f.sector_weightings, f.asset_classes))
    except Exception as e: print(f"[dentro] composizione non letta: {type(e).__name__}", file=sys.stderr)
    return out

def update(old, wanted, now=None, lettore=None, every=14 * 86400, cap=8, riposo=1800, tieni=260):
    now = now or datetime.now(timezone.utc); T = dict((old or {}).get("t") or {}); wanted = list(dict.fromkeys(wanted)); done = tent = vuoti = 0
    if now.timestamp() < FERMO["fino"]: return {"updated": (old or {}).get("updated"), "t": T}, 0
    if len(T) < 40: cap *= 3
    for t in wanted:
        try: age = (now - datetime.fromisoformat(T[t]["r"])).total_seconds()
        except (KeyError, TypeError, ValueError): age = 1e9
        if age < (every if t in T and ("h" in T[t] or "a" in T[t]) else 86400): continue      # senza composizione si riprova domani
        if tent >= cap: break
        tent += 1
        try: n = (lettore or leggi)(t)
        except anni.Vuoto:
            vuoti += 1; T[t] = {**(T.get(t) or {}), "r": now.isoformat()}
            if vuoti >= 3 and not done: FERMO["fino"] = now.timestamp() + riposo; return {"updated": (old or {}).get("updated"), "t": dict((old or {}).get("t") or {})}, 0
            continue
        except Exception as e: print(f"[dentro] lettura non riuscita: {type(e).__name__}", file=sys.stderr); FERMO["fino"] = now.timestamp() + riposo; break
        v = T.get(t) or {}   # se stavolta manca la composizione, resta quella di prima con la sua data
        if "h" not in n and "a" not in n: n = {**{k: v[k] for k in ("h", "s", "a", "q") if k in v}, **n}
        else: n["q"] = now.date().isoformat()
        T[t] = {**n, "r": now.isoformat()}; done += 1
        if lettore is None: time.sleep(.5)
    if len(T) > tieni:
        W = set(wanted); T = {t: v for t, v in T.items() if t in W}
    return {"updated": now.isoformat(), "t": T}, done
