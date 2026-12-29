"""Notizie recenti sui titoli seguiti, da Google News (RSS, in italiano): solo titolo, fonte, ora e link. Uso personale.
Il risultato va nell'archivio privato. Qui non si giudica nulla: le etichette e gli avvisi li calcola l'app."""
import html, re, sys, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

URL = "https://news.google.com/rss/search?q={}&hl=it&gl=IT&ceid=IT:it"
SUFFISSI = r"\b(incorporated|inc|corporation|corp|company|co|limited|ltd|plc|s\.?p\.?a|s\.?a|s\.?e|n\.?v|a\.?g|ab|oyj|a/s|holdings?|group|class [a-c]|common stock|adr|ordinary shares)\b\.?"
COMUNI = {"target", "visa", "gap", "snap", "block", "square", "ford", "shell", "best buy", "southern", "match", "unity", "progressive", "carnival", "hera", "terna", "fine", "oracle", "ball", "arch", "zoom", "generali", "stellantis"} - {"stellantis", "oracle"}
RUMORE = re.compile(r"\b(scont[oi]|offert[ae] (amazon|del giorno|lampo)|coupon|black friday|cyber monday|codice promo|recensione|oroscopo|dove (vedere|comprare)|migliori (smartphone|cuffie|tv|notebook)|unboxing|fantacalcio|cash collect|certificates?|covered warrant|turbo (long|short|call|put)|cw (call|put)|(discount|bonus cap|step[- ]in|call|put|equity) .*\d{2,6}( n)?$|prezzo obiettivo e consensus|quotazion[ei] (borsa italiana|in tempo reale)|quotazione in tempo reale|google finanza|commenti e chat|dirigenti e profilo|buone feste)\b", re.I)

NOMI = {"CPR.MI": "Campari", "PIRC.MI": "Pirelli", "BMPS.MI": "Monte dei Paschi", "G.MI": "Generali", "FBK.MI": "Fineco", "JUVE.MI": "Juventus", "SSL.MI": "Lazio", "BVB.DE": "Borussia Dortmund", "CCP.L": "Celtic", "AJAX.AS": "Ajax", "EXO.AS": "Exor"}     # come li chiamano i giornali

def clean_name(n):
    """Nome da cercare: senza forma societaria, al massimo tre parole."""
    n = re.sub(r"\(.*?\)|[,;]", " ", str(n or "")); n = re.sub(SUFFISSI, " ", n, flags=re.I); n = re.sub(r"^the\s+", "", n.strip(), flags=re.I)
    return " ".join(re.sub(r"[^\w&.'\- ]", " ", n).split()[:3]).strip(" .&-").removesuffix(" and").strip()

