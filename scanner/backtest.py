"""Backtest delle regole tecniche di TradingRadar sullo storico (5 anni).

Cosa misura: se in passato un titolo che mostrava un certo setup ha poi dato un rendimento migliore del caso,
con uno stop a 2 ATR e un target a 2R, diviso per regime di mercato.
Limiti, da leggere sempre: usa i titoli attuali degli indici (survivorship bias: i falliti non ci sono),
non include costi e tasse, testa solo la parte tecnica (i fondamentali storici non sono gratuiti), le osservazioni
sullo stesso titolo si sovrappongono. È una verifica di plausibilità delle regole, non una promessa.
"""
import json, math, os, random, statistics, sys, time
from bisect import bisect_right
from datetime import datetime, timezone
from pathlib import Path
import scan

OUT = scan.ROOT / "data" / "backtest.json"
STEP, HORIZON, WARM, MAXN = 5, 60, 252, 1500
SETUPS = {"all": "Tutti i titoli (riferimento)", "breakout": "Breakout con volumi", "pullback": "Pullback in trend",
          "base": "Base stretta", "rs80": "Forza relativa ≥ 80", "rsbase": "Forza relativa ≥ 80 + base stretta"}

def spy_regime(c):
    p, s50, s200 = c[-1], scan.sma(c, 50), scan.sma(c, 200)
    return "rialzista" if p > s50 > s200 else ("cauto" if p > s200 else "ribassista")

def outcome(s, i, atr):
    """Entrata alla chiusura successiva; stop = 2 ATR, target = 2R. Restituisce (rendimento %, R, stop_colpito, seduta di uscita).
    Se il prezzo apre già sotto lo stop si esce all'apertura: si perde più di 1 R, come succede davvero."""
    e = s["c"][i + 1]; risk = 2 * atr
    if risk <= 0 or e <= 0: return None
    stop, tgt = e - risk, e + 2 * risk
    end = min(len(s["c"]) - 1, i + 1 + HORIZON)
    for k in range(i + 2, end + 1):
        if s["l"][k] <= stop:
            o = s["o"][k] if s.get("o") else stop; x = min(stop, o) if o > 0 else stop
            return (x / e - 1) * 100, (x - e) / risk, True, k
        if s["h"][k] >= tgt: return (tgt / e - 1) * 100, 2.0, False, k
    x = s["c"][end]; return (x / e - 1) * 100, (x - e) / risk, False, end

def spy_stesso_periodo(spy, d0, d1):
    """Rendimento % dell'indice negli stessi giorni dell'operazione. Prima si usavano sempre 60 sedute, anche per operazioni chiuse dopo 5: il confronto era falsato."""
    a, b = bisect_right(spy["d"], d0) - 1, bisect_right(spy["d"], d1) - 1
    return (spy["c"][b] / spy["c"][a] - 1) * 100 if a >= 0 and b >= a else 0.0

def run(series, spy_t="SPY"):
    spy = series[spy_t]; sd = spy["d"]
    didx = {t: {d: i for i, d in enumerate(s["d"])} for t, s in series.items()}
    stocks = [t for t in series if t != spy_t and not t.startswith("^")]
    obs = []   # (setup, regime, ret, excess, R, stopHit, anno, giorno)
    for q in range(WARM, len(sd) - HORIZON - 2, STEP):
        d = sd[q]; reg = spy_regime(spy["c"][:q + 1])
        cand = []
        for t in stocks:
            i = didx[t].get(d); s = series[t]
            if i is None or i < 252 or i + HORIZON + 2 > len(s["c"]): continue
            if sum(a * b for a, b in zip(s["c"][i-19:i+1], s["v"][i-19:i+1])) / 20 < scan.MIN_DOLLAR_VOL: continue
            cand.append((t, i))
        if len(cand) < 30: continue
        perfs = [(t, scan.perf(series[t]["c"][:i + 1])) for t, i in cand]
        rk = scan.rs_rank(perfs)
        for t, i in cand:
            s = series[t]; w = {k: s[k][:i + 1] for k in ("c", "h", "l", "v")}
            m = scan.metrics(w)
            if m["sma200"] <= 0 or not math.isfinite(m["rsi"]): continue
            o = outcome(s, i, m["atr"])
            if not o: continue
            sc = scan.score({"s": "x"}, m); up = m["price"] > m["sma200"]
            base = scan.base_flag(w["c"], m)
            tags = ["all"]
            if sc["breakout"]: tags.append("breakout")
            if sc["pullback"]: tags.append("pullback")
            if base: tags.append("base")
            if up and rk[t] >= 80: tags.append("rs80")
            if up and rk[t] >= 80 and base: tags.append("rsbase")
            ex = o[0] - spy_stesso_periodo(spy, s["d"][i + 1], s["d"][o[3]])
            for g in tags: obs.append((g, reg, o[0], ex, o[1], o[2], d[:4], d))
    return obs

