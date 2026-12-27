"""I bilanci aiutano davvero? Prova su 10 anni con i documenti ufficiali della SEC, usando in ogni giorno solo ciò che era già stato depositato.

Per ogni giorno di prova: punteggio completo dell'app (bilanci + tecnica) e singole misure, contro la media delle altre azioni americane di quel giorno.
Limiti: solo società americane quotate ancora oggi (mancano fallite e acquisite: favorisce soprattutto le più rischiose), niente costi e tasse.
"""
import bisect, json, math, os, random, statistics, sys, time
from datetime import date, datetime, timedelta, timezone
import scan, secfund as S, backtest as B

N, STEP, WARM = 900, 10, 252
EXTRA = {"ni": ["NetIncomeLoss", "ProfitLoss"], "as": ["Assets"], "cfo": ["NetCashProvidedByUsedInOperatingActivities"], "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"]}
AZIONI = ["WeightedAverageNumberOfDilutedSharesOutstanding", "WeightedAverageNumberOfSharesOutstandingBasic"]
TAGS = set(S.REV + S.GP + S.COST + S.CASH + S.SHORT_INV + S.DEBT_TOTAL + S.DEBT_LT + ["LongTermDebtCurrent", "ShortTermBorrowings", "CommercialPaper", "DebtCurrent"] + [t for v in EXTRA.values() for t in v] + AZIONI)
RULES = {"entra": "ENTRA (regola completa)", "attendi": "ATTENDI", "neutro": "NEUTRO", "evita": "EVITA", "entra_t": "ENTRA senza guardare i bilanci",
         "entra_f": "ENTRA senza bilanci, stesse società", "entra_c": "ENTRA con crescita (30) e utile (10) al posto dei bilanci attuali", "entra_x": "ENTRA tecnico scartato dai bilanci", "cresce_u": "Ricavi oltre +20% e in utile",
         "b_alti": "Bilanci forti (30+ su 40)", "b_medi": "Bilanci medi", "b_bassi": "Bilanci deboli (sotto 12)",
         "cresce": "Ricavi oltre +20%", "cala": "Ricavi in calo", "marg_a": "Margine lordo oltre 60%", "marg_b": "Margine lordo sotto 25%",
         "cassa": "Più cassa che debiti", "debito": "Più debiti che cassa", "utile": "In utile nell'anno", "perdita": "In perdita nell'anno",
         "qual_a": "Qualità alta (utile lordo su attività, terzo migliore)", "qual_b": "Qualità bassa (terzo peggiore)", "cfo_a": "Molta cassa dalle attività (terzo migliore)", "cfo_b": "Poca cassa dalle attività (terzo peggiore)",
         "entra_q": "ENTRA tecnico e in utile", "su_qual": "Trend su e qualità alta", "giu_perd": "Trend giù e in perdita",
         # aggiunte il 27/12/2026, scelte PRIMA di vedere i risultati
         "val_a": "A buon prezzo sugli utili (terzo migliore)", "val_b": "Care sugli utili o in perdita (terzo peggiore)", "fcf_a": "Molta cassa libera rispetto al prezzo (terzo migliore)", "fcf_b": "Poca cassa libera rispetto al prezzo (terzo peggiore)",
         "set_a": "Margine sopra la metà del proprio settore", "set_b": "Margine sotto la metà del proprio settore", "su_val": "Trend su e a buon prezzo", "entra_v": "ENTRA tecnico e a buon prezzo", "entra_k": "ENTRA tecnico e caro", "entra_l": "ENTRA tecnico e molta cassa libera", "entra_s": "ENTRA tecnico e margine sopra il settore", "entra_n": "ENTRA con i quattro controlli nuovi al posto dei bilanci attuali"}

