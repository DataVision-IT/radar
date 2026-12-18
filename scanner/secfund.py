"""Fondamentali dai bilanci ufficiali depositati alla SEC (data.sec.gov, gratuiti, senza chiave).

Restituisce lo stesso formato di Yahoo, {"rev": crescita ricavi %, "gm": margine lordo %, "cash": cassa > debito}, più "src": "sec".
Regole SEC (Accessing EDGAR Data): User-Agent con nome e email, massimo 10 richieste al secondo (qui ~6).
Solo società americane che depositano in US-GAAP. Se qualcosa non torna restituisce None e lo scanner usa Yahoo.

Come si calcola (e dove differisce da Yahoo):
- Crescita ricavi: ultimo trimestre contro lo stesso trimestre dell'anno prima; se l'ultimo documento è il bilancio annuale (il quarto
  trimestre non viene depositato da solo), anno contro anno. Yahoo usa sempre l'ultimo trimestre.
- Margine lordo: utile lordo / ricavi dello stesso periodo; se manca l'utile lordo, ricavi meno costo del venduto. Banche e assicurazioni di solito non lo hanno: None.
- Cassa contro debito: ultimo stato patrimoniale. Cassa = liquidità più investimenti a breve; debito = debito finanziario (senza leasing operativi,
  che Yahoo a volte include): i casi al limite possono dare un risultato diverso.
"""
import gzip, json, re, sys, time, urllib.request
from datetime import date, datetime

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{:010d}.json"
RATE_SLEEP = 0.17          # ~6 richieste al secondo
MAX_STALE_DAYS = 460       # un bilancio più vecchio di così: la società non deposita più o ha cambiato forma, meglio non usarlo

