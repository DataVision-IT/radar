"""Prova storica dei bilanci: in ogni giorno si usa solo ciò che era già depositato."""
import sys, os, random, math
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scanner'))
import prova_bilanci as P, backtest as B, pandas as pd
from datetime import date
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
q = lambda s, e, v, f: {"start": s, "end": e, "val": v, "filed": f}; ist = lambda e, v, f: {"end": e, "val": v, "filed": f}
def facts(k=1.0): return {"facts": {"us-gaap": {n: {"units": {"USD": L}} for n, L in {
 "Revenues": [q("2022-01-01", "2022-12-31", 100, "2023-02-20"), q("2023-01-01", "2023-12-31", 120, "2024-02-20"), q("2023-01-01", "2023-03-31", 25, "2023-05-05"), q("2024-01-01", "2024-03-31", 40, "2024-05-05"), q("2022-01-01", "2022-12-31", 90, "2024-06-30")],
 "GrossProfit": [q("2022-01-01", "2022-12-31", 50, "2023-02-20"), q("2023-01-01", "2023-12-31", 60, "2024-02-20"), q("2023-01-01", "2023-03-31", 12, "2023-05-05"), q("2024-01-01", "2024-03-31", 24, "2024-05-05")],
 "NetIncomeLoss": [q("2022-01-01", "2022-12-31", -5, "2023-02-20"), q("2023-01-01", "2023-12-31", 10, "2024-02-20"), q("2023-01-01", "2023-03-31", 1, "2023-05-05"), q("2024-01-01", "2024-03-31", 6, "2024-05-05")],
 "Assets": [ist("2022-12-31", 200, "2023-02-20"), ist("2023-12-31", 200, "2024-02-20"), ist("2024-03-31", 240, "2024-05-05")],
 "CashAndCashEquivalentsAtCarryingValue": [ist("2022-12-31", 20, "2023-02-20"), ist("2023-12-31", 50, "2024-02-20"), ist("2024-03-31", 55, "2024-05-05")], "LongTermDebt": [ist("2023-12-31", 30, "2024-02-20"), ist("2024-03-31", 30, "2024-05-05")]}.items()}}}
raw = P.prune(facts()); a = P.snapshot(raw, date(2024, 2, 19)); b = P.snapshot(raw, date(2024, 2, 20)); c = P.snapshot(raw, date(2024, 5, 6))
chk(a["ni"] == -5 and b["ni"] == 10 and b["f"]["rev"] == 20.0 and b["f"]["cash"], "il giorno prima del deposito vede ancora il bilancio vecchio (%s poi %s)" % (a["ni"], b["ni"]))
chk(c["ni"] == 15 and c["f"]["rev"] == 60.0 and abs(c["gpa"] - 72 / 240) < 1e-9, "ultimi 12 mesi: anno + trimestre - stesso trimestre dell'anno prima (%s)" % c)
chk(P.snapshot(raw, date(2024, 6, 1))["f"] == c["f"] and P.snapshot(P.prune({}), date(2024, 1, 1))["f"] is None, "la rettifica successiva non si vede prima; dati assenti: niente")
tl = P.timeline(raw, "2024-01-01"); chk([d for d, _ in tl] == ["2023-05-06", "2024-02-21", "2024-05-06", "2024-07-01"], "i dati valgono dal giorno dopo il deposito")
raw2 = P.prune({"facts": {"us-gaap": {**facts()["facts"]["us-gaap"], "WeightedAverageNumberOfDilutedSharesOutstanding": {"units": {"shares": [q("2023-01-01", "2023-12-31", 10, "2024-02-20")]}}, "NetCashProvidedByUsedInOperatingActivities": {"units": {"USD": [q("2023-01-01", "2023-12-31", 30, "2024-02-20")]}}, "PaymentsToAcquirePropertyPlantAndEquipment": {"units": {"USD": [q("2023-01-01", "2023-12-31", 12, "2024-02-20")]}}}}})
o = P.snapshot(raw2, date(2024, 2, 21)); chk(o["az"] == (10.0, "2024-02-20") and o["fcf"] == 18 and abs(o["gmy"] - .5) < 1e-9, "azioni, cassa libera e margine (%s)" % (o,))
se = {"p": [4e7], "sp": [("2024-01-10", 3.0), ("2024-06-10", 10.0)]}; chk(P.valore(se, 0, o["az"]) == 4e7 * 100, "frazionamento dopo il deposito: conta una volta sola, quello di prima no")
rnd = random.Random(3); D = [d.strftime('%Y-%m-%d') for d in pd.bdate_range('2022-01-03', periods=620)]; ser, TL = {}, {}
def mk(mu):
    x = [100.0]
    for _ in D[1:]: x.append(x[-1] * math.exp(rnd.gauss(mu, .015)))
    return {'c': x, 'h': [v * 1.01 for v in x], 'l': [v * .99 for v in x], 'v': [10**7] * len(x), 'd': D}
ser['SPY'] = mk(.0003)
for i in range(120):
    g = i % 2 == 0; ser['T%d' % i] = mk(.0012 if g else -.0012); snap = {"f": {"rev": 40 if g else -10, "gm": 70 if g else 20, "cash": g}, "ni": 1 if g else -1, "gpa": .5 + i / 1000 if g else .1, "cfo": .2 if g else -.1}; TL['T%d' % i] = [(d, snap) for d in D[::100]]
for t, tl in TL.items():
    g = int(t[1:]) % 2 == 0; ser[t]["p"] = ser[t]["c"]
    for _, z in tl: z.update(az=(1e9, "2020-01-01"), ni=5e9 if g else -1e9, fcf=4e9 if g else -1e9, gmy=.6 if g else .2)
r = B.states_summary(P.weeks(ser, TL, settori={t: "35" for t in TL}), P.RULES, ymin=8)["rules"]; chk(r["val_a"]["20"]["avg"] > 1 and r["val_b"]["20"]["avg"] < -1 and r["fcf_a"]["20"]["avg"] > 1 and r["set_a"]["20"]["avg"] > 1 and r["set_b"]["20"]["avg"] < -1, "prezzo, cassa libera e settore: se contano, la prova se ne accorge")
r = B.states_summary(P.weeks(ser, TL), P.RULES, ymin=8)["rules"]
chk(r["b_alti"]["20"]["avg"] > 1 and r["b_bassi"]["20"]["avg"] < -1 and r["utile"]["20"]["beat"] > 60, "se i bilanci contano, la prova se ne accorge (%s, %s)" % (r["b_alti"]["20"]["avg"], r["b_bassi"]["20"]["avg"]))
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
