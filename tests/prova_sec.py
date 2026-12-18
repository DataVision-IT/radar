"""Bilanci SEC: calcolo da dati nel formato di data.sec.gov (ricavi di Apple reali, il resto costruito), casi limite, rete simulata."""
import sys, os, json, gzip
from datetime import date
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scanner'))
import secfund as sf
ok = True
def chk(c, m):
    global ok
    print(('ok   ' if c else 'FAIL ') + m); ok = ok and c

def ent(start, end, val, filed='2026-08-01'):
    d = {"end": end, "val": val, "filed": filed, "form": "10-Q"}
    if start: d["start"] = start
    return d
def tag(*ents): return {"units": {"USD": list(ents)}}

# Ricavi reali di Apple (data.sec.gov, concetto RevenueFromContractWithCustomerExcludingAssessedTax)
REV_Q = [ent("2025-03-30", "2025-06-28", 94036e6), ent("2025-03-30", "2025-06-28", 94036e6, "2026-07-31"),   # doppione: stesso periodo, deposito diverso
         ent("2025-09-28", "2025-12-27", 143756e6), ent("2025-12-28", "2026-03-28", 111184e6),
         ent("2025-09-28", "2026-03-28", 254940e6), ent("2025-09-28", "2026-06-27", 364357e6), ent("2026-03-29", "2026-06-27", 109417e6)]
REV_A = [ent("2024-09-29", "2025-09-27", 416161e6), ent("2025-09-28", "2026-09-26", 478834e6)]
GP_Q = [ent("2026-03-29", "2026-06-27", 54770e6), ent("2025-12-28", "2026-03-28", 54781e6)]
BS = lambda d, v: ent(None, d, v)

def facts(rev, gp=None, cost=None, cash=None, inv=None, debt=None, extra=None):
    g = {"RevenueFromContractWithCustomerExcludingAssessedTax": tag(*rev)}
    if gp: g["GrossProfit"] = tag(*gp)
    if cost: g["CostOfRevenue"] = tag(*cost)
    if cash is not None: g["CashAndCashEquivalentsAtCarryingValue"] = tag(BS("2026-06-27", cash))
    if inv is not None: g["MarketableSecuritiesCurrent"] = tag(BS("2026-06-27", inv))
    for k, v in (debt or {}).items(): g[k] = tag(BS("2026-06-27", v))
    g.update(extra or {})
    return {"facts": {"us-gaap": g}}

