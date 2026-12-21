"""Prova dal vivo dei segnali: la barra di oggi (ancora in corso) non deve mai servire a misurare un risultato."""
import sys, os, datetime as dt
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scanner'))
import scan
ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and c
U = lambda y, mo, d, h, mi=0: dt.datetime(y, mo, d, h, mi, tzinfo=dt.timezone.utc)
bc = scan.bar_complete
chk(bc('NVDA', '2026-12-18', U(2026, 12, 21, 7)) is True, 'barra di venerdi, lunedi mattina: definitiva')
chk(bc('NVDA', '2026-12-21', U(2026, 12, 21, 15, 7)) is False, 'USA lunedi 15:07 UTC (seduta in corso): barra di oggi NON definitiva')
chk(bc('NVDA', '2026-12-21', U(2026, 12, 21, 21, 7)) is False, 'USA lunedi 21:07 UTC (7 minuti dopo la chiusura): ancora in attesa')
chk(bc('NVDA', '2026-12-21', U(2026, 12, 21, 22, 7)) is True, 'USA lunedi 22:07 UTC: definitiva')
chk(bc('ENI.MI', '2026-12-21', U(2026, 12, 21, 9, 7)) is False and bc('ENI.MI', '2026-12-21', U(2026, 12, 21, 16, 50)) is True, 'Milano: in corso alle 10:07, definitiva dopo le 17:45')
chk(bc('BTC-USD', '2026-12-21', U(2026, 12, 21, 23, 0)) is False and bc('BTC-USD', '2026-12-20', U(2026, 12, 21, 0, 5)) is True, 'cripto: conta solo il giorno gia finito')
chk(bc('ABB.ST', '2026-12-21', U(2026, 12, 21, 15, 0)) is False and bc('ABB.ST', '2026-12-21', U(2026, 12, 21, 17, 0)) is True, 'Stoccolma: regole della sua borsa')
chk(bc('NVDA', '2026-12-22', U(2026, 12, 21, 12)) is False, 'data nel futuro: non definitiva')
# serie sintetica: segnale il 14/12, la 5a seduta dopo e' il 21/12
days = ['2026-12-11', '2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']
def mk(c): return {"c": c, "l": [x * 0.99 for x in c], "d": days}
ser = mk([100, 100, 101, 102, 103, 104, 106])           # il 21/12 e' a 106 (+6%)
rows = {"AAA": {"t": "AAA", "s": "Tech", "sc": {"signal": "NO", "total": 50}, "m": {"price": 106, "atr": 2}, "ser": ser},
        "SPY": {"t": "SPY", "s": "ETF", "sc": {"signal": "NO", "total": 50}, "m": {"price": 100, "atr": 1}, "ser": mk([100, 100, 100, 100, 100, 100, 100])}}
doc = {"log": [{"t": "AAA", "d": "2026-12-14", "p": 99.0, "sc": 90, "ac": "Azioni", "rg": "x", "r": 0.04, "res": {}}]}
r1 = scan.signals_update(doc, rows, "x", now=U(2026, 12, 21, 15, 7))          # seduta in corso
e = r1["log"][0]
chk(e["res"] == {}, '15:07 UTC del 21/12: il 5o giorno NON viene misurato con la barra parziale')
chk(e["p"] == 100.0, 'prezzo d\'ingresso riportato alla chiusura del 14/12 (100,0) invece di quello di meta seduta')
chk(r1["summary"]["5"] is None, 'nessun riepilogo finche non c e un risultato vero')
doc2 = {"log": [dict(x) for x in r1["log"]]}
r2 = scan.signals_update(doc2, rows, "x", now=U(2026, 12, 21, 22, 7))         # dopo la chiusura USA
e = r2["log"][0]
chk(e["res"].get("5") and e["res"]["5"][0] == 6.0 and e["res"]["5"][1] == 6.0, '22:07 UTC: risultato a 5 sedute +6,0%% e +6,0%% sull S&P (%s)' % e["res"].get("5"))
chk(r2["summary"]["5"] and r2["summary"]["5"]["n"] == 1, 'riepilogo con 1 caso')
# nuovo segnale a seduta in corso: non si registra; a seduta finita si
rows["BBB"] = {"t": "BBB", "s": "Tech", "sc": {"signal": "ENTRA", "total": 88}, "m": {"price": 50, "atr": 1}, "ser": {"c": [48, 49, 50], "l": [47, 48, 49], "d": ['2026-12-17', '2026-12-18', '2026-12-21']}}
a = scan.signals_update({"log": []}, rows, "x", now=U(2026, 12, 21, 15, 7))
chk(not any(x["t"] == "BBB" for x in a["log"]), 'segnale con barra di oggi in corso: non registrato')
b = scan.signals_update({"log": []}, rows, "x", now=U(2026, 12, 21, 22, 7))
chk(any(x["t"] == "BBB" and x["d"] == "2026-12-21" for x in b["log"]), 'a seduta finita: registrato con la data del giorno')
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