GENERICHE = set("""banca banco monte poste italiane italia telecom general generale american america united first bank energy digital systems international global national advanced micro devices technologies technology
financial pharmaceuticals therapeutics motors electric industries resources services solutions software health healthcare medical capital partners trust royal texas southern northern western eastern pacific atlantic world brands foods water power micron interactive applied materials instruments""".split()) - {"micron"} | set("""intesa banks insurance charles philip philips morgan stanley johnson thomson reuters howard henry arthur robert ralph walter martin williams jones parker warner harley davidson edwards
william george james thomas michael david daniel brown smith taylor wilson moore anderson jackson harris clark lewis allen young wright scott green baker adams nelson carter mitchell roberts turner phillips campbell evans collins stewart morris rogers cooper richardson
gruppo italian italiano holding assicurazioni energia servizi industrie partecipazioni finanziaria electronic electronics semiconductor semiconductors chemical chemicals petroleum mining metals properties property realty communications media entertainment sports football calcio airlines
water works machines business instrument scientific research laboratories biosciences biotech genetics platforms networks security retail stores restaurants hotels resorts automotive aerospace defense marine beauty royal dutch deutsche british french swiss nippon japan china europe europa""".split())
# Nomi che nei giornali indicano quasi sempre altro (persone, sport, parole comuni): serve un titolo che parli di affari
AMBIGUI = {k for k in COMUNI if " " not in k} | set("""leonardo ferrari campari generali apple amazon meta alphabet nike adidas puma orange total bper unipol saipem mercedes porsche ferragamo cucinelli lottomatica juventus lazio borussia ajax celtic manchester
hilton marriott dell deere lowe ross dover hershey kellogg tyson heineken santander barclays sky delta american discovery paramount comcast netflix spotify disney uber lyft roblox crown nucor steel mosaic ecolab iris carvana chewy linde sun moon rational adecco buzzi terna hera""".split())
PERSONE = {"leonardo", "ferrari", "ferragamo", "cucinelli", "ross", "dell", "deere", "ford", "hilton", "tyson", "marriott", "campari", "porsche", "mercedes", "benetton", "versace", "armani", "marsh", "iris", "santander"}
NON_COGNOMI = set("spa drs global international helicopters elicotteri aircraft electronics space cyber hispania uk usa italia group gruppo holding company sale scende corre vola cede perde guadagna crolla chiude apre cresce firma compra vende punta batte annuncia presenta lancia investe rallenta accelera rimbalza motor motors nv ag eu us".split())
AFFARI = re.compile(r"""\bazion[ei]\b|azionist|azionari|\bborsa\b|\bborse\b|wall street|piazza affari|ftse|\bmib\b|nasdaq|\bnyse\b|dow jones|s&p ?500|eurostoxx|\btitolo (in |sale|scende|corre|vola|crolla|cede|perde|guadagna|a |oltre|sopra|sotto)|commess[ae]|contratt[oi]\b|\bordin[ie]\b|\butil[ei]\b(?! per)|ricavi|fatturato|\bbilanci?o?\b|trimestr|semestr
|\bconti\b|dividend|cedol|buyback|riacquist|\btarget\b|\brating\b|analist|outperform|overweight|upgrade|downgrade|\bopa\b|\bopas\b|\bops\b|acquisizion|acquisisce|fusion[ei]\b|partecipazion[ei] (in|al|di)|investiment|investitor|miliard|\bmld\b|\bmln\b|\bceo\b|amministratore delegato|\bcda\b|\bcfo\b|guidance|\bstime\b|\bipo\b|quotazion|capitalizzazion|market cap|obbligazion|\bbond\b
|antitrust|\bdazi\b|licenziament|esuber|stabiliment|piano industriale|joint venture|partnership|brevett|richiam[aoi]|\bfda\b|\bema\b|aumento di capitale|class action|\bsec\b|earnings|revenue|shares?\b|stocks?\b|profit|price target|semicondutt|data ?center|fornitur|vendite|immatricolazion|export|\bs\.?p\.?a\b|multinazionale|colosso""".replace("\n", ""), re.I)
FONTI = re.compile(r"sole 24|milano finanza|\bmf\b|borsa|teleborsa|soldionline|finanz|investing|websim|traderlink|\blmf\b|wall street|bloomberg|reuters|marketscreener|morningstar|benzinga|marketwatch|class cnbc|trend-online|financial|barron|seeking alpha|zonebourse|ig italia|xtb|economy", re.I)
PROPRI = {"leonardo": re.compile(r"elicotter|\bdifesa\b|aerospaz|aeronautic|\bdron[ei]\b|eurofighter|\bcyber|satellit|radar|marina militare|\bdrs\b|\bcaccia\b|cingolani|mariani|fincantieri|rheinmetall|\bavio\b", re.I),
          "juventus": re.compile(r"exor|elkann|plusvalenz|\buefa\b|qualificazione|sponsor|ricapitalizz", re.I), "lazio": re.compile(r"lotito|\buefa\b|plusvalenz|sponsor", re.I),
          "ferrari": re.compile(r"purosangue|elettrica|\bluce\b|maranello.*(produz|stabil)|vigna", re.I)}
