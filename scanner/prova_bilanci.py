"""I bilanci aiutano davvero? Prova su 10 anni con i documenti ufficiali della SEC, usando in ogni giorno solo ciò che era già stato depositato.

Per ogni giorno di prova: punteggio completo dell'app (bilanci + tecnica) e singole misure, contro la media delle altre azioni americane di quel giorno.
Limiti: solo società americane quotate ancora oggi (mancano fallite e acquisite: favorisce soprattutto le più rischiose), niente costi e tasse.
"""
import bisect, json, math, os, random, statistics, sys, time
from datetime import date, datetime, timedelta, timezone
import scan, secfund as S, backtest as B

N, STEP, WARM = 900, 10, 252
EXTRA = {"ni": ["NetIncomeLoss", "ProfitLoss"], "as": ["Assets"], "cfo": ["NetCashProvidedByUsedInOperatingActivities"]}
TAGS = set(S.REV + S.GP + S.COST + S.CASH + S.SHORT_INV + S.DEBT_TOTAL + S.DEBT_LT + ["LongTermDebtCurrent", "ShortTermBorrowings", "CommercialPaper", "DebtCurrent"] + [t for v in EXTRA.values() for t in v])
RULES = {"entra": "ENTRA (regola completa)", "attendi": "ATTENDI", "neutro": "NEUTRO", "evita": "EVITA", "entra_t": "ENTRA senza guardare i bilanci",
         "entra_f": "ENTRA senza bilanci, stesse società", "entra_c": "ENTRA con crescita (30) e utile (10) al posto dei bilanci attuali", "entra_x": "ENTRA tecnico scartato dai bilanci", "cresce_u": "Ricavi oltre +20% e in utile",
         "b_alti": "Bilanci forti (30+ su 40)", "b_medi": "Bilanci medi", "b_bassi": "Bilanci deboli (sotto 12)",
         "cresce": "Ricavi oltre +20%", "cala": "Ricavi in calo", "marg_a": "Margine lordo oltre 60%", "marg_b": "Margine lordo sotto 25%",
         "cassa": "Più cassa che debiti", "debito": "Più debiti che cassa", "utile": "In utile nell'anno", "perdita": "In perdita nell'anno",
         "qual_a": "Qualità alta (utile lordo su attività, terzo migliore)", "qual_b": "Qualità bassa (terzo peggiore)", "cfo_a": "Molta cassa dalle attività (terzo migliore)", "cfo_b": "Poca cassa dalle attività (terzo peggiore)",
         "entra_q": "ENTRA tecnico e in utile", "su_qual": "Trend su e qualità alta", "giu_perd": "Trend giù e in perdita"}

def prune(facts):
    g = ((facts or {}).get("facts") or {}).get("us-gaap") or {}
    return {t: [e for e in ((g[t].get("units") or {}).get("USD") or []) if isinstance(e, dict) and e.get("filed")] for t in TAGS if t in g}

def _anno(gaap, tags):
    """Valore dell'ultimo anno: bilancio annuale, aggiornato coi trimestri (anno + periodo in corso - stesso periodo dell'anno prima) quando ci sono."""
    ent = S._best(gaap, tags, "periodo"); A = {k: v for k, v in ent.items() if 350 <= S._giorni(k) <= 380}
    if not A: return None, None
    a = max(A, key=lambda k: k[1]); Y = [k for k in ent if k[1] > a[1] and abs((k[0] - a[1]).days) <= 10 and S._giorni(k) < 300]
    if Y:
        y = max(Y, key=lambda k: k[1]); p = S._prior(ent, y, S._giorni(y) - 8, S._giorni(y) + 8)
        if p is not None: return A[a] + ent[y] - p, y[1]
    return A[a], a[1]

def snapshot(raw, day):
    """Che cosa si sapeva alla fine del giorno `day`: solo voci depositate fino a quel giorno."""
    iso = day.isoformat(); gaap = {t: {"units": {"USD": [e for e in L if str(e["filed"])[:10] <= iso]}} for t, L in raw.items()}
    f = S.fund_from_facts({"facts": {"us-gaap": gaap}}, today=day); o = {"f": f}
    st = S._best(gaap, EXTRA["as"], "istante"); at = None
    if st: k = max(st, key=lambda k: k[1]); at = st[k] if (day - k[1]).days <= S.MAX_STALE_DAYS else None
    ok = lambda v, e: v is not None and e is not None and (day - e).days <= S.MAX_STALE_DAYS
    ni, e = _anno(gaap, EXTRA["ni"]); o["ni"] = ni if ok(ni, e) else None
    cf, e = _anno(gaap, EXTRA["cfo"]); o["cfo"] = cf / at if at and at > 0 and ok(cf, e) else None
    rv, e1 = _anno(gaap, S.REV); gp, e2 = _anno(gaap, S.GP)
    if gp is None:
        co, e2 = _anno(gaap, S.COST); gp = rv - co if rv is not None and co is not None and e1 == e2 else None
    o["gpa"] = gp / at if at and at > 0 and ok(gp, e2) else None
    return o