def summarize(obs):
    def agg(rows):
        n = len(rows)
        if n < 30: return {"n": n}
        r = [x[2] for x in rows]; ex = [x[3] for x in rows]; R = [x[4] for x in rows]
        return {"n": n, "win": round(100 * sum(1 for v in r if v > 0) / n, 1), "med": round(statistics.median(r), 2),
                "excess": round(statistics.fmean(ex), 2), "avgR": round(sum(R) / n, 2), "stop": round(100 * sum(1 for x in rows if x[5]) / n, 1),
                "q": [round(v, 2) for v in statistics.quantiles(sorted(R), n=40, method="inclusive")]}   # 39 quantili di R: servono al simulatore dell'app
    out = {}; gg = {}
    for x in obs: gg.setdefault(x[6], set()).add(x[7])
    pieni = {y for y, v in gg.items() if len(v) * 3 >= max(map(len, gg.values()))}   # un anno con pochi giorni (il dicembre iniziale) non conta come anno
    for g in SETUPS:
        rows = [x for x in obs if x[0] == g]
        out[g] = {"label": SETUPS[g], "tot": agg(rows), "reg": {r: agg([x for x in rows if x[1] == r]) for r in ("rialzista", "cauto", "ribassista")},
                  "yr": {y: round(statistics.fmean(v), 2) for y in sorted({x[6] for x in rows} & pieni) if len(v := [x[4] for x in rows if x[6] == y]) >= 30}}
    return out

# ---------- Gli stati dell'app (e alcune regole alternative) contro il titolo mediano dello stesso giorno ----------
HZ = (5, 20, 60)
RULES = {"entra": "ENTRA (parte tecnica)", "entra1": "ENTRA, regola fino al 22/12/2026", "attendi": "ATTENDI", "neutro": "NEUTRO", "evita": "EVITA",
         "breakout": "Breakout con volumi", "pullback": "Ritorno sulla media a 50", "sopra200": "Sopra la media a 200",
         "rs80": "Forza relativa ≥ 80", "mom10": "Miglior 10% a 12 mesi (escluso l'ultimo)", "max52": "Entro il 5% dal massimo, trend su",
         "calmi": "Trend su, terzo meno volatile", "calmi_rs": "Trend su, forza ≥ 70, meno volatile della metà", "ribasso": "Trend su, RSI sotto 35", "ipervenduto": "Trend giù, RSI sotto 30"}

