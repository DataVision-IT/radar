#!/usr/bin/env python3
"""TradingRadar scanner (tutto su piani gratuiti: Yahoo Finance, SEC EDGAR, GitHub Actions, Supabase).

Imbuto:
  1. universo ampio (S&P 500 + S&P 400 + Nasdaq-100 + temi di crescita + Europa/Milano + ETF + watchlist condivisa)
  2. prezzi in blocco (yfinance), filtro di liquidità, indicatori, forza relativa (RS) tra tutti i titoli
  3. fondamentali solo per i candidati (cache di 20 ore), score finale
  4. segnali anticipati: base stretta vicino ai massimi, RS line sui massimi, acquisti degli insider (SEC), conti in arrivo
  5. regime di mercato e ampiezza (quanti titoli sopra la media a 200 giorni)
Scrive data/market.json e manda un solo riepilogo Telegram con le novità.
La logica di score è identica a quella di index.html: se la cambi qui, cambiala anche lì."""
import csv, io, json, math, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from bisect import bisect_right
from datetime import date, datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import insider as ins
import btp as btpmod
import mattina as mattinamod
import candele as candelemod
import verifica as verificamod
import secfund as secmod
import isinwd
import gem as gemmod
import notizie
import analisti
import aziende as aziendemod
import anni
import dentro
import fascia
import mercati
import temi
import scelti
import lungo
import notifiche

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "market.json"
INS = ROOT / "data" / "insider.json"
BTPF = ROOT / "data" / "btp.json"
# Titoli che l'app deve sempre avere nei dati (i pulsanti "set" del Diario li cercano): ETF di confronto e azioni di Milano a costi bassi
PIN_NAMES = {"DIA.MI": "Diasorin", "RACE.MI": "Ferrari", "LDO.MI": "Leonardo", "ISP.MI": "Intesa Sanpaolo", "UCG.MI": "UniCredit",
             "ENEL.MI": "Enel", "ENI.MI": "Eni"}
# Grandi nomi che le persone cercano per prima cosa: restano sempre nei dati, anche quando il mercato è debole e il punteggio basso
BIG = {"NVDA", "MSFT", "AMZN", "AAPL", "GOOGL", "META", "TSLA", "AVGO", "NFLX", "AMD", "ORCL", "JPM", "V", "MA", "LLY", "WMT", "COST", "BRK-B",
       "XOM", "UNH", "PLTR", "CRM", "ADBE", "INTC", "QCOM", "DIS", "BA", "MU", "KO", "PEP", "ASML.AS", "SAP.DE", "MC.PA", "SIE.DE"}
# Nomi noti che restano sempre in elenco (senza serie completa) anche quando il punteggio è basso; il FTSE MIB si aggiunge da solo in build_universe
NOTI = set("SPCX TSM SKHY CBRS BABA ARM UBER COIN PYPL NKE MCD JNJ ABBV PG HD BAC GS CVX CAT SPOT SONY TM NOVO-B.CO RHM.DE AIR.PA OR.PA RMS.PA ALV.DE SHEL.L JUVE.MI SSL.MI MANU BVB.DE AJAX.AS CCP.L EXO.AS".split())
MIB = set()
PINNED = set(PIN_NAMES) | {"XEON.MI", "VNGA40.MI", "VNGA60.MI", "VNGA80.MI", "VWCE.MI"} | BIG | {"ANT"}
BTP_DEFAULT = ["IT0005716839"]   # BTP 3% set 2029: quello degli esempi dell'app
SIG = ROOT / "data" / "signals.json"
MERC = ROOT / "data" / "mercati.json"; TEM = ROOT / "data" / "temi.json"
PREV, PAG = ROOT / "data" / "previsioni.json", ROOT / "data" / "pagella.json"     # fin dove può arrivare: previsioni in attesa e pagella
FUND_MAX_AGE = timedelta(hours=20)
MEM_AZ = ROOT / "data" / "aziende.json"     # bilanci e date già letti, anche di chi non è più in elenco
FUND_KEEP = timedelta(days=12)       # se la fonte non risponde i bilanci già letti restano validi per qualche giorno
FUND_MAX_AGE_SEC = timedelta(days=3)   # i bilanci della SEC cambiano al massimo ogni trimestre: niente ricarico a ogni giro
UA_WEB = "Mozilla/5.0 (TradingRadar)"
SP500_CSV = "https://raw.githubusercontent.com/datasets/s-and-p-500-companies/main/data/constituents.csv"
WIKI = {"sp400": "https://en.wikipedia.org/wiki/List_of_S%26P_400_companies",
        "ndx": "https://en.wikipedia.org/wiki/Nasdaq-100"}
MIN_DOLLAR_VOL = 2_000_000   # volume medio 20 giorni in valuta (solo azioni)
CALCIO = {"JUVE.MI": "Juventus", "SSL.MI": "Lazio", "MANU": "Manchester United", "BVB.DE": "Borussia Dortmund", "AJAX.AS": "Ajax", "CCP.L": "Celtic"}   # chi le cerca le trova anche se si scambiano poco; non danno mai un segnale
MIN_PRICE = 2.0              # niente penny stock (prezzo minimo, solo azioni)
CANDIDATES_MAX = 240
DOWNLOAD_BUDGET = 22 * 60    # secondi: oltre questo tempo si smette di scaricare liste extra (il job ha un limite di 45 minuti e servono ancora fondamentali e ISIN)
# Dai Secrets di GitHub possono arrivare spazi o a capo in fondo (capita incollando da telefono): li togliamo, e aggiungiamo https:// all'indirizzo se manca.
for _k in ("SUPABASE_URL", "SUPABASE_KEY", "ROOM_CODE", "TG_TOKEN", "TG_CHAT", "SEC_USER_AGENT"):
    if os.environ.get(_k) is not None: os.environ[_k] = os.environ[_k].strip()
if os.environ.get("SUPABASE_URL") and not os.environ["SUPABASE_URL"].lower().startswith("http"):
    os.environ["SUPABASE_URL"] = "https://" + os.environ["SUPABASE_URL"]

# I log di un repository pubblico sono pubblici: tutto ciò che viene stampato passa da qui, e i valori dei segreti diventano ***
# (anche in forma "ripulita" dagli spazi, che GitHub potrebbe non riconoscere da solo).
def _secrets():
    out = []
    for k in ("SUPABASE_KEY", "TG_TOKEN", "SEC_USER_AGENT", "TG_CHAT", "SUPABASE_URL"):
        v = os.environ.get(k, "")
        if v: out.append(v)
    out += [r.strip() for r in os.environ.get("ROOM_CODE", "").split(",")]
    host = urllib.parse.urlparse(os.environ.get("SUPABASE_URL", "")).hostname
    if host: out.append(host)
    return sorted({v for v in out if len(v) >= 6}, key=len, reverse=True)

class _Redact:
    def __init__(self, stream): self._s = stream
    def write(self, text):
        if isinstance(text, str):
            for v in _secrets(): text = text.replace(v, "***")
        return self._s.write(text)
    def flush(self): return self._s.flush()
    def __getattr__(self, k): return getattr(self._s, k)

sys.stdout, sys.stderr = _Redact(sys.stdout), _Redact(sys.stderr)
WIDE = os.getenv("TR_WIDE", "1") != "0"   # 0 = solo gli indici principali (più veloce)

# ---------- liste curate (i ticker inesistenti vengono semplicemente saltati) ----------
THEMES = {  # crescita / mid e small cap / temi: AI, spazio, quantistico, biotech, mercati emergenti
 "Tech/AI": "PLTR SNOW DDOG NET SHOP UBER TTD APP DUOL RDDT AFRM SOFI IONQ RGTI QBTS SOUN BBAI TEM CRWV NBIS VRT CLS ANET CELH HIMS ONON DOCS CFLT MDB ZS S OKTA TWLO PATH GLBE".split(),
 "Semi": "ARM MRVL ONTO ACLS CAMT LSCC SITM ALAB CRDO AEHR POWI MPWR MTSI".split(),
 "Pharma": "ARGX ALNY INSM MRNA BNTX NTRA EXAS TGTX KRYS CRSP BEAM VKTX SMMT MDGL RYTM CYTK PCVX LEGN GMAB ASND".split(),
 "Emerging": "MELI SE NU PDD RKLB ASTS LUNR JOBY ACHR HOOD CPNG GRAB BABA JD BIDU TME INFY IBN HDB KSPI STNE PAGS".split(),
 "Consumo": ["MANU"],
 "Industria": "AXON GEV CEG VST OKLO SMR NNE PWR EME FIX STRL TDW".split(),
}
EUROPE = {  # Yahoo: .MI Milano, .DE Xetra, .PA Parigi, .AS Amsterdam, .SW Zurigo, .CO Copenaghen, .L Londra
 "Milano": "RACE.MI PRY.MI MONC.MI REC.MI DIA.MI AMP.MI LDO.MI BAMI.MI UCG.MI ISP.MI G.MI ENEL.MI ENI.MI TEN.MI BC.MI STLAM.MI NEXI.MI IVG.MI TRN.MI SRG.MI PST.MI CPR.MI IP.MI BMED.MI FBK.MI JUVE.MI SSL.MI".split(),
 "Europa": "ASML.AS SAP.DE SIE.DE MC.PA RMS.PA OR.PA AIR.PA SU.PA SAF.PA ADYEN.AS NOVO-B.CO ROG.SW NOVN.SW ARGX.BR IFX.DE DSY.PA STM.PA BESI.AS ADS.DE RHM.DE EXO.AS BVB.DE AJAX.AS CCP.L".split(),
}
# ISIN verificati su justETF, Deutsche Börse e DWS. "dom" = domicilio del fondo: gli ETF USA non hanno il KID e un conto retail UE non li può comprare.
ETF_META = {"SWDA.MI": {"isin": "IE00B4L5Y983", "dom": "IE"}, "CSSPX.MI": {"isin": "IE00B5BMR087", "dom": "IE"},
            "EIMI.MI": {"isin": "IE00BKM4GZ66", "dom": "IE"}, "XEON.MI": {"isin": "LU0290358497", "dom": "LU"},
            "VWCE.MI": {"isin": "IE00BK5BQT80", "dom": "IE"},
            "SEGA.MI": {"isin": "IE00B4WXJJ64", "dom": "IE"}, "SGLN.MI": {"isin": "IE00B4ND3602", "dom": "IE"},
            "IWDP.MI": {"isin": "IE00B1FZS350", "dom": "IE"},
            "VWRL.MI": {"isin": "IE00B3RBWM25", "dom": "IE"},
            "VUAA.MI": {"isin": "IE00BFMXXD54", "dom": "IE"},
            "VUSA.MI": {"isin": "IE00B3XXRP09", "dom": "IE"},
            "VHVE.MI": {"isin": "IE00BK5BQV03", "dom": "IE"},
            "VNRA.MI": {"isin": "IE00BK5BQW10", "dom": "IE"},
            "VEUR.MI": {"isin": "IE00B945VV12", "dom": "IE"},
            "VFEA.MI": {"isin": "IE00BK5BR733", "dom": "IE"},
            "VJPN.MI": {"isin": "IE00B95PGT31", "dom": "IE"},
            "VAPX.MI": {"isin": "IE00B9F5YL18", "dom": "IE"},
            "VHYL.MI": {"isin": "IE00B8GKDB10", "dom": "IE"},
            "VUKE.MI": {"isin": "IE00B810Q511", "dom": "IE"},
            "VAGF.MI": {"isin": "IE00BG47KH54", "dom": "IE"},
            "VGEA.MI": {"isin": "IE00BH04GL39", "dom": "IE"},
            "VECA.MI": {"isin": "IE00BGYWT403", "dom": "IE"},
            "VUCE.MI": {"isin": "IE00BGYWFK87", "dom": "IE"},
            "VDTA.MI": {"isin": "IE00BGYWFS63", "dom": "IE"},
            "VDEA.MI": {"isin": "IE00BGYWCB81", "dom": "IE"},
            "VNGA40.MI": {"isin": "IE00BMVB5M21", "dom": "IE"},
            "VNGA60.MI": {"isin": "IE00BMVB5P51", "dom": "IE"},
            "VNGA80.MI": {"isin": "IE00BMVB5R75", "dom": "IE"}}
ETF_META.update({"CSNDX.MI": {"isin": "IE00B53SZB19", "dom": "IE"}, "IEAC.MI": {"isin": "IE00B3F81R35", "dom": "IE"},
                 "IBGS.MI": {"isin": "IE00B14X4Q57", "dom": "IE"}, "BTP10.MI": {"isin": "LU1598691217", "dom": "LU"},
                 "FMI.MI": {"isin": "LU1681037518", "dom": "LU"}, "SMART.MI": {"isin": "LU1190417599", "dom": "LU"}})
# costi annui (TER, %) e politica dei proventi (acc = reinveste, dist = distribuisce), letti su justETF: la fonte che conta è il KID del fondo
ETF_TER = {"SWDA.MI": (0.20, "acc"), "CSSPX.MI": (0.07, "acc"), "EIMI.MI": (0.18, "acc"), "XEON.MI": (0.10, "acc"), "VWCE.MI": (0.14, "acc"),
           "SEGA.MI": (0.07, "dist"), "SGLN.MI": (0.12, "acc"), "IWDP.MI": (0.59, "dist"), "VWRL.MI": (0.14, "dist"), "VUAA.MI": (0.07, "acc"),
           "VUSA.MI": (0.07, "dist"), "VHVE.MI": (0.12, "acc"), "VNRA.MI": (0.08, "acc"), "VEUR.MI": (0.10, "dist"), "VFEA.MI": (0.17, "acc"),
           "VJPN.MI": (0.10, "dist"), "VAPX.MI": (0.15, "dist"), "VHYL.MI": (0.29, "dist"), "VUKE.MI": (0.09, "dist"), "VAGF.MI": (0.08, "acc"),
           "VGEA.MI": (0.07, "acc"), "VECA.MI": (0.07, "acc"), "VUCE.MI": (0.07, "acc"), "VDTA.MI": (0.05, "acc"), "VDEA.MI": (0.23, "acc"),
           "VNGA40.MI": (0.25, "acc"), "VNGA60.MI": (0.25, "acc"), "VNGA80.MI": (0.25, "acc"), "CSNDX.MI": (0.30, "acc"),
           "IEAC.MI": (0.09, "dist"), "IBGS.MI": (0.10, "dist"), "BTP10.MI": (0.17, "acc"), "FMI.MI": (0.18, "acc"), "SMART.MI": (0.10, "acc")}
for _t, (_ter, _pol) in ETF_TER.items(): ETF_META[_t].update({"ter": _ter, "pol": _pol})
# ISIN e codici di Borsa Italiana verificati sulle schede ufficiali: SEGA (Euro Govt Bond), SGLN (oro fisico, ETC), IWDP (immobiliare globale)
for _t in ("SPY", "QQQ", "IWM", "SMH", "XBI", "XLK", "XLV", "XLE", "XLF", "EEM",
           "TLT", "IEF", "SHY", "LQD", "HYG", "TIP", "AGG", "GLD", "SLV", "DBC", "USO", "VNQ"): ETF_META[_t] = {"dom": "US"}
EU_INDEX = [("FTSE MIB", "https://en.wikipedia.org/wiki/FTSE_MIB", ".MI"), ("DAX", "https://en.wikipedia.org/wiki/DAX", ".DE"),
            ("MDAX", "https://en.wikipedia.org/wiki/MDAX", ".DE"), ("CAC 40", "https://en.wikipedia.org/wiki/CAC_40", ".PA"),
            ("AEX", "https://en.wikipedia.org/wiki/AEX_index", ".AS"), ("SMI", "https://en.wikipedia.org/wiki/Swiss_Market_Index", ".SW"),
            ("IBEX 35", "https://en.wikipedia.org/wiki/IBEX_35", ".MC"), ("OMX Copenhagen 25", "https://en.wikipedia.org/wiki/OMX_Copenhagen_25", ".CO"),
            ("FTSE Italia Mid Cap", "https://en.wikipedia.org/wiki/FTSE_Italia_Mid_Cap", ".MI"), ("OMX Stockholm 30", "https://en.wikipedia.org/wiki/OMX_Stockholm_30", ".ST"),
            ("OMX Helsinki 25", "https://en.wikipedia.org/wiki/OMX_Helsinki_25", ".HE")]
# indici con un modo tutto loro di scrivere i simboli: (nome, indirizzo, trasformazione del simbolo in simbolo Yahoo)
EU_INDEX_NORM = [("FTSE 100", "https://en.wikipedia.org/wiki/FTSE_100_Index", lambda v: str(v).strip().upper().replace(".", "-") + ".L"),
                 ("BEL 20", "https://en.wikipedia.org/wiki/BEL_20", lambda v: str(v).split(":")[-1].strip().upper().replace(".", "-") + ".BR")]
NASDAQ_TRADED = "https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqtraded.txt"
SKIP_NAME = re.compile(r"\b(warrants?|rights?|units?|preferred|depositary|notes?|debentures?|subordinated|acquisition|fund|etn)\b|due \d{4}", re.I)
ETFS = [("SPY","S&P 500 (USA)"),("QQQ","Nasdaq-100"),("IWM","Russell 2000 (small cap USA)"),("SMH","Semiconduttori"),("XBI","Biotech USA"),
        ("XLK","Tecnologia USA"),("XLV","Sanità USA"),("XLE","Energia USA"),("XLF","Finanza USA"),("EEM","Mercati emergenti"),
        ("SWDA.MI","iShares MSCI World (acc)"),("CSSPX.MI","iShares S&P 500 (acc)"),("EIMI.MI","iShares MSCI EM IMI"),
        ("XEON.MI","Xtrackers EUR Overnight (monetario)"),("VWCE.MI","Vanguard FTSE All-World (acc)")]
ETFS += [("TLT","Treasury USA 20+ anni"),("IEF","Treasury USA 7-10 anni"),("SHY","Treasury USA 1-3 anni"),("AGG","Obbligazioni USA aggregate"),
         ("LQD","Corporate USA investment grade"),("HYG","Corporate USA high yield"),("TIP","Treasury USA legati all'inflazione"),
         ("SEGA.MI","iShares Core Euro Govt Bond (dist)"),
         ("GLD","Oro"),("SLV","Argento"),("DBC","Materie prime diversificate"),("USO","Petrolio"),("SGLN.MI","iShares Physical Gold (ETC)"),
         ("VNQ","Immobiliare USA (REIT)"),("IWDP.MI","iShares Developed Markets Property Yield")]
# gamma Vanguard quotata a Milano (ISIN e codici dalla gamma ufficiale Vanguard per Borsa Italiana)
ETFS += [("VWRL.MI","Vanguard FTSE All-World (dist)"),("VUAA.MI","Vanguard S&P 500 (acc)"),("VUSA.MI","Vanguard S&P 500 (dist)"),("VHVE.MI","Vanguard FTSE Developed World (acc)"),("VNRA.MI","Vanguard FTSE North America (acc)"),("VEUR.MI","Vanguard FTSE Developed Europe (dist)"),("VFEA.MI","Vanguard FTSE Emerging Markets (acc)"),("VJPN.MI","Vanguard FTSE Japan (dist)"),("VAPX.MI","Vanguard Asia Pacifico ex Giappone (dist)"),("VHYL.MI","Vanguard FTSE All-World High Dividend (dist)"),("VUKE.MI","Vanguard FTSE 100 (dist)"),("VAGF.MI","Vanguard Global Aggregate Bond, EUR hedged (acc)"),("VGEA.MI","Vanguard Eurozone Government Bond (acc)"),("VECA.MI","Vanguard EUR Corporate Bond (acc)"),("VUCE.MI","Vanguard USD Corporate Bond (acc)"),("VDTA.MI","Vanguard USD Treasury Bond (acc)"),("VDEA.MI","Vanguard USD Emerging Markets Govt Bond (acc)"),("VNGA40.MI","Vanguard LifeStrategy 40% azioni (acc)"),("VNGA60.MI","Vanguard LifeStrategy 60% azioni (acc)"),("VNGA80.MI","Vanguard LifeStrategy 80% azioni (acc)")]
# ETF UCITS aggiunti il 17/12/2026: ISIN, TER e codice di Milano letti sulle schede justETF (copia archiviata di ottobre 2026)
ETFS += [("CSNDX.MI","iShares Nasdaq-100 (acc)"),("IEAC.MI","iShares Core EUR Corporate Bond (dist)"),("IBGS.MI","iShares Euro Govt Bond 1-3 anni (dist)"),
         ("BTP10.MI","Amundi BTP Government Bond 10 anni (acc)"),("FMI.MI","Amundi Italy MIB ESG (acc)"),("SMART.MI","Amundi Smart Overnight Return (monetario, acc)")]