T = date(2026, 12, 18)
# 1) percorso trimestrale (prima del bilancio annuale): 109.417 contro 94.036 = +16,4%; margine 54.770/109.417 = 50,1%
f = sf.fund_from_facts(facts(REV_Q, GP_Q, cash=30e9, inv=60e9, debt={"LongTermDebt": 90e9}), date(2026, 8, 20))
chk(f and f["rev"] == 16.4 and f["gm"] == 50.1 and f["src"] == "sec", f'trimestre: {f}')
chk(f["cash"] is False, 'cassa+investimenti (90) non supera il debito (90): False')
f2 = sf.fund_from_facts(facts(REV_Q, GP_Q, cash=30e9, inv=61e9, debt={"LongTermDebt": 90e9}), date(2026, 8, 20))
chk(f2["cash"] is True, 'cassa+investimenti (91) supera il debito (90): True')
# 2) percorso annuale (dopo il 10-K): 478.834 contro 416.161 = +15,1%
GP_A = [ent("2025-09-28", "2026-09-26", 478834e6 * 0.47)]
f = sf.fund_from_facts(facts(REV_Q + REV_A, GP_Q + GP_A, cash=1e9, debt={}), T)
chk(f and f["rev"] == 15.1 and f["gm"] == 47.0 and f["cash"] is True, f'annuale: {f}')
# 3) senza utile lordo ma con costo del venduto
f = sf.fund_from_facts(facts(REV_Q, None, cost=[ent("2026-03-29", "2026-06-27", 60000e6)], cash=1e9), date(2026, 8, 20))
chk(f and f["gm"] == 45.2, f'margine dal costo del venduto: {f and f["gm"]}')
# 4) niente margine -> None (si userà Yahoo)
chk(sf.fund_from_facts(facts(REV_Q, None, cash=1e9), date(2026, 8, 20)) is None, 'senza utile lordo né costo: None')
# 5) niente anno prima -> None
chk(sf.fund_from_facts(facts([ent("2026-03-29", "2026-06-27", 109417e6)], GP_Q, cash=1e9), date(2026, 8, 20)) is None, 'senza il trimestre dell\'anno prima: None')
# 6) bilancio troppo vecchio
chk(sf.fund_from_facts(facts(REV_Q, GP_Q, cash=1e9), date(2028, 6, 1)) is None, 'bilancio vecchio di oltre 15 mesi: None')
# 7) senza cassa
chk(sf.fund_from_facts(facts(REV_Q, GP_Q), date(2026, 8, 20)) is None, 'senza cassa: None')
# 8) debito senza totale: parte a lungo + quota corrente; DebtCurrent non si somma ai prestiti a breve
f = sf.fund_from_facts(facts(REV_Q, GP_Q, cash=50e9, debt={"LongTermDebtNoncurrent": 40e9, "LongTermDebtCurrent": 9e9, "ShortTermBorrowings": 2e9}), date(2026, 8, 20))
chk(f["cash"] is False, 'debito 40+9+2 = 51 > cassa 50: False')
f = sf.fund_from_facts(facts(REV_Q, GP_Q, cash=50e9, debt={"LongTermDebtNoncurrent": 40e9, "DebtCurrent": 9e9, "ShortTermBorrowings": 9e9}), date(2026, 8, 20))
chk(f["cash"] is True, 'DebtCurrent già comprende i prestiti a breve: 49 < 50 -> True')
# 9) etichetta alternativa dei ricavi: vince quella più recente
vecchio = {"SalesRevenueNet": tag(ent("2018-03-31", "2018-06-30", 1.0))}
f = sf.fund_from_facts(facts(REV_Q, GP_Q, cash=1e9, extra=vecchio), date(2026, 8, 20))
chk(f and f["rev"] == 16.4, 'tra etichette alternative sceglie la più recente')
# 10) dati ostili o incompleti: mai eccezioni
brutti = [None, {}, [], "x", {"facts": None}, {"facts": {"us-gaap": []}}, {"facts": {"us-gaap": {"Revenues": None}}},
          {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [None, 5, {"end": "ieri", "val": "boh"}, {"end": "2026-06-30", "start": "2026-04-01", "val": True}]}}}}},
          {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [{"end": "2026-06-30", "start": "2026-04-01", "val": 1e308 * 10}]}}}}}]
errori = 0
for b in brutti:
    try: r = sf.fund_from_facts(b, T); errori += 0 if r is None else 1
    except Exception as e: errori += 1; print('  eccezione', type(e).__name__, e)
chk(errori == 0, 'dati ostili o incompleti: sempre None, nessuna eccezione')
# 11) ricavi negativi o margine impossibile
chk(sf.fund_from_facts(facts(REV_Q, [ent("2026-03-29", "2026-06-27", 999999e9)], cash=1e9), date(2026, 8, 20)) is None, 'margine impossibile: None')

# 12) rete simulata
class Ris:
    def __init__(s, d, gz=False):
        s.b = json.dumps(d).encode(); s.b = gzip.compress(s.b) if gz else s.b
    def read(s): return s.b
    def __enter__(s): return s
    def __exit__(s, *a): pass
visti = []
def finto(req, timeout=0):
    visti.append((req.full_url, req.get_header('User-agent')))
    if 'company_tickers' in req.full_url: return Ris({"0": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple"}, "1": {"cik_str": 1067983, "ticker": "BRK-B"}, "2": {"bad": 1}}, gz=True)
    return Ris(facts(REV_Q, GP_Q, cash=1e9), gz=True)
c = sf.crea("TradingRadar Mario Rossi mario@example.com"); c._open = finto; c.pausa = 0
chk(sf.crea("") is None and sf.crea("senza email") is None and sf.crea(None) is None, 'senza User-Agent con email non si interroga la SEC')
r = c.fund("aapl")
chk(r and r["src"] == "sec" and any('CIK0000320193.json' in u for u, _ in visti), 'ticker -> CIK -> bilancio (anche con gzip)')
chk(all('mario@example.com' in (ua or '') for _, ua in visti), 'ogni richiesta dichiara nome ed email')
n = len(visti)
chk(c.fund("ZZZZ") is None and len(visti) == n, 'ticker sconosciuto: nessuna richiesta')
chk(c.cik.get("BRK-B") == 1067983 and "AAPL" in c.cik and len(c.cik) == 2, 'mappa ticker robusta alle righe rotte')
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
