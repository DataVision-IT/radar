#!/usr/bin/env python3
"""Copia con il marchio di un cliente: nome, colori e logo suoi ovunque, niente del nostro marchio, archivio separato, riepilogo inviato solo dall'utente."""
import functools, http.server, json, os, re, sys, tempfile, threading
from playwright.sync_api import sync_playwright
QUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(QUI, 'tools'))
import pubblica
bad = 0
def chk(ok, t):
    global bad; bad += not ok; print(('ok   ' if ok else 'FAIL ') + t)
D = tempfile.mkdtemp(); FOTO = sys.argv[1] if len(sys.argv) > 1 else ''
H = pubblica.crea(os.path.join(D, 'demo'), 'marchi/esempio'); P = pubblica.crea(os.path.join(D, 'prova')); M = pubblica.leggi_marchio('marchi/esempio'); leggi = lambda f: open(os.path.join(D, f), encoding='utf-8').read()
chk('TradingRadar' not in H and 'TradingRadar' in P and 'var MK=null' in P, 'il nostro nome non resta, e la versione di prova non cambia')
chk(not [c for c in M['colori'] if re.search(re.escape(c) + r'(?![0-9a-f,])', H)], 'nessun colore nostro rimasto')
chk(not re.search(r"['\"`](ar|tp)_[a-zA-Z]", H.replace('ar_docs', '')), 'archivio del cliente separato')
mf = json.loads(leggi('demo/manifest.webmanifest')); chk(mf['name'] == M['nome'] and mf['background_color'] == mf['theme_color'] == M['colori']['#0b0b0d'] and 'se-marchio-v' in leggi('demo/sw.js') and 'tp-prova' not in leggi('demo/sw.js'), 'icona, avvio e memoria del cliente')
for k, v in (('nome', '<img src=x>'), ('logo', '<script>1</script>'), ('logo', '<circle onload=alert(1)>'), ('logo', "<path fill='url(http://x)'/>"), ('prefisso', 'ar'), ('contatti', {'whatsapp': '39 333'}), ('contatti', {'telefono': 'javascript:1'}), ('contatti', {'email': '"><img>'}), ('contatti', {'sito': 'x'})):
    d = tempfile.mkdtemp(); json.dump({**M, k: v}, open(os.path.join(d, 'marchio.json'), 'w'))
    try: pubblica.leggi_marchio(d); chk(False, 'marchio rovinato accettato: ' + str(v))
    except SystemExit: pass
