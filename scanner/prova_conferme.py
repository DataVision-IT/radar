"""Contano le conferme indipendenti? Esame su sedici anni di prezzi e documenti SEC, usando in ogni giorno solo ciò che era già depositato.

Le sei conferme sono state scelte il 31/12/2026 PRIMA di vedere i risultati, una per tipo di informazione, tutte spiegabili in una riga:
  forza    salita dell'ultimo anno (senza l'ultimo mese) in rapporto a quanto balla: terzo migliore del giorno
  cassa    cassa libera rispetto al valore in Borsa: metà migliore
  utili    in utile e utile in crescita rispetto a un anno prima
  conti    dopo gli ultimi conti (8-K punto 2.02) in tre sedute è andata meglio della Borsa
  solida   cassa prodotta dalle attività rispetto a quanto possiede: metà migliore
  azioni   nell'ultimo anno non ha emesso più del 2% di azioni nuove
Limiti: società americane quotate ancora oggi (mancano le fallite), niente costi e tasse. Nei registri solo numeri."""
import bisect, os, random, sys, time
from datetime import date, timedelta
import scan, secfund as S, prova_bilanci as P

N, STEP, TEMPO = 900, 5, 3600
CONF = ("forza", "cassa", "utili", "conti", "solida", "azioni")
PERIODI = (("11-15", "2011-01", "2016"), ("16-20", "2016", "2021"), ("21-26", "2021", "2028"))

def date_conti(sec, cik):
    """Giorni in cui la società ha comunicato i conti (8-K, punto 2.02)."""
    d = sec._get("https://data.sec.gov/submissions/CIK%010d.json" % cik); f = d.get("filings") or {}; B = [f.get("recent") or {}]
    for x in (f.get("files") or [])[:4]:
        if str(x.get("filingTo") or "9") >= "2010": B.append(sec._get("https://data.sec.gov/submissions/" + x["name"]))
    return sorted({b["filingDate"][i] for b in B for i, m in enumerate(b.get("form") or []) if m == "8-K" and "2.02" in str((b.get("items") or [""] * 9999)[i])})

def azioni_a(az, sp):
    """Numero di azioni riportato a oggi: si moltiplica per i frazionamenti avvenuti dopo il deposito."""
    if not az: return None
    n = az[0]
    for d, r in sp:
        if d > az[1]: n *= r
    return n

def conferme(o, vecchio, med):
    """{conferma: True, False o None se il dato manca}. o e vecchio: misure di oggi e di un anno prima."""
    g = lambda k: o.get(k)
    c = {"forza": None if g("mv") is None or med.get("mv") is None else g("mv") >= med["mv"], "cassa": None if g("fy") is None or med.get("fy") is None else g("fy") >= med["fy"],
         "conti": None if g("rea") is None else g("rea") > 0, "solida": None if g("cfo") is None or med.get("cfo") is None else g("cfo") >= med["cfo"]}
    c["utili"] = None if g("ni") is None or (vecchio or {}).get("ni") is None else g("ni") > 0 and g("ni") > vecchio["ni"]
    a, b = g("naz"), (vecchio or {}).get("naz"); c["azioni"] = None if not a or not b or not .2 < a / b < 5 else a / b <= 1.02
    return c

