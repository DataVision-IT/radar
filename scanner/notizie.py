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
# Tre livelli. 2 = un fatto che riguarda l'azienda come investimento; 1 = commento sul prezzo (serve solo se non c'è altro); 0 = non aiuta chi investe e non si mostra
INUTILE = re.compile(r"""\bassum(e|ono|erà|iamo)\b|assunzion|\bcerca(no)? (\w+ ){0,3}(sviluppator|personale|laureat|diplomat|stagist|giovani|profil|addett|ingegner|operai|tecnic|neolaureat|elettricist|commess[ie]\b|autist)|lavora con|\bcandidature?\b.*(student|startup|aperte)|concorso (pubblico|per)|tirocin|\bstage\b|posti di lavoro in palio|borsa di studio|borse di studio
|\bmostr[ae]\b|\bmuse[oi]\b|gallerie d.italia|concerto|festival|\bpremio\b|\bpremia(ta|to|ti)?\b|\baward|best employer|in memoria|memoria di|celebra|\baddio al?\b|\bscompar(e|so|sa) (a |il |la )|è morto|\bvolontariat|beneficenza|solidariet|open innovation|\belite\b|start ?lab|hackathon|webinar|\bcorso (di|per)|master (in|univ)|alternanza scuola
|\bcomune (di|ai|contro)|\bstrad[ae]\b.*lavori|corrente staccata|\buffici bancari|una tantum.*comunit|\bpos rimborsat|rimborsat[ei] fino|\brtx\b|geforce|\bdlss\b|\bdriver\b.*(scaric|aggiorn|download)|\bgaming\b|videogioc|\bguida (a|al|alla|per|completa)\b|tutorial|come (fare|funziona|usare|scaricare|attivare|configurare|installare)|installazione|passo passo|monetario euro$|prospettiva .*euro$|\bfondo pensione\b.*euro$
|\boperai\b.*(protest|stipend)|natale senza|mobilitazione sindacale|\b\d+ anni di capitalismo|così è nat[ao]|racconto di|la storia di|foto|video:|\btrucchi\b|sfondi|wallpaper|incidente (stradale|mortale)|quando esce|cassette rosse|\bassunt[oaie]\b|portalettere|prima provincia|come nasce|nuovo (volume|libro)|calendario \d{4} di|tesoreria comunale|benvenuti|babbo natale|ai vincitori|giornata (mondiale|nazionale)|premi fissi|\bairbag \||\bxs\d{8}|\bidris|\bserie tv|\bfilm\b|\btrama\b|nel cast|\bepisod|\bpuntat[ae]\b|\bomicidi|\battor[ei]\b|\battrice|bomba marmotta|\broadster stunt|\barcade\b|\bcoupon\b""".replace("\n", ""), re.I)
COMMENTO = re.compile(r"""analisi tecnica|previsioni (sulle|per le|azioni|sul titolo)|cosa aspettarsi|può (ancora )?salire|conviene\b|cosa fare|\be adesso\?|segnali? (contrast|di acquist|di vendit)|andamento (rialzista|ribassista|positivo|negativo)|\btrading laterale|momentum|supporto|resistenz|\barea \d|azioni [\w&' ]+ \d{1,2} (gen|feb|mar|apr|mag|giu|lug|ago|set|ott|nov|dic)\w*\.?:|ftse ?mib|piazza affari|borse? (oggi|milano|europ)|\bborsa[:,]|quanto spazio rimane|uno sguardo al futuro|alla prova di|vale la pena|da comprare|\bcomprare (ora|adesso|azioni)|occasione|rialzo\?|rally\?|calendario finanziario|azioni proprie tra il|\bbuyback da .* sedute|perché il titolo .*\?$|scenderanno|saliranno|\bmetodo\b|verso nuovi record|cosa può succedere|troppo car[oa]|è troppo\?|\bjim cramer|opinion:|investor says|previsioni (20\d\d|e target)|grafico statico|da capogiro|\bportfolio\b.*(pays|dividends)|collects \$|analisi quotidiana|analisi settimanale|selezione dinamica|\bscambi in (positivo|negativo)|vale \d+ volte|\bnew york:|andamento negativo|\bsold out\b.*claim|si stabilizza|consolida (in|mentre)""".replace("\n", ""), re.I)
PARERE = re.compile(r", per [A-Z][\w’']+ [A-Z][\w’']+|[”\"],? Says\b")      # opinioni di una persona sola nei titoli inglesi: qui le maiuscole contano
EVENTO = re.compile(r"""consiglio (di (sorveglianza|amministrazione)|e?sul consiglio)|sul consiglio|presidenza|\bpresidente\b|\bamministrator|\btitolo\b|alleanz|\bpiano (di|industriale|strategico|20\d\d)|\brevoca|risiko|incrimin|procedimento|processo|condann|indagin|inchiest|istruttor|scalata|cession|\bcede\b|\bvende\b (la|il|le|i|un|una|quot|partec)|\bacquist[ao]\b|concorren|rivaleggi|\bsfida\b|fornitor|fornir[eà]|\baccord[oi]\b|\blanci[ao]\b|presenta|annuncia|\bnuov[oaie] (modell|chip|prodott|farmac|stabiliment|fabbric|impiant|accord|ceo|ad\b)|\bsciopero|\brichiam|\bhacker|attacco informatic|\bblocc[oa]|\bdivieto|sanzion|\bmult[ae]\b|\bcausa\b|tribunale|\bapprova|\bautorizz|\bferm[ao] (la )?produzion|\bprezz[oi]\b.*(aument|tagli)|\btagli[ao]?\b|contrabband|\bsuper(a|ano) le attese|\bproduzione\b|\bprodu(ce|rrà)\b|supercomputer|frenare|si allenta|\bintes[ae] (con|tra|fra|sul)|\bvertic[ei]\b|\bstop\b|\bcrisi\b|\bcroll|tegola|\blascia\b|\bfabbric|stabiliment|blacklist|lista nera|pentagon|casa bianca|white house|\bfalls?\b|\bdrops?\b|\bsinks?\b|plunge|\bsurges?\b|\bsoars?\b|tumbles?|deliver(y|ies)|consegn[ae]|production|tariff|approv(al|es|ed)|\bapprovazione|recalls?\b|\bdeal\b|\bdemand\b|\bforecast|outlook|merger|acquir|lawsuit|probe|\bcuts?\b|layoffs?|factor(y|ies)|\bbeats?\b|\bmisses\b|earnings|\bban(s|ned)?\b|ipotesi|minaccia|\bmilion|\bmiliard|\bml[nd]\b|\bacquisit[aoie]\b|\brileva\b|\bcompra\b|\bdimett|si oppone|\bimmunità|\bcartello\b|via libera|\binvest(e|ire|imento|imenti)\b|\btariff[ae]\b|autorizza""".replace("\n", ""), re.I)
AUTORITA = re.compile(r"antitrust|consob|bankitalia|\bsec\b|\bfda\b|\bema\b|procura|commissione (ue|europea)|consiglio di stato|\bopas?\b", re.I)      # se c'entra un'autorità la notizia conta anche se il resto sembra cronaca
SPORT = re.compile(r"""leclerc|hamilton|vasseur|horner|team principal|\bf1\b|formula ?1|gran premio|\bpilot[ai]\b|\bpole\b|in pista|monoposto|scuderia|le mans|\bwec\b|partit[ae]\b|vittori[ae]\b|\bgol\b|attaccant|difensor|portiere|centrocamp|\bwomen\b|next gen|girone|allenator|calciomercato|campionato|serie a\b|champions|classifica|\bderby|infortun|formazion|spalletti|\bstagione\b""".replace("\n", ""), re.I)
FONTI_SPORT = re.compile(r"juve|formula|\bf1|gpking|motorcycle|fuori pista|gazzetta dello sport|corriere dello sport|tuttosport|calcio|sport|goal|laziali|lazionews", re.I)
SPORT_SOLDI = re.compile(r"\bmilion|\bmln\b|exor|aumento di capitale|\bin borsa\b|plusvalenz|sponsor|\buefa\b|debit|ricapitalizz|azionist|\bopa\b|cessione del club|conti in rosso", re.I)
def livello(h, fonte="", nome=""):
    if nome.lower() in ("ferrari", "juventus", "lazio", "borussia dortmund", "ajax", "celtic", "manchester united") and (SPORT.search(h) or FONTI_SPORT.search(fonte)) and not SPORT_SOLDI.search(h): return 0
    if (INUTILE.search(h) or CRONACA.search(h)) and not AUTORITA.search(h): return 0
    if COMMENTO.search(h) or PARERE.search(h): return 1
    return 2 if EVENTO.search(h) or affari(h, fonte, nome) else 0
