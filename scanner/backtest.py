"""Backtest delle regole tecniche di TradingRadar sullo storico (5 anni).

Cosa misura: se in passato un titolo che mostrava un certo setup ha poi dato un rendimento migliore del caso,
con uno stop a 2 ATR e un target a 2R, diviso per regime di mercato.
Limiti, da leggere sempre: usa i titoli attuali degli indici (survivorship bias: i falliti non ci sono),
non include costi e tasse, testa solo la parte tecnica (i fondamentali storici non sono gratuiti), le osservazioni
sullo stesso titolo si sovrappongono. È una verifica di plausibilità delle regole, non una promessa.
"""
import json, math, os, random, statistics, sys, time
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
    """Entrata alla chiusura successiva; stop = 2 ATR, target = 2R. Restituisce (rendimento %, R, stop_colpito)."""
    e = s["c"][i + 1]; risk = 2 * atr
    if risk <= 0 or e <= 0: return None
    stop, tgt = e - risk, e + 2 * risk
    end = min(len(s["c"]) - 1, i + 1 + HORIZON)
    for k in range(i + 2, end + 1):
        if s["l"][k] <= stop: return (stop / e - 1) * 100, -1.0, True
        if s["h"][k] >= tgt: return (tgt / e - 1) * 100, 2.0, False
    x = s["c"][end]; return (x / e - 1) * 100, (x - e) / risk, False

def run(series, spy_t="SPY"):
    spy = series[spy_t]; sd = spy["d"]
    didx = {t: {d: i for i, d in enumerate(s["d"])} for t, s in series.items()}
    stocks = [t for t in series if t != spy_t and not t.startswith("^")]
    obs = []   # (setup, regime, ret, excess, R, stopHit)
    for q in range(WARM, len(sd) - HORIZON - 2, STEP):
        d = sd[q]; reg = spy_regime(spy["c"][:q + 1]); spy_ret = spy["c"][min(len(sd) - 1, q + 1 + HORIZON)] / spy["c"][q + 1] - 1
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
            ex = o[0] - spy_ret * 100
            for g in tags: obs.append((g, reg, o[0], ex, o[1], o[2]))
    return obs

def summarize(obs):
    def agg(rows):
        n = len(rows)
        if n < 30: return {"n": n}
        r = [x[2] for x in rows]; ex = [x[3] for x in rows]; R = [x[4] for x in rows]
        return {"n": n, "win": round(100 * sum(1 for v in r if v > 0) / n, 1), "med": round(statistics.median(r), 2),
                "excess": round(statistics.median(ex), 2), "avgR": round(sum(R) / n, 2), "stop": round(100 * sum(1 for x in rows if x[5]) / n, 1),
                "q": [round(v, 2) for v in statistics.quantiles(sorted(R), n=40, method="inclusive")]}   # 39 quantili di R: servono al simulatore dell'app
    out = {}
    for g in SETUPS:
        rows = [x for x in obs if x[0] == g]
        out[g] = {"label": SETUPS[g], "tot": agg(rows), "reg": {r: agg([x for x in rows if x[1] == r]) for r in ("rialzista", "cauto", "ribassista")}}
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

def states_summary(weeks):
    """Ogni settimana pesa uguale (minimo 3 titoli): così un giorno con tanti segnali non decide tutto. Prima metà e seconda metà separate: una regola vale solo se regge in entrambe."""
    out = {}; days = sorted({w[0] for w in weeks}); half = days[len(days) // 2] if days else ""
    def agg(W, g):
        X = [w[5][g] for w in W if g in w[5] and w[5][g][0] >= 3]
        if len(X) < 20: return None
        n = sum(x[0] for x in X)
        return {"w": len(X), "n": n, "beat": round(100 * sum(x[1] for x in X) / n, 1), "avg": round(sum(x[2] for x in X) / len(X), 2), "med": round(sum(x[3] for x in X) / len(X), 2),
                "won": round(100 * sum(1 for x in X if x[2] > 0) / len(X)), "pos": round(100 * sum(x[4] for x in X) / n)}
    for g in RULES:
        out[g] = {"label": RULES[g]}
        for h in HZ:
            W = [w for w in weeks if w[2] == h]; a = agg(W, g)
            if not a: continue
            a["h1"], a["h2"] = agg([w for w in W if w[0] < half], g), agg([w for w in W if w[0] >= half], g)
            ys = sorted({w[0][:4] for w in W}); yr = {y: agg([w for w in W if w[0][:4] == y], g) for y in ys}
            a["yr"] = {y: v["avg"] for y, v in yr.items() if v}; a["reg"] = {r: (lambda z: z and {"avg": z["avg"], "beat": z["beat"], "w": z["w"]})(agg([w for w in W if w[1] == r], g)) for r in ("rialzista", "cauto", "ribassista")}
            out[g][str(h)] = a
    return {"half": half, "weeks": len(days), "rules": out}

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
                    series[t] = {"c": [float(x) for x in sub["Close"]], "h": [float(x) for x in sub["High"]], "l": [float(x) for x in sub["Low"]],
                                 "v": [int(x) for x in sub["Volume"]], "d": [d.strftime("%Y-%m-%d") for d in sub.index]}
                break
            except Exception as e:
                print(f"[backtest] {tick[:2]} tentativo {attempt + 1}: {e}", file=sys.stderr); time.sleep(5)
    if "SPY" not in series or len(series) < 100:
        print("Dati insufficienti, backtest non aggiornato.", file=sys.stderr); sys.exit(1)
    st = states_summary(states(series))
    for g, v in st["rules"].items():
        for h in HZ:
            a = v.get(str(h))
            if a: print(f"[stati] {g:12s} {h:2d} sedute | n {a['n']:6d} sett {a['w']:3d} | batte {a['beat']:4.1f}% | media {a['avg']:+.2f} mediana {a['med']:+.2f} | settimane vinte {a['won']}% | meta1 {a['h1'] and a['h1']['avg']} meta2 {a['h2'] and a['h2']['avg']} | anni {a['yr']} | regimi { {r: z and z['avg'] for r, z in a['reg'].items()} }")
    obs = run(series)
    res = {"updated": datetime.now(timezone.utc).isoformat(), "tickers": len(series) - 1, "obs": len(obs),
           "from": series["SPY"]["d"][WARM], "to": series["SPY"]["d"][-1], "horizon": HORIZON, "states": st, "setups": summarize(obs)}
    OUT.parent.mkdir(exist_ok=True); OUT.write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")))
    if scan.cloud_ready(): scan.cloud_put("backtest", "latest", res)
    print(f"OK backtest: {res['tickers']} titoli, {res['obs']} osservazioni, {res['from']} → {res['to']}")

if __name__ == "__main__":
    main()
