#!/usr/bin/env python3
"""Edizione pubblica: niente segnali né dati di borsa, nessuna connessione esterna, archivio separato, percorso guidato e Controllo a mano."""
import http.server, os, re, sys, tempfile, threading, functools
from playwright.sync_api import sync_playwright
QUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(QUI, 'tools'))
import pubblica
bad = 0
def chk(ok, t):
    global bad; bad += not ok; print(('ok   ' if ok else 'FAIL ') + t)
D = tempfile.mkdtemp(); H = pubblica.crea(os.path.join(D, 'prova')); FOTO = sys.argv[1] if len(sys.argv) > 1 else ''
csp = re.search(r'Content-Security-Policy" content="([^"]+)"', H).group(1)
chk("connect-src 'self';" in csp and 'frame-src' not in csp and 'https:' not in csp, 'la pagina può parlare solo con il suo sito')
class S(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8977), functools.partial(S, directory=D)); threading.Thread(target=srv.serve_forever, daemon=True).start()
# la CSP aggiorna a https: in locale si toglie solo quella voce
p_ = os.path.join(D, 'prova', 'index.html'); open(p_, 'w', encoding='utf-8').write(H.replace('; upgrade-insecure-requests', ''))
with sync_playwright() as p:
    b = p.chromium.launch(); cx = b.new_context(viewport={'width': 360, 'height': 780}, device_scale_factor=2, bypass_csp=False, service_workers='block'); pg = cx.new_page(); er, rq = [], []
    pg.on('pageerror', lambda e: er.append(str(e))); pg.on('console', lambda m: er.append(m.text) if m.type == 'error' else None); pg.on('request', lambda r: rq.append(r.url))
    pg.goto('http://127.0.0.1:8977/prova/index.html?nointro'); pg.wait_for_timeout(1500)
    vis = lambda s: pg.locator(s).first.is_visible()
    foto = lambda n: pg.screenshot(path=f'{FOTO}/{n}.png') if FOTO else None
    chk(pg.locator('.tabbar button:visible').all_inner_texts() == ['Piano', 'Calcola', 'Diario'], 'tre sezioni: Piano, Calcola, Diario'); chk(vis('#t-plan') and not vis('#t-radar'), 'si apre sul Piano')
    chk(not [u for u in rq if '/data/' in u or '127.0.0.1' not in u and not u.startswith('data:')], 'nessun dato di borsa scaricato %s' % [u for u in rq if '/data/' in u][:2])
    chk(vis('#legalBar') and vis('#inizio') and '0 di 4' in pg.inner_text('#inizio'), 'avvertenza e percorso in quattro passi'); foto('1')
    pg.click('#legalBar [data-legal]'); pg.wait_for_timeout(200); LG = []
    for k in ('privacy', 'termini', 'rimborsi', 'resp'): pg.click(f'[data-leg={k}]'); pg.evaluate("document.querySelectorAll('#legBody details').forEach(d=>d.open=true)"); LG.append(pg.inner_text('#legBody'))
    LX = ' '.join(LG); chk('resta su questo telefono' in LG[0] and 'Garante' in LG[0] and 'maggiorenne' in LG[1] and 'niente da rimborsare' in LG[2] and 'colpa grave' in LG[3], 'privacy, termini, rimborsi e responsabilità prima di iniziare')
    chk(not any(w in LX for w in ('Yahoo', 'Supabase', 'Telegram', 'watchlist', 'undefined', '${')), 'testi della versione pubblica: niente servizi che non usa'); pg.evaluate("legVai('termini')"); foto('legale'); pg.click('[data-close]'); pg.wait_for_timeout(150); chk(vis('#legalBar'), 'leggere le condizioni non chiude l\'avviso')
    pg.click('[data-ack]'); chk(not vis('#legalBar'), 'avvertenza letta'); foto('2')
    # link pagati: spenti; accesi per prova, seguono le regole
    Q = lambda q: pg.evaluate(q); chk(Q("AFF.attivo") is False and Q("[affOn(),affBox(true),brkFine().includes('Nessun compenso')]") == [False, '', True], 'link pagati spenti: niente si vede')
    Q("AFF.attivo=true"); chk(Q("affOn()") is False, 'acceso senza indirizzi: resta tutto nascosto'); Q("AFF.url={sc:'https://esempio.it/x?a=1',tr:'javascript:alert(1)',di:'http://esempio.it'}")
    chk(Q("Object.keys(BRK).filter(affUrl)") == ['sc'], 'solo indirizzi https'); Q("state.plan.prof=profClean({bk:'int',fix:3,pct:.24,min:3.5,est:10,fx:0});cfrOpen(500,'mi')"); t = pg.inner_text('#sheetBody'); nm = Q("[...document.querySelectorAll('#cfrT span:nth-child(odd)')].map(e=>e.textContent.replace(' (il tuo)',''))")
    chk('Pubblicità' in t and 'link pagati' in t and 'Nessun compenso' not in t and nm == sorted(nm) and len(nm) == 5 and t.index('Trade Republic') < t.index('Pubblicità') and Q("document.querySelector('#affBox a').rel").startswith('sponsored'), 'accesi: elenco intero, conto prima, pubblicità dichiarata'); foto('aff')
    Q("cfrOpen(50,'mi')"); chk(not Q("!!$('affBox')"), 'se cambiare non serve, nessuna pubblicità'); Q("AFF.attivo=false;AFF.url={};$('sheet').classList.remove('on')")
    v = pg.evaluate("lsGet('tp_ack',0)===LEGAL_VER"); chk(v is True, 'si ricorda quale versione delle condizioni e\' stata letta')
    pre = pg.evaluate("[...document.querySelectorAll('.tab input,.tab textarea')].filter(e=>e.type!=='checkbox'&&e.value!==''&&!['cFx','kTax','stMult','stDur','stDurB'].includes(e.id)&&!e.closest('.no-pub')).map(e=>e.id+'='+e.value)"); chk(not pre, 'nessuna cifra già scritta %s' % pre)
    chk(not re.search(r'\d+ ?€|\d%', pg.evaluate("[...document.querySelectorAll('.fold>summary .note')].filter(e=>!e.closest('.no-pub')).map(e=>e.textContent).join(' ')")), 'nemmeno nelle righe di sintesi')
    chk(pg.evaluate("+getComputedStyle($('planPick')).zIndex<+getComputedStyle(document.querySelector('.tabbar')).zIndex"), 'le pillole non coprono la barra in basso')
    pg.evaluate("planView('stressBox')"); pg.wait_for_timeout(500); chk('almeno un importo' in pg.inner_text('#stressOut') and '0 di 4' in pg.evaluate("$('inizio').innerText"), 'crollo senza numeri: chiede, non inventa')
    pg.evaluate("$('stressBox').open=false;$('allocBox').open=true;scrollTo(0,0)"); pg.wait_for_timeout(300); chk(pg.evaluate("document.querySelector('#planPick .on').dataset.pl") == 'allocBox', 'pillola accesa = riquadro aperto')
    TX = []
    def leggi():
        TX.append(pg.evaluate("[...document.querySelectorAll('.tab.on details')].forEach(d=>d.open=true),document.querySelector('.tab.on').innerText"))
        w = pg.evaluate("document.documentElement.scrollWidth"); chk(w <= 360, 'nessuno scorrimento di lato (%s)' % w)
    pg.click('[data-passo="cap"]'); pg.wait_for_timeout(500); pg.fill('#pCap', '20000'); [pg.fill('#' + k, v) for k, v in (('pCore', '70'), ('pRes', '20'), ('pSat', '10'))]; chk('14.000' in pg.inner_text('#planOut') and '1 di 4' in pg.inner_text('#inizio'), 'primo passo fatto')
    pg.click('[data-passo="bk"]'); pg.wait_for_timeout(500); pg.select_option('#pBk', 'fi'); pg.wait_for_timeout(200); chk('2 di 4' in pg.inner_text('#inizio'), 'broker scelto')
    pg.click('[data-passo="str"]'); pg.wait_for_timeout(500); chk('3 di 4' in pg.inner_text('#inizio') and '−' in pg.inner_text('#stressOut'), 'prova di crollo con i suoi numeri')
    for e in ('subito', 'due', 'rate'): pg.evaluate("document.getElementById('entryBox').open=true"); pg.click(f'[data-entry="{e}"]'); leggi()
    pg.evaluate("scrollTo(0,0)"); pg.click('[data-passo="chk"]'); pg.wait_for_timeout(200); chk(vis('#xNm') and not vis('#xTk'), 'Controllo: il titolo si scrive a mano')
    pg.fill('#xNm', '<b>Enel'); pg.fill('#xEur', '1000'); pg.click('[data-xh="lungo"]'); chk('che cos' in pg.inner_text('#chkOut'), 'chiede che cos\'è'); pg.select_option('#xTipo', 'az'); pg.select_option('#xVen', 'mi'); t = pg.inner_text('#chkV'); chk('Fermati' in t or 'Quasi' in t, 'semaforo senza prezzi di borsa')
    pg.select_option('#xTipo', 'etf'); pg.click('[data-xr="si"]'); pg.click('[data-xn="no"]'); pg.click('[data-xm="studio"]'); chk('Controlli superati' in pg.inner_text('#chkV') and 'BENLESS' not in t and '<' not in pg.inner_text('#chkV'), 'tutto a posto: verde'); foto('3'); leggi()
    pg.click('[data-xm="detto"]'); chk('Fermati' in pg.inner_text('#chkV') and 'Il motivo non è tuo' in pg.inner_text('#chkOut'), 'comprare perché te l\'hanno detto: rosso')
    pg.select_option('#xTipo', 'az'); pg.click('[data-xh="breve"]'); chk('Manca lo stop' in pg.inner_text('#chkOut'), 'breve: chiede lo stop'); pg.fill('#xStop', '9'); chk('Manca il prezzo' in pg.inner_text('#chkOut'), 'breve: chiede il prezzo')
    pg.fill('#xPx', '10'); pg.click('[data-xm="studio"]'); chk('100,00' in pg.inner_text('#chkOut') and '(10,0%)' in pg.evaluate("document.getElementById('chkOut').textContent"), 'perdita calcolata: 10% di 1.000'); chk('Manca la tua regola' in pg.inner_text('#chkOut'), 'senza regola lo dice'); leggi(); foto('4')
    pg.click('[data-xj]'); pg.wait_for_timeout(200); chk(vis('#jTk') and pg.input_value('#jSh') == '100' and pg.input_value('#jEn') == '10', 'dal Controllo al Diario')
    pg.fill('#jNote', 'Conti in crescita, esco sotto 9'); pg.click('#jAdd'); pg.wait_for_timeout(100)
    if 'comunque' in pg.inner_text('#jAdd'): pg.click('#jAdd')
    chk('BENEL' in pg.inner_text('#tradeList') or 'ENEL' in pg.inner_text('#tradeList'), 'operazione registrata'); leggi()
    for v in ('btp', 'goal'): pg.click(f'[data-dv="{v}"]'); leggi()
    foto('5')
    for v in ('pos', 'costi', 'btp'): pg.click('.tabbar [data-tab="calc"]'); pg.click(f'[data-cv="{v}"]'); leggi()
    pg.click('.tabbar [data-tab="plan"]'); chk(not vis('#inizio'), 'percorso finito: il riquadro sparisce'); pg.evaluate("scrollTo(0,0)"); foto('6')
    pg.evaluate("goTab('radar')"); chk(vis('#t-plan'), 'il Radar non si apre nemmeno chiedendolo') if True else None
    pg.click('#fbGo'); pg.click('[data-fb="chiaro|0"]'); pg.click('[data-fb="paga|1"]'); pg.click('[data-fb="cosa|0"]'); pg.fill('#fbNo', 'Il target'); x = pg.evaluate("fbTxt()"); chk('pagheresti? Simulazioni' in x and 'serve? Sì' in x and '3-5 €' in x and 'Il target' in x and '20000' not in x and '20.000' not in x, 'risposte pronte da inviare, senza importi'); foto('7')
    pg.click('[data-set-back]'); TX.append(pg.inner_text('#sheetBody')); foto('8')
    for k in ('dati', 'legal'): pg.evaluate(f"openSettings('{k}')"); pg.evaluate("document.querySelectorAll('#sheetBody details').forEach(d=>d.open=true)"); TX.append(pg.inner_text('#sheetBody'))
    T = '\n'.join(TX); v = sorted(set(re.findall(r'DA VALUTARE|DA SEGUIRE|TREND SU|TREND GIÙ|Supabase|Telegram|Finnhub|Yahoo|watchlist|Watchlist|dal Radar|nel Radar|XEON|VNGA|SWDA|VWCE|Vanguard|BTP 3%|Enel|NVDA|di esempio|Infinity|undefined|NaN', T)))
    chk(not v, 'nei testi niente segnali, servizi o ETF nominati %s' % [(k, T[max(0, T.find(k) - 60):T.find(k) + 30]) for k in v])
    ks = pg.evaluate("Object.keys(localStorage)"); chk(ks and all(k.startswith('tp_') for k in ks), 'archivio separato da quello personale %s' % ks)
    pg.reload(); pg.wait_for_timeout(1200); chk(pg.input_value('#pCap') == '20000', 'i dati restano dopo la riapertura')
    # esempio: numeri inventati in memoria, i dati veri non si toccano
    prima = pg.evaluate("JSON.stringify(localStorage)"); pg.evaluate("openSettings('esempio')"); pg.click('[data-es="1"]'); pg.wait_for_timeout(1500)
    chk(pg.evaluate('scrollY') == 0, 'l\'esempio si apre dall\'inizio')
    chk(vis('#esBar') and pg.input_value('#pCap') == '10000' and pg.evaluate("state.journal.length") == 3 and 'Esempio' in pg.inner_text('#srcTxt'), 'esempio compilato, con la striscia che lo dice'); foto('9')
    pg.evaluate("$('capEdit').open=true"); pg.fill('#pCap', '555'); pg.click('.tabbar [data-tab="diary"]'); foto('10'); chk('inventato' not in pg.evaluate("JSON.stringify(localStorage)") and pg.evaluate("JSON.stringify(localStorage)") == prima, 'nell\'esempio non si scrive niente sui dati veri')
    pg.evaluate("openSettings('dati')"); chk(not vis('[data-wipe]') and not vis('#impF'), 'dall\'esempio non si cancella e non si sostituisce niente'); pg.evaluate("closeSheet()"); pg.click('.tabbar [data-tab="calc"]'); chk('Quasi' in pg.inner_text('#chkV'), 'esempio: semaforo giallo'); foto('11')
    pg.click('#esBar [data-es="0"]'); pg.wait_for_timeout(1500); chk(not pg.query_selector('#esBar') and pg.input_value('#pCap') == '20000', 'uscita: tornano i dati veri')
    # copia: si scarica, si cancella tutto, si ricarica
    pg.evaluate("openSettings('dati')")
    with pg.expect_download() as d: pg.click('[data-export-json]')
    F = d.value.path(); import json; J = json.load(open(F)); cattivo = dict(J); cattivo['diario'] = J['diario'] + [{'t': '<img src=x onerror=1>', 'shares': 1, 'entry': 2, 'stop': 1, 'note': '<script>1</script>', 'status': 'open', 'id': '"><b>'}, {'t': 'X'}, None, 5]; cattivo['piano'] = {**J['piano'], 'btp': [{'mat': 'boh'}, 3], 'prof': {**J['piano']['prof'], 'broker': '<b>x'}}
    open(D + '/c.json', 'w').write(json.dumps(cattivo)); open(D + '/no.json', 'w').write('{"app":"altro"}')
    pg.evaluate("localStorage.clear()"); pg.reload(); pg.wait_for_timeout(1200); chk(pg.input_value('#pCap') == '', 'telefono nuovo: vuoto'); pg.evaluate("openSettings('dati')")
    pg.set_input_files('#impF', D + '/no.json'); pg.wait_for_timeout(200); chk('non è una copia' in pg.inner_text('#impM') and not vis('[data-imp-ok]'), 'file sbagliato: lo dice e non cambia niente')
    pg.set_input_files('#impF', D + '/c.json'); pg.wait_for_timeout(200); chk('2 operazioni' in pg.inner_text('#impM') and pg.evaluate("state.journal.length") == 0, 'copia letta: chiede conferma prima di sostituire'); foto('12')
    pg.click('[data-imp-ok]'); pg.wait_for_timeout(1500); chk(pg.input_value('#pCap') == '20000' and pg.evaluate("state.plan.prof.bk") == 'fi' and pg.evaluate("state.journal.length") == 2, 'copia ricaricata: piano, broker e diario'); pg.click('.tabbar [data-tab="diary"]'); chk(not pg.query_selector('#tradeList img,#tradeList script'), 'copia rovinata o ostile: solo testo')
    # parole difficili
    pg.click('.tabbar [data-tab="plan"]'); pg.evaluate("$('allocBox').open=$('capEdit').open=true"); pg.click('[data-gl="pCore"]'); chk('molti anni' in pg.inner_text('.glt'), 'un ? spiega le parole difficili'); foto('13'); pg.click('[data-gl="pCore"]'); chk(not pg.query_selector('.glt'), 'e si richiude')
    chk(pg.evaluate("Object.keys(GLOS).every(k=>document.querySelector('[data-gl='+k+']'))"), 'ogni spiegazione ha il suo campo')
    chk(not er, 'nessun errore %s' % er[:3]); b.close()
srv.shutdown(); print('TUTTO OK' if not bad else f'{bad} FAIL'); sys.exit(bool(bad))