def prune(facts):
    g = ((facts or {}).get("facts") or {}).get("us-gaap") or {}
    return {t: [e for e in ((g[t].get("units") or {}).get("shares" if t in AZIONI else "USD") or []) if isinstance(e, dict) and e.get("filed")] for t in TAGS if t in g}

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
    o["gmy"] = gp / rv if rv and rv > 0 and ok(gp, e2) and ok(rv, e1) and e1 == e2 else None
    cx, e3 = _anno(gaap, EXTRA["capex"]); o["fcf"] = cf - cx if ok(cf, e) and ok(cx, e3) else None
    az = S._best(gaap, AZIONI, "periodo"); o["az"] = None
    if az:
        k = max(az, key=lambda k: (k[1], k[0])); dep = [str(x["filed"])[:10] for t in AZIONI for x in raw.get(t, []) if str(x["filed"])[:10] <= iso and str(x.get("end"))[:10] == k[1].isoformat()]
        if az[k] > 0 and (day - k[1]).days <= S.MAX_STALE_DAYS and dep: o["az"] = (az[k], max(dep))      # numero di azioni e giorno in cui è stato scritto: serve per i frazionamenti successivi
    return o

def timeline(raw, start):
    """[(primo giorno utile, fotografia)]: un punto per ogni giorno di deposito. I dati valgono dal giorno DOPO il deposito."""
    days = sorted({str(e["filed"])[:10] for L in raw.values() for e in L}); i = max(0, bisect.bisect_left(days, start) - 1)
    return [((date.fromisoformat(d) + timedelta(days=1)).isoformat(), snapshot(raw, date.fromisoformat(d))) for d in days[i:]]

def fpts(f): cl = lambda x, a, b: min(b, max(a, x)); return cl(f["rev"] / 30, 0, 1) * 18 + cl((f["gm"] - 30) / 40, 0, 1) * 12 + (10 if f["cash"] else 0)

def valore(s, i, az):
    """Quanto vale in Borsa la società quel giorno. Il prezzo di Yahoo è già corretto per i frazionamenti, il numero di azioni depositato no: si moltiplica per quelli avvenuti dopo il deposito."""
    if not az or "p" not in s: return None
    n = az[0]
    for d, r in s.get("sp") or []:
        if d > az[1]: n *= r
    v = n * s["p"][i]; return v if 2e7 < v < 1e13 else None