class S(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(S, directory=D)); threading.Thread(target=srv.serve_forever, daemon=True).start(); U = f'http://127.0.0.1:{srv.server_port}/demo/index.html'
open(os.path.join(D, 'demo', 'index.html'), 'w', encoding='utf-8').write(H.replace('; upgrade-insecure-requests', ''))
with sync_playwright() as p:
    b = p.chromium.launch(); cx = b.new_context(viewport={'width': 360, 'height': 780}, device_scale_factor=2, service_workers='block'); pg = cx.new_page(); er, rq = [], []
    pg.on('pageerror', lambda e: er.append(str(e))); pg.on('console', lambda m: er.append(m.text) if m.type == 'error' else None); pg.on('request', lambda r: rq.append(r.url))
    foto = lambda n: pg.screenshot(path=f'{FOTO}/{n}.png') if FOTO else None
    pg.goto(U); pg.wait_for_timeout(900); chk(pg.locator('#intro .mkin b').count() == 1 and pg.inner_text('#intro .mkin b') == M['nome'] and float(pg.evaluate("getComputedStyle(document.querySelector('#intro .mkin')).opacity")) > .8, 'si apre con il logo del cliente'); foto('0')
    pg.wait_for_selector('#intro', state='detached', timeout=8000); chk(True, 'poi entra nell\'app')
    chk('nome inventato' in pg.inner_text('#legalBar'), 'dice che il marchio è inventato'); foto('1'); pg.click('[data-ack]')
    chk(pg.inner_text('#srcTxt') == 'Demo' and pg.inner_text('h1 >> nth=0') == M['nome'] and pg.evaluate("document.documentElement.scrollWidth") <= 360, 'nome in alto, niente scorrimento di lato')
    pg.evaluate("AFF.attivo=true;AFF.url={sc:'https://esempio.it/x'}"); chk(pg.evaluate('affOn()') is False, 'mai link pagati nella copia di un cliente'); pg.evaluate("AFF.attivo=false;AFF.url={}")
    pg.click('[data-es="1"]'); pg.wait_for_timeout(1200); foto('2'); pg.click('#cfgBtn'); pg.wait_for_timeout(200); t = pg.inner_text('#sheetBody'); chk('Manda un riepilogo' in t and 'cosa ne pensi' not in t and 'Animazione' not in t, 'impostazioni della copia'); foto('3')
    pg.evaluate("window.INV=[];navigator.share=o=>{INV.push(o.text);return Promise.resolve()};0"); pg.click('[data-set="studio"]'); v = lambda: pg.input_value('#mkT'); chk('Capitale: 10.000,00' in v() and 'AZIENDA A' not in v() and 'Fondo' not in v() and v().startswith('ESEMPIO'), 'riepilogo: obiettivo e operazioni solo se li scegli'); foto('4')
    pg.check('[data-mkp=oper]'); pg.uncheck('[data-mkp=piano]'); chk('AZIENDA A' in v() and 'AZIENDA B' not in v() and 'Capitale' not in v(), 'cambia con le scelte, le operazioni chiuse non ci sono')
    chk(pg.evaluate('INV.length') == 0, 'niente parte da solo'); pg.fill('#mkT', 'Solo questo'); pg.click('[data-mk-send]'); chk(pg.evaluate('INV') == ['Solo questo'], 'si invia esattamente quello che si legge'); chk(pg.inner_text('#fbMsg') == 'Fatto.', 'conferma')
    pg.click('[data-close]'); pg.evaluate("openLegal('privacy')"); L = pg.evaluate("document.getElementById('sheetBody').textContent"); pg.evaluate("openLegal('resp')"); L += pg.evaluate("document.getElementById('sheetBody').textContent"); chk('Manda un riepilogo' in L and 'non ci sono link pagati' in L and 'sei domande' not in L and 'undefined' not in L, 'condizioni adatte alla copia')
    pg.evaluate("openSettings('aiuto')"); t = pg.inner_text('#sheetBody'); foto('aiuto'); chk('Risponde una persona, dal lunedì al venerdì' in t and all(x in t for x in ('WhatsApp', 'Chiama', 'Scrivi una mail')) and pg.locator('#sheetBody a[href]').count() == 0, 'assistenza: tre modi, nella demo nessun numero vero')
    pg.click('[data-mk-finta="WhatsApp"]'); chk('dimostrazione' in pg.inner_text('#mkFin'), 'la demo lo dice'); pg.click('#sheetBody [data-set-open="studio"]'); chk(pg.locator('#mkT').count() == 1, 'dal contatto al riepilogo')
    pg.evaluate("MK.dimostrativa=false;MK.contatti={whatsapp:'390000000000',telefono:'',email:'studio@esempio.it'};openSettings('aiuto')"); L2 = pg.evaluate("[...document.querySelectorAll('#sheetBody a')].map(a=>a.getAttribute('href'))"); chk(L2 == ['https://wa.me/390000000000', 'mailto:studio@esempio.it'], 'con i contatti veri: solo quelli compilati'); pg.evaluate("MK.dimostrativa=true;MK.contatti={orari:'dal lunedì al venerdì, 9-18'}")
    pg.evaluate("sessionStorage.clear()"); pg.goto(U + '?nointro'); pg.wait_for_timeout(600); pg.evaluate("openSettings('studio')"); chk('non ancora scritto' in v() and 'undefined' not in v() and 'NaN' not in v(), 'senza dati lo dice')
    chk(not [u for u in rq if '127.0.0.1' not in u and not u.startswith('data:')], 'nessuna connessione esterna'); chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if not bad else f'{bad} ERRORI'); sys.exit(bool(bad))