def main():
    import numpy as np, pandas as pd, yfinance as yf
    sec = S.crea(os.getenv("SEC_USER_AGENT", ""))
    if not sec: print("[conferme] manca SEC_USER_AGENT"); sys.exit(1)
    sec.carica_cik(); uni = [t for t, n, s in scan.build_universe([]) if s != "ETF" and "." not in t and t in sec.cik]; random.Random(23).shuffle(uni)
    C, A, V, SP = {}, {}, {}, {}; cand = ["SPY"] + uni[:int(N * 2.2)]
    for i in range(0, len(cand), 100):
        try: df = yf.download(cand[i:i + 100], start="2009-06-01", auto_adjust=False, actions=True, group_by="ticker", threads=True, progress=False)
        except Exception as e: print(f"[conferme] prezzi: {type(e).__name__}", file=sys.stderr); continue
        for t in cand[i:i + 100]:
            try: q = df[t].dropna(subset=["Close", "Adj Close", "Volume"])
            except KeyError: continue
            if len(q) < 700 or (q["Adj Close"].pct_change().abs() > 1.5).any(): continue
            if t != "SPY" and (q["Close"] * q["Volume"]).tail(20).mean() < scan.MIN_DOLLAR_VOL: continue
            C[t] = q["Adj Close"]; A[t] = q["Close"]; V[t] = q["Close"] * q["Volume"]; SP[t] = [(x.strftime("%Y-%m-%d"), float(v)) for x, v in q["Stock Splits"].items() if v and v == v and v > 0] if "Stock Splits" in q else []
        if len(C) > N: break
        time.sleep(1)
    spy = C.pop("SPY"); X = pd.DataFrame(C).reindex(spy.index); PZ = pd.DataFrame(A).reindex(spy.index); W = pd.DataFrame(V).reindex(spy.index).rolling(20).mean(); G = [x.strftime("%Y-%m-%d") for x in X.index]
    TL, ER, bad = {}, {}, 0; t0 = time.time()
    for t in list(X.columns):
        if time.time() - t0 > TEMPO: print("[conferme] tempo esaurito, uso le società lette fin qui"); break
        try:
            tl = P.timeline(P.prune(sec._get(S.FACTS_URL.format(sec.cik[t]))), "2010-01-01")
            if tl: TL[t] = tl; ER[t] = date_conti(sec, sec.cik[t])
        except Exception: bad += 1
    print(f"[conferme] prezzi {X.shape[1]}, bilanci {len(TL)}, non letti {bad}, con date dei conti {sum(1 for v in ER.values() if len(v) > 8)}, minuti {(time.time() - t0) / 60:.0f}")
    r = X.pct_change(fill_method=None); v = r.rolling(63).std(); s50, s200 = X.rolling(50).mean(), X.rolling(200).mean(); mv = (X.shift(21) / X.shift(252) - 1) / v
    d = X.diff(); g = d.clip(lower=0).ewm(alpha=1 / 14).mean(); l = (-d.clip(upper=0)).ewm(alpha=1 / 14).mean(); rsi = 100 - 100 / (1 + g / l); dist = X / s50 - 1
    seg = (s50 > s200) & (X > s200) & (dist >= -.03) & (dist <= .03) & (rsi >= 40) & (rsi <= 48)
    REA = {}      # dal giorno dopo la terza seduta: quanto ha fatto meglio o peggio dell'S&P attorno ai conti
    for t, L in ER.items():
        c = X[t].values; o = []
        for e in L:
            j = bisect.bisect_left(G, e)
            if 1 <= j < len(G) - 1 and c[j-1] == c[j-1] and c[j+1] == c[j+1]: o.append((G[j+1], c[j+1] / c[j-1] - spy.values[j+1] / spy.values[j-1]))
        REA[t] = o
    K = {t: [a for a, _ in tl] for t, tl in TL.items()}; KR = {t: [a for a, _ in o] for t, o in REA.items()}; righe = []
    def foto(t, g, mx=220):
        k = bisect.bisect_right(K[t], g) - 1
        return TL[t][k][1] if k >= 0 and (date.fromisoformat(g) - date.fromisoformat(K[t][k])).days <= mx else None
    F = {h: X.shift(-1 - h) / X.shift(-1) - 1 for h in (21, 63, 252)}; v21, v252 = r.rolling(21).std(), r.rolling(252).std(); lo = X.shift(-1).rolling(21).min().shift(-21) / X.shift(-1) - 1
    for i in range(380, len(G) - 23, STEP):
        g = G[i]; ga = (date.fromisoformat(g) - timedelta(days=365)).isoformat(); R = {}
        for t in TL:
            x = X[t].values[i]
            if not x == x or not W[t].values[i] >= scan.MIN_DOLLAR_VOL or not mv[t].values[i] == mv[t].values[i]: continue
            z = foto(t, g)
            if not z: continue
            n = azioni_a(z.get("az"), SP[t]); pz = PZ[t].values[i]; val = n * pz if n else None; val = val if val and 2e7 < val < 1e13 else None
            k = bisect.bisect_right(KR[t], g) - 1; rea = REA[t][k][1] if k >= 0 and (date.fromisoformat(g) - date.fromisoformat(KR[t][k])).days <= 110 else None
            y = foto(t, ga, 400); fy = z["fcf"] / val if val and z.get("fcf") is not None else None
            R[t] = ({"mv": float(mv[t].values[i]), "fy": fy if fy is not None and -3 < fy < .6 else None, "cfo": z.get("cfo"), "ni": z.get("ni"), "naz": n, "rea": rea}, {"ni": y.get("ni"), "naz": azioni_a(y.get("az"), SP[t])} if y else None)
        if len(R) < 100: continue
        q = lambda k, p: (lambda a: a[int(len(a) * p)] if len(a) >= 60 else None)(sorted(o[k] for o, _ in R.values() if o[k] is not None)); med = {"mv": q("mv", 2 / 3), "fy": q("fy", .5), "cfo": q("cfo", .5)}
        for t, (o, y) in R.items():
            c = conferme(o, y, med); righe.append((i, t, *[None if c[k] is None else int(c[k]) for k in CONF], bool(seg[t].values[i]), bool(X[t].values[i] > s200[t].values[i]), float(v[t].values[i]), float(F[21][t].values[i]), float(F[63][t].values[i]), float(lo[t].values[i]), float(v21[t].values[i]), float(v252[t].values[i]), None if o["ni"] is None else float(o["ni"] > 0), float(F[252][t].values[i])))
    D = pd.DataFrame(righe, columns=["i", "t", *CONF, "seg", "su", "v", "f21", "f63", "lo", "v21", "v252", "utile", "f252"]); D["g"] = [G[i] for i in D.i]; D["n"] = D[list(CONF)].notna().sum(axis=1); D["s"] = D[list(CONF)].sum(axis=1)
    for h in ("f21", "f63"): D["x" + h] = D[h] - D.groupby("i")[h].transform("median"); D["m" + h] = D[h] - D.groupby("i")[h].transform("mean")
    print(f"[conferme] casi {len(D)}, dal {D.g.min()}, con tutte e sei le voci {int((D.n == 6).mean() * 100)}%, con almeno cinque {int((D.n >= 5).mean() * 100)}%")
    def riga(nome, Z):
        o = []
        for h in ("f21", "f63"):
            for p, a, b in PERIODI:
                z = Z[(Z.g >= a) & (Z.g < b)].dropna(subset=[h])
                if len(z) < 150: o.append(f"{h[1:]}g {p} pochi ({len(z)})"); continue
                mm = z.groupby(z.g.str[:7])["m" + h].mean(); t = mm.mean() / (mm.std() / len(mm) ** .5) if len(mm) > 6 else 0
                o.append(f"{h[1:]}g {p} n{len(z)} batte {(z['x' + h] > 0).mean() * 100:.1f}% media {z['m' + h].mean() * 100:+.2f} t{t:.1f}" + (f" -10:{(z.lo <= -.1).mean() * 100:.0f}%" if h == "f21" else f" ass {z[h].mean() * 100:+.1f}"))
        print(f"[conferme] {nome} | " + " | ".join(o))
    T = D[D.n >= 5]; T = T.assign(q=T.s / T.n)
    riga("tutti", D)
    for k in CONF: riga(f"{k} sì", D[D[k] == 1]); riga(f"{k} no", D[D[k] == 0])
    Z6 = D[D.n == 6]
    for k in range(7): riga(f"{k} su 6", Z6[Z6.s == k])
    riga("almeno 5 voci: 80% e oltre", T[T.q >= .8]); riga("almeno 5 voci: 20% e meno", T[T.q <= .2])
    riga("Da valutare (solo grafico)", D[D.seg]); riga("Da valutare + 80%", T[T.seg & (T.q >= .8)]); riga("Da valutare + 60-79%", T[T.seg & (T.q >= .6) & (T.q < .8)]); riga("Da valutare + meno di 40%", T[T.seg & (T.q < .4)])
    riga("80% e sopra media 200", T[T.su & (T.q >= .8)]); riga("20% e sotto media 200", T[~T.su & (T.q <= .2)]); riga("20% e balla >3%", T[(T.v > .03) & (T.q <= .2)]); riga("80% e balla <2%", T[(T.v < .02) & (T.q >= .8)])
    top = T.sort_values(["i", "q", "v"], ascending=[True, False, True]).groupby("i")
    riga("i 10 con più conferme, i più calmi prima", top.head(10))
    # quanto aiutano a capire il RISCHIO, a parità di quanto balla il titolo?
    U = D.dropna(subset=["lo", "v21", "v252"]); U = U[(U.v21 > 0) & (U.v252 > 0)].copy(); U["c"] = (U.lo <= -.1).astype(float); U["qv"] = np.ceil(U.groupby("i").v.rank(pct=True) * 5).clip(1, 5)
    U["q"] = np.where(U.n >= 5, U.s / U.n, np.nan); U["gr"] = pd.cut(U.q, [-.01, .34, .67, 1.01], labels=["poche", "medie", "molte"])
    for k in range(1, 6):
        for gr in ("poche", "medie", "molte"):
            z = U[(U.qv == k) & (U.gr == gr)]; o = []
            for p, a, b in PERIODI:
                y = z[(z.g >= a) & (z.g < b)]; w = y.dropna(subset=["f252"]); o.append(f"{p} n{len(y)} -10:{y.c.mean() * 100:.0f}% mediana63 {y.f63.median() * 100:+.1f} | 12 mesi mediana {w.f252.median() * 100:+.0f} in perdita {(w.f252 < 0).mean() * 100:.0f}% oltre -30: {(w.f252 < -.3).mean() * 100:.0f}%")
            print(f"[rischio] balla quinto {k}, conferme {gr} | " + " | ".join(o))
    for k in (*CONF, "utile", "su"):
        o = []
        for p, a, b in PERIODI:
            y = U[(U.g >= a) & (U.g < b)]; y = y[y[k].notna()]; m = y.groupby(["qv", y[k].astype(float)]).c.mean().unstack(); y2 = y.dropna(subset=["f252"]).assign(p=lambda x: (x.f252 < -.3).astype(float)); m2 = y2.groupby(["qv", y2[k].astype(float)]).p.mean().unstack(); o.append(f"{p} no {m[0.].mean() * 100:.1f} sì {m[1.].mean() * 100:.1f} (12 mesi oltre -30: no {m2[0.].mean() * 100:.1f} sì {m2[1.].mean() * 100:.1f})")
        print(f"[rischio] {k}, a parità di oscillazione | " + " | ".join(o))
    def fit(Z, y):
        mu, sd = Z.mean(0), Z.std(0) + 1e-9; Q = np.c_[np.ones(len(Z)), (Z - mu) / sd]; w = np.zeros(Q.shape[1])
        for _ in range(25):
            p = 1 / (1 + np.exp(-Q @ w)); H = (Q * (p * (1 - p))[:, None]).T @ Q + np.eye(len(w)); e = np.linalg.solve(H, Q.T @ (p - y)); w -= e
            if abs(e).max() < 1e-6: break
        return lambda K: 1 / (1 + np.exp(-(np.c_[np.ones(len(K)), (K - mu) / sd] @ w)))
    def auc(p, y): k = pd.Series(p).rank().values; n1 = y.sum(); return (k[y > 0].sum() - n1 * (n1 + 1) / 2) / max(1, n1 * (len(y) - n1))
    for k in ("v", "v21", "v252"): U["l" + k] = np.log(U[k])
    for k in (*CONF, "utile"): U["z" + k] = U[k].astype(float).fillna(.5)
    U["zsu"] = U.su.astype(float); U["anno"] = U.g.str[:4].astype(int); B3 = ["lv", "lv21", "lv252"]
    for nm, L in (("solo prezzi", B3), ("prezzi + utile sì/no", B3 + ["zutile"]), ("prezzi + sei conferme + utile", B3 + ["zutile"] + ["z" + k for k in CONF])):
        P2 = []
        for a in range(2014, 2027):
            tr, te = U[U.g < f"{a - 1}-11-25"], U[U.anno == a]
            if len(te): P2.append(pd.DataFrame({"p": fit(tr[L].values.astype(float), tr.c.values)(te[L].values.astype(float)), "c": te.c.values, "i": te.i.values}))
        q = pd.concat(P2); print(f"[rischio] {nm}: anni mai visti, dentro il giorno {np.mean([auc(z.p.values, z.c.values) for _, z in q.groupby('i') if 3 < z.c.sum() < len(z) - 3]):.4f}, errore {((q.p - q.c) ** 2).mean():.5f}, detto/successo " + str([(round(z.p.mean() * 100), round(z.c.mean() * 100), len(z)) for _, z in q.groupby(pd.cut(q.p, [0, .06, .1, .15, .2, .3, .4, .5, 1]), observed=True) if len(z) > 200]))
    print(f"OK conferme: {len(TL)} società")

if __name__ == "__main__": main()