REV = ["RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax", "Revenues", "SalesRevenueNet", "SalesRevenueGoodsNet", "SalesRevenueServicesNet"]
GP = ["GrossProfit"]
COST = ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold", "CostOfServices"]
CASH = ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "Cash"]
SHORT_INV = ["MarketableSecuritiesCurrent", "ShortTermInvestments", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"]
DEBT_TOTAL = ["LongTermDebt"]
DEBT_LT = ["LongTermDebtNoncurrent", "LongTermNotesPayable", "ConvertibleNotesPayableNoncurrent"]


def _d(s):
    try: return datetime.strptime(str(s)[:10], "%Y-%m-%d").date()
    except (ValueError, TypeError): return None


def _entries(gaap, tag):
    """Valori in USD di un concetto, senza doppioni: per ogni periodo vale il deposito più recente (rettifiche comprese)."""
    node = gaap.get(tag) if isinstance(gaap, dict) else None
    out = {}
    for e in ((node or {}).get("units") or {}).get("USD") or []:
        if not isinstance(e, dict): continue
        end, start, val = _d(e.get("end")), _d(e.get("start")), e.get("val")
        if end is None or not isinstance(val, (int, float)) or isinstance(val, bool): continue
        k = (start, end)
        if k not in out or str(e.get("filed", "")) >= out[k][1]: out[k] = (float(val), str(e.get("filed", "")))
    return {k: v[0] for k, v in out.items()}


def _best(gaap, tags, durata=None):
    """Tra i concetti alternativi sceglie quello con il dato più recente (le società cambiano etichetta nel tempo)."""
    best, best_end = {}, None
    for t in tags:
        ent = _entries(gaap, t)
        if durata == "periodo": ent = {k: v for k, v in ent.items() if k[0] is not None}
        elif durata == "istante": ent = {k: v for k, v in ent.items() if k[0] is None}
        if not ent: continue
        e = max(k[1] for k in ent)
        if best_end is None or e > best_end: best, best_end = ent, e
    return best


def _giorni(k): return (k[1] - k[0]).days if k[0] else None


def _near(ent, start_ref, end_ref, tol=4):
    for (s, e), v in ent.items():
        if s and abs((s - start_ref).days) <= tol and abs((e - end_ref).days) <= tol: return v
    return None


def _prior(ent, k, lo, hi, tol=20):
    """Lo stesso periodo dell'anno prima."""
    for (s, e), v in ent.items():
        d = _giorni((s, e))
        if d is None or not (lo <= d <= hi): continue
        if abs((e - k[1]).days + 365) <= tol: return v
    return None


def _debito(at):
    """Debito finanziario: totale del debito a lungo (quota corrente compresa) più prestiti a breve e carta commerciale.
    Se non c'è il totale: parte a lungo + quota corrente (DebtCurrent include già i prestiti a breve)."""
    tot = at(DEBT_TOTAL)
    if tot is not None:
        return tot + (at(["ShortTermBorrowings"]) or 0) + (at(["CommercialPaper"]) or 0)
    lt = at(DEBT_LT)
    cur = at(["LongTermDebtCurrent"])
    if cur is not None:
        return (lt or 0) + cur + (at(["ShortTermBorrowings"]) or 0) + (at(["CommercialPaper"]) or 0)
    return (lt or 0) + (at(["DebtCurrent"]) or (at(["ShortTermBorrowings"]) or 0) + (at(["CommercialPaper"]) or 0))


def fund_from_facts(facts, today=None):
    """facts: risposta di companyfacts. Ritorna {"rev","gm","cash","src"} oppure None."""
    gaap = ((facts or {}).get("facts") or {}).get("us-gaap") if isinstance(facts, dict) else None
    if not isinstance(gaap, dict): return None
    today = today or date.today()
    rev = _best(gaap, REV, "periodo")
    if not rev: return None
    trim = {k: v for k, v in rev.items() if 80 <= _giorni(k) <= 100}
    anno = {k: v for k, v in rev.items() if 350 <= _giorni(k) <= 380}
    qk = max(trim, key=lambda k: k[1]) if trim else None
    ak = max(anno, key=lambda k: k[1]) if anno else None
    if ak and (not qk or ak[1] >= qk[1]): base, lo, hi, pool = ak, 350, 380, anno
    elif qk: base, lo, hi, pool = qk, 80, 100, trim
    else: return None
    if (today - base[1]).days > MAX_STALE_DAYS: return None
    prima = _prior(pool, base, lo, hi)
    cur = rev[base]
    if not prima or prima <= 0 or cur < 0: return None
    crescita = (cur / prima - 1) * 100
    # margine lordo sullo stesso periodo dei ricavi
    gp = _near(_best(gaap, GP, "periodo"), base[0], base[1])
    if gp is None:
        costo = _near(_best(gaap, COST, "periodo"), base[0], base[1])
        gp = cur - costo if costo is not None else None
    if gp is None or cur <= 0: return None
    margine = gp / cur * 100
    if not (-200 <= margine <= 100): return None
    # cassa e debito all'ultimo stato patrimoniale
    cassa_e = _best(gaap, CASH, "istante")
    if not cassa_e: return None
    fine = max(k[1] for k in cassa_e)
    if (today - fine).days > MAX_STALE_DAYS: return None
    at = lambda tags: (lambda ent: ent.get((None, fine)) if ent else None)(_best(gaap, tags, "istante"))
    cassa = (cassa_e.get((None, fine)) or 0) + (at(SHORT_INV) or 0)
    debito = _debito(at)
    return {"rev": round(crescita, 1), "gm": round(margine, 1), "cash": bool(cassa > debito), "src": "sec"}


# ---------- rete ----------
class Sec:
    def __init__(self, ua, aprire=None, pausa=RATE_SLEEP):
        self.ua, self.pausa, self._open = ua, pausa, aprire or urllib.request.urlopen
        self.cik = None; self.fatti = 0

    def _get(self, url):
        req = urllib.request.Request(url, headers={"User-Agent": self.ua, "Accept-Encoding": "gzip"})
        time.sleep(self.pausa)
        with self._open(req, timeout=60) as r:
            raw = r.read()
            if raw[:2] == b"\x1f\x8b": raw = gzip.decompress(raw)
            return json.loads(raw.decode("utf-8"))

    def carica_cik(self):
        d = self._get(TICKERS_URL)
        self.cik = {}
        for v in (d.values() if isinstance(d, dict) else []):
            try: self.cik.setdefault(str(v["ticker"]).upper(), int(v["cik_str"]))
            except (KeyError, TypeError, ValueError): continue

    def fund(self, ticker):
        if self.cik is None: self.carica_cik()
        c = self.cik.get(str(ticker).upper())
        if not c: return None
        self.fatti += 1
        return fund_from_facts(self._get(FACTS_URL.format(c)))


def crea(ua):
    """None se manca lo User-Agent (nome e email): senza non si interroga la SEC."""
    ua = (ua or "").strip()
    return Sec(ua) if "@" in ua else None