# ETF UCITS aggiunti il 25/12/2026 per tema, fattore e area: ISIN e TER da justETF, VanEck e BlackRock, codice di Milano verificato su Yahoo
ETFS += [("SMH.MI","VanEck Semiconductor (acc)"),("DFNS.MI","VanEck Defense, difesa (acc)"),("XAIX.MI","Xtrackers AI & Big Data (acc)"),("NUCL.MI","VanEck Uranium and Nuclear (acc)"),
         ("XDWH.MI","Xtrackers MSCI World Health Care (acc)"),("MEUD.MI","Amundi Core Stoxx Europe 600 (acc)"),("XDEW.MI","Xtrackers S&P 500 Equal Weight (acc)"),
         ("IWMO.MI","iShares MSCI World Momentum (acc)"),("IWQU.MI","iShares MSCI World Quality (acc)"),("AGGH.MI","iShares Global Aggregate Bond, EUR hedged (acc)"),
         ("IBCI.MI","iShares Euro Inflation Linked Govt Bond (acc)")]
for _t, _i, _c in (("SMH.MI","IE00BMC38736",.35),("DFNS.MI","IE000YYE6WK5",.55),("XAIX.MI","IE00BGV5VN51",.35),("NUCL.MI","IE000M7V94E1",.55),("XDWH.MI","IE00BM67HK77",.25),
                   ("MEUD.MI","LU0908500753",.07),("XDEW.MI","IE00BLNMYC90",.15),("IWMO.MI","IE00BP3QZ825",.25),("IWQU.MI","IE00BP3QZ601",.25),("AGGH.MI","IE00BDBRDM35",.10),("IBCI.MI","IE00B0M62X26",.09)):
    ETF_META[_t] = {"isin": _i, "dom": _i[:2], "ter": _c, "pol": "acc"}
# cripto-attività: prezzi in dollari da Yahoo, mercato aperto 7 giorni su 7; non hanno ISIN né KID (si comprano su un exchange, non dalla banca)
ETFS += [("BTC-USD","Bitcoin"),("ETH-USD","Ethereum"),("SOL-USD","Solana"),("XRP-USD","XRP"),("BNB-USD","BNB"),("ADA-USD","Cardano"),("DOGE-USD","Dogecoin"),("AVAX-USD","Avalanche"),("LINK-USD","Chainlink"),("DOT-USD","Polkadot"),("LTC-USD","Litecoin")]
for _t,_ in ETFS[-11:]: ETF_META[_t] = {"dom": "CRYPTO"}
# classe di attivo: serve al Panorama (cosa è forte adesso) e al filtro dell'app; le azioni singole sono "Azioni"
ETF_CLASS = {}
for _c, _l in (("ETF azionari", "SPY QQQ IWM SMH XBI XLK XLV XLE XLF EEM SWDA.MI CSSPX.MI EIMI.MI VWCE.MI VWRL.MI VUAA.MI VUSA.MI VHVE.MI VNRA.MI VEUR.MI VFEA.MI VJPN.MI VAPX.MI VHYL.MI VUKE.MI CSNDX.MI FMI.MI SMH.MI DFNS.MI XAIX.MI NUCL.MI XDWH.MI MEUD.MI XDEW.MI IWMO.MI IWQU.MI"),
               ("Obbligazioni", "TLT IEF SHY AGG LQD HYG TIP IEAC.MI IBGS.MI BTP10.MI SEGA.MI VAGF.MI VGEA.MI VECA.MI VUCE.MI VDTA.MI VDEA.MI AGGH.MI IBCI.MI"),
               ("Materie prime", "GLD SLV DBC USO SGLN.MI"),
               ("Immobiliare", "VNQ IWDP.MI"),
               ("Bilanciati", "VNGA40.MI VNGA60.MI VNGA80.MI"),
               ("Cripto", "BTC-USD ETH-USD SOL-USD XRP-USD BNB-USD ADA-USD DOGE-USD AVAX-USD LINK-USD DOT-USD LTC-USD"),
               ("Monetario", "XEON.MI SMART.MI")):
    for _t in _l.split(): ETF_CLASS[_t] = _c
ETF_T = {t for t, _ in ETFS} | {"^VIX"}
GICS = {"Information Technology": "Tech/AI", "Communication Services": "Tech/AI", "Health Care": "Pharma", "Industrials": "Industria",
        "Financials": "Finanza", "Consumer Discretionary": "Consumo", "Consumer Staples": "Consumo", "Energy": "Energia",
        "Materials": "Altro", "Utilities": "Altro", "Real Estate": "Altro"}

# ---------- indicatori (speculari a index.html) ----------
def sma(a, n):
    w = a[-n:]; return sum(w) / len(w)   # con meno di n sedute (titolo appena quotato) è la media dei giorni disponibili, non una somma divisa per n

def rsi(c, n=14):
    g = l = 0.0
    for i in range(1, n + 1):
        d = c[i] - c[i-1]
        if d >= 0: g += d
        else: l -= d
    g /= n; l /= n
    for i in range(n + 1, len(c)):
        d = c[i] - c[i-1]
        g = (g*(n-1) + max(d, 0)) / n
        l = (l*(n-1) + max(-d, 0)) / n
    return 100.0 if l == 0 else 100 - 100 / (1 + g / l)

def atr(h, l, c, n=14):
    s = 0.0
    for i in range(len(c) - n, len(c)):
        s += max(h[i]-l[i], abs(h[i]-c[i-1]), abs(l[i]-c[i-1]))
    return s / n

def metrics(s):
    c, n = s["c"], len(s["c"])
    return dict(price=c[-1], chg1d=(c[-1]/c[-2]-1)*100, sma20=sma(c, 20), sma50=sma(c, 50), sma200=sma(c, 200), rsi=rsi(c),
                atr=atr(s["h"], s["l"], c), high20=max(c[max(0, n-21):n-1]), high52=max(c[-252:]),
                volRatio=s["v"][-1] / ((sum(s["v"][max(0, n-21):n-1]) / max(1, len(s["v"][max(0, n-21):n-1]))) or max(1, s["v"][-1])))

def score(it, m):
    cl = lambda x, a, b: min(b, max(a, x))
    dist = (m["price"]/m["sma50"] - 1) * 100
    up = m["price"] > m["sma200"]
    breakout = up and m["price"] >= m["high20"] and m["volRatio"] >= 1.5
    pullback = m["sma50"] > m["sma200"] and -3 <= dist <= 3 and 40 <= m["rsi"] <= 48
    trend = (15 if m["price"] > m["sma200"] else 0) + (10 if m["sma50"] > m["sma200"] else 0) + (5 if m["price"] > m["sma50"] else 0)
    setup = 20 if (breakout or pullback) else (6 if (up and 40 <= m["rsi"] <= 60 and abs(dist) <= 6) else 0)
    r = m["rsi"]
    mom = 10 if 40 <= r <= 65 else (5 if 65 < r <= 75 else (3 if 30 <= r < 40 else 0))
    f = it.get("fund")
    fund = None if not f else cl(f["rev"]/30, 0, 1)*18 + cl((f["gm"]-30)/40, 0, 1)*12 + (10 if f["cash"] else 0)
    tech = trend + setup + mom
    # senza bilanci non si regala il punteggio pieno: metà dei 40 punti, quindi al massimo 80. Gli ETF (e le prove su prezzi, "x") contano solo la parte tecnica
    total = math.floor((fund + tech if fund is not None else tech/60*100 if it.get("s") in ("ETF", "x") else tech + 20) + 0.5)
    # dal 22/12/2026 il breakout da solo vale ATTENDI: nel test su 4 anni non ha reso più della media (vedi GUIDA, 7.1 septetricies)
    signal = "NEUTRO"
    if not up: signal = "EVITA"
    elif pullback and total >= 70 and (fund is not None or it.get("s") == "ETF"): signal = "ENTRA"
    elif total >= 55: signal = "WATCH"
    return dict(total=total, signal=signal, breakout=breakout, pullback=pullback)

# Rischio di un calo oltre il 10% nelle 20 sedute dopo, volte su 100, per oscillazione media (ATR 14 in % del prezzo): studio di dicembre 2026 su 20 anni, vedi GUIDA. La stessa tabella è in index.html (RISK)
RISK = {"US": ((1.5, 2, 2.5, 3, 4, 5.5), (5, 9, 14, 19, 26, 36, 52)), "MI": ((1.5, 2, 2.5, 3, 4, 5.5), (7, 11, 16, 22, 28, 37, 48)),
        "ETF": ((.75, 1, 1.25, 1.5, 2, 2.5, 3), (1, 3, 4, 7, 10, 13, 18, 32))}
def risk_pct(t, s, a):
    if str(t).endswith("-USD") or s == "CRYPTO" or not a > 0: return None
    B, P = RISK["ETF" if s == "ETF" else "MI" if str(t).endswith(".MI") else "US"]
    return P[sum(1 for b in B if a >= b)]

def supertrend(h, l, c, n=10, k=3):
    """Linea di protezione (uguale a protSerie dell'app): 1 prezzo sopra, -1 sotto, 0 storia insufficiente."""
    D = [0] * len(c); a = fu = fl = None; d = 1
    for i in range(1, len(c)):
        tr = max(h[i] - l[i], abs(h[i] - c[i-1]), abs(l[i] - c[i-1])); a = tr if a is None else a + (tr - a) / n
        if i < n: continue
        m = (h[i] + l[i]) / 2; U, L, p = m + k*a, m - k*a, c[i-1]
        fu = U if fu is None or U < fu or p > fu else fu; fl = L if fl is None or L > fl or p < fl else fl
        if d > 0 and c[i] < fl: d = -1
        elif d < 0 and c[i] > fu: d = 1
        D[i] = d
    return D

def andamento(t, ser, now=None):
    """Andamento sulle sole sedute chiuse: k 0 in salita (sopra linea e media 200), 1 incerto, 2 in discesa (sotto tutte e due); d da quando; a oscillazione in %."""
    c, h, l, ds = ser["c"], ser["h"], ser["l"], ser["d"]; n = len(c)
    if n and not bar_complete(t, str(ds[-1])[:10], now): n -= 1
    if n < 215: return None
    c, h, l = c[:n], h[:n], l[:n]; D = supertrend(h, l, c); K = []; s = sum(c[:200])
    for i in range(199, n):
        if i > 199: s += c[i] - c[i-200]
        su = c[i] > s / 200; K.append(0 if su and D[i] > 0 else 2 if not su and D[i] < 0 else 1)
    j = len(K) - 1
    while j > 0 and K[j-1] == K[-1]: j -= 1
    return {"k": K[-1], "d": str(ds[199 + j])[:10] if j else None, "a": round(atr(h, l, c) / c[-1] * 100, 2)}

def base_flag(c, m):
    w = c[-20:]
    return m["price"] > m["sma50"] > m["sma200"] and (max(w) - min(w)) / m["price"] <= 0.08 and m["price"] >= 0.92 * m["high52"]

def vcp(c, h, l, v, m):
    """Contrazione di volatilità (VCP): in trend, vicino ai massimi, tre tratti da 20 giorni con range sempre più stretti e volumi in secca."""
    if len(c) < 120 or not (m["price"] > m["sma50"] > m["sma200"]) or m["price"] < 0.90 * m["high52"]: return False
    rg = []
    for k in (3, 2, 1):
        a, b = len(c) - 20 * k, len(c) - 20 * (k - 1)
        mid = (max(h[a:b]) + min(l[a:b])) / 2
        if mid <= 0: return False
        rg.append((max(h[a:b]) - min(l[a:b])) / mid)
    dry = sum(v[-10:]) / 10 < 0.9 * sum(v[-50:]) / 50
    return rg[0] > rg[1] > rg[2] and rg[2] <= 0.10 and dry

