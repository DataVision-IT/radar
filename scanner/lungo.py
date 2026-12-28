"""Lo storico completo di un titolo per il grafico: ultimi 5 anni (una chiusura a settimana) e tutta la vita in borsa (al massimo 520 punti a distanza regolare).
Dati privati: un documento per titolo su Supabase (extras/lungo-SIGLA), che l'app chiede solo quando apri la scheda. Indice delle date in extras/lungo-_idx.
Le raccolte ammesse sono fissate in supabase/setup.sql: una nuova verrebbe rifiutata."""
import math, sys, time
from datetime import date, datetime, timedelta, timezone
import anni

FERMO = {"fino": 0.0}
PUNTI = 520
TUTTI_DAL = datetime(2026, 12, 30, tzinfo=timezone.utc)      # prima solo i titoli aperti o seguiti: le versioni vecchie dell'app scaricavano tutto insieme

def cifre(v): return float(f"{v:.5g}")

def impacca(R):
    return {"d0": R[0][0].isoformat(), "g": [(b[0] - a[0]).days for a, b in zip(R, R[1:])], "c": [cifre(p) for _, p in R]}

def settimane(R):
    W = {}
    for d, p in R: W[d.isocalendar()[:2]] = (d, p)      # l'ultima chiusura di ogni settimana
    return [W[k] for k in sorted(W)]

def dirada(R, n=PUNTI):
    """Un punto ogni k, contando dalla fine; il massimo e il minimo assoluti restano sempre."""
    if len(R) <= n: return R
    k = math.ceil(len(R) / (n - 1)); hi = max(range(len(R)), key=lambda i: R[i][1]); lo = min(range(len(R)), key=lambda i: R[i][1]); out = []
    for e in range(len(R) - 1, -1, -k):
        g = range(max(0, e - k + 1), e + 1); out.append(R[hi if hi in g else lo if lo in g else e])
    out.reverse()
    return out if out[0][0] == R[0][0] else [R[0]] + out

def calcola(rows, today=None):
    today = today or datetime.now(timezone.utc).date(); R = [(d, a) for d, _, a in anni.pulisci(rows)]
    if len(R) < 60 or (today - R[-1][0]).days > 15: return {}
    W = settimane(R); out = {"a": impacca(dirada(W))}
    inizio = today - timedelta(days=5 * 365 + 2)
    if W[0][0] < inizio - timedelta(days=60): out["w"] = impacca([x for x in W if x[0] >= inizio])
    return out

def leggi(t):
    import yfinance as yf
    df = yf.Ticker(t).history(period="max", interval="1d", auto_adjust=False).dropna(subset=["Close"])
    if not len(df): raise anni.Vuoto(t)
    adj = df["Adj Close"] if "Adj Close" in df else df["Close"]
    return calcola([(i.date(), c, a) for i, c, a in zip(df.index, df["Close"], adj)])

def update(idx, miei, altri, scrivi, now=None, lettore=None, cap=8, every=6 * 86400, riposo=1800):
    """Legge prima i titoli aperti di recente, poi quelli seguiti, poi gli altri del Radar. scrivi(t, dati) deve dire se il documento è stato salvato."""
    now = now or datetime.now(timezone.utc); T = dict((idx or {}).get("t") or {}); done = tent = vuoti = 0
    if now.timestamp() < FERMO["fino"]: return {"t": T}, 0
    for t in dict.fromkeys(list(miei) + (list(altri) if now >= TUTTI_DAL else [])):
        try: age = (now - datetime.fromisoformat(T[t])).total_seconds()
        except (KeyError, TypeError, ValueError): age = 1e9
        if age < every: continue
        if tent >= cap: break
        tent += 1
        try: r = (lettore or leggi)(t)
        except anni.Vuoto:
            vuoti += 1
            if vuoti >= 3: FERMO["fino"] = now.timestamp() + riposo; break
            continue
        except Exception as e: print(f"[lungo] lettura non riuscita: {type(e).__name__}", file=sys.stderr); FERMO["fino"] = now.timestamp() + riposo; break
        if scrivi(t, {**r, "q": now.date().isoformat()}): T[t] = now.isoformat(); done += 1
        else: FERMO["fino"] = now.timestamp() + riposo; break      # archivio che rifiuta: inutile rileggere tutto a ogni giro
        if lettore is None: time.sleep(.4)
    return {"t": T}, done
