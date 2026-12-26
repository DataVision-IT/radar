"""Anno per anno: rendimento (dividendi inclusi) e prezzo medio di ogni anno solare, per i titoli seguiti o aperti di recente.
Dati privati: vanno solo su Supabase (extras/anni). Una lettura al giorno per titolo, pochi per giro."""
import sys, time
from datetime import datetime, timezone, date, timedelta

FERMO = {"fino": 0.0}
SEMPRE = ["VNGA60.MI"]
MAX_ANNI = 10

def pulisci(rows):
    """Toglie i prezzi impossibili: un giorno solo lontano oltre il 25% da ieri e da domani, che invece sono vicini tra loro."""
    R = [(d, float(c), float(a)) for d, c, a in rows if c and a and c == c and a == a and 0 < float(c) < 1e8 and 0 < float(a) < 1e8]
    R.sort(key=lambda r: r[0]); out = []
    for i, r in enumerate(R):
        if 0 < i < len(R) - 1:
            p, n = R[i - 1][1], R[i + 1][1]
            if abs(n / p - 1) < .12 and abs(r[1] / p - 1) > .25 and abs(r[1] / n - 1) > .25: continue
        out.append(r)
    return out

def calcola(rows, today=None):
    today = today or datetime.now(timezone.utc).date(); R = pulisci(rows)
    if len(R) < 60 or (today - R[-1][0]).days > 15: return {}
    Y = {}
    for d, c, a in R: Y.setdefault(d.year, []).append((d, c, a))
    y = []
    for k in sorted(Y)[-(MAX_ANNI + 1):]:
        g, pr = Y[k], Y.get(k - 1); ultimo = g[-1][0]; intero = k < today.year
        if not pr or pr[-1][0] < date(k - 1, 12, 10) or (intero and ultimo < date(k, 12, 10)): continue
        r = (g[-1][2] / pr[-1][2] - 1) * 100
        if not -99.9 < r < 5000: continue
        y.append([k, round(r, 2), round(sum(x[1] for x in g) / len(g), 4)])
    m = [c for d, c, _ in R if d > today - timedelta(days=365)]
    out = {"y": y, "p": round(R[-1][1], 4), "d": R[-1][0].isoformat()}
    if len(m) >= 200: out["m12"] = round(sum(m) / len(m), 4)
    return out if y or "m12" in out else {}

class Vuoto(RuntimeError):
    """La fonte ha risposto, ma senza prezzi per questo titolo."""

def leggi(t):
    import yfinance as yf
    df = yf.Ticker(t).history(period="max", interval="1d", auto_adjust=False).dropna(subset=["Close"])
    if not len(df): raise Vuoto(t)
    adj = df["Adj Close"] if "Adj Close" in df else df["Close"]
    return calcola([(i.date(), c, a) for i, c, a in zip(df.index, df["Close"], adj)])

def update(old, wanted, now=None, lettore=None, every=86400, cap=8, tieni=90, riposo=1800):
    now = now or datetime.now(timezone.utc); wanted = list(dict.fromkeys(SEMPRE + list(wanted)))[:tieni]
    T = {t: v for t, v in ((old or {}).get("t") or {}).items() if t in set(wanted)}; done = tent = 0; vuoti = []
    if now.timestamp() < FERMO["fino"]: return {"updated": (old or {}).get("updated") or now.isoformat(), "t": T}, 0
    for t in wanted:
        try: age = (now - datetime.fromisoformat(T[t]["r"])).total_seconds()
        except (KeyError, TypeError, ValueError): age = 1e9
        if age < every: continue
        if tent >= cap: break
        tent += 1
        try: T[t] = {**(lettore or leggi)(t), "r": now.isoformat()}; done += 1
        except Vuoto:      # un titolo senza dati non ferma gli altri; tre di fila vuol dire che è la fonte a non rispondere
            vuoti.append(t)
            if len(vuoti) >= 3 and not done: print("[anni] tre risposte vuote: mi fermo", file=sys.stderr); FERMO["fino"] = now.timestamp() + riposo; return {"updated": now.isoformat(), "t": T}, 0
        except Exception as e:
            print(f"[anni] lettura non riuscita: {type(e).__name__}", file=sys.stderr); FERMO["fino"] = now.timestamp() + riposo; break
        if lettore is None: time.sleep(.5)
    if done:
        for t in vuoti: T[t] = {**(T.get(t) or {}), "r": now.isoformat()}      # si riprova domani
        if vuoti: print(f"[anni] {len(vuoti)} titoli senza dati alla fonte", file=sys.stderr)
    return {"updated": now.isoformat(), "t": T}, done