def timeline(raw, start):
    """[(primo giorno utile, fotografia)]: un punto per ogni giorno di deposito. I dati valgono dal giorno DOPO il deposito."""
    days = sorted({str(e["filed"])[:10] for L in raw.values() for e in L}); i = max(0, bisect.bisect_left(days, start) - 1)
    return [((date.fromisoformat(d) + timedelta(days=1)).isoformat(), snapshot(raw, date.fromisoformat(d))) for d in days[i:]]

def fpts(f): cl = lambda x, a, b: min(b, max(a, x)); return cl(f["rev"] / 30, 0, 1) * 18 + cl((f["gm"] - 30) / 40, 0, 1) * 12 + (10 if f["cash"] else 0)

def weeks(series, TL, step=STEP):
    spy = series["SPY"]; sd = spy["d"]; idx = {t: {d: i for i, d in enumerate(s["d"])} for t, s in series.items()}; keys = {t: [a for a, _ in v] for t, v in TL.items()}; out = []
    for q in range(WARM, len(sd) - 6, step):
        d = sd[q]; C = []
        for t, tl in TL.items():
            s = series.get(t); i = idx.get(t, {}).get(d)
            if s is None or i is None or i < 252 or i + 1 >= len(s["c"]): continue
            if sum(a * b for a, b in zip(s["c"][i-19:i+1], s["v"][i-19:i+1])) / 20 < scan.MIN_DOLLAR_VOL: continue
            k = bisect.bisect_right(keys[t], d) - 1
            if k < 0 or (date.fromisoformat(d) - date.fromisoformat(keys[t][k])).days > 220: continue
            m = scan.metrics({z: s[z][max(0, i-399):i + 1] for z in ("c", "h", "l", "v")})
            if m["sma200"] <= 0 or m["price"] <= 0 or not math.isfinite(m["rsi"]): continue
            C.append((t, i, m, tl[k][1]))
        if len(C) < 80: continue
        def terzi(key):
            v = sorted(o[key] for _, _, _, o in C if o.get(key) is not None); return (v[len(v) // 3], v[2 * len(v) // 3]) if len(v) >= 60 else (None, None)
        g1, g2 = terzi("gpa"); c1, c2 = terzi("cfo"); tags = {}
        for t, i, m, o in C:
            f = o["f"]; up = m["price"] > m["sma200"]; te = scan.score({"s": "x"}, m); et = up and te["pullback"] and te["total"] >= 70; g = []
            if f:
                g.append({"ENTRA": "entra", "WATCH": "attendi", "NEUTRO": "neutro", "EVITA": "evita"}[scan.score({"s": "x", "fund": f}, m)["signal"]]); p = fpts(f)
                if et:
                    g.append("entra_f"); full = "entra" in g
                    if not full: g.append("entra_x")
                if up and te["pullback"] and o.get("ni") is not None and te["total"] * .6 + min(1, max(0, f["rev"] / 30)) * 30 + (10 if o["ni"] > 0 else 0) >= 70: g.append("entra_c")
                if f["rev"] > 20 and (o.get("ni") or 0) > 0: g.append("cresce_u")
                g.append("b_alti" if p >= 30 else "b_bassi" if p < 12 else "b_medi")
                if f["rev"] > 20: g.append("cresce")
                if f["rev"] < 0: g.append("cala")
                if f["gm"] > 60: g.append("marg_a")
                if f["gm"] < 25: g.append("marg_b")
                g.append("cassa" if f["cash"] else "debito")
            if et: g.append("entra_t")
            if o.get("ni") is not None:
                g.append("utile" if o["ni"] > 0 else "perdita")
                if et and o["ni"] > 0: g.append("entra_q")
                if not up and o["ni"] <= 0: g.append("giu_perd")
            if o.get("gpa") is not None and g1 is not None:
                if o["gpa"] >= g2: g.append("qual_a"); up and g.append("su_qual")
                elif o["gpa"] <= g1: g.append("qual_b")
            if o.get("cfo") is not None and c1 is not None:
                if o["cfo"] >= c2: g.append("cfo_a")
                elif o["cfo"] <= c1: g.append("cfo_b")
            tags[t] = g
        reg = B.spy_regime(spy["c"][:q + 1])
        for h in B.HZ:
            R = {t: max(-100.0, min(150.0, (series[t]["c"][i + 1 + h] / series[t]["c"][i + 1] - 1) * 100)) for t, i, _, _ in C if i + 1 + h < len(series[t]["c"]) and series[t]["c"][i + 1] > 0}
            if len(R) < 80: continue
            md = statistics.median(R.values()); mn = sum(R.values()) / len(R); gr = {}
            for t, x in R.items():
                for g in tags[t]: gr.setdefault(g, []).append(x)
            out.append((d, reg, h, md, mn, {g: (len(v), sum(1 for x in v if x > md), sum(v) / len(v) - mn, statistics.median(v) - md, sum(1 for x in v if x > 0)) for g, v in gr.items()}))
    return out

def main():
    ua = os.getenv("SEC_USER_AGENT", ""); sec = S.crea(ua)
    if not sec: print("[bilanci] manca SEC_USER_AGENT: prova non eseguita"); sys.exit(1)
    sec.carica_cik(); uni = [t for t, n, s in scan.build_universe([]) if s != "ETF" and "." not in t and t in sec.cik]; random.Random(11).shuffle(uni)
    import yfinance as yf, pandas as pd
    series, cand = {}, ["SPY"] + uni[:int(N * 2.2)]
    for i in range(0, len(cand), 100):
        part = cand[i:i + 100]
        try: df = yf.download(part, period="10y", interval="1d", auto_adjust=True, group_by="ticker", threads=True, progress=False)
        except Exception as e: print(f"[bilanci] prezzi: {type(e).__name__}", file=sys.stderr); continue
        for t in part:
            try: sub = df[t].dropna(subset=["Close", "High", "Low", "Volume"])
            except KeyError: continue
            if len(sub) < 600: continue
            c = [float(x) for x in sub["Close"]]
            if t != "SPY" and sum(a * b for a, b in zip(c[-20:], sub["Volume"].tolist()[-20:])) / 20 < scan.MIN_DOLLAR_VOL: continue
            series[t] = {"c": c, "h": [float(x) for x in sub["High"]], "l": [float(x) for x in sub["Low"]], "v": [int(x) for x in sub["Volume"]], "d": [x.strftime("%Y-%m-%d") for x in sub.index]}
        if len(series) > N: break
    start = series["SPY"]["d"][WARM]; TL, bad = {}, 0; t0 = time.time()
    for t in [x for x in series if x != "SPY"]:
        if time.time() - t0 > 2100: print("[bilanci] tempo esaurito, uso le società lette fin qui"); break
        try:
            tl = timeline(prune(sec._get(S.FACTS_URL.format(sec.cik[t]))), start)
            if tl: TL[t] = tl
        except Exception as e: bad += 1
    print(f"[bilanci] prezzi {len(series) - 1}, bilanci letti {len(TL)}, non letti {bad}, con i 3 dati dell'app {sum(1 for v in TL.values() if v[-1][1]['f'])}")
    W = weeks(series, TL); st = B.states_summary(W, RULES, ymin=8)
    for g, v in st["rules"].items():
        for h in (20, 60):
            a = v.get(str(h))
            if a: print(f"[bilanci] {g:9s} {h:2d} | n {a['n']:6d} | batte {a['beat']:4.1f}% | media {a['avg']:+.2f} mediana {a['med']:+.2f} | vinte {a['won']}% | meta {a['h1'] and a['h1']['avg']} / {a['h2'] and a['h2']['avg']} | anni {a['yr']} | {({r: z and z['avg'] for r, z in a['reg'].items()})}")
    res = {"updated": datetime.now(timezone.utc).isoformat(), "tickers": len(TL), "from": start, "to": series["SPY"]["d"][-1], **st}
    if scan.cloud_ready(): scan.cloud_put("backtest", "bilanci", res)
    print(f"OK bilanci: {len(TL)} società, dal {start}")

if __name__ == "__main__": main()
