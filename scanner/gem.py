"""Quotazione di Milano in euro (Euronext Global Equity Market) dalla scheda di Borsa Italiana, per ISIN."""
import re, sys, time, urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import btp

BASE = "https://www.borsaitaliana.it/borsa/"
URLS = {"gem": BASE + "azioni/scheda/{}-BGEM.html?lang=it", "az": BASE + "azioni/scheda/{}.html?lang=it", "etf": BASE + "etf/scheda/{}.html?lang=it"}
# ISIN delle azioni del FTSE MIB (Wikipedia, voce FTSE MIB, dicembre 2026). Ogni lettura ricontrolla ISIN e codice sulla scheda.
MI_ISIN = dict(x.split(":") for x in """A2A:IT0001233417 AMP:IT0004056880 AVIO:IT0005119810 AZM:IT0003261697 BMED:IT0004776628 BMPS:IT0005508921
BAMI:IT0005218380 BPE:IT0000066123 BC:IT0004764699 BZU:IT0001347308 CPR:NL0015435975 ENEL:IT0003128367 ENI:IT0003132476 RACE:NL0011585146
FCT:IT0005599938 FBK:IT0000072170 G:IT0000062072 HER:IT0001250932 ISP:IT0000072618 INW:IT0005090300 IG:IT0005211237 IVG:NL0015000LU4
LDO:IT0003856405 LTMC:IT0005541336 MB:IT0000062957 MONC:IT0004965148 NEXI:IT0005366767 PST:IT0003796171 PRY:IT0004176001 REC:IT0003828271
SPM:IT0005495657 SRG:IT0003153415 STLAM:NL00150001Q9 STMMI:NL0000226223 TPRO:IT0005482333 TIT:IT0005712671 TEN:LU2598331598 TRN:IT0003242622
UCG:IT0005239360 UNI:IT0004810054""".split())

MI_NAME = dict(x.split(":") for x in """A2A:A2A|AMP:Amplifon|AVIO:Avio|AZM:Azimut|BMED:Banca Mediolanum|BMPS:Monte dei Paschi|BAMI:Banco BPM|BPE:BPER Banca|BC:Brunello Cucinelli|BZU:Buzzi|CPR:Campari|ENEL:Enel|ENI:Eni|RACE:Ferrari|FCT:Fincantieri|FBK:FinecoBank|G:Generali|HER:Hera|ISP:Intesa Sanpaolo|INW:Inwit|IG:Italgas|IVG:Iveco|LDO:Leonardo|LTMC:Lottomatica|MB:Mediobanca|MONC:Moncler|NEXI:Nexi|PST:Poste Italiane|PRY:Prysmian|REC:Recordati|SPM:Saipem|SRG:Snam|STLAM:Stellantis|STMMI:STMicroelectronics|TPRO:Technoprobe|TIT:Telecom Italia|TEN:Tenaris|TRN:Terna|UCG:UniCredit|UNI:Unipol""".split("|"))

def fetch(isin, kind="gem"):
    if not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}\d", isin or ""): raise ValueError("ISIN non valido")
    req = urllib.request.Request(URLS[kind].format(isin), headers={"User-Agent": btp.UA, "Accept-Language": "it-IT,it;q=0.9"})
    with urllib.request.urlopen(req, timeout=25) as r:
        page = r.read().decode("utf-8", "replace")
    if isin not in page: raise RuntimeError("pagina senza l'ISIN")
    return page

def parse(page, isin, code=None, src="gem"):
    """Legge la scheda: prezzo in euro, variazione, ora dell'ultimo contratto. None se qualcosa non torna (mai un numero inventato)."""
    L = btp.lines(page)
    if btp.after(L, "Codice Isin") != isin: return None
    alfa = btp.after(L, "Codice Alfanumerico")
    if code and alfa and alfa.upper() != code.upper(): return None      # la scheda è di un altro titolo
    try: i = L.index("Fase:")
    except ValueError: return None
    if i < 2: return None
    p, chg = btp.num(L[i - 2]), btp.num(L[i - 1]) if L[i - 1].endswith("%") else None
    if p is None or not (0 < p < 1e6) or chg is None or not (-99 < chg < 1000): return None
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{2})\s+(\d{2})\.(\d{2})\.(\d{2})", btp.after(L, "Ultimo Contratto:") or "")
    if not m: return None
    try:
        d, mo, y, h, mi, s = (int(x) for x in m.groups())
        at = datetime(2000 + y, mo, d, h, mi, s, tzinfo=ZoneInfo("Europe/Rome")).astimezone(timezone.utc)
    except ValueError: return None
    out = {"p": p, "pc": round(p / (1 + chg / 100), 4), "chg": chg, "at": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "ccy": "EUR", "src": src}
    hi, lo = btp.num(btp.after(L, "Max oggi") or ""), btp.num(btp.after(L, "Min oggi") or "")
    if hi and lo and lo <= p <= hi: out["hi"], out["lo"] = hi, lo
    return out


def quote(isin, fetcher=fetch):
    """Quotazione di Milano per un ISIN, oppure None (titolo non quotato lì, pagina cambiata, rete assente)."""
    try: return parse(fetcher(isin), isin)
    except Exception as e:
        print(f"[gem] scheda non letta: {type(e).__name__}", file=sys.stderr); return None      # mai il titolo: il registro è pubblico



def milano(ticker, isin, etf=False, fetcher=None):
    """Prezzo di un titolo di Milano dalla scheda ufficiale (scambi di pochi secondi o minuti prima), oppure None."""
    try:
        page = (fetcher or fetch)(isin, "etf" if etf else "az")
        return parse(page, isin, ticker.rsplit(".", 1)[0], "bi")
    except Exception as e:
        print(f"[milano] scheda non letta: {type(e).__name__}", file=sys.stderr); return None


if __name__ == "__main__":
    isin = sys.argv[1] if len(sys.argv) > 1 else "US03703U1079"
    print(quote(isin))
