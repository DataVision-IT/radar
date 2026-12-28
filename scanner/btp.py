"""Prezzi dei BTP letti dalla pagina pubblica di Borsa Italiana (mercato MOT).

Dati pubblici e possibili ritardi: servono come riferimento, il prezzo che conta è quello della tua banca.
Pochi ISIN, una richiesta a testa con pausa: nessun carico sul sito. Se la pagina cambia o non risponde
non si inventa niente: resta l'ultimo valore buono, con la sua data.
"""
import html, re, time, urllib.request
from datetime import datetime, timezone

URLS = ("https://www.borsaitaliana.it/borsa/obbligazioni/mot/btp/scheda/{}.html?lang=it",
        "https://www.borsaitaliana.it/borsa/obbligazioni/mot/btp/scheda/{}-MOTX.html?lang=it")   # alcuni titoli stanno solo sul MOTX
UA = "Mozilla/5.0 (compatible; TradingRadar uso personale)"
ISIN_RE = re.compile(r"^IT\d{10}$")
MAX_ISIN = 12


def num(s):
    s = str(s).strip().replace("\xa0", "").replace("%", "").replace("+", "").replace("−", "-")
    if not re.fullmatch(r"-?\d{1,3}(\.\d{3})*(,\d+)?|-?\d+(,\d+)?", s): return None
    try: return float(s.replace(".", "").replace(",", "."))
    except ValueError: return None


def lines(page):
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", "", page)
    t = html.unescape(re.sub(r"(?s)<[^>]+>", "\n", t))
    return [x.strip().replace("\xa0", " ") for x in t.split("\n") if x.strip()]


def after(L, label, k=1):
    """Il valore che segue un'etichetta (prima occorrenza)."""
    for i, x in enumerate(L):
        if x.rstrip(":").lower() == label.lower().rstrip(":") and i + k < len(L): return L[i + k]
    return None


def parse(page, isin):
    """Estrae prezzo, data e rendimento. Restituisce None se qualcosa non torna (meglio niente che un dato sbagliato)."""
    L = lines(page)
    if after(L, "Codice Isin") != isin: return None
    out = {}
    # prezzo dell'ultimo contratto: sta due righe prima di "Fase:" (prezzo, variazione %, "Fase:")
    f = next((i for i, x in enumerate(L) if x.rstrip(":") == "Fase"), None)
    if f and f >= 2 and re.fullmatch(r"[+\-−]?\d+,\d+%", L[f - 1]):
        out["p"] = num(L[f - 2]); out["chg"] = num(L[f - 1])
    ref = num(after(L, "Prezzo di riferimento") or ""); refd = after(L, "Data di riferimento") or ""
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", refd)
    if ref and m: out["ref"] = ref; out["refd"] = f"{m[3]}-{m[2]}-{m[1]}"
    lc = after(L, "Ultimo Contratto:") or ""
    m = re.match(r"(\d{2})/(\d{2})/(\d{2})\s+(\d{2})[.:](\d{2})", lc)
    if m: out["d"] = f"20{m[3]}-{m[2]}-{m[1]}"; out["h"] = f"{m[4]}:{m[5]}"
    for key, lab in (("y", "Rendimento effettivo a scadenza lordo"), ("yn", "Rendimento effettivo a scadenza netto"),
                     ("md", "Duration modificata"), ("acc", "Rateo Lordo")):
        v = num(after(L, lab) or "")
        if v is not None: out[key] = v
    # il prezzo da usare: l'ultimo contratto se c'è e ha una data, altrimenti il riferimento
    if not out.get("p") or not out.get("d"):
        if "ref" not in out: return None
        out["p"], out["d"] = out["ref"], out["refd"]; out.pop("h", None); out.pop("chg", None)
    if not (20 <= out["p"] <= 200): return None
    if "y" in out and not (-1 <= out["y"] <= 15): return None
    return {k: (round(v, 5) if isinstance(v, float) else v) for k, v in out.items()}


def fetch(isin):
    """Prova la pagina principale, poi quella MOTX; restituisce la prima che contiene davvero l'ISIN."""
    last = None
    for u in URLS:
        try:
            req = urllib.request.Request(u.format(isin), headers={"User-Agent": UA, "Accept-Language": "it-IT,it;q=0.9"})
            with urllib.request.urlopen(req, timeout=25) as r:
                page = r.read().decode("utf-8", "replace")
            if isin in page: return page
        except Exception as e:
            last = e
        time.sleep(1.0)
    raise RuntimeError(f"pagina non trovata ({last})")


def update(prev, isins, fetcher=fetch, pause=2.0):
    """prev: documento precedente (o None). Restituisce il nuovo documento; i fallimenti tengono il vecchio valore."""
    items = dict((prev or {}).get("items", {}))
    ok = fail = 0
    for isin in [i for i in dict.fromkeys(isins) if ISIN_RE.match(i)][:MAX_ISIN]:
        try:
            got = parse(fetcher(isin), isin)
        except Exception as e:
            got = None; print(f"[btp] scheda non letta: {type(e).__name__}")
        if got: items[isin] = {**got, "at": datetime.now(timezone.utc).isoformat(timespec="minutes")}; ok += 1
        else: fail += 1; print("[btp] dato non letto, tengo il precedente")
        time.sleep(pause)
    print(f"[btp] {ok} letti, {fail} non letti")
    return {"source": "Borsa Italiana (pagina pubblica, dati anche in ritardo)", "updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "items": items}