def weeks(series, TL, step=STEP, settori=None):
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
            o = dict(tl[k][1]); v = valore(s, i, o.get("az")); ep = o["ni"] / v if v and o.get("ni") is not None else None; fy = o["fcf"] / v if v and o.get("fcf") is not None else None
            o["ep"] = ep if ep is not None and -3 < ep < .6 else None; o["fy"] = fy if fy is not None and -3 < fy < .6 else None      # oltre: azioni o utili letti male
            C.append((t, i, m, o))
        if len(C) < 80: continue
        def terzi(key):
            v = sorted(o[key] for _, _, _, o in C if o.get(key) is not None); return (v[len(v) // 3], v[2 * len(v) // 3]) if len(v) >= 60 else (None, None)
        g1, g2 = terzi("gpa"); c1, c2 = terzi("cfo"); v1, v2 = terzi("ep"); w1, w2 = terzi("fy"); tags = {}
        G = {}
        for t, _, _, o in C:
            if o.get("gmy") is not None and (settori or {}).get(t): G.setdefault(settori[t], []).append(o["gmy"])
        G = {k: statistics.median(v) for k, v in G.items() if len(v) >= 8}; epm = statistics.median(x) if len(x := [o["ep"] for *_, o in C if o.get("ep") is not None]) >= 60 else None; fym = statistics.median(x) if len(x := [o["fy"] for *_, o in C if o.get("fy") is not None]) >= 60 else None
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
            if o.get("ep") is not None and v1 is not None:
                if o["ep"] >= v2: g.append("val_a"); up and g.append("su_val"); et and g.append("entra_v")
                elif o["ep"] <= v1: g.append("val_b"); et and g.append("entra_k")
            if o.get("fy") is not None and w1 is not None:
                if o["fy"] >= w2: g.append("fcf_a"); et and g.append("entra_l")
                elif o["fy"] <= w1: g.append("fcf_b")
            sm = G.get((settori or {}).get(t))
            if sm is not None and o.get("gmy") is not None:
                g.append("set_a" if o["gmy"] >= sm else "set_b"); et and o["gmy"] >= sm and g.append("entra_s")
                if up and te["pullback"] and f and o.get("ep") is not None and o.get("fy") is not None and epm is not None and fym is not None:
                    if te["total"] * .6 + min(1, max(0, f["rev"] / 30)) * 10 + 10 * (o["ep"] >= epm) + 10 * (o["fy"] >= fym) + 10 * (o["gmy"] >= sm) >= 70: g.append("entra_n")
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
        try: df = yf.download(part, period="10y", interval="1d", auto_adjust=False, actions=True, group_by="ticker", threads=True, progress=False)
        except Exception as e: print(f"[bilanci] prezzi: {type(e).__name__}", file=sys.stderr); continue
        for t in part:
            try: sub = df[t].dropna(subset=["Close", "High", "Low", "Volume"])
            except KeyError: continue
            if len(sub) < 600: continue
            p = [float(x) for x in sub["Close"]]; ag = [float(a) / b if b and a == a else 1.0 for a, b in zip(sub["Adj Close"], p)]; c = [a * b for a, b in zip(p, ag)]
            sp = [(x.strftime("%Y-%m-%d"), float(v)) for x, v in sub["Stock Splits"].items() if v and v == v and v > 0] if "Stock Splits" in sub else []
            if t != "SPY" and sum(a * b for a, b in zip(c[-20:], sub["Volume"].tolist()[-20:])) / 20 < scan.MIN_DOLLAR_VOL: continue
            series[t] = {"c": c, "p": p, "sp": sp, "h": [float(x) * a for x, a in zip(sub["High"], ag)], "l": [float(x) * a for x, a in zip(sub["Low"], ag)], "v": [int(x) for x in sub["Volume"]], "d": [x.strftime("%Y-%m-%d") for x in sub.index]}
        if len(series) > N: break
    start = series["SPY"]["d"][WARM]; TL, bad, SET = {}, 0, {}; t0 = time.time()
    for t in [x for x in series if x != "SPY"]:
        if time.time() - t0 > 2100: print("[bilanci] tempo esaurito, uso le società lette fin qui"); break
        try:
            tl = timeline(prune(sec._get(S.FACTS_URL.format(sec.cik[t]))), start)
            if tl:
                TL[t] = tl
                try: SET[t] = str(sec._get("https://data.sec.gov/submissions/CIK%010d.json" % sec.cik[t]).get("sic") or "")[:2]
                except Exception: pass
        except Exception as e: bad += 1
    print(f"[bilanci] prezzi {len(series) - 1}, bilanci letti {len(TL)}, non letti {bad}, con i 3 dati dell'app {sum(1 for v in TL.values() if v[-1][1]['f'])}")
    con = [v[-1][1] for v in TL.values()]; print(f"[bilanci] settore {sum(1 for v in SET.values() if v)}, utile su prezzo possibile {sum(1 for o in con if o.get('az') and o.get('ni') is not None)}, cassa libera {sum(1 for o in con if o.get('az') and o.get('fcf') is not None)}")
    for t in ("AAPL", "NVDA", "TSLA", "WMT", "AVGO"):
        if t in TL: v = valore(series[t], -1, TL[t][-1][1].get("az")); print(f"[bilanci] controllo {t}: valore in Borsa {v and round(v / 1e9)} miliardi, azioni {TL[t][-1][1].get('az')}")
    W = weeks(series, TL, settori=SET); st = B.states_summary(W, RULES, ymin=8)
    for g, v in st["rules"].items():
        for h in (20, 60):
            a = v.get(str(h))
            if a: print(f"[bilanci] {g:9s} {h:2d} | n {a['n']:6d} | batte {a['beat']:4.1f}% | media {a['avg']:+.2f} mediana {a['med']:+.2f} | vinte {a['won']}% | meta {a['h1'] and a['h1']['avg']} / {a['h2'] and a['h2']['avg']} | anni {a['yr']} | {({r: z and z['avg'] for r, z in a['reg'].items()})}")
    res = {"updated": datetime.now(timezone.utc).isoformat(), "tickers": len(TL), "from": start, "to": series["SPY"]["d"][-1], **st}
    if scan.cloud_ready(): scan.cloud_put("backtest", "bilanci", res)
    print(f"OK bilanci: {len(TL)} società, dal {start}")

if __name__ == "__main__": main()
