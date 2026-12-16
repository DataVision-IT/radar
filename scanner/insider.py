"""Acquisti degli insider dalle comunicazioni Form 4 della SEC (EDGAR, gratuito e ufficiale).

Un acquisto di mercato aperto (codice P) fatto da amministratori o dirigenti con i propri soldi è uno dei segnali
anticipati più studiati; più persone che comprano nello stesso periodo ("cluster") pesano di più.
Regole SEC: User-Agent con nome e email, massimo 10 richieste al secondo (qui ne usiamo ~6).
"""
import json, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone

BASE = "https://www.sec.gov/Archives/"
KEEP_DAYS = 14
RATE_SLEEP = 0.17          # ~6 richieste/secondo
MAX_FETCH_PER_RUN = 2500   # budget per esecuzione: la cache si completa in 2-4 giri

def _get(url, ua):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")

def idx_url(d):
    return f"{BASE}edgar/daily-index/{d.year}/QTR{(d.month - 1)//3 + 1}/form.{d:%Y%m%d}.idx"

def parse_index(text):
    """Righe 'FORM  NOME AZIENDA  CIK  AAAAMMGG  edgar/data/.../ACCESSION.txt' -> percorsi dei Form 4 (non rettifiche)."""
    out, seen = [], set()
    for line in text.splitlines():
        parts = line.rstrip().rsplit(None, 3)
        if len(parts) != 4: continue
        front, cik, dt, path = parts
        if not (cik.isdigit() and len(dt) == 8 and dt.isdigit() and path.startswith("edgar/data/") and path.endswith(".txt")): continue
        if front.split(None, 1)[0] != "4": continue
        acc = path.rsplit("/", 1)[1]   # lo stesso Form 4 compare sotto l'emittente e sotto ogni dichiarante
        if acc in seen: continue
        seen.add(acc); out.append(path)
    return out

def _txt(el, path):
    n = el.find(path)
    return (n.text or "").strip() if n is not None and n.text else ""

def parse_form4(text):
    """Estrae gli acquisti di mercato aperto (codice P, acquisizione) da un Form 4."""
    m = re.search(r"<ownershipDocument>.*?</ownershipDocument>", text, re.S)
    if not m: return []
    try: root = ET.fromstring(m.group(0))
    except ET.ParseError: return []
    sym = _txt(root, "issuer/issuerTradingSymbol").upper().replace(".", "-")
    if not sym: return []
    owners = []
    for ro in root.findall("reportingOwner"):
        name = _txt(ro, "reportingOwnerId/rptOwnerName")
        rel = ro.find("reportingOwnerRelationship")
        title = _txt(rel, "officerTitle") if rel is not None else ""
        isdir = _txt(rel, "isDirector") in ("1", "true") if rel is not None else False
        isoff = _txt(rel, "isOfficer") in ("1", "true") if rel is not None else False
        owners.append((name, title or ("Director" if isdir else ("Officer" if isoff else "")), isoff, isdir))
    if not owners: return []
    name, role, isoff, isdir = owners[0]
    buys = []
    for tx in root.findall("nonDerivativeTable/nonDerivativeTransaction"):
        if _txt(tx, "transactionCoding/transactionCode") != "P": continue
        if _txt(tx, "transactionAmounts/transactionAcquiredDisposedCode/value") != "A": continue
        try:
            sh = float(_txt(tx, "transactionAmounts/transactionShares/value"))
            px = float(_txt(tx, "transactionAmounts/transactionPricePerShare/value") or 0)
        except ValueError:
            continue
        if sh <= 0 or px <= 0: continue
        buys.append({"t": sym, "o": name, "r": role, "off": isoff, "dir": isdir, "v": round(sh * px),
                     "d": _txt(tx, "transactionDate/value")[:10]})
    return buys

def update_cache(cache, ua, today=None, fetch=_get, sleep=time.sleep):
    """Aggiunge ai dati in cache i giorni mancanti (dal più recente), nel limite del budget di richieste."""
    today = today or datetime.now(timezone.utc).date()
    cache.setdefault("days", {})
    budget = MAX_FETCH_PER_RUN
    for back in range(1, KEEP_DAYS + 1):        # "oggi" non è completo: si parte da ieri
        d = today - timedelta(days=back)
        key = d.isoformat()
        if d.weekday() >= 5 or cache["days"].get(key, {}).get("done"): continue
        try: paths = parse_index(fetch(idx_url(d), ua))
        except Exception as e:
            print(f"[insider] indice {key} non disponibile: {e}", file=sys.stderr); continue
        if len(paths) > budget:
            print(f"[insider] {key}: {len(paths)} comunicazioni oltre il budget, rimando al prossimo giro", file=sys.stderr); continue
        buys, fails = [], 0
        for p in paths:
            try: buys += parse_form4(fetch(BASE + p, ua))
            except Exception: fails += 1
            sleep(RATE_SLEEP)
        budget -= len(paths)
        cache["days"][key] = {"done": fails <= max(5, len(paths) // 20), "buys": buys}
        print(f"[insider] {key}: {len(paths)} Form 4, {len(buys)} acquisti, {fails} errori", file=sys.stderr)
    cutoff = (today - timedelta(days=KEEP_DAYS + 3)).isoformat()
    cache["days"] = {k: v for k, v in cache["days"].items() if k >= cutoff}
    return cache

def clusters(cache, window=14, today=None):
    """ticker -> {n: persone diverse, v: dollari totali, d: giorni dall'ultimo acquisto, ceo: acquista un dirigente di vertice}"""
    today = today or datetime.now(timezone.utc).date()
    per = {}
    for day, rec in cache.get("days", {}).items():
        for b in rec.get("buys", []):
            try: age = (today - date.fromisoformat(b["d"] or day)).days
            except ValueError: age = (today - date.fromisoformat(day)).days
            if age < 0 or age > window: continue
            e = per.setdefault(b["t"], {"owners": set(), "v": 0, "last": age, "top": False})
            e["owners"].add(b["o"]); e["v"] += b["v"]; e["last"] = min(e["last"], age)
            if re.search(r"\b(CEO|Chief Executive|CFO|Chief Financial|President)\b", b.get("r", ""), re.I): e["top"] = True
    out = {}
    for t, e in per.items():
        n = len(e["owners"])
        if (n >= 2 and e["v"] >= 100_000) or e["v"] >= 500_000:
            out[t] = {"n": n, "v": e["v"], "d": e["last"], "top": e["top"]}
    return out