CERCA = {"juventus": '"Juventus" (azioni OR borsa OR titolo OR bilancio OR Exor)', "lazio": '"Lazio" (Lotito OR azioni OR bilancio) (borsa OR titolo OR quotata OR milioni)', "leonardo": '"Leonardo" (azioni OR borsa OR difesa OR elicotteri OR commessa)', "ferrari": '"Ferrari" (azioni OR borsa OR ricavi OR titolo OR Vigna)'}
# cronaca locale: il nome della banca o del negozio c'entra solo perché è successo lì davanti
CRONACA = re.compile(r"\b(esplo\w+|assalt\w+|furt[oi]|rapin\w+|colpo|spaccata|fatt[oi] saltare|scoppi\w+|incendi\w+)\b.*\b(bancomat|sportell[oi]|filiale|postamat|gioielleria|supermercato)\b|\b(bancomat|sportell[oi]|filiale|postamat|supermercato)\b.*\b(esplo\w+|assalt\w+|furt[oi]|rapin\w+|spaccata|fatt[oi] saltare|scoppi\w+|incendi\w+)\b|\b(rapinator[ei]|ladri|banda del bancomat|truffa agli anziani|finto (carabiniere|maresciallo|operatore))\b", re.I)
def affari(h, fonte="", nome=""):
    p = PROPRI.get(nome.lower()); return bool(AFFARI.search(h) or FONTI.search(fonte) or p and p.search(h))
def persona(h, nome):
    """Il nome è attaccato a un altro nome proprio (Leonardo Bonucci, Enzo Ferrari): si parla di una persona. Vale solo per i nomi che sono anche di persona."""
    if nome.lower() == "lazio": return bool(re.search(r"\b(regione|nel|del|dal|il|al|sul|tutto|basso|alto) lazio\b", h, re.I))      # la regione, non la squadra
    if nome.lower() not in PERSONE: return False
    parole = re.findall(r"[^\s]+", h); trovate = altre = 0
    for i, k in enumerate(parole):
        if re.sub(r"[^\w]", "", k).lower() != nome.lower(): continue
        trovate += 1; dopo = parole[i + 1] if i + 1 < len(parole) and k[-1].isalnum() else ""; prima = parole[i - 1] if i and parole[i - 1][-1].isalnum() else ""
        prop = lambda z: bool(re.match(r"^[A-ZÀ-Ý][a-zà-ÿ'’]{2,}", z)) and re.sub(r"[^\w]", "", z).lower() not in NON_COGNOMI
        if prop(dopo) or i > 1 and prop(prima) or dopo.lower() in ("da", "di", "del", "della") and i + 2 < len(parole) and parole[i + 2][:1].isupper() and nome.lower() == "leonardo": altre += 1
    return trovate > 0 and trovate == altre

def mentions(h, name, ticker=""):
    """Il titolo della notizia nomina la società? 2 = nome intero, 1 = solo una sua parola distintiva o il ticker in maiuscolo, 0 = no."""
    w = lambda k, t: re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", t)
    if w(name.lower(), h.lower()) and (w(name, h) or w(name.upper(), h) or w(name.capitalize(), h) or w(name.title(), h)): return 2      # con la maiuscola: «generali» e «target» sono parole comuni
    parts = name.lower().split()
    if len(parts) > 1 and any(len(k) >= 5 and k not in GENERICHE and w(k, h.lower()) for k in parts): return 1
    b = ticker.split(".")[0]; return int(len(b) >= 3 and bool(w(b, h)))

def query(name):
    if name.lower() in CERCA: return CERCA[name.lower()] + " when:7d"
    q = f'"{name}"'
    if len(name) <= 5 or name.lower() in COMUNI or name.lower() in AMBIGUI: q += " (azioni OR titolo OR borsa OR conti OR azienda)"
    return q + " when:7d"

def fetch(name):
    req = urllib.request.Request(URL.format(urllib.parse.quote(query(name))), headers={"User-Agent": "Mozilla/5.0 (TradingRadar, uso personale)", "Accept-Language": "it"})
    with urllib.request.urlopen(req, timeout=20) as r: return r.read(1_500_000)

CRIPTO = re.compile(r"bitcoin|\bbtc\b|crypto|cripto|ethereum|blockchain|stablecoin|altcoin", re.I)   # non c'entrano con le notizie di borsa (@USA, @FED...)