def sector_strength(rows, min_n=8):
    """RS mediana per settore (solo azioni). Restituisce la classifica e l'insieme dei primi tre."""
    by = {}
    for r in rows.values():
        if r["s"] in ("ETF", "Altro") or "rs" not in r: continue
        by.setdefault(r["s"], []).append((r["rs"], r["t"]))
    out = []
    for sec, lst in by.items():
        if len(lst) < min_n: continue
        lst.sort(reverse=True)
        out.append({"s": sec, "rs": int(sorted(x[0] for x in lst)[len(lst) // 2]), "n": len(lst), "top": [t for _, t in lst[:3]]})
    out.sort(key=lambda d: -d["rs"])
    return out

def class_panorama(rows):
    """Forza per classe di attivo: rendimento mediano a 3 e 1 mese e quota di strumenti sopra la media a 200 giorni."""
    by = {}
    for r in rows.values():
        if r["s"] == "ETF": cl = ETF_CLASS.get(r["t"])
        elif r["s"] != "Altro": cl = "Azioni"
        else: cl = None
        if cl: by.setdefault(cl, []).append(r)
    med = lambda a: sorted(a)[len(a) // 2]
    out = []
    for cl, lst in by.items():
        r3 = [r["ser"]["c"][-1] / r["ser"]["c"][-64] - 1 for r in lst if len(r["ser"]["c"]) > 64]
        r1 = [r["ser"]["c"][-1] / r["ser"]["c"][-22] - 1 for r in lst if len(r["ser"]["c"]) > 22]
        if not r3 or (cl != "Azioni" and len(lst) < 1): continue
        up = sum(1 for r in lst if r["m"]["price"] > r["m"]["sma200"]) / len(lst)
        m3 = med(r3) * 100
        state = "forte" if (up >= 0.6 and m3 > 2) else ("debole" if (up <= 0.4 or m3 < -2) else "neutra")
        if cl == "Monetario": state = "neutra"   # il monetario sale sempre piano: è il punto di riferimento, non un segnale
        best = sorted(lst, key=lambda r: -(r["ser"]["c"][-1] / r["ser"]["c"][-64] - 1)) if cl != "Azioni" else sorted(lst, key=lambda r: -r.get("rs", 0))
        out.append({"c": cl, "n": len(lst), "up": round(up * 100), "r3": round(m3, 1), "r1": round(med(r1) * 100, 1) if r1 else 0,
                    "st": state, "top": [r["t"] for r in best[:3]]})
    out.sort(key=lambda d: -d["r3"])
    return out

def perf(c):
    n = len(c); at = lambda k: c[max(0, n-1-k)]
    return .4*(c[-1]/at(63)-1) + .3*(c[-1]/at(126)-1) + .3*(c[-1]/at(252)-1)

def rs_rank(pairs):
    s = sorted(pairs, key=lambda x: x[1]); N = len(s)
    return {t: (50 if N < 2 else min(99, max(1, math.floor(i/(N-1)*98 + 1 + 0.5)))) for i, (t, _) in enumerate(s)}

def rs_lead(dates, c, bdates, bc):
    """RS line (prezzo / benchmark) sui massimi a 52 settimane mentre il prezzo è almeno 2% sotto i suoi: forza che anticipa il prezzo."""
    bm = dict(zip(bdates, bc)); last = None; line = []
    for d, p in zip(dates, c):
        last = bm.get(d, last)
        if last: line.append(p / last)
    if len(line) < 200: return False
    return line[-1] >= max(line[-252:]) * 0.999 and c[-1] <= max(c[-252:]) * 0.98

# ---------- universo ----------
def http_text(url, ua=UA_WEB, timeout=30):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": ua}), timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")

def isin_ok(x):
    """ISIN valido: formato e cifra di controllo (Luhn sulle cifre ottenute convertendo le lettere in 10-35)."""
    if not isinstance(x, str) or not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", x): return False
    tot = 0
    for i, ch in enumerate(reversed("".join(str(int(c, 36)) for c in x))):
        d = int(ch) * (2 if i % 2 else 1); tot += d - 9 if d > 9 else d
    return tot % 10 == 0

ISIN_RETRY_DAYS = 14

def get_isin(t):
    try:
        import yfinance as yf
        v = yf.Ticker(t).isin
        return v if isin_ok(v) else False    # False = Yahoo ha risposto ma non ha l'ISIN; None = errore di rete (si riprova al giro dopo)
    except Exception:
        return None

def yahoo_sym(s): return str(s).strip().upper().replace(".", "-")

def parse_sp500_csv(text):
    rd = csv.DictReader(io.StringIO(text)); out = []
    for row in rd:
        sym = row.get("Symbol") or row.get("symbol")
        name = row.get("Security") or row.get("Name") or sym
        sec = row.get("GICS Sector") or row.get("Sector") or ""
        if sym: out.append((yahoo_sym(sym), name, GICS.get(sec, "Altro")))
    return out

def wiki_table(url, symcols=("Symbol", "Ticker", "Ticker symbol"), min_rows=50, suffix="", norm=None):
    import pandas as pd
    tables = pd.read_html(io.StringIO(http_text(url)))
    for t in tables:
        cols = [str(c) for c in t.columns]
        sc = next((c for c in cols if c in symcols), None)
        if sc is None or len(t) < min_rows: continue
        nc = next((c for c in cols if c in ("Security", "Company", "Name")), sc)
        gc = next((c for c in cols if "Sector" in c), None)
        sym = norm if norm else (lambda v: (str(v).strip().upper() if "." in str(v) else str(v).strip().upper() + suffix)) if suffix else yahoo_sym
        return [(sym(r[sc]), str(r[nc]), GICS.get(str(r[gc]), "Altro") if gc else "Altro") for _, r in t.iterrows() if str(r[sc]).strip() not in ("", "nan")]
    print(f"[universo] nessuna tabella adatta in {url}: " + " | ".join(f"{len(t)}x{[str(c)[:18] for c in t.columns][:5]}" for t in tables if len(t) > 15)[:600], file=sys.stderr)
    return []

ADR = re.compile(r"\s*\(?\s*(?:(?:un)?sponsored\s+)?american depositary (?:shares?|receipts?).*$", re.I)
# già presenti con la quotazione europea: due volte la stessa società confonde
DOPPIONI = set("SHEL BP UL GSK HLN LYG NWG VOD RELX NGG RTO IHG WPP AZN HSBC BCS SNY NOK ERIC NVO NVS SAP FMS GRFS TS PSO SNN BTI DEO RIO BBVA SAN TEF PHG ING BUD E".split())
def parse_nasdaq_traded(text):
    """Tutte le azioni quotate negli USA (Nasdaq, NYSE, NYSE American): niente ETF, test, warrant, diritti, unit, privilegiate, SPAC."""
    out = []
    for row in csv.DictReader(io.StringIO(text), delimiter="|"):
        sym = (row.get("Symbol") or "").strip(); name = (row.get("Security Name") or "").strip()
        if not sym or sym.startswith("File Creation") or "$" in sym or "^" in sym: continue
        if row.get("ETF") == "Y" or row.get("Test Issue") == "Y" or row.get("Financial Status") not in ("N", "", None): continue
        adr = ADR.search(name)
        if adr and not re.search(r"preferred|preference|warrant|right to", name, re.I):   # società estere quotate a New York (ADS): si tengono
            if yahoo_sym(sym) in DOPPIONI: continue
            name = re.sub(r"[\s,\-–]+$", "", name[:adr.start()])
        if SKIP_NAME.search(name) or len(sym) > 5 and "." not in sym: continue
        out.append((yahoo_sym(sym), name.split(" - ")[0][:60], "Altro"))
    return out

CORE = set()    # ticker dell'universo prima delle liste extra (serve per il controllo di sicurezza sui dati scaricati)
EXTRA = set()   # titoli aggiunti solo perché sono nella tua watchlist: restano privati (mai in market.json)

# ---- Trade Republic: elenco ufficiale tradotto in codici di borsa da scanner/trade.py (documento privato extras/trade) ----
TRADE = {}        # codice -> (isin, nome, tipo A/E, milioni di $ al giorno)
TRADE_ALIAS = {}  # codice che usiamo noi -> isin, quando nell'elenco lo stesso titolo ha il codice di un'altra borsa
TRADE_NEW = set() # azioni entrate solo grazie a questo elenco: fuori dalla prova dal vivo dei segnali, che resta sullo stesso insieme di titoli
TRADE_ETF = set() # ETF entrati grazie a questo elenco
TRADE_BORSE = {"T", "HK", "AX", "TO", "OL", "WA", "VI", "LS", "ST", "CO", "HE", "MC", "PA", "DE", "MI", "AS", "BR", "SW", "L"}
TRADE_AZ_VOL, TRADE_ETF_VOL, TRADE_ETF_MAX = 5, .3, 150
LEVA = re.compile(r"\b(lev(erage[d]?)?|[2345]x|x[2345]|short(?!.?(dur|term|mat))|inverse|ultra|daily|bear|bull)\b|-[123]x", re.I)

def classe_etf(n):
    """Classe di un ETF dal nome; None se è a leva o inverso (non si aggiunge)."""
    if LEVA.search(n): return None
    for rx, c in ((r"\b(overnight|money market|cash|estr|smart ?overnight)\b|€str", "Monetario"), (r"bitcoin|ethereum|crypto|solana|ripple|xrp|cardano|litecoin|polkadot", "Cripto"), (r"\b(bond|bonds|govt|government|treasur\w*|corp|corporate|aggregate|high yield|inflation|tips|gilt|btp|bund|t-?bills?|coco|floating|credit|ibonds|debt|yr|maturity)\b", "Obbligazioni"),
                  (r"\b(gold|silver|platinum|palladium|commodit\w*|cmci|copper|oil|brent|wti|natural gas|(?<!strategic )metals)\b(?!.*(miner|producer|equit|rare earth))", "Materie prime"), (r"\b(reit|real estate|property)\b", "Immobiliare"), (r"lifestrategy|multi-?asset|portfolio", "Bilanciati")):
        if re.search(rx, n, re.I): return c
    return "ETF azionari"

def load_trade(doc=None):
    """Legge l'elenco una volta per scansione. Se manca, tutto resta come prima."""
    TRADE.clear()
    if doc is None:
        orig = os.environ.get("ROOM_CODE", "")
        try:
            if rooms(): os.environ["ROOM_CODE"] = rooms()[0]
            doc = cloud_get("extras", "trade") or {}
        finally: os.environ["ROOM_CODE"] = orig
    if doc.get("v") != 2: doc = {}   # elenco assente o costruito a metà: meglio nessuno che uno sbagliato
    for a in doc.get("i") or []:
        try: i, n, k, t, v = a
        except (TypeError, ValueError): continue
        if t and isinwd.isin_ok(i) and (t not in TRADE or v > TRADE[t][3]): TRADE[t] = (i, str(n)[:60], k, float(v or 0))
    TRADE_ALIAS.clear(); TRADE_ALIAS.update({str(t): i for t, i in (doc.get("alias") or {}).items() if isinwd.isin_ok(str(i)) and t not in TRADE})
    if TRADE: print(f"[trade] {len(doc.get('i') or [])} strumenti, {len(TRADE)} con codice di borsa, elenco del {str(doc.get('at'))[:10]}", file=sys.stderr)
    return len(TRADE)

def add_trade(add, uni):
    TRADE_NEW.clear(); TRADE_ETF.clear(); gia = {i for t, i in TRADE_ALIAS.items() if t in uni}
    for t, (i, n, k, v) in sorted(TRADE.items(), key=lambda x: -x[1][3]):
        suf = t.rsplit(".", 1)[1] if "." in t else "US"
        if t in uni or suf not in TRADE_BORSE or i in gia: continue
        if k == "A" and v >= TRADE_AZ_VOL:
            add(t, n, "Milano" if suf == "MI" else "Altro" if suf in ("T", "HK", "AX", "TO") else "Europa"); TRADE_NEW.add(t)
        elif k == "E" and suf == "MI" and v >= TRADE_ETF_VOL and len(TRADE_ETF) < TRADE_ETF_MAX and (c := classe_etf(n)):
            add(t, n, "ETF"); TRADE_ETF.add(t); ETF_CLASS[t] = c; ETF_META[t] = {"isin": i, "dom": i[:2], **({"pol": "acc"} if re.search(r"\(acc|\bacc\b", n, re.I) else {"pol": "dist"} if re.search(r"\bdist\b", n, re.I) else {})}
    if TRADE: print(f"[trade] aggiunti {len(TRADE_NEW)} azioni e {len(TRADE_ETF)} ETF; già presenti {sum(1 for t in uni if t in TRADE)}", file=sys.stderr)

def build_universe(watch):
    uni = {}; EXTRA.clear()
    def add(t, n, s):
        if t and t not in uni: uni[t] = (t, n, s)
    for src, fn in (("S&P 500", lambda: parse_sp500_csv(http_text(SP500_CSV))),
                    ("S&P 500 (Wikipedia)", lambda: wiki_table("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies")),
                    ("S&P 400", lambda: wiki_table(WIKI["sp400"])), ("Nasdaq-100", lambda: wiki_table(WIKI["ndx"]))):
        if src == "S&P 500 (Wikipedia)" and len(uni) >= 400: continue
        try:
            rows = fn(); [add(*r) for r in rows]; print(f"[universo] {src}: {len(rows)}", file=sys.stderr)
        except Exception as e:
            print(f"[universo] {src} non disponibile: {e}", file=sys.stderr)
    for sec, tl in THEMES.items(): [add(t, t, sec) for t in tl]
    for tl in EUROPE.values(): [add(t, t, "Milano" if t.endswith(".MI") else "Europa") for t in tl]
    for t, n in ETFS: add(t, n, "ETF")
    add("ANT", "Anthropic", "Tech/AI")   # quotata sul Nasdaq dal novembre 2026: titolo seguito anche con poca storia (con avviso)
    CORE.clear(); CORE.update(uni)
    if WIDE:   # allarga il bacino: S&P 600, indici europei e tutte le azioni USA liquide (le liste che falliscono vengono saltate)
        extra = [("S&P 600", lambda: wiki_table("https://en.wikipedia.org/wiki/List_of_S%26P_600_companies"))]
        extra += [(n, (lambda u=u, sfx=sfx: wiki_table(u, min_rows=15, suffix=sfx))) for n, u, sfx in EU_INDEX]
        extra += [(n, (lambda u=u, nm=nm: wiki_table(u, min_rows=15, norm=nm))) for n, u, nm in EU_INDEX_NORM]
        extra += [("tutte le azioni USA", lambda: parse_nasdaq_traded(http_text(NASDAQ_TRADED, timeout=60)))]
        for src, fn in extra:
            try:
                rows = fn(); before = len(uni)
                if src == "FTSE MIB": MIB.clear(); MIB.update(t for t, _, _ in rows)
                for t, n, sec in rows: add(t, n, "Milano" if t.endswith(".MI") else ("Europa" if "." in t else sec))
                print(f"[universo] {src}: {len(rows)} (nuovi {len(uni) - before})", file=sys.stderr)
            except Exception as e:
                print(f"[universo] {src} non disponibile: {e}", file=sys.stderr)
    add_trade(add, uni)
    for w in watch:
        t = str(w.get("t", "")).strip().upper()
        if t and len(t) <= 12 and all(ch.isalnum() or ch in ".-=^" for ch in t):
            if t not in uni: EXTRA.add(t)
            tr = TRADE.get(t); add(t, tr[1] if tr else t, "ETF" if tr and tr[2] == "E" else "Altro")
            if tr and tr[2] == "E" and t not in ETF_CLASS: ETF_CLASS[t] = classe_etf(tr[1]) or "ETF azionari"; ETF_META.setdefault(t, {"isin": tr[0], "dom": tr[0][:2]})
    return list(uni.values())

# ---------- dati ----------
STALE_DAYS = 7   # ultimo dato più vecchio di così: lo strumento è fermo o non aggiornato, meglio non mostrarlo come attuale

NUOVE_VOL = 50e6   # scambi medi al giorno (20 sedute) da cui una società appena quotata entra anche con poca storia
def storia_minima(t, sub):
    if t in PINNED or t in NOTI: return 16
    if t in EXTRA: return 40   # lo segui tu: si analizza anche con poca storia, con avviso
    if not re.fullmatch(r"[A-Z]{1,5}|[A-Z0-9-]+\.[A-Z]{1,2}", t) or t in ETF_T or len(sub) < 40: return 210
    return 40 if float((sub["Close"].tail(20) * sub["Volume"].tail(20)).mean()) >= NUOVE_VOL and not t.endswith(".L") else 210

def data_quality(t, s, today=None):
    """Controlli di coerenza sui prezzi scaricati (fonte gratuita e non ufficiale).
    Ritorna (usabile, avvisi): se i dati recenti sono incoerenti o troppo vecchi lo strumento si scarta,
    se c'è solo qualcosa di strano (un salto enorme, pochi scambi) resta ma con un avviso visibile nell'app."""
    c, h, l, v, d = s["c"], s["h"], s["l"], s["v"], s["d"]; n = len(c); flags = []
    today = today or datetime.now(timezone.utc).date()
    if min(c[-60:]) <= 0 or min(l[-60:]) <= 0: return False, ["prezzi nulli o negativi"]
    bad = [i for i in range(max(0, n - 60), n) if h[i] < l[i] * 0.999 or c[i] > h[i] * 1.01 or c[i] < l[i] * 0.99]
    if bad and bad[-1] >= n - 5: return False, ["barre dei prezzi incoerenti negli ultimi giorni"]
    try: last = datetime.fromisoformat(d[-1]).date()
    except ValueError: return False, ["data dell'ultimo prezzo non valida"]
    if (today - last).days > STALE_DAYS: return False, [f"ultimo prezzo del {d[-1]}: troppo vecchio"]
    lim = 0.6 if t.endswith("-USD") else 0.5
    for i in range(n - 5, n):
        r = c[i] / c[i - 1] - 1
        if abs(r) > lim: flags.append(f"salto di {r * 100:+.0f}% il {d[i][8:10]}/{d[i][5:7]}: verifica il dato prima di fidarti")
    if bad: flags.append("alcune barre recenti dei prezzi sono incoerenti")
    if not t.endswith("-USD") and sum(1 for x in v[-20:] if x == 0) >= 10: flags.append("scambi scarsi: molti giorni senza volumi, il prezzo può essere poco affidabile")
    return True, flags

SENZA_CHIUSURA = {}   # titolo -> giorni recenti in cui la fonte dà gli scambi ma non il prezzo: la seduta c'è stata, va ricostruita

def series_from_df(df, tickers):
    import pandas as pd
    multi = isinstance(df.columns, pd.MultiIndex); out = {}
    for t in tickers:
        try:
            sub = df[t] if multi else df
            coda = sub.tail(15); SENZA_CHIUSURA[t] = [d.strftime("%Y-%m-%d") for d in coda.index[coda["Close"].isna() & (coda["Volume"] > 0)]]
            sub = sub.dropna(subset=["Open", "Close", "High", "Low"])          # senza il volume la seduta resta: buttarla falsava la variazione del giorno
            sub = sub.assign(Volume=sub["Volume"].fillna(0))
            if len(sub) < storia_minima(t, sub):   # quotazioni recenti: bastano pochi mesi se sono molto scambiate, con avviso e senza segnali
                if t in PINNED: print(f"[prezzi] {t}: solo {len(sub)} sedute con dati completi, non analizzato", file=sys.stderr)
                continue
            sub = sub.tail(260)
            if t not in ETF_T and t not in TRADE_ETF and t not in EXTRA and t not in CALCIO and (float(sub["Close"].iloc[-1]) < MIN_PRICE or
                                   float((sub["Close"].tail(20) * sub["Volume"].tail(20)).mean()) < MIN_DOLLAR_VOL): continue   # scarta subito i titoli illiquidi: meno memoria
            nd = 4 if float(sub["Close"].iloc[-1]) < 5 else 2      # sotto i 5 $ servono più decimali (cripto e titoli a prezzo basso)
            r2 = lambda s: [round(float(x), nd) for x in s]
            ser = {"o": r2(sub["Open"]), "c": r2(sub["Close"]), "h": r2(sub["High"]), "l": r2(sub["Low"]), "v": [int(x) for x in sub["Volume"]],
                   "d": [d.strftime("%Y-%m-%d") for d in sub.index]}
            ok, flags = data_quality(t, ser)
            if not ok:
                print(f"[qualità] {t} scartato: {flags[0]}", file=sys.stderr); continue
            if flags: ser["dq"] = flags
            ser["h"] = [max(a) for a in zip(ser["h"], ser["o"], ser["c"])]; ser["l"] = [min(a) for a in zip(ser["l"], ser["o"], ser["c"])]   # a volte la chiusura esce di poco dal minimo-massimo dato dalla fonte
            out[t] = ser
        except Exception as e:
            if t in PINNED: print(f"[prezzi] {t}: scartato per errore ({type(e).__name__})", file=sys.stderr)
            continue
    return out

# Giorni feriali di chiusura (fonti: NYSE, Borsa Italiana, Euronext, Cboe Europe; controllati il 26/12/2026). Lo stesso elenco è in index.html (MKT_DAYS): un test li confronta
CHIUSO = {"US": {"2026-11-26", "2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"},
          "MI": {"2026-12-24", "2026-12-25", "2026-12-31", "2027-01-01", "2027-03-26", "2027-03-29"},
          "AS": {"2026-12-25", "2027-01-01", "2027-03-26", "2027-03-29"},
          "PA": {"2026-12-25", "2027-01-01", "2027-03-26", "2027-03-29"},
          "BR": {"2026-12-25", "2027-01-01", "2027-03-26", "2027-03-29"},
          "LS": {"2026-12-25", "2027-01-01", "2027-03-26", "2027-03-29"},
          "MC": {"2026-12-25", "2027-01-01", "2027-03-26", "2027-03-29"},
          "L": {"2026-12-25", "2026-12-28", "2027-01-01", "2027-03-26", "2027-03-29", "2027-05-03", "2027-05-31", "2027-08-30", "2027-12-27", "2027-12-28"},
          "DE": {"2026-12-24", "2026-12-25", "2026-12-31", "2027-01-01", "2027-03-26", "2027-03-29", "2027-12-24", "2027-12-31"},
          "ST": {"2026-12-24", "2026-12-25", "2026-12-31", "2027-01-01", "2027-01-06", "2027-03-26", "2027-03-29", "2027-05-06", "2027-06-25", "2027-12-24", "2027-12-31"},
          "HE": {"2026-12-24", "2026-12-25", "2026-12-31", "2027-01-01", "2027-01-06", "2027-03-26", "2027-03-29", "2027-05-06", "2027-06-25", "2027-12-06", "2027-12-24", "2027-12-31"},
          "SW": {"2026-12-24", "2026-12-25", "2026-12-31", "2027-01-01", "2027-03-26", "2027-03-29", "2027-05-06", "2027-05-17", "2027-12-24", "2027-12-31"},
          "CO": {"2026-12-24", "2026-12-25", "2026-12-31", "2027-01-01", "2027-03-25", "2027-03-26", "2027-03-29", "2027-05-06", "2027-05-07", "2027-05-17", "2027-12-24", "2027-12-31"},
          "OL": {"2026-12-24", "2026-12-25", "2026-12-31", "2027-01-01", "2027-03-25", "2027-03-26", "2027-03-29", "2027-05-06", "2027-05-17", "2027-12-24", "2027-12-31"},
          "VI": {"2026-12-24", "2026-12-25", "2026-12-31", "2027-01-01", "2027-03-26", "2027-03-29", "2027-10-26", "2027-12-24", "2027-12-31"},
          "WA": {"2026-12-24", "2026-12-25", "2026-12-31", "2027-01-01", "2027-01-06", "2027-03-26", "2027-03-29", "2027-05-03", "2027-05-27", "2027-11-01", "2027-11-11", "2027-12-24", "2027-12-31"}}

def market_of(t):
    return "US" if re.fullmatch(r"[A-Z]{1,5}", t) else t.rsplit(".", 1)[1] if re.search(r"\.[A-Z]{1,2}$", t) else None

def missing_days(series, now=None, back=12):
    """Sedute recenti che mancano, per titolo. Milano e USA: dal calendario. Altre borse: giorni che la maggior parte dei titoli di quella borsa ha.
    Ovunque: i giorni con scambi ma senza prezzo (il 28/12/2026 mancava la chiusura a tutta Tokyo e a tutta Hong Kong, e nessuno se ne accorgeva)."""
    from collections import Counter
    now = now or datetime.now(timezone.utc); by = {}
    for t in series:
        m = market_of(t)
        if m: by.setdefault(m, []).append(t)
    out = {}
    for m, T in by.items():
        days = [(now.date() - timedelta(days=k)).isoformat() for k in range(back)]
        if m in CHIUSO: exp = [d for d in days if datetime.fromisoformat(d).weekday() < 5 and d not in CHIUSO[m] and bar_complete(T[0], d, now)]
        else:
            cnt = Counter(d for t in T for d in series[t]["d"][-back:]); exp = [d for d in days if cnt[d] > len(T) * 0.5]
        for t in T:
            have = set(series[t]["d"][-back - 3:]); vuoti = [d for d in SENZA_CHIUSURA.get(t, []) if d in days and bar_complete(t, d, now)]
            miss = sorted(d for d in {*exp, *vuoti} if d not in have and d > series[t]["d"][0])
            if miss: out[t] = miss
    return out

def daily_from_hours(df, t, days):
    """Ricostruisce le sedute richieste dalle barre orarie (solo orario ordinario)."""
    rule = session_rule(t); sub = df.dropna(subset=["Open", "High", "Low", "Close"]); out = {}
    for d in days:
        g = sub[[x.strftime("%Y-%m-%d") == d and (rule is None or rule[0] <= x.hour * 60 + x.minute < rule[1]) for x in sub.index]]
        if len(g) < 3: continue
        out[d] = (float(g["Open"].iloc[0]), float(g["High"].max()), float(g["Low"].min()), float(g["Close"].iloc[-1]), int(g["Volume"].fillna(0).sum()))
    return out

SALUTE = {}           # esito dei controlli sui dati: l'app avvisa solo se qualcosa non va

def repair_days(series, first=(), now=None, loader=None, limit=400, limit5=6000):
    """Rimette le sedute che Yahoo ha saltato. Quelle che non si trovano vengono dichiarate nell'app."""
    from collections import Counter
    miss = missing_days(series, now); SALUTE.update(tot=len(series), miss=0)
    if not miss: print("[sedute] nessuna seduta mancante", file=sys.stderr); return series
    print("[sedute] titoli con sedute mancanti: " + ", ".join(f"{k} {v}" for k, v in Counter(market_of(t) for t in miss).most_common(8)) +
          " | giorni: " + ", ".join(f"{k} {v}" for k, v in Counter(d for x in miss.values() for d in x).most_common(6)), file=sys.stderr)
    first = set(first); T = sorted(miss, key=lambda t: (t not in first, t not in ETF_T, t)); ok = 0
    # buchi degli ultimi giorni (capita che la fonte salti la chiusura di ieri per tutta la borsa): bastano 5 giorni di barre orarie, veloci anche per migliaia di titoli. Buchi più vecchi: un mese di barre, solo per i primi.
    rec = ((now or datetime.now(timezone.utc)).date() - timedelta(days=5)).isoformat()
    new = [t for t in T if min(miss[t]) >= rec][:limit5]; old = [t for t in T if min(miss[t]) < rec][:limit]
    if loader is None:
        import yfinance as yf
        loader = lambda p, per="1mo": yf.download(p, period=per, interval="60m", auto_adjust=True, group_by="ticker", threads=True, progress=False)
    import inspect
    two = len(inspect.signature(loader).parameters) > 1
    for part, per in [(L[i:i + n], per) for L, n, per in ((old, 100, "1mo"), (new, 300, "5d")) for i in range(0, len(L), n)]:
        try: df = loader(part, per) if two else loader(part)
        except Exception as e: print(f"[sedute] barre orarie non scaricate: {type(e).__name__}", file=sys.stderr); continue
        for t in part:
            try:
                s = series[t]; sub = df[t] if getattr(df.columns, "nlevels", 1) > 1 else df
                if getattr(sub.index, "tz", None) is not None and rule_tz(t): sub = sub.tz_convert(rule_tz(t))
                nd = 4 if s["c"][-1] < 5 else 2
                for d, (o, h, l, cl, v) in sorted(daily_from_hours(sub, t, miss[t]).items()):
                    k = next((j for j, x in enumerate(s["d"]) if x > d), len(s["d"])); near = s["c"][max(0, k - 1)]
                    if not (near * 0.6 < cl < near * 1.6): continue
                    for key, val in zip("ohlc", (o, h, l, cl)): s[key].insert(k, round(val, nd))
                    s["v"].insert(k, v); s["d"].insert(k, d); miss[t] = [x for x in miss[t] if x != d]
                if not miss[t]: ok += 1
            except Exception: continue
    left = {t: m for t, m in miss.items() if m}
    for t, m in left.items():
        series[t].setdefault("dq", []).insert(0, "nella fonte manca la seduta del " + ", ".join(f"{d[8:10]}/{d[5:7]}" for d in m[-3:]) + ": la variazione del giorno può essere sbagliata")
    SALUTE["miss"] = len(left)
    print(f"[sedute] ricostruiti {ok} titoli, ancora incompleti {len(left)}", file=sys.stderr)
    return series

def rule_tz(t):
    for rx, tz in SESS_TZ:
        if rx.search(str(t)): return tz
    return None

def download_all(tickers, chunk=100):
    import yfinance as yf
    res = {}; t0 = time.time()
    for i in range(0, len(tickers), chunk):
        if time.time() - t0 > DOWNLOAD_BUDGET:
            print(f"[prezzi] tempo massimo raggiunto: scaricati {i} titoli su {len(tickers)}, il resto alla prossima scansione", file=sys.stderr); break
        part = tickers[i:i+chunk]
        for attempt in range(2):
            try:
                df = yf.download(part, period="14mo", interval="1d", auto_adjust=True, group_by="ticker", threads=True, progress=False)
                res.update(series_from_df(df, part)); break
            except Exception as e:
                print(f"[prezzi] blocco {i//chunk} tentativo {attempt+1}: {e}", file=sys.stderr); time.sleep(5)
        time.sleep(1)
    try: repair_days(res, PINNED)
    except Exception as e: print(f"[sedute] controllo non riuscito: {type(e).__name__}: {e}", file=sys.stderr)
    return res

SEC = None            # lettore dei bilanci SEC: creato in main se c'è SEC_USER_AGENT (nome e email)
SEC_BUDGET_S = 900    # oltre questo tempo si passa a Yahoo per i titoli rimasti
SEC_T0 = 0.0

def get_fund(ticker):
    global SEC
    if SEC is not None:
        if time.time() - SEC_T0 > SEC_BUDGET_S:
            print("[sec] tempo a disposizione finito: per gli altri titoli si usa Yahoo", file=sys.stderr); SEC = None
        else:
            try:
                f = SEC.fund(ticker)
                if f: return f
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):   # la SEC ci sta limitando: si smette per questo giro e si usa Yahoo
                    print(f"[sec] limite o blocco (HTTP {e.code}): per gli altri titoli si usa Yahoo", file=sys.stderr); SEC = None
            except Exception as e:
                print(f"[sec] {ticker}: {type(e).__name__}", file=sys.stderr)
    a = AZ.get(ticker)
    if a and a.get("fund"): return a["fund"]
    try: return aziendemod.prospetti(ticker)
    except Exception as e:
        print(f"[warn] bilanci {ticker}: {type(e).__name__}", file=sys.stderr)
    return None

AZ = {}      # ticker -> bilanci, date e nome letti a inizio analisi (aziende.py)
CALOK = set()   # titoli di cui il calendario dei conti è stato letto davvero: senza, l'app dice che non lo sa
EXDIV = {}   # ticker -> data di stacco del dividendo, riempito da next_earnings (stessa richiesta al calendario)

def next_earnings(ticker, days=45):
    a = AZ.get(ticker)
    if a and a.get("cal"):
        CALOK.add(ticker)
        if a.get("ex"): EXDIV[ticker] = a["ex"]
        return a.get("er")
    try:
        import yfinance as yf
        cal = yf.Ticker(ticker).calendar
        if isinstance(cal, dict) and cal: CALOK.add(ticker)
        today = datetime.now(timezone.utc).date()
        def pick(key):
            raw = cal.get(key) if isinstance(cal, dict) else None
            if raw is None: return None
            for d in (raw if isinstance(raw, (list, tuple)) else [raw]):
                dd = d if hasattr(d, "year") else datetime.fromisoformat(str(d)[:10]).date()
                if 0 <= (dd - today).days <= days: return dd.isoformat()
            return None
        try:
            ex = pick("Ex-Dividend Date")
            if ex: EXDIV[ticker] = ex
        except Exception:
            pass
        return pick("Earnings Date")
    except Exception:
        pass
    return None

CAL_SKIP = re.compile(r"(-USD$|-EUR$|=X$|=F$|^\^|^[A-Z]{2}\d{10}$)")

def own_calendar(tickers, rows, days=45, limit=40):
    """Conti e stacco del dividendo dei SOLI titoli dell'utente (watchlist, posizioni, portafoglio di prova): resta privato, va solo su Supabase."""
    out = []
    for t in sorted(set(tickers))[:limit]:
        if CAL_SKIP.search(t) or (t in rows and rows[t].get("s") == "ETF"): continue
        EXDIV.pop(t, None)
        er = next_earnings(t, days); ex = EXDIV.get(t)
        if er or ex:
            e = {"t": t}
            if er: e["er"] = er
            if ex: e["ex"] = ex
            out.append(e)
    return out

def load_json(p):
    try: return json.loads(Path(p).read_text())
    except Exception: return None

TICKER_RE = re.compile(r"[A-Za-z0-9.^=\-]{1,20}")   # solo simboli plausibili: niente testo libero che finisca in richieste o messaggi

def load_cloud(col):
    url, key, room = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"), os.getenv("ROOM_CODE")
    if not (url and key and room): return []
    q = f"{url.rstrip('/')}/rest/v1/ar_docs?select=data&col=eq.{urllib.parse.quote(col)}"
    hdr = {"apikey": key, "x-room": room}
    if key.startswith("eyJ"): hdr["Authorization"] = f"Bearer {key}"   # le chiavi "publishable" nuove non sono JWT
    try:
        with urllib.request.urlopen(urllib.request.Request(q, headers=hdr), timeout=20) as r:
            return [row["data"] for row in json.load(r) if isinstance(row.get("data"), dict) and TICKER_RE.fullmatch(str(row["data"].get("t") or ""))]
    except Exception as e:
        print(f"[warn] {col} dal cloud non letto: {e}", file=sys.stderr); return []

def cloud_hdr(extra=None):
    key, room = os.getenv("SUPABASE_KEY"), os.getenv("ROOM_CODE")
    h = {"apikey": key, "x-room": room, "Content-Type": "application/json"}
    if key.startswith("eyJ"): h["Authorization"] = f"Bearer {key}"   # le chiavi "publishable" nuove non sono JWT
    h.update(extra or {}); return h

def cloud_ready(): return all(os.getenv(k) for k in ("SUPABASE_URL", "SUPABASE_KEY", "ROOM_CODE"))

def nome_doc(col, id_):
    """Per i registri, che sono pubblici: mai la sigla di un titolo, solo il tipo di documento."""
    return col + "/" + re.match(r"[a-z_]*", str(id_)).group()

def cloud_get(col, id_):
    """Un solo documento di ar_docs (non filtrato per 't')."""
    if not cloud_ready(): return None
    q = f"{os.getenv('SUPABASE_URL').rstrip('/')}/rest/v1/ar_docs?select=data&col=eq.{urllib.parse.quote(col)}&id=eq.{urllib.parse.quote(id_)}"
    try:
        with urllib.request.urlopen(urllib.request.Request(q, headers=cloud_hdr()), timeout=20) as r:
            rows = json.load(r); return rows[0]["data"] if rows else None
    except Exception as e:
        print(f"[warn] {nome_doc(col, id_)} non letto: {e}", file=sys.stderr); return None

def cloud_put(col, id_, data):
    if not cloud_ready(): return False
    room = os.getenv("ROOM_CODE")
    body = json.dumps([{"room": room, "col": col, "id": id_, "data": data, "updated_at": datetime.now(timezone.utc).isoformat()}]).encode()
    try:
        req = urllib.request.Request(f"{os.getenv('SUPABASE_URL').rstrip('/')}/rest/v1/ar_docs?on_conflict=room,col,id", data=body,
                                     headers=cloud_hdr({"Prefer": "resolution=merge-duplicates,return=minimal"}), method="POST")
        urllib.request.urlopen(req, timeout=20).read(); return True
    except Exception as e:
        print(f"[warn] {nome_doc(col, id_)} non scritto: {e}", file=sys.stderr); return False

def cloud_push():
    """In una lettura sola: il documento del server e i telefoni iscritti alle notifiche. None se la lettura non riesce (mai confuso con "nessuno")."""
    if not cloud_ready(): return None
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{os.getenv('SUPABASE_URL').rstrip('/')}/rest/v1/ar_docs?select=id,data&col=eq.alerts&id=like.push*", headers=cloud_hdr()), timeout=20) as r: L = json.load(r)
        return next((x["data"] for x in L if x["id"] == "push_srv"), None), {x["id"]: x["data"] for x in L if str(x["id"]).startswith("pushdev-") and isinstance(x["data"], dict)}
    except Exception as e: print(f"[warn] notifiche non lette: {type(e).__name__}", file=sys.stderr); return None

def cloud_del(col, id_):
    try: urllib.request.urlopen(urllib.request.Request(f"{os.getenv('SUPABASE_URL').rstrip('/')}/rest/v1/ar_docs?col=eq.{urllib.parse.quote(col)}&id=eq.{urllib.parse.quote(id_)}", headers=cloud_hdr({"Prefer": "return=minimal"}), method="DELETE"), timeout=20).read()
    except Exception as e: print(f"[warn] {col} non cancellato: {type(e).__name__}", file=sys.stderr)

def rooms(): return [r.strip() for r in os.getenv("ROOM_CODE", "").split(",") if r.strip()]

def each_room(fn):
    """Esegue fn() una volta per ogni codice stanza (ROOM_CODE può contenerne più d'uno, separati da virgola: un diario a testa)."""
    orig = os.environ.get("ROOM_CODE", ""); out = []
    try:
        for r in rooms():
            os.environ["ROOM_CODE"] = r; out.append(fn())
    finally:
        os.environ["ROOM_CODE"] = orig
    return out

def load_watch_one(): return load_cloud("watch")

def load_watch():
    seen, out = set(), []
    for lst in each_room(lambda: load_cloud("watch")):
        for w in lst:
            k = str(w["t"]).upper()
            if k not in seen: seen.add(k); out.append(w)
    return out
def load_journal(): return [j for j in load_cloud("journal") if j.get("status") == "open"]   # per stanza: vedi quick_main

# ---------- analisi ----------
MARGINE = .02      # il mercato cambia stato solo quando passa la media lunga di almeno il 2%. Esame del 31/12/2026 dal 2009: 1,6 cambi l'anno invece di 5,5, con risultati simili
def in_discesa(c, k=MARGINE):
    """Sotto la media a 200 giorni, con un margine: vale l'ultima volta che il prezzo se n'è staccato di almeno k, da una parte o dall'altra."""
    n = len(c)
    if n < 200: return False
    s = sum(c[n-200:])
    for i in range(n, 199, -1):
        a = s / 200
        if c[i-1] > a * (1 + k): return False
        if c[i-1] < a * (1 - k): return True
        if i > 200: s += c[i-201] - c[i-1]
    return c[199] < sum(c[:200]) / 200
def regime_di(c): return "ribassista" if in_discesa(c) else "rialzista" if c[-1] > sma(c, 50) > sma(c, 200) else "cauto"

def market_regime(spy, vix, breadth200, breadth50, highs, n):
    m = metrics(spy); regime = regime_di(spy["c"])
    return {"regime": regime, "spy": {k: round(m[k], 2) for k in ("price", "chg1d", "sma50", "sma200", "rsi")},
            "vix": round(vix["c"][-1], 1) if vix else None, "breadth200": round(breadth200), "breadth50": round(breadth50),
            "highs": highs, "n": n}

def analyse(series, uni, prev, watch, insiders, args):
    meta = {t: (n, s) for t, n, s in uni}
    spy = series.get("SPY"); vix = series.get("^VIX")
    rows = {}
    for t, s in series.items():
        if t not in meta or t == "^VIX": continue
        n, sec = meta[t]
        c = s["c"]
        if sec != "ETF" and t not in EXTRA and t not in CALCIO and (c[-1] < MIN_PRICE or sum(a*b for a, b in zip(c[-20:], s["v"][-20:])) / 20 < MIN_DOLLAR_VOL): continue
        if len(c) < 16: continue   # meno di 16 sedute: RSI e volatilità a 14 giorni non hanno senso
        m = metrics(s)
        if m["sma200"] <= 0 or not math.isfinite(m["rsi"]): continue
        if len(c) < 200:   # appena quotato: avviso ben visibile e nessun segnale ENTRA
            s["dq"] = list(s.get("dq") or []) + [f"Quotata da poco: solo {len(c)} sedute di storia. Le medie a 50 e 200 giorni sono calcolate sui giorni disponibili e il punteggio è poco affidabile. Aspetta più storia prima di fidarti dei segnali."]
        rows[t] = {"t": t, "n": n, "s": sec, "fund": None, "m": m, "ser": s, "short": len(c) < 200 or t in CALCIO}
    stocks = [t for t, r in rows.items() if r["s"] != "ETF"]
    ranks = rs_rank([(t, perf(rows[t]["ser"]["c"])) for t in stocks])
    for t in stocks: rows[t]["rs"] = ranks[t]
    # candidati ai fondamentali: in trend e con buon punteggio tecnico
    pre = {t: score({"s": rows[t]["s"]}, rows[t]["m"]) for t in rows}
    watch_t = {str(w["t"]).upper() for w in watch}
    cand = sorted([t for t in stocks if rows[t]["m"]["price"] > rows[t]["m"]["sma200"] and pre[t]["total"] >= 53], key=lambda t: -pre[t]["total"])[:CANDIDATES_MAX]
    cand = list(dict.fromkeys(cand + [t for t in watch_t if t in rows and rows[t]["s"] != "ETF"]))
    now = datetime.now(timezone.utc)
    for t in cand:
        old = prev.get(t)
        src = (old.get("fund") or {}).get("src") if old else None
        eta = FUND_MAX_AGE_SEC if (src == "sec" or (SEC is not None and src == "yahoo")) else FUND_MAX_AGE   # i dati senza fonte (vecchi) con la SEC attiva si rileggono una volta
        if old and old.get("fundAt") and now - datetime.fromisoformat(old["fundAt"]) < eta and not (SEC is not None and old.get("fund") and not src):
            rows[t]["fund"], rows[t]["fundAt"] = old.get("fund"), old["fundAt"]
        else:
            f = args["get_fund"](t)
            if f: rows[t]["fund"], rows[t]["fundAt"] = f, now.isoformat()
            elif old: rows[t]["fund"], rows[t]["fundAt"] = old.get("fund"), old.get("fundAt")
    for t in stocks:   # non solo i candidati: chi è già stato letto non perde i bilanci
        if rows[t].get("fund"): continue
        o, a = prev.get(t) or {}, AZ.get(t) or {}
        if a.get("fund"): rows[t]["fund"], rows[t]["fundAt"] = a["fund"], now.isoformat()
        elif o.get("fund") and o.get("fundAt") and now - datetime.fromisoformat(o["fundAt"]) < FUND_KEEP: rows[t]["fund"], rows[t]["fundAt"] = o["fund"], o["fundAt"]
    for t in stocks:
        nm = (AZ.get(t) or {}).get("n") or (prev.get(t) or {}).get("n")
        if nm and nm != t and rows[t]["n"] in ("", None, t): rows[t]["n"] = nm
    from collections import Counter
    cf = Counter(((rows[t]["fund"] or {}).get("src") or "yahoo (vecchio)") if rows[t].get("fund") else "nessuno" for t in cand if t in rows)
    print(f"[fondamentali] {len(cand)} candidati: " + ", ".join(f"{k} {v}" for k, v in sorted(cf.items())), file=sys.stderr)
    bd, bc = (spy["d"], spy["c"]) if spy else ([], [])
    for t, r in rows.items():
        r["sc"] = score(r, r["m"])
        if r.get("short") and r["sc"].get("signal") == "ENTRA": r["sc"]["signal"] = "WATCH"
        x = {}
        if r["s"] != "ETF":
            if base_flag(r["ser"]["c"], r["m"]): x["base"] = 1
            if vcp(r["ser"]["c"], r["ser"]["h"], r["ser"]["l"], r["ser"]["v"], r["m"]): x["vcp"] = 1
            if spy and rs_lead(r["ser"]["d"], r["ser"]["c"], bd, bc): x["rsLead"] = 1
            if t in insiders: x["ins"] = insiders[t]
        r["x"] = x
    # conti in arrivo: solo per i migliori
    top = sorted(rows.values(), key=lambda r: -r["sc"]["total"])[:60]
    da_leggere = {r["t"] for r in top if r["s"] != "ETF" and (r["sc"]["signal"] in ("ENTRA", "WATCH") or r["t"] in watch_t)}
    oggi_s = now.date().isoformat()
    for t in stocks:
        r, o = rows[t], prev.get(t) or {}
        if t not in da_leggere and t not in AZ:   # letto da poco: vale la lettura di prima
            if o.get("cal"):
                r["cal"] = o["cal"]
                for k in ("er", "ex"):
                    if str((o.get("x") or {}).get(k) or "") >= oggi_s: r["x"][k] = o["x"][k]
            continue
        if t not in AZ and o.get("cal") and now - datetime.fromisoformat(o["cal"]) < timedelta(hours=20): er, ex, letto = (o.get("x") or {}).get("er"), (o.get("x") or {}).get("ex"), o["cal"]
        else: er = args["next_earnings"](t); ex = EXDIV.get(t); letto = now.isoformat(timespec="seconds") if t in CALOK else None
        if er and er >= oggi_s: r["x"]["er"] = er
        if ex and ex >= oggi_s: r["x"]["ex"] = ex
        if letto: r["cal"] = letto
    n_up200 = sum(1 for t in stocks if rows[t]["m"]["price"] > rows[t]["m"]["sma200"])
    n_up50 = sum(1 for t in stocks if rows[t]["m"]["price"] > rows[t]["m"]["sma50"])
    highs = sum(1 for t in stocks if rows[t]["m"]["price"] >= 0.98 * rows[t]["m"]["high52"])
    N = max(1, len(stocks))
    market = market_regime(spy, vix, 100*n_up200/N, 100*n_up50/N, highs, len(stocks)) if spy else None
    secs = sector_strength(rows)
    if market is not None:
        market["sectors"] = secs[:8]
        market["classes"] = class_panorama(rows)
    lead = {d["s"] for d in secs[:3] if d["rs"] >= 55}
    for r in rows.values():
        if r["s"] in lead and r.get("rs", 0) >= 70 and r["m"]["price"] > r["m"]["sma200"]: r["x"]["sec"] = 1
    return rows, market

def pasqua(y):
    a, b, c = y % 19, y // 100, y % 100; d = (19*a + b - b//4 - (b - (b+8)//25 + 1)//3 + 15) % 30; e = (32 + 2*(b % 4) + 2*(c//4) - d - c % 4) % 7; m = (a + 11*d + 22*e) // 451
    return date(y, (d + e - 7*m + 114) // 31, (d + e - 7*m + 114) % 31 + 1)

def borsa_chiusa(t, d):
    """Giorni di chiusura di Milano e Francoforte. Per le altre borse: None, non lo sappiamo."""
    if not re.search(r"\.(MI|DE)$", str(t)): return None
    p = pasqua(d.year)
    return d.weekday() > 4 or (d.month, d.day) in ((1, 1), (5, 1), (12, 24), (12, 25), (12, 26), (12, 31)) or d in (p - timedelta(days=2), p + timedelta(days=1))

def data_attesa(t, ref):
    """Ultima seduta che ci si aspetta per quel titolo: la più comune, togliendo i giorni in cui la sua borsa era chiusa."""
    d = datetime.fromisoformat(ref[:10]).date()
    while borsa_chiusa(t, d): d -= timedelta(days=1)
    return d.isoformat()

STORIA = {}            # serie complete dei titoli pubblicati con il solo grafico breve: un file ciascuno, l'app lo scarica quando si apre la scheda
def storia_scrivi(items, dove):
    """Solo titoli già presenti nel file pubblico: niente che riveli la lista privata."""
    import shutil
    shutil.rmtree(dove, ignore_errors=True); dove.mkdir(parents=True); n = 0
    for it in items:
        if "c" in it or it["t"] not in STORIA or not re.fullmatch(r"[A-Z0-9.^=\-]{1,12}", it["t"]): continue
        (dove / (it["t"] + ".json")).write_text(json.dumps(STORIA[it["t"]], separators=(",", ":"))); n += 1
    return n

def pack(rows, watch_t):
    """Abbina serie complete solo ai titoli più interessanti: tiene il file leggero."""
    ranked = sorted(rows.values(), key=lambda r: -r["sc"]["total"])
    full = {r["t"] for r in ranked[:80]} | {r["t"] for r in rows.values() if r["t"] in ETF_T or r["t"] in watch_t or r["t"] in PINNED}
    keep = [r for r in ranked if r["t"] in full or (r["m"]["price"] > r["m"]["sma200"] and r.get("rs", 0) >= 60) or r["x"] or r["s"] == "ETF" or r["t"] in NOTI or r["t"] in MIB]
    keep = keep[:420] + [r for r in keep[420:] if r["t"] in full or r["s"] == "ETF" or r["t"] in NOTI or r["t"] in MIB]   # oltre 420 solo le serie complete (nessun doppione)
    out = []
    from collections import Counter
    last_dates = Counter(r["ser"]["d"][-1] for r in rows.values() if not r["t"].endswith("-USD") and r["ser"].get("d"))
    ref = last_dates.most_common(1)[0][0] if last_dates else None
    for r in keep:
        it = {"t": r["t"], "n": PIN_NAMES.get(r["t"]) or CALCIO.get(r["t"]) or (gemmod.MI_NAME.get(r["t"][:-3]) if r["t"].endswith(".MI") and r["n"] in ("", None, r["t"]) else None) or candelemod.nome_corto(r["n"], 60) or r["n"], "s": r["s"], "fund": r["fund"], "m": {k: round(v, 4) for k, v in r["m"].items()}}
        if r.get("fundAt"): it["fundAt"] = r["fundAt"]
        if r.get("cal"): it["cal"] = r["cal"]
        if "rs" in r: it["rs"] = r["rs"]
        if r["x"]: it["x"] = r["x"]
        if r["t"] in ETF_META: it.update(ETF_META[r["t"]])
        if r["t"] in ETF_CLASS: it["ac"] = ETF_CLASS[r["t"]]
        s = r["ser"]
        it["asof"] = s["d"][-1]
        an = andamento(r["t"], s)
        if an: it["an"] = an
        if r["s"] != "ETF" and not r["t"].endswith("-USD"):
            rk = scelti.rischio(s["c"] if bar_complete(r["t"], s["d"][-1]) else s["c"][:-1])
            if rk: it["rk"] = rk
        if not r["t"].endswith("-USD"):
            vg = fascia.oscillazione(s["c"] if bar_complete(r["t"], s["d"][-1]) else s["c"][:-1])
            if vg: it["vg"] = round(vg, 5)
        dq = list(s.get("dq") or [])
        if ref and not r["t"].endswith("-USD") and s["d"][-1][:10] < data_attesa(r["t"], ref):
            dq.insert(0, f"ultimo prezzo del {s['d'][-1][8:10]}/{s['d'][-1][5:7]}, mentre le altre quotazioni sono del {ref[8:10]}/{ref[5:7]}: titolo poco scambiato o dato in ritardo, il prezzo può non essere aggiornato")
        if dq: it["dq"] = dq[:3]
        lunga = {"c": s["c"], "h": s["h"], "l": s["l"], "v": s["v"]}
        if r["t"] in full:
            it.update(lunga)
            try:   # date delle sedute in forma compatta: prima data + distanza in giorni tra una seduta e la successiva
                ds = [datetime.fromisoformat(x[:10]).date() for x in s["d"]]
                it["d0"] = s["d"][0][:10]; it["dg"] = [(b - a).days for a, b in zip(ds, ds[1:])]
            except (ValueError, TypeError, KeyError): pass
        else:
            it["spark"] = s["c"][-60:]
            try: ds = [datetime.fromisoformat(x[:10]).date() for x in s["d"]]; lunga.update(d0=s["d"][0][:10], dg=[(b - a).days for a, b in zip(ds, ds[1:])])
            except (ValueError, TypeError, KeyError): pass
            STORIA[r["t"]] = lunga
        out.append(it)
    miss = sorted(PINNED - {i['t'] for i in out})
    print(f"[pin] titoli fissati: {len(PINNED) - len(miss)} su {len(PINNED)}" + (f", assenti: {', '.join(miss)}" if miss else ""), file=sys.stderr)
    return out

# ---------- prova dal vivo dei segnali (senza soldi veri) ----------
SIG_H = (5, 20, 60)        # dopo quante sedute si guarda com'è andata
SIG_PAUSE_DAYS = 14        # lo stesso titolo non viene registrato di nuovo prima di due settimane
SIG_KEEP_DAYS = 420

def _sig_class(r): return ETF_CLASS.get(r["t"], "ETF azionari") if r["s"] == "ETF" else "Azioni"

BASE_MIN = 200           # sotto questo numero di titoli il confronto non si fa

def base_all(rows, d, h, now=None):
    """Com'è andato, nelle h sedute dopo il giorno d, il titolo mediano fra TUTTE le azioni analizzate; e, a parte, chi quel giorno era sopra o sotto la media a 200."""
    A, up, dn = [], [], []
    for t, r in rows.items():
        if r.get("s") == "ETF" or t.endswith("-USD") or t in TRADE_NEW: continue
        s = r["ser"]
        try: i = s["d"].index(d, max(0, len(s["d"]) - h - 25))
        except ValueError:
            try: i = s["d"].index(d)
            except ValueError: continue
        n_ok = len(s["c"]) - (0 if bar_complete(t, s["d"][-1], now) else 1)
        if i + h >= n_ok or not s["c"][i] > 0: continue
        x = (s["c"][i + h] / s["c"][i] - 1) * 100; A.append(x)
        if i >= 149:
            w = s["c"][max(0, i - 199):i + 1]; (up if s["c"][i] > sum(w) / len(w) else dn).append(x)
    if len(A) < BASE_MIN: return None
    med = lambda a: round(sorted(a)[len(a) // 2], 2) if len(a) >= 20 else None
    return {"n": len(A), "med": med(A), "pos": round(100 * sum(1 for x in A if x > 0) / len(A)), "up": med(up), "dn": med(dn), "nu": len(up), "nd": len(dn)}

SIG_RULE = 2           # versione della regola ENTRA: 1 = breakout o ritorno sulla media, 2 = solo ritorno sulla media

def signals_update(doc, rows, regime=None, now=None):
    """Registra ogni segnale ENTRA e, quando passano 5, 20 e 60 sedute, misura com'è andata (rendimento, extra rispetto all'S&P 500 e stop toccato).
    Usa la chiusura del giorno del segnale: è una prova su carta, utile per capire se il metodo funziona davvero."""
    log = [e for e in doc.get("log", []) if isinstance(e, dict) and e.get("t") and e.get("d")]
    spy = (rows.get("SPY") or {}).get("ser")
    last = {}
    for e in log: last[e["t"]] = max(last.get(e["t"], ""), e["d"])
    sp_idx = {d: i for i, d in enumerate(spy["d"])} if spy else {}
    n_spy = len(spy["c"]) - (0 if spy and bar_complete("SPY", spy["d"][-1], now) else 1) if spy else 0
    for t, r in rows.items():
        if r.get("sc", {}).get("signal") != "ENTRA" or t in TRADE_NEW: continue
        ser = r["ser"]; d = ser["d"][-1]
        if not bar_complete(t, d, now): continue          # barra di oggi ancora in corso: il segnale si registra a seduta finita
        if last.get(t) == d: continue
        if t in last and (datetime.fromisoformat(d) - datetime.fromisoformat(last[t])).days < SIG_PAUSE_DAYS: continue
        m = r["m"]
        e = {"t": t, "d": d, "p": round(m["price"], 4), "sc": r["sc"]["total"], "ac": _sig_class(r), "rg": regime or "", "r": round(2 * m["atr"] / m["price"], 4), "v": SIG_RULE, "f": str((r.get("fund") or {}).get("src") or "")[:1], "res": {}}
        log.append(e); last[t] = d
    cut = (datetime.now(timezone.utc).date() - timedelta(days=SIG_KEEP_DAYS)).isoformat()
    log = [e for e in log if e["d"] >= cut][-4000:]
    for e in log:
        r = rows.get(e["t"])
        if not r: continue
        ser = r["ser"]
        try: i = ser["d"].index(e["d"])
        except ValueError: continue
        n_ok = len(ser["c"]) - (0 if bar_complete(e["t"], ser["d"][-1], now) else 1)     # solo barre definitive
        if not e.get("res") and i < n_ok: e["p"] = round(ser["c"][i], 4)                # prezzo d'ingresso = chiusura di quel giorno, non un prezzo di metà seduta
        for h in SIG_H:
            k = str(h)
            if k in e.get("res", {}) or i + h >= n_ok: continue
            fine = ser["d"][i + h]
            if n_spy and spy["d"][n_spy - 1] < fine: continue      # l'indice non ha ancora chiuso quel giorno: si misura al giro dopo
            ret = (ser["c"][i + h] / e["p"] - 1) * 100
            ex = None
            if n_spy:   # stesse DATE, non stesso numero di sedute: le Borse hanno feste diverse e il conto si sfasava
                a, b = bisect_right(spy["d"], e["d"], 0, n_spy) - 1, bisect_right(spy["d"], fine, 0, n_spy) - 1
                if a >= 0: ex = round(ret - (spy["c"][b] / spy["c"][a] - 1) * 100, 2)
            stop = 1 if min(ser["l"][i + 1:i + h + 1]) <= e["p"] * (1 - e["r"]) else 0
            e.setdefault("res", {})[k] = [round(ret, 2), ex, stop]
    base = {d: dict(v) for d, v in (doc.get("base") or {}).items() if isinstance(v, dict) and d >= cut}
    for d in sorted({e["d"] for e in log}):
        j = sp_idx.get(d)
        if j is None: continue
        for h in SIG_H:
            if str(h) in base.get(d, {}) or j + h >= n_spy: continue       # si calcola una volta sola, a sedute finite
            b = base_all(rows, d, h, now)
            if b: base.setdefault(d, {})[str(h)] = b
    med = lambda a: sorted(a)[len(a) // 2] if a else None
    def versus(h, only=None):
        """Segnali su azioni contro il titolo mediano dello stesso giorno: quanti punti in più o in meno, e quante volte lo battono (50% = a caso)."""
        k = str(h); L = [(e["res"][k][0], base[e["d"]][k]) for e in log if e.get("ac") == "Azioni" and (only is None or e.get("v", 1) == only) and k in e.get("res", {}) and k in base.get(e["d"], {})]
        if not L: return None
        D = [a - b["med"] for a, b in L]; mean = lambda f: round(sum(b[f] for _, b in L if b[f] is not None) / max(1, sum(1 for _, b in L if b[f] is not None)), 2) if any(b[f] is not None for _, b in L) else None
        return {"n": len(L), "diff": round(med(D), 2), "beat": round(100 * sum(1 for x in D if x > 0) / len(D)), "days": len({e["d"] for e in log if e.get("ac") == "Azioni" and (only is None or e.get("v", 1) == only) and k in e.get("res", {}) and k in base.get(e["d"], {})}),
                "med": mean("med"), "up": mean("up"), "dn": mean("dn"), "nall": max(b["n"] for _, b in L)}
    def stats(es, h):
        v = [x["res"][str(h)] for x in es if str(h) in x.get("res", {})]
        if not v: return None
        ex = [a[1] for a in v if a[1] is not None]
        return {"n": len(v), "pos": round(100 * sum(1 for a in v if a[0] > 0) / len(v)), "med": round(med([a[0] for a in v]), 2),
                "exc": round(med(ex), 2) if ex else None, "avg": round(sum(a[0] for a in v) / len(v), 2), "exa": round(sum(ex) / len(ex), 2) if ex else None, "stop": round(100 * sum(a[2] for a in v) / len(v))}
    summary = {str(h): stats(log, h) for h in SIG_H}
    by = {}
    for c in sorted({e["ac"] for e in log}):
        es = [e for e in log if e["ac"] == c]
        st = {str(h): stats(es, h) for h in SIG_H}
        if any(v and v["n"] >= 5 for v in st.values()): by[c] = st
    return {"updated": datetime.now(timezone.utc).isoformat(), "since": min((e["d"] for e in log), default=None),
            "total": len(log), "horizons": list(SIG_H), "summary": summary, "vsAll": {str(h): versus(h) for h in SIG_H}, "rule": SIG_RULE,
            "byRule": {str(r): {"total": sum(1 for e in log if e.get("v", 1) == r), "since": min((e["d"] for e in log if e.get("v", 1) == r), default=None), "vsAll": {str(h): versus(h, r) for h in SIG_H}} for r in (1, 2)}, "base": base, "byClass": by, "log": log}

# ---------- avvisi ----------
def telegram(text):
    tok, chat = os.getenv("TG_TOKEN"), os.getenv("TG_CHAT")
    if not (tok and chat):
        # il log di un repository pubblico è pubblico: niente contenuti (ticker, posizioni), solo il fatto
        print(f"[telegram non configurato] {len(text.splitlines())} righe di avviso non inviate"); return
    data = urllib.parse.urlencode({"chat_id": chat, "text": text[:3900]}).encode()
    try: urllib.request.urlopen(f"https://api.telegram.org/bot{tok}/sendMessage", data, timeout=20)
    except Exception as e: print(f"[warn] telegram: {str(e).replace(tok, '***')}", file=sys.stderr)

def notifica(text, tipo):
    """Gli stessi avvisi di Telegram come notifiche dell'app. Non deve mai fermare il resto."""
    def una():
        P = cloud_push()
        if not P or not P[1]: return 0
        off = ((cloud_get("settings", "plan") or {}).get("push") or {}).get("off") or []
        L = notifiche.scelti(notifiche.messaggi(text, tipo), off)
        if not L: return 0
        ok, via = notifiche.invia(L, P[1])
        for i in via: cloud_del("alerts", i)
        return sum(ok.values())
    try:
        n = sum(each_room(una))
        if n: print(f"[notifiche] {n} consegnate ({tipo})", file=sys.stderr)
    except Exception as e: print(f"[notifiche] non inviate: {type(e).__name__}", file=sys.stderr)

def notifiche_giro():
    """Prepara la chiave per l'app e conferma i telefoni appena iscritti."""
    def uno():
        P = cloud_push()
        if P is None: return
        doc, nuovo, via = notifiche.giro(P[0], P[1])
        for i in via: cloud_del("alerts", i)
        if nuovo: cloud_put("alerts", "push_srv", doc); print(f"[notifiche] pronte, {len(doc.get('ok') or {})} telefoni confermati", file=sys.stderr)
    try: each_room(uno)
    except Exception as e: print(f"[notifiche] giro non riuscito: {type(e).__name__}", file=sys.stderr)

def early(it):
    x, m = it.get("x", {}), it["m"]
    return it.get("rs", 0) >= 85 and (x.get("base") or x.get("rsLead") or x.get("vcp")) and m["price"] > m["sma200"] and m["price"] >= 0.95 * m["high52"]

def watch_hit(price, tg, d):
    """Target della watchlist: 'down' scatta quando il prezzo scende fino al livello, altrimenti quando ci sale."""
    return tg > 0 and (price <= tg if d == "down" else price >= tg)

def fx_eurusd():
    """Cambio euro/dollaro dall'ultima chiusura giornaliera (Yahoo). Dato solo informativo per mostrare l'equivalente in euro."""
    try:
        import yfinance as yf
        df = yf.download("EURUSD=X", period="10d", interval="1d", auto_adjust=True, progress=False)
        col = df["Close"]
        if hasattr(col, "columns"): col = col.iloc[:, 0]
        col = col.dropna()
        if len(col) == 0: return None
        r = float(col.iloc[-1]); d = str(col.index[-1])[:10]
        if not (0.5 < r < 2.0) or not re.match(r"^\d{4}-\d{2}-\d{2}$", d): return None
        return {"usd": round(r, 5), "d": d}
    except Exception as ex:
        print(f"[cambio] non letto: {type(ex).__name__}: {ex}", file=sys.stderr); return None


FX_ALTRE = ("GBP", "CHF", "SEK", "DKK", "NOK", "PLN", "JPY", "HKD", "AUD", "CAD", "SGD", "MXN")

def fx_altre():
    """Gli altri cambi, 1 euro = X. Servono al calcolatore per i titoli non in dollari. Se manca qualcosa l'app chiede il cambio."""
    try:
        import yfinance as yf
        df = yf.download([f"EUR{k}=X" for k in FX_ALTRE], period="10d", interval="1d", auto_adjust=True, progress=False)["Close"]; out = {}
        for k in FX_ALTRE:
            col = df[f"EUR{k}=X"].dropna() if f"EUR{k}=X" in df else []
            if len(col) and 0.1 < float(col.iloc[-1]) < 1000: out[k] = round(float(col.iloc[-1]), 5)
        return out
    except Exception as ex:
        print(f"[cambio] altre valute non lette: {type(ex).__name__}", file=sys.stderr); return {}


def digest(items, prev_items, watch, market, prev_market):
    prev = {i["t"]: i for i in prev_items}; targets = {str(w["t"]).upper(): (float(w.get("target") or 0), "down" if w.get("dir") == "down" else "up") for w in watch}
    sec = {"entra": [], "early": [], "ins": [], "tgt": [], "etf": []}
    for it in items:
        m, old = it["m"], prev.get(it["t"]); t = it["t"]
        sc = score(it, m)
        was = score({**old, "fund": old.get("fund") or it.get("fund")}, old["m"])["signal"] if old and old.get("m") else None   # se sono arrivati solo i bilanci non è una novità
        er = it.get("x", {}).get("er")
        suffix = f" · conti il {er[8:10]}/{er[5:7]}" if er else ""
        if sc["signal"] == "ENTRA" and was != "ENTRA":
            kind = "breakout con volumi" if sc["breakout"] else "pullback sulla SMA50"
            sec["entra"].append(f"{t} score {sc['total']}: {kind}, prezzo {m['price']:.2f}, stop indicativo {m['price'] - 2*m['atr']:.2f}{suffix}")
        if early(it) and not (old and old.get("m") and early(old)):
            sec["early"].append(f"{t} RS {it['rs']}: " + ("base stretta" if it["x"].get("base") else "RS line sui massimi") + f", prezzo {m['price']:.2f}{suffix}")
        i = it.get("x", {}).get("ins"); oi = (old or {}).get("x", {}).get("ins")
        if i and not oi:
            sec["ins"].append(f"{t}: {i['n']} insider hanno comprato ${i['v']:,.0f} (ultimo {i['d']} gg fa{', ruolo di vertice' if i.get('top') else ''})")
        tg, wd = targets.get(t, (0, "up"))
        if watch_hit(m["price"], tg, wd) and (not old or not old.get("m") or not watch_hit(old["m"]["price"], tg, wd)): sec["tgt"].append(f"{t}: {'sceso al' if wd == 'down' else 'raggiunto il'} livello {tg:.2f} (ora {m['price']:.2f})")
        if it["s"] == "ETF" and it.get("c"):
            dd = (m["price"]/max(it["c"][-252:]) - 1) * 100
            if dd <= -5 and (not old or not old.get("m") or (old["m"]["price"]/old["m"]["high52"] - 1) * 100 > -5): sec["etf"].append(f"{t}: {dd:.1f}% dai massimi, valuta di anticipare la Tranche 2")
    head = []
    if market and prev_market and market["regime"] != prev_market.get("regime"):
        head.append(f"Regime di mercato: {prev_market['regime']} -> {market['regime']}")
    parts = [("SETUP D'INGRESSO", "entra"), ("LEADER PRECOCI", "early"), ("ACQUISTI INSIDER", "ins"), ("TARGET RAGGIUNTI", "tgt"), ("ETF", "etf")]
    body = [f"{h}\n" + "\n".join(f"- {x}" for x in sec[k][:8]) + (f"\n- ... e altri {len(sec[k]) - 8}" if len(sec[k]) > 8 else "") for h, k in parts if sec[k]]
    return "\n\n".join(head + body)

# ---------- controllo rapido (ogni 15 minuti): solo watchlist e posizioni aperte ----------
SESS = [(re.compile(r"^[A-Z]{1,5}$"), 570, 960), (re.compile(r"\.(MI|DE|PA|AS|BR|ST|SW|MC|VI)$"), 540, 1050), (re.compile(r"\.OL$"), 540, 980), (re.compile(r"\.(WA)$"), 540, 1020), (re.compile(r"\.LS$"), 480, 990), (re.compile(r"\.T$"), 540, 930), (re.compile(r"\.HK$"), 570, 960), (re.compile(r"\.AX$"), 600, 960), (re.compile(r"\.TO$"), 570, 960), (re.compile(r"\.CO$"), 540, 1020), (re.compile(r"\.HE$"), 600, 1110), (re.compile(r"\.L$"), 480, 990)]   # ore di borsa ordinarie, nel fuso della borsa
SESS_TZ = [(re.compile(r"^[A-Z]{1,5}$"), "America/New_York"), (re.compile(r"\.MI$"), "Europe/Rome"), (re.compile(r"\.DE$"), "Europe/Berlin"), (re.compile(r"\.(PA|AS|BR)$"), "Europe/Paris"),
           (re.compile(r"\.ST$"), "Europe/Stockholm"), (re.compile(r"\.SW$"), "Europe/Zurich"), (re.compile(r"\.MC$"), "Europe/Madrid"), (re.compile(r"\.CO$"), "Europe/Copenhagen"),
           (re.compile(r"\.HE$"), "Europe/Helsinki"), (re.compile(r"\.OL$"), "Europe/Oslo"), (re.compile(r"\.WA$"), "Europe/Warsaw"), (re.compile(r"\.VI$"), "Europe/Vienna"), (re.compile(r"\.LS$"), "Europe/Lisbon"), (re.compile(r"\.T$"), "Asia/Tokyo"), (re.compile(r"\.HK$"), "Asia/Hong_Kong"), (re.compile(r"\.AX$"), "Australia/Sydney"), (re.compile(r"\.TO$"), "America/Toronto"), (re.compile(r"\.L$"), "Europe/London")]
BAR_GRACE_MIN = 15   # dopo la chiusura si aspetta un po': la barra del giorno è definitiva solo allora

def bar_complete(t, d, now=None):
    """La barra giornaliera con data d è definitiva? Durante la seduta Yahoo manda anche la barra di oggi, ancora parziale:
    non va usata per misurare i risultati dei segnali né come prezzo d'ingresso."""
    from zoneinfo import ZoneInfo
    now = now or datetime.now(timezone.utc)
    rule = session_rule(t); tz = next((z for rx, z in SESS_TZ if rx.search(str(t))), None)
    if rule and tz:
        loc = now.astimezone(ZoneInfo(tz)); today = loc.date().isoformat()
        if d < today: return True
        if d > today: return False
        return loc.weekday() < 5 and loc.hour * 60 + loc.minute >= rule[1] + BAR_GRACE_MIN
    return d < now.date().isoformat()     # senza orari noti (cripto, indici, cambi): vale solo il giorno già finito


def session_rule(t):
    for rx, a, b in SESS:
        if rx.search(str(t)): return a, b
    return None

def usa_mezza_giornata(d):
    """Wall Street chiude alle 13: vigilia di Natale, giorno dopo il Ringraziamento, vigilia del 4 luglio (se da lunedì a giovedì)."""
    return (d.month, d.day) in ((12, 24), (7, 3)) and d.weekday() < 4 or d.month == 11 and d.weekday() == 4 and 23 <= d.day <= 29

def quotes_from_df(df, tickers):
    """Ultimo prezzo (solo seduta ordinaria) e chiusura precedente, da barre di pochi minuti. In piu: le barre dell'ultima seduta (i) e l'ultimo prezzo fuori orario (ah)."""
    import pandas as pd
    multi = isinstance(df.columns, pd.MultiIndex); out = {}
    for t in tickers:
        try:
            sub = (df[t] if multi else df).dropna(subset=["Close"])
            if sub.empty: continue
            rule = session_rule(t); tz = rule_tz(t)
            # scaricando insieme Milano e New York l'indice ha un fuso solo: l'orario di seduta va letto nel fuso del titolo
            if tz and getattr(sub.index, "tz", None) is not None: sub = sub.copy(); sub.index = sub.index.tz_convert(tz)
            if rule is not None and getattr(sub.index, "tz", None) is not None:
                if str(tz).startswith("Europe/"): rule = (rule[0], rule[1] + 10)   # l'asta di chiusura arriva subito dopo l'orario ed è il prezzo ufficiale, non un fuori orario
                usa = tz == "America/New_York"
                dentro = lambda d: rule[0] <= d.hour * 60 + d.minute < (780 if usa and usa_mezza_giornata(d.date()) else rule[1])
                reg = sub[[dentro(d) for d in sub.index]]
            else:
                rule = None; reg = sub
            if reg.empty: reg = sub; rule = None
            days = sorted({d.date() for d in reg.index}); last_day = days[-1]
            prev = reg[[d.date() < last_day for d in reg.index]]
            p = float(reg["Close"].iloc[-1])
            q = {"p": round(p, 2), "pc": round(float(prev["Close"].iloc[-1]), 2) if len(prev) else None, "at": reg.index[-1].isoformat()}
            day = reg[[d.date() == last_day for d in reg.index]]
            if "High" in day and "Low" in day and day["High"].notna().any() and day["Low"].notna().any(): q["hi"], q["lo"] = round(float(day["High"].max()), 2), round(float(day["Low"].min()), 2)
            if len(day) >= 3:
                k = max(1, -(-len(day) // 60)); keep = [j for j in range(len(day)) if (len(day) - 1 - j) % k == 0]   # massimo 60 punti, l'ultimo sempre incluso
                q["i"] = {"d": str(last_day), "t": [int(day.index[j].timestamp()) for j in keep], "c": [round(float(day["Close"].iloc[j]), 2) for j in keep]}
            if rule is not None:
                ext = sub[[d > reg.index[-1] for d in sub.index]]
                ext = ext[[not dentro(d) for d in ext.index]]
                if len(ext):
                    m = ext.index[-1].hour * 60 + ext.index[-1].minute
                    q["ah"] = {"p": round(float(ext["Close"].iloc[-1]), 2), "at": ext.index[-1].isoformat(), "k": "pre" if m < rule[0] else "post"}
            out[t] = q
        except Exception:
            continue
    return out

def download_quotes(tickers):
    import yfinance as yf
    df = yf.download(tickers, period="5d", interval="5m", auto_adjust=True, prepost=True, group_by="ticker", threads=True, progress=False)
    return quotes_from_df(df, tickers)

def move_rules():
    """Avvisi di movimento scelti nell'app: {ticker: (percento, 'up' | 'down' | 'both')}, massimo 30."""
    M = (cloud_get("settings", "plan") or {}).get("mv"); out = {}
    for t, r in (M.items() if isinstance(M, dict) else []):
        try: p = float(r["p"])
        except (KeyError, TypeError, ValueError): continue
        if TICKER_RE.fullmatch(str(t)) and 1 <= p <= 50 and len(out) < 30: out[t] = (p, r.get("d") if r.get("d") in ("up", "down") else "both")
    return out

def move_alerts(quotes, rules, state, now):
    """Un titolo sale o scende della percentuale scelta rispetto alla chiusura di ieri. Un avviso per gradino (3%, 6%, 9%…), solo sulla seduta di oggi."""
    sent = state.setdefault("sent", {}); day = now.date().isoformat(); msgs = []; n = lambda v, k=2: f"{v:.{k}f}".replace(".", ",")
    for t, (pct, d) in rules.items():
        q = quotes.get(t) or {}; p, pc = q.get("p"), q.get("pc")
        if not p or not pc or str(q.get("at", ""))[:10] != day: continue
        ch = (p / pc - 1) * 100; k = min(5, int(abs(ch) / pct + 1e-9)); v = "up" if ch > 0 else "down"
        if k < 1 or d not in ("both", v) or abs(ch) > 60 or f"mv|{t}|{day}|{v}|{pct:g}|{k}" in sent: continue
        for j in range(1, k + 1): sent[f"mv|{t}|{day}|{v}|{pct:g}|{j}"] = day
        msgs.append(f"{t} {'sale' if v == 'up' else 'scende'} del {n(abs(ch), 1)}% oggi: prezzo {n(p)}, ieri aveva chiuso a {n(pc)}. Avviso impostato al {pct:g}%.")
    return msgs

def quick_alerts(quotes, watch, journal, state, today):
    """Avvisi una sola volta per evento: stop e target delle posizioni aperte, target della watchlist."""
    sent = state.setdefault("sent", {}); msgs = []
    def once(key):
        if key in sent: return False
        sent[key] = today; return True
    for j in journal:
        q = quotes.get(str(j["t"]).upper())
        if not q: continue
        p, jid = q["p"], str(j.get("id", j["t"]))
        stop, tgt = float(j.get("stop") or 0), float(j.get("target") or 0)
        if stop > 0 and p <= stop and once(f"stop|{jid}"):
            by = f" [{j['by']}]" if j.get("by") else ""
            msgs.append(f"STOP raggiunto su {j['t']}{by}: prezzo {p:.2f}, stop {stop:.2f} (ingresso {float(j.get('entry') or 0):.2f}, {j.get('shares', '?')} az.). Valuta l'uscita come da piano.")
        elif tgt > 0 and p >= tgt and once(f"tgt|{jid}"):
            by = f" [{j['by']}]" if j.get("by") else ""
            msgs.append(f"TARGET raggiunto su {j['t']}{by}: prezzo {p:.2f}, target {tgt:.2f}. Valuta di incassare o di alzare lo stop.")
    for w in watch:
        t = str(w["t"]).upper(); tg = float(w.get("target") or 0); q = quotes.get(t)
        wd = "down" if w.get("dir") == "down" else "up"
        if q and watch_hit(q["p"], tg, wd) and once(f"w|{t}|{tg}|{wd}"):
            msgs.append(f"{t} in watchlist è sceso al livello {tg:.2f} (ora {q['p']:.2f}): valuta la seconda tranche." if wd == "down" else f"{t} in watchlist ha raggiunto il target {tg:.2f} (ora {q['p']:.2f}).")
    limit = (datetime.fromisoformat(today) - timedelta(days=45)).date().isoformat()
    state["sent"] = {k: v for k, v in sent.items() if v >= limit}
    return msgs

GAIN_GOAL = 10   # % di guadagno sul prezzo d'ingresso oltre il quale scatta l'avviso "incassa" (se non c'è un target)
EXIT_DAYS = 60   # stessa durata del backtest: oltre questo tempo senza target la tesi va rivalutata

def exit_review(row, j, today):
    """Segnali di uscita per una posizione aperta: stop mobile, trend rotto, conti in arrivo, tempo. Dicono di rivalutare, non di vendere per forza."""
    m, ser = row["m"], row["ser"]; p = m["price"]
    entry, stop, tgt = float(j.get("entry") or 0), float(j.get("stop") or 0), float(j.get("target") or 0)
    opened = str(j.get("openedAt") or "")[:10]; out = []; trail = None
    if opened and entry > stop > 0:
        hs = [h for d, h in zip(ser["d"], ser["h"]) if d >= opened]
        if hs and max(hs) >= entry + (entry - stop):     # almeno +1R toccato: da qui lo stop segue il prezzo
            peak = max(hs); trail = round(peak - 2 * m["atr"], 2)
            if p < trail:
                out.append(("trail", "alta", f"ha restituito più di 2 volte la sua volatilità dal massimo ({peak:.2f}): stop mobile a {trail:.2f}, il prezzo è sotto"))
    if entry > 0 and p > entry:
        gain = (p / entry - 1) * 100
        if gain >= GAIN_GOAL and tgt <= entry:   # con un target impostato ci pensa l'avviso di target
            out.append(("gain", "media", f"è salito del {gain:.1f}% dal tuo ingresso: obiettivo di guadagno raggiunto, valuta di incassare tutto o una parte"))
        if gain >= 5 and p - m["sma50"] > 4 * m["atr"] and m["rsi"] >= 68:
            out.append(("stretch", "media", f"salita molto tirata (+{gain:.1f}%, RSI {m['rsi']:.0f}, prezzo lontano dalla media a 50 giorni): da solo non è un motivo per vendere, ma puoi alzare lo stop per proteggere il guadagno"))
    if p < m["sma200"]: out.append(("sma200", "alta", "il prezzo è sotto la media a 200 giorni: il trend di fondo è finito"))
    elif p < m["sma50"]: out.append(("sma50", "media", "il prezzo è sotto la media a 50 giorni: il trend si sta indebolendo"))
    er = (row.get("x") or {}).get("er")
    if er:
        try:
            d = (datetime.fromisoformat(str(er)[:10]).date() - today).days
            if 0 <= d <= 3: out.append(("er", "media", f"conti in arrivo tra {d} giorni: possibile gap in entrambe le direzioni"))
        except ValueError: pass
    if opened:
        try:
            age = (today - datetime.fromisoformat(opened).date()).days
            if age > EXIT_DAYS and not (tgt > 0 and p >= tgt): out.append(("age", "bassa", f"aperta da {age} giorni senza arrivare al target: rivaluta la tesi"))
        except ValueError: pass
    return {"p": round(p, 2), "trail": trail, "reasons": [{"k": k, "lv": lv, "t": t} for k, lv, t in out]}

def load_events():
    try:
        d = json.loads((Path(__file__).parent / "events.json").read_text(encoding="utf-8"))
        return [e for e in d.get("events", []) if isinstance(e, dict) and e.get("d") and e.get("t")]
    except (OSError, ValueError): return []

def trend_alerts(rows, tickers, state, now=None):
    """Un titolo seguito passa da salita a discesa (o viceversa), oppure comincia a oscillare molto di più. Solo azioni, solo a seduta chiusa; la prima volta si prende nota e basta."""
    old = state.get("and") if isinstance(state.get("and"), dict) else {}; new, msgs = {}, []; n = lambda v, k=1: f"{v:.{k}f}".replace(".", ",")
    for t in tickers:
        r = rows.get(t); an = andamento(t, r["ser"], now) if r and r.get("s") != "ETF" else None
        if not an:
            if t in old: new[t] = old[t]
            continue
        o = old.get(t) if isinstance(old.get(t), dict) else None; k, a = an["k"], an["a"]; ner = a >= 3 or bool(o and o.get("n") and a >= 2.7)
        if o and k != 1 and o.get("k") in (0, 2) and o["k"] != k:
            msgs.append(f"{t} passa in salita: ha chiuso sopra la linea di protezione e sopra la media a 200 giorni." if k == 0 else f"{t} passa in discesa: ha chiuso sotto la linea di protezione e sotto la media a 200 giorni.")
        rk = scelti.rischio(scelti.chiuse(t, r["ser"], lambda x, d: bar_complete(x, d, now))[1]) if r["s"] != "ETF" and not t.endswith("-USD") else None
        p, q = (rk, o["rk"]) if rk and o and o.get("rk") else (risk_pct(t, r["s"], a), risk_pct(t, r["s"], (o or {}).get("a") or 0))
        if o and ner and not o.get("n") and p and q and p > q:
            msgs.append(f"{t} si muove di più: oscilla del {n(a)}% a seduta. Con questa oscillazione i cali oltre il 10% in un mese sono capitati {p} volte su 100, prima eravamo a {q}.")
        new[t] = {"k": k if k != 1 or not o else o.get("k", 1), "n": ner, "a": a, **({"rk": rk} if rk else {})}
    state["and"] = new
    if msgs: msgs.append("Descrive quello che è successo, non prevede dove andrà il prezzo.")
    return msgs

def event_alerts(events, state, today):
    """Avviso il giorno prima di un evento macro (il venerdì per quelli del lunedì). Una sola volta per evento."""
    sent = state.setdefault("sent", {}); msgs = []
    for e in events:
        try: d = (datetime.fromisoformat(e["d"]).date() - today).days
        except ValueError: continue
        key = f"ev|{e['d']}|{e.get('k','')}"
        if key in sent or not (d == 1 or (d == 3 and today.weekday() == 4)): continue
        sent[key] = today.isoformat()
        quando = "domani" if d == 1 else f"lunedì ({e['d'][8:10]}/{e['d'][5:7]})"
        msgs.append(f"Calendario: {quando} - {e['t']}. {e.get('n','')} Prima dell'evento i prezzi possono muoversi bruscamente.")
    return msgs

def exit_alerts(exits, journal, state, today):
    """Un avviso per posizione e per motivo (alta e media importanza)."""
    sent = state.setdefault("sent", {}); msgs = []
    for j in journal:
        jid = str(j.get("id", j["t"])); info = exits.get(jid)
        if not info: continue
        for r in info["reasons"]:
            key = f"exit|{jid}|{r['k']}"
            if r["lv"] == "bassa" or key in sent: continue
            sent[key] = today.isoformat()
            msgs.append(f"Verifica uscita su {j['t']}: {r['t']}. Ingresso {float(j.get('entry') or 0):.2f}, ora {info['p']:.2f}, stop {float(j.get('stop') or 0):.2f}. È un segnale per rivalutare, la decisione resta tua.")
    limit = (today - timedelta(days=45)).isoformat()
    state["sent"] = {k: v for k, v in sent.items() if v >= limit}
    return msgs

TK_PAPER = re.compile(r"^[A-Z0-9.\-]{1,14}$")

def paper_tickers():
    """Ticker del portafoglio di prova e dei titoli aperti di recente (stanza corrente): servono solo per prezzo e grafico del giorno, non generano avvisi."""
    try:
        plan = cloud_get("settings", "plan") or {}
        out = []
        for p in (plan.get("paperAtt") if isinstance(plan.get("paperAtt"), list) else [])[:10] + (plan.get("paper") or [])[:60]:      # prima gli acquisti finti in attesa del prezzo
            t = str((p or {}).get("t") or "").upper() if isinstance(p, dict) else ""
            if TK_PAPER.match(t) and not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}\d", t) and t not in out: out.append(t)
        out = out[:40]
        for r in (plan.get("recent") or [])[:20]:
            t = str(r or "").upper() if isinstance(r, str) else ""
            if TK_PAPER.match(t) and not re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}\d", t) and t not in out: out.append(t)
        return out[:60]
    except Exception as e:
        print(f"[rapido] portafoglio di prova non letto: {e}", file=sys.stderr); return []


def gem_targets(plan=None):
    """(ticker, ISIN) dei titoli aperti di recente per cui l'app ha l'ISIN: massimo 6, per non pesare su Borsa Italiana."""
    try:
        plan = plan if plan is not None else (cloud_get("settings", "plan") or {})
        ids = plan.get("recentIsin") if isinstance(plan.get("recentIsin"), dict) else {}
        out = []
        for t in [str(x).upper() for x in (plan.get("recent") or []) if isinstance(x, str)]:
            i = str(ids.get(t) or "").upper()
            if re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}\d", i) and isinwd.isin_ok(i) and not t.endswith(".MI") and (t, i) not in out: out.append((t, i))   # i titoli di Milano hanno già la loro scheda
        return out[:6]
    except Exception as e:
        print(f"[rapido] ISIN dei titoli recenti non letti: {e}", file=sys.stderr); return []


GEM_NO = {}      # ISIN senza scheda in euro a Milano, con l'ora dell'ultimo tentativo
BI = {}          # ultime letture da Borsa Italiana, per ISIN (valgono per tutto il ciclo)
HOT = {"at": 0.0, "list": [], "qat": 0.0, "q": {}}
BI_OGNI, HOT_OGNI, BI_MAX = 115, 290, 8

def milano_targets(tickers, plan_isin=None):
    """(ticker, ISIN, è un ETF) dei titoli di Milano di cui si conosce l'ISIN, nell'ordine ricevuto."""
    out = []
    for t in tickers:
        if not t.endswith(".MI"): continue
        etf = t in ETF_META
        i = ETF_META[t].get("isin") if etf else gemmod.MI_ISIN.get(t[:-3]) or (plan_isin or {}).get(t)
        if isin_ok(i) and (t, i, etf) not in out: out.append((t, i, etf))
    return out[:BI_MAX]

def fresher(yq, bq):
    """Unisce Yahoo e Borsa Italiana: vince lo scambio più recente; le barre del grafico del giorno restano quelle di Yahoo."""
    if not bq: return yq
    if not yq: return dict(bq)
    try: newer = datetime.fromisoformat(bq["at"].replace("Z", "+00:00")) >= datetime.fromisoformat(yq["at"])
    except (KeyError, TypeError, ValueError): return yq
    return {**yq, "p": bq["p"], "pc": bq["pc"], "at": bq["at"], "src": bq["src"], **{k: bq[k] for k in ("hi", "lo") if bq.get(k)}} if newer else yq

def pick_hot(doc, n=40):
    """I primi titoli del Radar pubblico: prima quelli con ENTRA, poi per punteggio. Il file non contiene il punteggio: si ricalcola con la stessa funzione."""
    L = []
    for i in doc.get("items", []):
        try:
            if TK_PAPER.match(str(i["t"])): L.append((i["t"], score(i, i["m"]), i.get("s")))
        except (KeyError, TypeError, ZeroDivisionError): continue
    L.sort(key=lambda a: -a[1]["total"])
    return list(dict.fromkeys([t for t, s, k in L if s["signal"] == "ENTRA" and k != "ETF"][:8] + [t for t, _, _ in L]))[:n]

def hot_list():
    """I titoli più in alto nel Radar pubblico: anche loro hanno un prezzo recente. Letti dal sito, una volta per ciclo."""
    if time.time() - HOT["at"] < (3000 if HOT["list"] else 300): return HOT["list"]
    owner, _, repo = os.getenv("GITHUB_REPOSITORY", "DataVision-IT/radar").partition("/")
    try:
        with urllib.request.urlopen(f"https://{owner.lower()}.github.io/{repo}/data/market.json", timeout=30) as r: d = json.load(r)
        HOT["list"] = pick_hot(d); HOT["names"] = {i["t"]: i.get("n") or "" for i in d.get("items", []) if i.get("t")}
    except Exception as e: print(f"[rapido] titoli in evidenza non letti: {type(e).__name__}", file=sys.stderr)
    HOT["at"] = time.time(); return HOT["list"]

def eta_usa(quotes, now):
    """Età in minuti del prezzo USA più vecchio, solo a borsa aperta: nel registro pubblico va il numero, mai il titolo."""
    from zoneinfo import ZoneInfo
    ny = now.astimezone(ZoneInfo("America/New_York")); m = ny.hour * 60 + ny.minute
    if ny.weekday() > 4 or not 600 <= m < 960: return ""
    A = [(now - datetime.fromisoformat(q["at"].replace("Z", "+00:00"))).total_seconds() / 60 for t, q in quotes.items() if re.match(r"^[A-Z]{1,5}$", t) and q.get("at")]
    return f" (USA: il più vecchio ha {max(A):.0f} minuti)" if A else ""

def news_wanted(tickers):
    """(ticker, nome della società) dei titoli seguiti o aperti di recente. Niente ETF, cripto e titoli di cui non si conosce il nome."""
    N = HOT.get("names") or {}; out = []
    for t in tickers:
        if t in ETF_META or t in ETF_T or t.endswith("-USD"): continue
        n = PIN_NAMES.get(t) or gemmod.MI_NAME.get(t[:-3] if t.endswith(".MI") else "") or N.get(t) or ""
        if n and n.upper() != t: out.append((t, n))
    return out

MERV = {"at": 0.0, "k": None, "kat": 0.0}
def mercati_vivi(ogni=170):
    """Ogni tre minuti circa i prezzi di indici, materie prime e valute, per tutte le stanze. I contratti in uso li dice l'ultima scansione."""
    if time.time() - MERV["at"] < ogni: return
    MERV["at"] = time.time(); owner, _, repo = os.getenv("GITHUB_REPOSITORY", "DataVision-IT/radar").partition("/")
    if MERV["k"] is None or time.time() - MERV["kat"] > 3000:
        try:
            with urllib.request.urlopen(f"https://{owner.lower()}.github.io/{repo}/data/mercati.json", timeout=30) as r: k = json.load(r).get("k")
            MERV.update(k=k if isinstance(k, dict) else {}, kat=time.time())
        except Exception as e: print(f"[mercati] contratti non letti: {type(e).__name__}", file=sys.stderr)
    V = mercati.vivi(MERV["k"]); vx = mercati.vivo("^VIX")
    if vx: V["^VIX"] = vx
    if len(V) >= 5: each_room(lambda: cloud_put("quotes", "mercati", {"updated": datetime.now(timezone.utc).isoformat(), "q": V}))
    def termo():
        st = cloud_get("alerts", "state")
        if not isinstance(st, dict): return ""      # archivio non letto: meglio tacere che avvisare due volte
        p = st.get("vix"); m = temi.avviso(vx, st)
        if st.get("vix") != p: cloud_put("alerts", "state", st)
        return m
    m = next((x for x in each_room(termo) if x), "") if vx else ""
    if m: telegram("TradingRadar\n\n" + m); notifica(m, "rapido")
    print(f"[mercati] in diretta {len(V)} su {len(mercati.LISTA)}", file=sys.stderr)

def aperti(n=6):
    """Gli ultimi titoli aperti nell'app: anche loro hanno il grafico della giornata."""
    try: D = cloud_get("extras", "scelti") or {}; sc = [p["t"] for z in (D, D.get("sett") or {}) for p in z.get("aperte") or []][:6]      # e le scelte in prova
    except (TypeError, KeyError): sc = []
    L = (cloud_get("settings", "plan") or {}).get("recent"); return sc + [t for t in (str(r).upper() for r in (L if isinstance(L, list) else []) if isinstance(r, str)) if TICKER_RE.fullmatch(t)][:n]

def quick_main():
    if not cloud_ready() or not rooms():
        print("Controllo rapido: mancano SUPABASE_URL, SUPABASE_KEY o ROOM_CODE, niente da fare."); return
    per = each_room(lambda: (load_watch_one(), load_journal(), paper_tickers(), gem_targets())); mvs = each_room(move_rules); ape = each_room(aperti)
    tickers = sorted({str(x["t"]).upper() for w, j, pp, gg in per for x in w + j + [{"t": t} for t in pp]} | {t for r in mvs for t in r} | {t for r in ape for t in r})
    now = datetime.now(timezone.utc)
    quotes = {}
    if tickers:
        try: quotes = download_quotes(tickers)
        except Exception as e: print(f"[rapido] prezzi non scaricati: {e}", file=sys.stderr)
    hot = [t for t in hot_list() if t not in tickers]
    if hot and time.time() - HOT["qat"] >= HOT_OGNI:
        HOT["qat"] = time.time()
        try: HOT["q"] = {t: {k: v for k, v in q.items() if k not in ("i", "ah")} for t, q in download_quotes(hot).items()}
        except Exception as e: print(f"[rapido] titoli in evidenza: prezzi non scaricati: {type(e).__name__}", file=sys.stderr)
    from zoneinfo import ZoneInfo
    rome = now.astimezone(ZoneInfo("Europe/Rome")); mr = rome.hour * 60 + rome.minute
    mi = milano_targets(tickers + hot); gem_isin = sorted({i for w, j, pp, gg in per for t, i in gg})
    if rome.weekday() < 5 and time.time() - BI.get("_at", 0) >= BI_OGNI:      # pochi titoli, ogni 2 minuti, con pausa: carico minimo sul sito
        BI["_at"] = time.time()
        for t, i, etf in (mi if 535 <= mr <= 1070 else []):
            q = gemmod.milano(t, i, etf)
            if q: BI[t] = q
            time.sleep(0.7)
        for i in (gem_isin if 535 <= mr <= 1240 else []):
            if time.time() - GEM_NO.get(i, 0) < 10800: continue      # non quotato a Milano in euro: si riprova dopo tre ore
            q = gemmod.quote(i)
            if q: BI[i] = q; GEM_NO.pop(i, None)
            elif i not in BI: GEM_NO[i] = time.time()
            time.sleep(0.7)
    for t, i, etf in mi:
        if t in quotes or t in tickers:
            m = fresher(quotes.get(t), BI.get(t))
            if m: quotes[t] = m
        else:
            m = fresher(HOT["q"].get(t), BI.get(t))
            if m: HOT["q"][t] = m
    gems = {i: BI[i] for i in gem_isin if i in BI}
    msgs_all = []; news_n = 0
    orig = os.environ.get("ROOM_CODE", "")
    try:
        for room, (watch, journal, paper, gem_t), mv, ap in zip(rooms(), per, mvs, ape):
            os.environ["ROOM_CODE"] = room
            mine = sorted({str(x["t"]).upper() for x in watch + journal + [{"t": t} for t in paper]} | set(mv) | set(ap))
            old = (cloud_get("quotes", "latest") or {}).get("q", {})
            merged = {**{t: v for t, v in old.items() if t in mine or t in hot or t.endswith("@GEM")}, **{t: v for t, v in HOT["q"].items() if t in hot}, **{t: v for t, v in quotes.items() if t in mine}}
            for t, i in gem_t:
                if i in gems: merged[t + "@GEM"] = gems[i]
            for t in [k for k in merged if k.endswith("@GEM") and k[:-4] not in {x for x, _ in gem_t}]: del merged[t]
            cloud_put("quotes", "latest", {"updated": now.isoformat(), "q": merged})
            try:
                plan = cloud_get("settings", "plan") or {}; rec = [str(r).upper() for r in (plan.get("recent") or []) if isinstance(r, str)]
                first = [t for t in rec[:5] if t in mine]; want = news_wanted(list(dict.fromkeys(first + sorted({str(x["t"]).upper() for x in watch + journal} | {str(p.get("t", "")).upper() for p in (plan.get("paper") or []) if isinstance(p, dict)}) + rec)))
                nw, nd = notizie.update(cloud_get("extras", "news"), list(notizie.MERCATO) + want, now, cap=29)
                if nd: cloud_put("extras", "news", nw); news_n += nd
            except Exception as e: print(f"[notizie] non aggiornate: {type(e).__name__}", file=sys.stderr)
            try:
                paper_t = [str(p.get("t", "")).upper() for p in (plan.get("paper") or []) if isinstance(p, dict)]
                want_a = [t for t in rec[:5] + sorted({str(x["t"]).upper() for x in watch + journal}) + paper_t + rec if t and TICKER_RE.fullmatch(t) and t not in ETF_META and t not in ETF_T and not CAL_SKIP.search(t)]
                aw, ad = analisti.update(cloud_get("extras", "analisti"), want_a, now, cap=15)
                if ad: cloud_put("extras", "analisti", aw); print(f"[analisti] {ad} titoli letti, {len(aw['t'])} pronti", file=sys.stderr)
            except Exception as e: print(f"[analisti] non aggiornati: {type(e).__name__}", file=sys.stderr)
            try:
                want_y = [t for t in rec[:5] + sorted({str(x["t"]).upper() for x in watch + journal}) + paper_t + rec + [t for t in ETF_META if t.endswith(".MI")] if t and TICKER_RE.fullmatch(t)]
                yw, yd = anni.update(cloud_get("extras", "anni"), want_y, now)
                if yd: cloud_put("extras", "anni", yw); print(f"[anni] {yd} titoli letti, {len(yw['t'])} pronti", file=sys.stderr)
            except Exception as e: print(f"[anni] non aggiornati: {type(e).__name__}", file=sys.stderr)
            try:
                miei_l = [t for t in rec + sorted({str(x["t"]).upper() for x in watch + journal}) + paper_t if t and TICKER_RE.fullmatch(t)]
                lw, ld = lungo.update(cloud_get("extras", "lungo-_idx"), miei_l, list(HOT.get("names") or {}), lambda t, d: cloud_put("extras", "lungo-" + t, d), now)
                if ld: cloud_put("extras", "lungo-_idx", lw); print(f"[lungo] {ld} storici letti, {len(lw['t'])} pronti", file=sys.stderr)
            except Exception as e: print(f"[lungo] non aggiornato: {type(e).__name__}", file=sys.stderr)
            try:
                is_etf = lambda t: t in ETF_META or t in ETF_T; miei_e = [t for t in rec[:5] + sorted({str(x["t"]).upper() for x in watch + journal}) + paper_t + rec if is_etf(t)]
                dw, dd = dentro.update(cloud_get("extras", "dentro"), miei_e + anni.SEMPRE + [t for t in ETF_META if t.endswith(".MI")] + [t for t, _ in ETFS], now)
                if dd: cloud_put("extras", "dentro", dw); print(f"[dentro] {dd} ETF letti, {len(dw['t'])} pronti", file=sys.stderr)
            except Exception as e: print(f"[dentro] non aggiornato: {type(e).__name__}", file=sys.stderr)
            state = cloud_get("alerts", "state") or {}
            msgs_all += quick_alerts({t: v for t, v in merged.items() if t in mine}, watch, journal, state, now.date().isoformat())
            msgs_all += move_alerts({t: v for t, v in merged.items() if t in mv}, mv, state, now)
            cloud_put("alerts", "state", state)
    finally:
        os.environ["ROOM_CODE"] = orig
    if msgs_all: telegram("TradingRadar\n\n" + "\n\n".join(msgs_all)); notifica("\n\n".join(msgs_all), "rapido")
    notifiche_giro()
    print(f"OK rapido: {len(quotes)}/{len(tickers)} prezzi{eta_usa(quotes, now)}, {len(HOT['q'])} in evidenza, Milano {sum(1 for t, _, _ in mi if t in BI)}/{len(mi)}, GEM {len(gems)}/{len(gem_isin)}, notizie {news_n}, {len(msgs_all)} avvisi, {len(rooms())} stanze")

def quick_loop(max_min=55, every=60, now_fn=None, sleep_fn=None, clock=None):
    """Controllo rapido ripetuto: GitHub avvia i lavori 'ogni 15 minuti' solo circa ogni ora, quindi un solo lavoro
    gira per quasi un'ora e ripete il controllo ogni minuto. Si ferma dopo la chiusura USA, nel fine settimana o allo scadere del tempo."""
    now_fn = now_fn or (lambda: datetime.now(timezone.utc)); sleep_fn = sleep_fn or time.sleep; clock = clock or time.time
    end = clock() + max_min * 60; n = 0
    while True:
        n += 1
        try: quick_main()
        except Exception as e: print(f"[rapido] giro {n} non riuscito: {e}", file=sys.stderr)
        try: mercati_vivi()
        except Exception as e: print(f"[mercati] diretta non riuscita: {type(e).__name__}", file=sys.stderr)
        t = now_fn()
        if t.weekday() >= 5 or not 6 * 60 + 40 <= t.hour * 60 + t.minute < 21 * 60 + 5: break
        if clock() + every > end: break
        sleep_fn(every)
    print(f"Ciclo rapido finito dopo {n} giri")

def btp_isins():
    """ISIN dei BTP: quello di esempio più quelli scritti nel Diario (campo ISIN o nome) di ogni stanza."""
    out = list(BTP_DEFAULT)
    try:
        for plan in each_room(lambda: cloud_get("settings", "plan")):
            for b in ((plan or {}).get("btp") or []):
                if not isinstance(b, dict): continue
                for k in ("isin", "name"):
                    m = re.search(r"\bIT\d{10}\b", str(b.get(k) or "").upper())
                    if m: out.append(m.group(0)); break
    except Exception as e:
        print(f"[btp] ISIN dal diario non letti: {e}", file=sys.stderr)
    return out

def btp_update():
    """Aggiorna data/btp.json. Mai bloccante: se qualcosa va storto la scansione prosegue."""
    try:
        BTPF.parent.mkdir(parents=True, exist_ok=True)
        BTPF.write_text(json.dumps(btpmod.update(load_json(BTPF) or {}, btp_isins()), separators=(",", ":")))
    except Exception as e:
        print(f"[btp] non aggiornato: {e}", file=sys.stderr)

def cross_check(rows, watch_t, prev_items):
    """Seconda fonte per i titoli americani che contano. Ritorna ({ticker: vf}, insieme dei ticker pubblicabili). Mai bloccante."""
    key = os.getenv("TWELVEDATA_API_KEY", "").strip()
    pub = [r for r in sorted(rows.values(), key=lambda r: -r["sc"]["total"]) if r["t"] not in EXTRA]
    pubsel = set(PINNED) | {r["t"] for r in pub[:20]}
    if not key:
        print("[verifica] TWELVEDATA_API_KEY non impostata: controllo incrociato saltato", file=sys.stderr)
        return {}, pubsel
    try:
        from zoneinfo import ZoneInfo
        oggi = datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")
        prec = {i["t"]: i["vf"] for i in prev_items if isinstance(i.get("vf"), dict)}
        ordine = sorted(watch_t) + [t for t in sorted(pubsel, key=lambda t: -rows[t]["sc"]["total"] if t in rows else 0) if t not in watch_t]
        vf = verificamod.verifica(rows, ordine, key, oggi, prec)
        c = {k: sum(1 for v in vf.values() if v["e"] == k) for k in ("ok", "lieve", "diverso")}; SALUTE.update(vn=len(vf), vd=c["diverso"])
        print(f"[verifica] {len(vf)} titoli controllati: {c['ok']} ok, {c['lieve']} scarto lieve, {c['diverso']} diversi", file=sys.stderr)
        return vf, pubsel
    except Exception as ex:
        print(f"[verifica] non eseguita: {type(ex).__name__}", file=sys.stderr)
        return {}, pubsel

SC_DOC = {"d": None}
def scelte_giro(rows, regime, info):
    """Le scelte del Radar (scelti.py): dati privati, nei registri solo numeri. I titoli presenti solo perché li segui tu restano fuori: una scelta finisce fra i titoli pubblicati."""
    try:
        R = {t: r for t, r in rows.items() if t not in EXTRA}
        for t, v in info.items():
            if v.get("fund") and t in R and not R[t].get("fund"): R[t]["fund"] = v["fund"]
        letti = dict(SC_DOC.get("news") or {})
        def news(t, n):
            if t not in letti:
                nm = notizie.NOMI.get(t) or notizie.clean_name(n); letti[t] = None
                p = notizie.due_fonti(nm, t); time.sleep(.6)
                letti[t] = None if p is None else [{**a, "voce": temi.voce(a["h"])} for a in p]
            return letti[t]
        K = dict(regime=regime, leggi_info=lambda t: info[t] if t in info else analisti.leggi(t), leggi_news=news, prendi_bilancio=get_fund, trade=(lambda t: t in TRADE or t in TRADE_ALIAS) if TRADE else None)
        W = (SC_DOC["d"] or {}).get("sett") if isinstance(SC_DOC["d"], dict) else None; d = scelti.aggiorna(SC_DOC["d"], R, bar_complete, **K)
        S5 = scelti.SETT; W = scelti.aggiorna(W, R, bar_complete, regola=scelti.candidati_sett, durata=S5["durata"], pausa=S5["pausa"], guarda=S5["guarda"], studio=False, insieme=True, esclusi={p["t"] for p in d["aperte"]}, **K)
        for z in (d, W): z["info"] = {t: v for t, v in info.items() if t in (z.get("pross") or [])}; z["nomi"] = {t: str(R[t].get("n") or t)[:60] for t in z.get("pross") or [] if t in R}
        d["sett"] = W
        PINNED.update(p["t"] for p in d["aperte"]); PINNED.update(p["t"] for p in d["chiuse"][:6]); PINNED.update(p["t"] for p in W["aperte"] + W["chiuse"][:3]); PINNED.update(p["t"] for p in (d.get("lon") or {}).get("l") or [])
        n = sum(1 for x in each_room(lambda: cloud_put("extras", "scelti", d)) if x)
        g = (d.get("gara") or {}).get("regolari") or {}
        z = d.get("lon") or {}; print(f"[rischio] mostrati {len(z.get('l') or [])}, giorni in verifica {len(z.get('att') or [])}, verificati {sum(x[0] for x in (z.get('tot') or {}).values())}", file=sys.stderr)
        print(f"[scelte] aperte {len(d['aperte'])}, finite {d['tot']['n']}, scartate {d.get('perche') or 0}, candidati {d.get('cand', 0)}, rinvii {d.get('rinvii', 0)}{' per ' + str(d['att']) if d.get('att') else ''}, gara giorni {(g.get('1') or {}).get('n', 0)}, salvate {n}; settimana: aperte {len(W['aperte'])}, finite {W['tot']['n']}, scartate {W.get('perche') or 0}, candidati {W.get('cand', 0)}, rinvii {W.get('rinvii', 0)}", file=sys.stderr)
    except Exception as ex: print(f"[scelte] non aggiornate: {type(ex).__name__}: {str(ex)[:80]}", file=sys.stderr)

def main():
    prev_doc = load_json(OUT) or {}
    prev = {i["t"]: i for i in prev_doc.get("items", [])}; mem_az = load_json(MEM_AZ) or {}
    watch = load_watch()
    per_j = each_room(load_journal)                     # posizioni aperte, una lista per stanza
    watch_x = watch + [{"t": str(j["t"]).upper()} for lst in per_j for j in lst if j.get("t")]   # le tue posizioni vengono sempre analizzate
    global SEC, SEC_T0
    SEC = secmod.crea(os.getenv("SEC_USER_AGENT", "")); SEC_T0 = time.time()
    print("[sec] bilanci ufficiali SEC attivi (Yahoo come ripiego)" if SEC else "[sec] SEC_USER_AGENT non impostato: bilanci da Yahoo", file=sys.stderr)
    load_trade()
    uni = build_universe(watch_x)
    print(f"[universo] {len(uni)} titoli", file=sys.stderr)
    MERC.parent.mkdir(parents=True, exist_ok=True)      # per primi: dopo migliaia di richieste Yahoo non dice più quale contratto è in uso
    try:
        mc = mercati.aggiorna(load_json(MERC))
        if mc: MERC.write_text(json.dumps(mc, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    except Exception as ex: print(f"[mercati] non scritti: {type(ex).__name__}", file=sys.stderr)
    try: TEM.write_text(json.dumps(temi.aggiorna(load_json(TEM), mercati.vivo("^VIX")), separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    except Exception as ex: print(f"[temi] non scritti: {type(ex).__name__}", file=sys.stderr)
    scelte_i = {}
    try:   # le scelte in prova: analisti, conti e bilanci dei candidati del giro prima
        SC_DOC["d"] = next((d for d in each_room(lambda: cloud_get("extras", "scelti")) if d), None) if cloud_ready() else None
        try: print(f"[stime] lette {scelti.leggi_stime(SC_DOC['d'], scelti.leggi_eps, datetime.now(timezone.utc))}, del {((SC_DOC['d'] or {}).get('st') or {}).get('d', 'mai')}", file=sys.stderr)
        except Exception as ex: print(f"[stime] non lette: {type(ex).__name__}", file=sys.stderr)
        scelte_i = scelti.prepara(SC_DOC["d"], analisti.leggi, get_fund); D = SC_DOC["d"] or {}; SC_DOC["news"] = {}; W = D.get("sett") or {}
        scelte_i = {**scelti.prepara(W, analisti.leggi, get_fund, quanti=scelti.SETT["guarda"]), **scelte_i}
        for t, n in [x for z in (D, W) if len(z.get("aperte") or []) < scelti.QUANTE for x in list((z.get("nomi") or {}).items())[:scelti.GUARDA]]:
            if t in SC_DOC["news"]: continue      # le notizie dei candidati, prima che la fonte si fermi
            nm = notizie.NOMI.get(t) or notizie.clean_name(n)
            p = notizie.due_fonti(nm, t)
            if p is None: break
            SC_DOC["news"][t] = [{**a, "voce": temi.voce(a["h"])} for a in p]; time.sleep(1.2)
        if D.get("pross"): print(f"[scelte] letti prima: {len(scelte_i)} candidati, notizie {len(SC_DOC['news'])}", file=sys.stderr)
    except Exception as ex: print(f"[scelte] preparazione saltata: {type(ex).__name__}", file=sys.stderr)
    try:   # prima dei prezzi: dopo, Yahoo non risponde più su bilanci e date dei conti
        priv_t = {str(w["t"]).upper() for w in watch_x} | {str(t).upper() for lst in each_room(paper_tickers) for t in lst}
        AZ.update(aziendemod.prepara(prev, sorted(t for t in priv_t if TICKER_RE.fullmatch(t) and not CAL_SKIP.search(t) and t not in ETF_META and t not in ETF_T), prossimi=[t for t in mem_az.get("next") or [] if isinstance(t, str) and not ((mem_az.get("t") or {}).get(t) or {}).get("fund")]))
    except Exception as e: print(f"[aziende] saltato: {type(e).__name__}", file=sys.stderr)
    series = download_all([t for t, _, _ in uni] + ["^VIX"])
    core = CORE or {t for t, _, _ in uni}   # senza liste extra vale l'intero universo
    got_core = sum(1 for t in series if t in core)
    if got_core < max(30, len(core) // 4):
        sys.exit(f"Troppi pochi dati ({got_core} su {len(core)} titoli principali): non sovrascrivo market.json")
    insiders = {}
    ua = os.getenv("SEC_USER_AGENT", "").strip()
    if "@" in ua:
        try:
            cache = load_json(INS) or {}
            cache = ins.update_cache(cache, ua)
            INS.write_text(json.dumps(cache, separators=(",", ":")))
            insiders = ins.clusters(cache)
        except Exception as e:
            print(f"[insider] saltato: {e}", file=sys.stderr)
    else:
        print("[insider] SEC_USER_AGENT non impostato (nome e email): salto gli acquisti degli insider", file=sys.stderr)
    rows, market = analyse(series, uni, aziendemod.con_memoria(prev, mem_az), watch_x, insiders, {"get_fund": get_fund, "next_earnings": next_earnings})
    try:
        SIG.parent.mkdir(parents=True, exist_ok=True)
        SIG.write_text(json.dumps(signals_update(load_json(SIG) or {}, rows, market.get("regime")), separators=(",", ":")))
    except Exception as ex:
        print(f"[segnali] registro non aggiornato: {ex}", file=sys.stderr)
    if cloud_ready() and market: scelte_giro(rows, market.get("regime"), scelte_i)
    watch_t = {str(w["t"]).upper() for w in watch_x}
    items_all = pack(rows, watch_t)
    items = [i for i in pack(rows, set()) if i["t"] not in EXTRA]          # pubblico: nulla che riveli la tua watchlist
    for i in items:   # letto solo perché lo segui tu: nel file pubblico non deve vedersi
        if (AZ.get(i["t"]) or {}).get("priv"):
            i.pop("cal", None); i.get("x", {}).pop("er", None); i.get("x", {}).pop("ex", None)
    try:
        pv = fascia.aggiorna(load_json(PREV), [i["t"] for i in items], lambda t: (rows.get(t) or {}).get("ser"), bar_complete, datetime.now(timezone.utc).date())
        PREV.write_text(json.dumps(pv, separators=(",", ":"))); pg = fascia.pagella(pv, datetime.now(timezone.utc).isoformat()); PAG.write_text(json.dumps(pg, separators=(",", ":")))
        print("[pagella] " + ", ".join(f"{h} sedute: {pg[str(h)]['n']} misurate, {pg[str(h)]['att']} in attesa" for h in fascia.H), file=sys.stderr)
    except Exception as ex: print(f"[pagella] non aggiornata: {type(ex).__name__}: {ex}", file=sys.stderr)
    try:
        m_az = aziendemod.memoria(rows, {i["t"] for i in items}, mem_az, AZ, set(EXTRA) | (watch_t - {i["t"] for i in items})); MEM_AZ.write_text(json.dumps(m_az, separators=(",", ":")))
        print(f"[aziende] in memoria {len(m_az['t'])} società, {len(m_az['next'])} da leggere al prossimo giro", file=sys.stderr)
    except Exception as ex: print(f"[aziende] memoria non scritta: {type(ex).__name__}", file=sys.stderr)
    az_p = [i for i in items if i["s"] != "ETF"]; SALUTE.update(an=len(az_p), bm=sum(1 for i in az_p if not i.get("fund")), cm=sum(1 for i in az_p if not i.get("cal")))
    print(f"[aziende] pubblicate {len(az_p)} azioni: {SALUTE['bm']} senza bilanci, {SALUTE['cm']} senza data dei conti verificata", file=sys.stderr)
    priv = [i for i in items_all if i["t"] in watch_t]                     # privato: solo su Supabase, nella tua stanza
    old_priv = ((cloud_get("extras", "latest") or {}).get("items") or []) if cloud_ready() else []
    cache = {i["t"]: i["isin"] for i in prev_doc.get("items", []) + old_priv if isin_ok(i.get("isin"))}
    cache.update({k + ".MI": v for k, v in gemmod.MI_ISIN.items() if isin_ok(v)})
    vf, pubsel = cross_check(rows, watch_t, prev_doc.get("items", []) + old_priv)
    for it in items_all:
        if it["t"] in vf: it["vf"] = vf[it["t"]]
    for it in items:   # pubblico: solo titoli scelti con criteri pubblici, altrimenti la presenza del controllo rivelerebbe la tua watchlist
        if it["t"] in vf and it["t"] in pubsel: it["vf"] = vf[it["t"]]
    new, t_isin = 0, time.time()
    oggi_n = datetime.now(timezone.utc).date().toordinal()
    miss = {t: d for t, d in (prev_doc.get("isinMiss") or {}).items() if isinstance(t, str) and isinstance(d, int) and oggi_n - d < ISIN_RETRY_DAYS}   # senza risposta da Yahoo: non si richiede per 14 giorni
    try:   # prima Wikidata (Yahoo quasi mai risponde); la watchlist privata non viene mai inviata fuori
        da_cercare = [it["t"] for it in items_all if it["s"] != "ETF" and "c" in it and it["t"] not in cache and it["t"] not in EXTRA]
        trovati = isinwd.isin_us(da_cercare)
        cache.update({t: v for t, v in trovati.items() if isin_ok(v)})
        print(f"[isin] Wikidata: {len(trovati)} ISIN su {len(da_cercare)} titoli cercati", file=sys.stderr)
    except Exception as ex:
        print(f"[isin] Wikidata saltato: {type(ex).__name__}", file=sys.stderr)
    for it in items_all:   # ISIN delle azioni con scheda completa: massimo 40 richieste nuove a giro, le altre dalla memoria
        if it["s"] == "ETF" or "c" not in it or it["t"] in cache or it["t"] in miss: continue
        if new >= 40 or time.time() - t_isin > 120: break
        new += 1; v = get_isin(it["t"])
        if v: cache[it["t"]] = v
        elif v is False and it["t"] not in EXTRA: miss[it["t"]] = oggi_n    # i titoli della watchlist privata non si segnano nel file pubblico
    n_ok = sum(1 for it in items if it.get("s") != "ETF" and "c" in it and it["t"] in cache)
    n_tot = sum(1 for it in items if it.get("s") != "ETF" and "c" in it)
    print(f"[isin] azioni con scheda completa: {n_ok}/{n_tot} con ISIN; richieste nuove {new}; in attesa di riprova {len(miss)}", file=sys.stderr)
    for L in (items_all, items, priv):
        for it in L:
            if it["t"] in TRADE or it["t"] in TRADE_ALIAS: it["tr"] = 1; it.setdefault("isin", TRADE[it["t"]][0] if it["t"] in TRADE else TRADE_ALIAS[it["t"]])
            if it["t"] in cache and "isin" not in it: it["isin"] = cache[it["t"]]
    today = datetime.now(timezone.utc).date(); exits = {}
    for lst in per_j:
        for j in lst:
            r = rows.get(str(j.get("t", "")).upper())
            if r: exits[str(j.get("id", j["t"]))] = exit_review(r, j, today)
    cal = []
    if cloud_ready():
        try:
            pap = [t for lst in each_room(paper_tickers) for t in lst]
            cal = own_calendar(list(watch_t) + pap, rows)
            print(f"[calendario] {len(cal)} titoli tuoi con conti o dividendi nei prossimi 45 giorni", file=sys.stderr)
        except Exception as ex:
            print(f"[calendario] saltato: {type(ex).__name__}", file=sys.stderr)
    if cloud_ready() and (watch_t or cal): cloud_put("extras", "latest", {"updated": datetime.now(timezone.utc).isoformat(), "items": priv, "exits": exits, "cal": cal})
    exit_msgs, and_msgs, orig = [], [], os.environ.get("ROOM_CODE", "")
    try:
        for room, lst in zip(rooms(), per_j):
            os.environ["ROOM_CODE"] = room
            st = cloud_get("alerts", "state") or {}
            exit_msgs += exit_alerts(exits, lst, st, today); exit_msgs += event_alerts(load_events(), st, today)
            try:   # titoli seguiti e portafoglio di prova; le posizioni aperte hanno già i loro avvisi di uscita
                mie = {str(j.get("t", "")).upper() for j in lst}
                and_msgs += trend_alerts(rows, sorted(({str(w["t"]).upper() for w in load_watch_one()} | {str(p.get("t", "")).upper() for p in (cloud_get("settings", "plan") or {}).get("paper") or [] if isinstance(p, dict)}) - mie), st)
            except Exception as ex: print(f"[andamento] saltato: {type(ex).__name__}", file=sys.stderr)
            cloud_put("alerts", "state", st)
    finally:
        os.environ["ROOM_CODE"] = orig
    if exit_msgs: telegram("TradingRadar: verifica uscite\n\n" + "\n\n".join(exit_msgs)); notifica("\n\n".join(exit_msgs), "uscite")
    if and_msgs: telegram("TradingRadar: andamento dei titoli che segui\n\n" + "\n\n".join(and_msgs)); notifica("\n\n".join(and_msgs), "andamento")
    OUT.parent.mkdir(exist_ok=True)
    btp_update()
    try: (OUT.parent / "events.json").write_text((Path(__file__).parent / "events.json").read_text(encoding="utf-8"), encoding="utf-8")
    except OSError as ex: print(f"[eventi] calendario non copiato: {ex}", file=sys.stderr)
    try:   # indice leggero di tutti i titoli analizzati: l'app lo usa per la ricerca anche quando un titolo non è tra i migliori
        (OUT.parent / "index.json").write_text(json.dumps({"updated": datetime.now(timezone.utc).isoformat(), "i": [
            [r["t"], str(r["n"])[:42], r["s"], round(r["sc"]["total"]), round(r["m"]["price"], 4), round(r["m"].get("chg1d", 0), 2)]
            for r in sorted(rows.values(), key=lambda r: -r["sc"]["total"])]}, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    except (OSError, KeyError, TypeError) as ex: print(f"[indice] non scritto: {ex}", file=sys.stderr)
    try:
        nh, nb = candles_write(rows); print(f"[candele] {nh} figure oggi, {nb} titoli con candele", file=sys.stderr)
    except Exception as ex: print(f"[candele] non scritto: {type(ex).__name__}: {ex}", file=sys.stderr)
    fx = fx_eurusd()
    if fx: print(f"[cambio] 1 euro = {fx['usd']} dollari ({fx['d']})", file=sys.stderr); fx["r"] = fx_altre()
    if fx: print(f"[cambio] altre valute: {len(fx['r'])} su {len(FX_ALTRE)}", file=sys.stderr)
    else: fx = (prev_doc.get("fx") if isinstance(prev_doc, dict) else None) or None
    OUT.write_text(json.dumps({"source": "yahoo", "updated": datetime.now(timezone.utc).isoformat(), "market": market,
                               "stats": {"universe": len(uni), "scanned": len(rows)}, "salute": SALUTE, "isinMiss": miss, "fx": fx, "items": items}, separators=(",", ":")))
    try: print(f"[storia] {storia_scrivi(items, OUT.parent / 's')} titoli con la storia completa a parte", file=sys.stderr)
    except Exception as ex: print(f"[storia] non scritta: {type(ex).__name__}", file=sys.stderr)
    msg = digest(items_all, prev_doc.get("items", []) + old_priv, watch, market, prev_doc.get("market"))
    if msg and prev_doc: telegram("TradingRadar\n\n" + msg); notifica(msg, "novita")
    notifiche_giro()
    print(f"OK: {len(items)} titoli in output, {len(rows)} analizzati su {len(uni)}; insider: {len(insiders)}")

CANDLES = ROOT / "data" / "candles.json"

def quasi_fermo(r):
    """Fondi monetari e simili: il prezzo sale piano ogni giorno, le candele non dicono niente."""
    if ETF_CLASS.get(r["t"]) == "Monetario": return True
    m = r.get("m") or {}; p, a = m.get("price") or 0, m.get("atr")
    return r.get("s") == "ETF" and p > 0 and a is not None and a / p < 0.0015

def riga_chiusa(r, now=None):
    """La stessa riga senza la candela di oggi se non è ancora finita (borsa aperta, cripto)."""
    s = r["ser"]
    if not s.get("d") or bar_complete(r["t"], s["d"][-1], now): return r
    n = len(s["d"]); s2 = {k: (v[:-1] if isinstance(v, list) and len(v) == n else v) for k, v in s.items()}; c = s2["c"]
    if len(c) < 2: return None
    return {**r, "ser": s2, "m": {**r["m"], "chg1d": (c[-1] / c[-2] - 1) * 100 if c[-2] else 0}}

def candles_write(rows, now=None):
    """Candele giornaliere per la schermata Candele: figure di oggi, ultime 60 candele dei titoli utili, statistiche e casi per l'allenamento.
    Nulla che dipenda dalla tua watchlist privata: i titoli EXTRA restano fuori."""
    pub = {t: r for t, r in ((t, riga_chiusa(r, now)) for t, r in rows.items() if t not in EXTRA and not quasi_fermo(r)) if r}
    mine = lambda r: r["t"] in PINNED or r["s"] == "ETF"
    hits = candelemod.hits_today(pub, mine, 70)
    ranked = sorted(pub.values(), key=lambda r: -r["sc"]["total"])
    want = {h["t"] for h in hits} | {r["t"] for r in pub.values() if mine(r)} | {r["t"] for r in ranked[:60]}
    bars = {}
    for t in sorted(want):
        s = pub[t]["ser"]
        if s.get("o") and len(s["o"]) == len(s["c"]) and len(s["c"]) >= 30: bars[t] = candelemod.bars_of(s, 60)
    sm = {t: r["ser"] for t, r in pub.items()}
    day = datetime.now(timezone.utc).date().isoformat()
    doc = {"updated": datetime.now(timezone.utc).isoformat(), "hits": hits, "bars": bars,
           "names": {t: candelemod.nome_corto(pub[t]["n"]) for t in bars}, "stats": candelemod.build_stats(sm.values()),
           "quiz": candelemod.quiz_cases(sm, day, 40)}
    CANDLES.parent.mkdir(exist_ok=True)
    CANDLES.write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    return len(hits), len(bars)

def mattina_main():
    """Riepilogo delle 8 (ora di Roma) su Telegram, uno per stanza. Il workflow parte sia alle 6 che alle 7 UTC per seguire l'ora legale:
    qui si controlla l'ora vera di Roma e si invia una sola volta al giorno. Con --force si salta il controllo (prove a mano)."""
    from zoneinfo import ZoneInfo
    force = "--force" in sys.argv
    now = datetime.now(ZoneInfo("Europe/Rome")); today = now.date()
    if not force and now.hour != 8:
        print(f"Riepilogo del mattino: a Roma sono le {now:%H:%M}, si invia alle 8. Niente da fare."); return
    if not cloud_ready() or not rooms():
        print("Riepilogo del mattino: mancano SUPABASE_URL, SUPABASE_KEY o ROOM_CODE, niente da fare."); return
    market = load_json(OUT) or {}; sig = load_json(SIG) or {}; btp = (load_json(BTPF) or {}).get("items") or {}
    regime = (market.get("market") or {}).get("regime") if isinstance(market.get("market"), dict) else None
    log = [e for e in sig.get("log", []) if isinstance(e, dict) and e.get("t") and e.get("d")]
    new_sigs = []
    if log:
        D = max(e["d"] for e in log)
        try: fresh = (today - datetime.fromisoformat(str(D)[:10]).date()).days <= 4
        except ValueError: fresh = False
        if fresh: new_sigs = sorted(((str(e["t"]), e.get("sc", 0)) for e in log if e["d"] == D), key=lambda x: -(x[1] if isinstance(x[1], (int, float)) else 0))
    events = load_events(); sent_n = 0; orig = os.environ.get("ROOM_CODE", "")
    try:
        for room in rooms():
            os.environ["ROOM_CODE"] = room
            state = cloud_get("alerts", "state") or {}; key = f"mattina|{today.isoformat()}"
            if key in state.get("sent", {}) and not force:
                print("Riepilogo del mattino: già inviato oggi per questa stanza."); continue
            q = cloud_get("quotes", "latest") or {}; ex = (cloud_get("extras", "latest") or {}).get("exits") or {}
            plan = cloud_get("settings", "plan") or {}
            btp_lines = []
            for b in (plan.get("btp") or []):
                if not isinstance(b, dict) or b.get("sim") is True: continue   # le simulazioni non sono titoli comprati
                m = re.search(r"\bIT\d{10}\b", (str(b.get("isin") or "") + " " + str(b.get("name") or "")).upper()); v = btp.get(m.group(0)) if m else None
                if v and v.get("p"):
                    when = str(v.get("d") or "")[:10]; when = f"{when[8:10]}/{when[5:7]}" if len(when) == 10 else "?"
                    y = f", rendimento lordo {mattinamod.n(float(v['y']))}%" if isinstance(v.get("y"), (int, float)) else ""
                    btp_lines.append(f"{mattinamod.clip(b.get('name') or m.group(0), 34)}: {mattinamod.n(float(v['p']))}{y} (dato del {when})")
            at = ""
            try:
                u = datetime.fromisoformat(str(q.get("updated"))).astimezone(ZoneInfo("Europe/Rome")); at = f"ultimo controllo il {u:%d/%m} alle {u:%H:%M}"
            except (ValueError, TypeError): pass
            jn, wt = load_journal(), load_watch_one()
            cal = []
            for c in ((cloud_get("extras", "latest") or {}).get("cal") or []):
                if not isinstance(c, dict) or not TICKER_RE.fullmatch(str(c.get("t") or "")): continue
                if c.get("er"): cal.append((str(c["t"]), "conti", str(c["er"])))
                if c.get("ex"): cal.append((str(c["t"]), "stacco del dividendo", str(c["ex"])))
            text = mattinamod.build(today, regime, events, new_sigs, jn, wt, q.get("q") or {}, ex, btp_lines, at, cal)
            telegram(text); notifica(text, "mattina"); sent_n += 1
            if not force:   # una prova a mano non deve far saltare il vero riepilogo delle 8
                state.setdefault("sent", {})[key] = today.isoformat(); cloud_put("alerts", "state", state)
    finally:
        os.environ["ROOM_CODE"] = orig
    print(f"OK riepilogo del mattino: {sent_n} messaggi")

if __name__ == "__main__":
    mattina_main() if "--mattina" in sys.argv else quick_loop() if "--quick-loop" in sys.argv else quick_main() if "--quick" in sys.argv else main()