# fra i fatti, questi restano in elenco anche se ne arrivano altri più freschi
GROSSO = re.compile(r"\bopas?\b|\bops\b|fusion|acquisizion|acquisisce|scalata|antitrust|indagin|incrimin|\bmult[ae]\b|sanzion|trimestr|semestr|\butili\b|ricavi|guidance|profit warning|dividend|cedol|\bacconto\b|aumento di capitale|\brating\b|piano industriale|amministratore delegato|\bceo\b|dimission|\bdazi\b|contratt|commess[ae]\b|\bfda\b|richiam|\bcroll|pentagon|blacklist|\bcrisi\b|vertic[ei]\b|\bstop\b|\bfalls?\b|plunge|recall|earnings|merger", re.I)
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

YURL = "https://feeds.finance.yahoo.com/rss/2.0/headline?s={}&region=US&lang=en-US"
def due_fonti(name, ticker, now=None, google=None, yahoo=None):
    """Le notizie di un titolo da Google (italiano) e da Yahoo (inglese). None solo se non ha risposto nessuna delle due."""
    def y(t):
        with urllib.request.urlopen(urllib.request.Request(YURL.format(urllib.parse.quote(t)), headers={"User-Agent": "Mozilla/5.0 (TradingRadar, uso personale)"}), timeout=20) as r: return r.read(1_500_000)
    L, lette = [], 0
    for f, a in ((google or fetch, name), (yahoo or y, ticker)):
        try: p = parse(f(a), name, now, ticker=ticker)
        except Exception as e: print(f"[notizie] una fonte non risponde: {type(e).__name__} {getattr(e, 'code', '')}", file=sys.stderr); continue
        if p is not None: lette += 1; L += [x for x in p["n"] if x["h"] not in {k["h"] for k in L}]
    return sorted(L, key=lambda a: a["at"], reverse=True) if lette else None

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
        q = 2 if ticker.startswith("@") else livello(h, src, name)
        if not q: continue
        seen.append(w); L.append({"h": h[:180], "u": u[:700], "s": src, "at": at.strftime("%Y-%m-%dT%H:%M:%SZ"), "q": q})
    L.sort(key=lambda a: a["at"], reverse=True); lim = (now - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M:%SZ")
    F = [a for a in L if a["q"] == 2]; g = [a for a in F if GROSSO.search(a["h"])][:keep // 2]; T = F if ticker.startswith("@") else (g + [a for a in F if a not in g])[:keep]      # metà posto ai fatti grossi, poi i più freschi
    if len(T) < 2: T = T + [a for a in L if a["q"] == 1][:2 - len(T)]      # quasi niente: allora anche i commenti
    T = sorted(T[:keep], key=lambda a: a["at"], reverse=True)
    return {"n": [{k: v for k, v in a.items() if k != "q"} for a in T], "c48": sum(1 for a in F if a["at"] >= lim), "c7": len(F) if len(items) < 95 else None}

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