def parse(raw, name, now=None, keep=6, ticker=""):
    """Titoli che nominano davvero la società, senza doppioni. c48 e c7 = quante notizie in 48 ore e in 7 giorni (None se la fonte ha tagliato l'elenco)."""
    now = now or datetime.now(timezone.utc)
    if b"<!DOCTYPE" in raw[:2000] or b"<!ENTITY" in raw: return None
    root = ET.fromstring(raw); items = root.findall(".//item"); L, seen, C = [], [], []
    for it in items:
        src = (it.findtext("source") or "").strip()[:40]; h = html.unescape(it.findtext("title") or "").strip().lstrip("* "); u = (it.findtext("link") or "").strip()
        if src and h.endswith(" - " + src): h = h[:-len(src) - 3].strip()
        try: at = parsedate_to_datetime(it.findtext("pubDate") or "").astimezone(timezone.utc)
        except (TypeError, ValueError): continue
        if not h or not u.startswith("https://") or RUMORE.search(h) or CRONACA.search(h) or ticker.startswith("@") and CRIPTO.search(h + " " + src): continue
        if not timedelta(0) <= now - at + timedelta(minutes=10) <= timedelta(days=7, minutes=10): continue
        g = 2 if ticker.startswith("@") and mentions(h, name, ticker) else mentions(h, name, ticker)
        if not g: continue
        C.append((h, u, src, at, g, ticker.startswith("@") or affari(h, src, name)))
    # Quanti titoli col nome intero parlano di affari? Se sono pochi il nome vuol dire anche altro, pure se non è nell'elenco: allora valgono solo quelli
    pieni = [a for *_, g, a in C if g == 2]; amb = name.lower() in AMBIGUI or len(pieni) >= 6 and sum(pieni) < .35 * len(pieni)
    for h, u, src, at, g, a in C:
        if not a and (amb or g == 1) or persona(h, name): continue
        w = set(re.findall(r"\w{4,}", h.lower()))
        if any(len(w & s) >= .6 * max(1, min(len(w), len(s))) for s in seen): continue
        seen.append(w); L.append({"h": h[:180], "u": u[:700], "s": src, "at": at.strftime("%Y-%m-%dT%H:%M:%SZ")})
    L.sort(key=lambda a: a["at"], reverse=True); lim = (now - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"n": L[:keep], "c48": sum(1 for a in L if a["at"] >= lim), "c7": len(L) if len(items) < 95 else None}

MERCATO = (("@USA", "Wall Street"), ("@ITA", "Piazza Affari"), ("@FED", "Fed"), ("@BCE", "BCE"))      # notizie di mercato: servono soprattutto agli ETF

FERMO = {"fino": 0.0}      # dopo un rifiuto della fonte si aspetta: insistere ogni minuto allunga il blocco

def update(old, wanted, now=None, fetcher=None, every=1800, cap=25, pause=.6, riposo=1200):
    """wanted = [(ticker, nome)]. Rilegge ogni mezz'ora; un titolo nuovo viene letto subito. Se la fonte non risponde resta l'ultima lettura."""
    now = now or datetime.now(timezone.utc); T = dict((old or {}).get("t") or {}); wanted = list(dict(wanted).items())[:cap]; keep = {t for t, _ in wanted}; done = bad = 0
    if now.timestamp() < FERMO["fino"]: return {"updated": now.isoformat(), "t": {t: v for t, v in T.items() if t in keep}}, 0
    for t, n in wanted:
        cur = T.get(t) or {}
        try: age = (now - datetime.fromisoformat(cur["r"])).total_seconds()
        except (KeyError, TypeError, ValueError): age = 1e9
        nm = NOMI.get(t) or clean_name(n)
        if age < every or len(nm) < 2: continue
        try:
            p = parse((fetcher or fetch)(nm), nm, now, ticker=t)
            if p is not None: T[t] = {**p, "r": now.isoformat()}; done += 1
        except Exception as e:
            bad += 1; print(f"[notizie] lettura non riuscita: {type(e).__name__} {getattr(e, 'code', '')}", file=sys.stderr)
            if bad >= 3 or getattr(e, "code", 0) in (403, 429, 503):
                FERMO["fino"] = now.timestamp() + riposo; print(f"[notizie] pausa di {riposo // 60} minuti", file=sys.stderr); break
        time.sleep(pause)
    return {"updated": now.isoformat(), "t": {t: v for t, v in T.items() if t in keep}}, done