def states(series, spy_t="SPY", step=5):
    """Per ogni settimana: che cosa avrebbe detto l'app su ogni titolo e quanto ha reso dopo 5/20/60 sedute, meno il titolo mediano di quel giorno.
    Entrata alla chiusura del giorno dopo. Niente stop, costi o fondamentali (lo storico dei bilanci non è disponibile)."""
    spy = series[spy_t]; sd = spy["d"]; idx = {t: {d: i for i, d in enumerate(s["d"])} for t, s in series.items()}
    stocks = [t for t in series if t != spy_t and not t.startswith("^")]; weeks = []
    for q in range(WARM, len(sd) - 6, step):
        d = sd[q]; C = []
        for t in stocks:
            i = idx[t].get(d); s = series[t]
            if i is None or i < 252 or i + 1 >= len(s["c"]): continue
            if sum(a * b for a, b in zip(s["c"][i-19:i+1], s["v"][i-19:i+1])) / 20 < scan.MIN_DOLLAR_VOL: continue
            m = scan.metrics({k: s[k][i-399 if i >= 399 else 0:i + 1] for k in ("c", "h", "l", "v")})
            if m["sma200"] <= 0 or m["price"] <= 0 or not math.isfinite(m["rsi"]): continue
            C.append((t, i, m))
        if len(C) < 100: continue
        rk = scan.rs_rank([(t, scan.perf(series[t]["c"][:i + 1])) for t, i, _ in C])
        mom = {t: series[t]["c"][i-21] / series[t]["c"][i-252] - 1 for t, i, _ in C}; top = sorted(mom.values())[int(len(mom) * .9)]
        vol = {t: m["atr"] / m["price"] for t, _, m in C}; v3, v5 = sorted(vol.values())[len(vol) // 3], sorted(vol.values())[len(vol) // 2]
        tags = {}
        for t, i, m in C:
            sc = scan.score({"s": "x"}, m); up = m["price"] > m["sma200"]; g = []
            g.append("evita" if not up else "entra" if sc["pullback"] and sc["total"] >= 70 else "attendi" if sc["total"] >= 55 else "neutro")
            if up and (sc["breakout"] or sc["pullback"]) and sc["total"] >= 70: g.append("entra1")
            if sc["breakout"]: g.append("breakout")
            if up and sc["pullback"]: g.append("pullback")
            if up: g.append("sopra200")
            if up and rk[t] >= 80: g.append("rs80")
            if mom[t] >= top: g.append("mom10")
            if up and m["price"] >= .95 * m["high52"]: g.append("max52")
            if up and vol[t] <= v3: g.append("calmi")
            if up and rk[t] >= 70 and vol[t] <= v5: g.append("calmi_rs")
            if up and m["rsi"] < 35: g.append("ribasso")
            if not up and m["rsi"] < 30: g.append("ipervenduto")
            tags[t] = g
        reg = spy_regime(spy["c"][:q + 1])
        for h in HZ:
            R = {t: max(-100.0, min(150.0, (series[t]["c"][i + 1 + h] / series[t]["c"][i + 1] - 1) * 100)) for t, i, _ in C if i + 1 + h < len(series[t]["c"]) and series[t]["c"][i + 1] > 0}
            if len(R) < 100: continue
            md = statistics.median(R.values()); mn = sum(R.values()) / len(R); gr = {}
            for t, x in R.items():
                for g in tags[t]: gr.setdefault(g, []).append(x)
            weeks.append((d, reg, h, md, mn, {g: (len(v), sum(1 for x in v if x > md), sum(v) / len(v) - mn, statistics.median(v) - md, sum(1 for x in v if x > 0)) for g, v in gr.items()}))
    return weeks

def states_summary(weeks, rules=None, ymin=20):
    """Ogni settimana pesa uguale (minimo 3 titoli): così un giorno con tanti segnali non decide tutto. Prima metà e seconda metà separate: una regola vale solo se regge in entrambe."""
    rules = rules or RULES; out = {}; days = sorted({w[0] for w in weeks}); half = days[len(days) // 2] if days else ""
    def agg(W, g, least=20):
        X = [w[5][g] for w in W if g in w[5] and w[5][g][0] >= 3]
        if len(X) < least: return None
        n = sum(x[0] for x in X)
        return {"w": len(X), "n": n, "beat": round(100 * sum(x[1] for x in X) / n, 1), "avg": round(sum(x[2] for x in X) / len(X), 2), "med": round(sum(x[3] for x in X) / len(X), 2),
                "won": round(100 * sum(1 for x in X if x[2] > 0) / len(X)), "pos": round(100 * sum(x[4] for x in X) / n)}
    for g in rules:
        out[g] = {"label": rules[g]}
        for h in HZ:
            W = [w for w in weeks if w[2] == h]; a = agg(W, g)
            if not a: continue
            a["h1"], a["h2"] = agg([w for w in W if w[0] < half], g), agg([w for w in W if w[0] >= half], g)
            ys = sorted({w[0][:4] for w in W}); yr = {y: agg([w for w in W if w[0][:4] == y], g, ymin) for y in ys}
            a["yr"] = {y: v["avg"] for y, v in yr.items() if v}; a["reg"] = {r: (lambda z: z and {"avg": z["avg"], "beat": z["beat"], "w": z["w"]})(agg([w for w in W if w[1] == r], g)) for r in ("rialzista", "cauto", "ribassista")}
            out[g][str(h)] = a
    return {"half": half, "weeks": len(days), "rules": out}

# ---------- ETF: tenerli 1, 2 o 3 anni, e la regola della media a 200 giorni ----------
ETF_G = {"az": ("Azionari", ["SPY", "QQQ", "IWM", "ACWI", "VT", "EFA", "EEM", "SWDA.MI", "CSSPX.MI", "EIMI.MI", "VEUR.MI", "VWCE.MI"]),
         "misti": ("Misti azioni e obbligazioni", ["AOR", "AOM", "VBINX", "VNGA40.MI", "VNGA60.MI", "VNGA80.MI"]),
         "obb": ("Obbligazionari", ["AGG", "IEF", "TLT", "LQD", "HYG", "TIP", "VAGF.MI"])}
HOLD = {"1": 252, "2": 504, "3": 756}; COSTO = 0.001      # 0,1% a ogni entrata o uscita

def etf_one(c, step=5):
    """Un ETF: esito di ogni acquisto settimanale tenuto 1, 2 o 3 anni; e confronto fra restare sempre dentro e stare dentro solo sopra la media a 200 (deciso ogni settimana, eseguito il giorno dopo)."""
    out = {"hold": {}, "st": {}}
    for y, h in HOLD.items():
        R = [(c[i + h] / c[i] - 1) * 100 for i in range(0, len(c) - h, step)]
        if len(R) >= 50: out["hold"][y] = R
    S = {"su": [], "giu": []}; ps = [0.0]
    for x in c: ps.append(ps[-1] + x)
    for i in range(200, len(c) - 61, step):
        up = c[i] > (ps[i + 1] - ps[i - 199]) / 200; e = c[i + 1]; w = c[i + 1:i + 62]
        S["su" if up else "giu"].append(((w[-1] / e - 1) * 100, (min(w) / e - 1) * 100))
    out["st"] = S
    if len(c) < 1260: return out
    def dd(v):
        pk, worst = v[0], 0.0
        for x in v: pk = max(pk, x); worst = min(worst, x / pk - 1)
        return worst * 100
    a, r, inside, n = [1.0], [1.0], None, 0
    for i in range(200, len(c) - 1):
        g = c[i + 1] / c[i]; a.append(a[-1] * g)
        if (i - 200) % step == 0: want = c[i - 1] > (ps[i] - ps[i - 200]) / 200          # decide sulla chiusura di ieri
        v = r[-1]
        if want != inside:
            if inside is not None or want: v *= 1 - COSTO; n += 1
            inside = want
        r.append(v * g if inside else v)
    yrs = (len(a) - 1) / 252
    out["str"] = {"hold": ((a[-1] ** (1 / yrs) - 1) * 100, dd(a)), "sma": ((r[-1] ** (1 / yrs) - 1) * 100, dd(r)), "sw": n / yrs, "y": yrs}
    return out

def etf_test(series):
    res = {}; q = lambda a, p: sorted(a)[min(len(a) - 1, int(len(a) * p))]
    for g, (label, T) in ETF_G.items():
        P = {t: etf_one(series[t]["c"]) for t in T if t in series and len(series[t]["c"]) >= 500}
        if not P: continue
        o = {"label": label, "n": len(P), "from": min(series[t]["d"][0] for t in P), "t": sorted(P), "hold": {}, "st": {}}
        for y in HOLD:
            L = [v["hold"][y] for v in P.values() if y in v["hold"]]
            if L: o["hold"][y] = {"n": len(L), "pos": round(sum(100 * sum(1 for x in a if x > 0) / len(a) for a in L) / len(L)), "med": round(sum(q(a, .5) for a in L) / len(L), 1),
                                  "bad": round(sum(q(a, .05) for a in L) / len(L), 1), "min": round(min(min(a) for a in L), 1)}
        for s in ("su", "giu"):
            L = [v["st"][s] for v in P.values() if len(v["st"][s]) >= 30]
            if L: o["st"][s] = {"avg": round(sum(sum(x[0] for x in a) / len(a) for a in L) / len(L), 2), "drop": round(sum(100 * sum(1 for x in a if x[1] <= -10) / len(a) for a in L) / len(L), 1)}
        L = [v["str"] for v in P.values() if "str" in v]
        if L:
            m = lambda f: round(sum(f(x) for x in L) / len(L), 1)
            o["str"] = {"n": len(L), "hr": m(lambda x: x["hold"][0]), "hd": m(lambda x: x["hold"][1]), "sr": m(lambda x: x["sma"][0]), "sd": m(lambda x: x["sma"][1]), "sw": m(lambda x: x["sw"]), "win": sum(1 for x in L if x["sma"][0] > x["hold"][0])}
        res[g] = o
        print(f"[etf] {label}: {len(P)} dal {o['from']} | tenere {o['hold']} | sopra/sotto media 200 a 60 sedute {o['st']} | sempre dentro o regola {o.get('str')}")
    return res

def etf_series():
    import yfinance as yf
    out = {}
    for t in sorted({t for _, T in ETF_G.values() for t in T}):
        try:
            df = yf.Ticker(t).history(period="max", interval="1d", auto_adjust=True).dropna(subset=["Close"])
            c = [float(x) for x in df["Close"]]; d = [x.strftime("%Y-%m-%d") for x in df.index]
            if len(c) >= 500 and min(c) > 0 and max(max(a / b, b / a) for a, b in zip(c, c[1:])) < 1.45: out[t] = {"c": c, "d": d}      # salti impossibili = dato sbagliato, si scarta
            else: print(f"[etf] {t} scartato ({len(c)} sedute)")
        except Exception as e: print(f"[etf] {t}: {type(e).__name__}", file=sys.stderr)
        time.sleep(.3)
    return out

def main():
    uni = scan.build_universe([])
    stocks = [t for t, n, s in uni if s != "ETF"]
    random.Random(7).shuffle(stocks); stocks = stocks[:MAXN]
    import yfinance as yf
    series = {}
    for tick in [["SPY"]] + [stocks[i:i + 100] for i in range(0, len(stocks), 100)]:
        for attempt in range(2):
            try:
                df = yf.download(tick, period="5y", interval="1d", auto_adjust=True, group_by="ticker", threads=True, progress=False)
                import pandas as pd
                multi = isinstance(df.columns, pd.MultiIndex)
                for t in tick:
                    sub = (df[t] if multi else df).dropna(subset=["Close", "High", "Low", "Volume"])
                    if len(sub) < 600: continue
                    series[t] = {"c": [float(x) for x in sub["Close"]], "o": [float(x) if x == x else 0.0 for x in sub["Open"]], "h": [float(x) for x in sub["High"]], "l": [float(x) for x in sub["Low"]],
                                 "v": [int(x) for x in sub["Volume"]], "d": [d.strftime("%Y-%m-%d") for d in sub.index]}
                break
            except Exception as e:
                print(f"[backtest] {tick[:2]} tentativo {attempt + 1}: {e}", file=sys.stderr); time.sleep(5)
    if "SPY" not in series or len(series) < 100:
        print("Dati insufficienti, backtest non aggiornato.", file=sys.stderr); sys.exit(1)
    try: etf = etf_test(etf_series())
    except Exception as e: etf = {}; print(f"[etf] test non riuscito: {type(e).__name__}: {e}", file=sys.stderr)
    st = states_summary(states(series))
    for g, v in st["rules"].items():
        for h in HZ:
            a = v.get(str(h))
            if a: print(f"[stati] {g:12s} {h:2d} sedute | n {a['n']:6d} sett {a['w']:3d} | batte {a['beat']:4.1f}% | media {a['avg']:+.2f} mediana {a['med']:+.2f} | settimane vinte {a['won']}% | meta1 {a['h1'] and a['h1']['avg']} meta2 {a['h2'] and a['h2']['avg']} | anni {a['yr']} | regimi { {r: z and z['avg'] for r, z in a['reg'].items()} }")
    obs = run(series)
    tab = summarize(obs)
    for g, v in tab.items(): print(f"[setup] {g:9s} n {v['tot']['n']:6d} | vinti {v['tot'].get('win')}% | R {v['tot'].get('avgR')} | contro S&P stessi giorni {v['tot'].get('excess')} | per anno {v['yr']}")
    res = {"updated": datetime.now(timezone.utc).isoformat(), "tickers": len(series) - 1, "obs": len(obs),
           "from": series["SPY"]["d"][WARM], "to": series["SPY"]["d"][-1], "horizon": HORIZON, "v": 3, "states": st, "etf": etf, "setups": tab}
    OUT.parent.mkdir(exist_ok=True); OUT.write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")))
    if scan.cloud_ready(): scan.cloud_put("backtest", "latest", res)
    print(f"OK backtest: {res['tickers']} titoli, {res['obs']} osservazioni, {res['from']} → {res['to']}")

if __name__ == "__main__":
    main()
