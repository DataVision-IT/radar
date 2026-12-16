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
STEP, HORIZON, WARM, MAXN = 5, 60, 252, 600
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
    obs = run(series)
    res = {"updated": datetime.now(timezone.utc).isoformat(), "tickers": len(series) - 1, "obs": len(obs),
           "from": series["SPY"]["d"][WARM], "to": series["SPY"]["d"][-1], "horizon": HORIZON, "setups": summarize(obs)}
    OUT.parent.mkdir(exist_ok=True); OUT.write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")))
    if scan.cloud_ready(): scan.cloud_put("backtest", "latest", res)
    print(f"OK backtest: {res['tickers']} titoli, {res['obs']} osservazioni, {res['from']} → {res['to']}")

if __name__ == "__main__":
    main()
