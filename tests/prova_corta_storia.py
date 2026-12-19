import sys, math, random
sys.path.insert(0, "scanner")
import scan
ok = True
def chk(c, m):
    global ok; print(("ok   " if c else "FAIL ") + m); ok = ok and c
chk(abs(scan.sma([10.0] * 25, 200) - 10.0) < 1e-9 and abs(scan.sma([1, 2, 3, 4], 2) - 3.5) < 1e-9, "media con meno sedute del periodo: media dei giorni disponibili")
random.seed(3)
def serie(n, p0=83.0):
    c = [p0]
    for _ in range(n - 1): c.append(max(1, c[-1] * (1 + random.uniform(-.03, .035))))
    return {"d": [f"2026-11-{(i % 28) + 1:02d}" for i in range(n)], "c": c, "h": [x * 1.01 for x in c], "l": [x * .99 for x in c], "v": [5e7] * n}
args = {"get_fund": lambda t: None, "next_earnings": lambda t: None}
uni = [("ANT", "Anthropic", "Tech/AI"), ("OLD", "Vecchia", "Tech/AI"), ("TINY", "Troppo nuova", "Tech/AI"), ("AT21", "Ventuno", "Tech/AI"), ("AT16", "Sedici", "Tech/AI"), ("AT15", "Quindici", "Tech/AI")]
ser = {"ANT": serie(25), "OLD": serie(260, 50.0), "TINY": serie(12), "AT21": serie(21), "AT16": serie(16), "AT15": serie(15)}
rows, mk = scan.analyse(ser, uni, {}, [], {}, args)
chk("ANT" in rows and "OLD" in rows and "TINY" not in rows and "AT15" not in rows and "AT21" in rows and "AT16" in rows, "ANT (25 sedute) analizzata, OLD sì, titoli con 12 e 15 sedute esclusi, 16 e 21 inclusi")
a = rows["ANT"]
chk(a["short"] and any("Quotata da poco" in d for d in a["ser"].get("dq", [])), "ANT ha l'avviso di storia breve")
chk(a["sc"]["signal"] != "ENTRA" and 0 <= a["sc"]["total"] <= 100, "ANT non può dare ENTRA (segnale %s, punteggio %s)" % (a["sc"]["signal"], a["sc"]["total"]))
chk(not rows["OLD"]["short"] and not rows["OLD"]["ser"].get("dq"), "titolo con storia lunga: nessun avviso")
chk(all(math.isfinite(v) for v in a["m"].values()), "metriche di ANT finite: sma200 %.2f, prezzo %.2f" % (a["m"]["sma200"], a["m"]["price"]))
import pandas as pd
idx = pd.bdate_range(end="2026-12-18", periods=21)
d = {"Open": [83 + i for i in range(21)], "High": [85 + i for i in range(21)], "Low": [82 + i for i in range(21)], "Close": [84 + i for i in range(21)], "Volume": [5e7] * 21}
df = pd.DataFrame(d, index=idx)
scan.STALE_DAYS = 10**6
out = scan.series_from_df(df, ["ANT"])
chk("ANT" in out and len(out["ANT"]["c"]) == 21, "download con 21 sedute: ANT passa i controlli di qualita (prima IndexError silenzioso)")
print("TUTTO OK" if ok else "ERRORI"); sys.exit(0 if ok else 1)
