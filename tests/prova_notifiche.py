"""Notifiche sul telefono: cifratura standard, testi, iscrizione, tocco che apre il titolo."""
import sys, os, json, threading, http.server, functools
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); sys.path.insert(0, os.path.join(ROOT, 'scanner')); ok = True
import notifiche as N
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
UA, AU = 'BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4', 'BTBZMqHH6r4Tts7J_aSIgg'
e = ec.derive_private_key(int.from_bytes(N.unb64('yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw'), 'big'), ec.SECP256R1())
chk(N.b64(N.cifra(b'When I grow up, I want to be a watermelon', UA, AU, e, N.unb64('DGv6ra1nlYgDCS1FRnbzlw'))) == 'DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQpu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN', 'cifratura uguale all\'esempio ufficiale (RFC 8291)')
K = N.chiave('123456789:prova-non-vera-abcdefghij'); K2 = N.chiave('123456789:altra-non-vera-abcdefghij'); pub = N.b64(N._pub(K))
chk(N.b64(N._pub(N.chiave(' 123456789:prova-non-vera-abcdefghij\n'))) == pub != N.b64(N._pub(K2)) and N.chiave('') is None, 'chiave stabile, diversa se cambia il segreto, assente senza segreto')
E1 = 'https://fcm.googleapis.com/fcm/send/abc'; j = N.gettone(K, E1, 1000); h, p, s = j.split('.'); sg = N.unb64(s)
K.public_key().verify(encode_dss_signature(int.from_bytes(sg[:32], 'big'), int.from_bytes(sg[32:], 'big')), (h + '.' + p).encode(), ec.ECDSA(hashes.SHA256()))
chk(json.loads(N.unb64(p)) == {'aud': 'https://fcm.googleapis.com', 'exp': 22600, 'sub': N.SITO}, 'firma valida, destinatario e scadenza giusti')
D = {'e': E1, 'p': UA, 'a': AU, 'k': pub}; bad = lambda **k: N.valida({**D, **k})
chk(N.valida(D) and not any((bad(e='https://evil.example/x'), bad(e='http://fcm.googleapis.com/x'), bad(e='https://fcm.googleapis.com.evil.it/x'), bad(e='https://fcm.googleapis.com@evil.it/x'), bad(e='https://10.0.0.1/x'), bad(p='x'), bad(a='x'), N.valida({}), N.valida(None))), 'si spedisce solo ai servizi veri')
M = N.messaggi('TradingRadar\n\nSTOP raggiunto su ENI.MI [Io]: prezzo 13.10, stop 13.20 (ingresso 14.00). Valuta.\n\nNVDA in watchlist è sceso al livello 130.00 (ora 129.50): valuta la seconda tranche.\n\nAMD in watchlist ha raggiunto il target 200.00 (ora 201.00).', 'rapido')
chk([(m['t'], m.get('k')) for m in M] == [('STOP raggiunto su ENI.MI [Io]', 'ENI.MI'), ('NVDA in watchlist è sceso al livello 130.00 (ora 129.50)', 'NVDA'), ('TradingRadar', 'AMD')] and 'raggiunto il target' in M[2]['b'], 'una notifica per evento, con il titolo da aprire')
chk([m['i'] for m in M] == ['stop', 'livello', 'livello'] and N.messaggi('TARGET raggiunto su A: b', 'rapido')[0]['i'] == 'target' and all(os.path.exists(os.path.join(ROOT, 'avviso-%s.png' % x)) for x in ('stop', 'target', 'livello', 'riepilogo')), 'simbolo per tipo di avviso'); chk(len(N.messaggi('\n\n'.join(['X: y'] * 9), 'rapido')) == 6 and 'altri 3' in N.messaggi('\n\n'.join(['X: y'] * 9), 'rapido')[-1]['b'], 'mai una raffica'); G = N.messaggi('TradingRadar\n\nSETUP D\'INGRESSO\n- ' + 'parola ' * 400, 'novita'); chk(len(G) == 1 and len(G[0]['b']) <= 701 and G[0]['b'].endswith('…') and N.messaggi('', 'rapido') == [], 'riepiloghi: una sola, accorciata')
V = []; f = lambda c: (lambda k, d, m: V.append((d['e'], m['t'])) or c); n0 = datetime(2026, 12, 24, 15, tzinfo=timezone.utc)
doc, new, via = N.giro(None, {}, f(201), K, n0); chk(doc == {'k': pub, 'ok': {}} and new and not V, 'prima di tutto pubblica la chiave'); doc, new, via = N.giro(doc, {'pushdev-a': D}, f(201), K, n0); chk(new and len(V) == 1 and V[0][1] == 'Notifiche attive', 'telefono nuovo: conferma')
_, new, _ = N.giro(doc, {'pushdev-a': D}, f(201), K, n0); chk(not new and len(V) == 1, 'una volta sola'); _, _, via = N.giro(doc, {'pushdev-a': {**D, 'e': E1 + 'nuovo'}}, f(410), K, n0); chk(via == {'pushdev-a'}, 'telefono non più iscritto: si toglie')
o, _ = N.invia([{'t': 'a'}, {'t': 'b'}], {'x': D, 'y': {**D, 'e': 'https://evil.example'}}, f(201), K); chk(o == {'x': 2}, 'invio')
import scan as S
S.cloud_push = lambda: None; put = []; S.cloud_put = lambda *a: put.append(a); os.environ['ROOM_CODE'] = 'x' * 20; os.environ['TG_TOKEN'] = '123456789:prova-non-vera-abcdefghij'; S.notifiche_giro(); S.notifica('X: y', 'rapido'); chk(not put, 'archivio non leggibile: non tocca nulla')
h = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); h.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8944), h); threading.Thread(target=srv.serve_forever, daemon=True).start(); O = 'http://127.0.0.1:8944'
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(viewport={'width': 360, 'height': 705}); c.grant_permissions(['notifications'], origin=O); pg = c.new_page(); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto(O + '/index.html?nointro'); pg.wait_for_timeout(1500); ev = pg.evaluate; ev("openSettings()"); chk('collega Supabase' in ev("$('pushBox').innerText"), 'senza archivio privato: dice cosa fare prima')
    ev("(k)=>{Cloud.on=()=>true;window.pull=async()=>{};flush=async()=>{};window.Q=[];dbSet=(p,o)=>Q.push([p,o]);dbDel=p=>Q.push([p]);window.SUB=null;Object.defineProperty(window,'Notification',{configurable:true,value:{permission:'granted',requestPermission:async()=>'granted'}});PushManager.prototype.getSubscription=async()=>SUB;PushManager.prototype.subscribe=async o=>SUB={endpoint:'https://fcm.googleapis.com/fcm/send/'+'z'.repeat(40)+o.applicationServerKey[5],options:{applicationServerKey:o.applicationServerKey.buffer},getKey:n=>new Uint8Array(n==='auth'?16:65).fill(7).buffer,unsubscribe:async()=>{window.UN=(window.UN||0)+1;SUB=null}};state.psrv=null;openSettings()}", pub)
    chk('Attiva le notifiche' in ev("$('pushBox').innerText"), 'pulsante'); ev("Push.start()"); pg.wait_for_timeout(300); chk('preparando' in ev("$('pushBox').innerText") and not ev("Q.length"), 'server non ancora pronto: lo dice')
    ev("k=>{state.psrv={k,ok:{}}}", pub); pg.click('[data-push-on]'); pg.wait_for_timeout(500); q = ev("Q"); chk(len(q) == 1 and q[0][0].startswith('alerts/pushdev-') and N.valida(q[0][1]) and q[0][1]['k'] == pub, 'iscrizione salvata, e lo scanner la accetta'); chk('Quasi pronte' in ev("$('pushBox').innerText"), 'aspetta la conferma')
    if len(sys.argv) > 1: ev("$('pushBox').scrollIntoView()"); pg.locator('#pushBox').screenshot(path=sys.argv[1])
    ev("s=>{state.psrv.ok={[Push.dev()]:{s:SUB.endpoint.slice(-24),at:'2026-12-24T15:00:00Z'}};Push.paint()}"); chk('Attive' in ev("$('pushBox').innerText"), 'confermate'); ev("Push.check()"); pg.wait_for_timeout(200); chk(ev("Q.length") == 1, 'niente scritture inutili')
    ev("k=>{state.psrv={k,ok:{}};return Push.check()}", N.b64(N._pub(K2))); chk(ev("Q.length") == 2 and ev("UN") == 1, 'chiave cambiata: si riscrive da sola'); ev("Push.stop()"); pg.wait_for_timeout(300); chk(ev("Q[2].length") == 1 and ev("SUB") is None and 'Attiva le' in ev("$('pushBox').innerText"), 'spegni: tolta dal telefono e dall\'archivio')
    ev("closeSheet()"); pg.reload(); pg.wait_for_timeout(1500); cd = c.new_cdp_session(pg); R = []; cd.on('ServiceWorker.workerRegistrationUpdated', lambda x: R.extend(x['registrations'])); cd.send('ServiceWorker.enable'); pg.wait_for_timeout(500); rid = R[-1]['registrationId']
    # il Chromium senza schermo non mostra notifiche: si registra quello che il service worker chiede di mostrare
    w = c.service_workers[0]; w.evaluate("self.V=[];ServiceWorkerRegistration.prototype.showNotification=async(t,o)=>{self.V.push([t,o])};0")
    cd.send('ServiceWorker.deliverPushMessage', {'origin': O, 'registrationId': rid, 'data': json.dumps(M[0])}); pg.wait_for_timeout(500); cd.send('ServiceWorker.deliverPushMessage', {'origin': O, 'registrationId': rid, 'data': 'rotto{'}); pg.wait_for_timeout(500); n = w.evaluate("self.V")
    chk(len(n) == 2 and n[0][0] == M[0]['t'] and n[0][1]['body'] == M[0]['b'] and n[0][1]['data'] == {'k': 'ENI.MI'} and n[0][1]['icon'] == 'avviso-stop.png' and 'icon-192' in n[-1][1]['icon'], 'la notifica compare con il simbolo giusto, o con il nostro logo'); chk(n[-1][0] == 'TradingRadar' and n[-1][1]['body'], 'messaggio rovinato: avviso generico')
    w.evaluate("()=>{const e=new ExtendableEvent('notificationclick');Object.defineProperty(e,'notification',{value:{close(){},data:{k:'NVDA'}}});self.dispatchEvent(e)}"); pg.wait_for_timeout(900); chk(pg.evaluate("state.openT==='NVDA'&&$('sheet').classList.contains('on')"), 'app già aperta: il tocco apre il titolo')
    pg.goto('about:blank'); pg.goto(O + '/index.html?nointro#apri=NVDA'); pg.wait_for_timeout(1800); chk(pg.evaluate("state.openT==='NVDA'&&$('sheet').classList.contains('on')&&!location.hash"), 'un tocco apre il titolo'); pg.evaluate("closeSheet();apriDa('ZZZZ')"); chk(pg.evaluate("$('t-diary').classList.contains('on')"), 'titolo non in elenco: si apre il Diario'); pg.evaluate("apriDa('<img src=x>')"); chk(not er, 'nessun errore %s' % er[:2]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
