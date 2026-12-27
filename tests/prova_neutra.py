"""App neutra: broker a scelta con i costi usati ovunque, come entrare, sezioni richiudibili, simulazioni BTP separate, telefono di un'altra persona."""
import sys, os, threading, http.server, functools
from playwright.sync_api import sync_playwright
ROOT = os.path.join(os.path.dirname(__file__), '..'); ok = True
def chk(c, m):
    global ok; print(('ok   ' if c else 'FAIL ') + m); ok = ok and bool(c)
H = functools.partial(http.server.SimpleHTTPRequestHandler, directory=ROOT); H.func.log_message = lambda *a, **k: None
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 8953), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
with sync_playwright() as p:
    b = p.chromium.launch(); pg = b.new_page(viewport={'width': 360, 'height': 780}, device_scale_factor=2); er = []; pg.on('pageerror', lambda e: er.append(str(e)))
    pg.goto('http://127.0.0.1:8953/index.html?nointro'); pg.wait_for_timeout(2500); ev = pg.evaluate; tx = lambda i: ev("$('%s').textContent" % i)
    vis = "document.querySelector('section.tab.on').innerText"
    pg.click('button[data-tab=plan]'); pg.wait_for_timeout(300)
    chk('Broker' in tx('profSum') and ev("$('pBk').value") == '' and 'costi di esempio' in tx('pBkNote'), 'nessun broker scelto: lo dice'); chk('Trade Republic' not in ev(vis) and 'Intesa' not in ev(vis), 'nessun broker in primo piano')
    pg.screenshot(path='/tmp/ne1.png')
    # costi: ogni preimpostazione
    C = lambda k, a, v: round(ev("([k,a,v])=>ordCost(a,v,BRK[k])", [k, a, v]), 2)
    chk([C('tr', 1000, 'mi'), C('sc', 1000, 'us'), C('di', 1000, 'mi')] == [1, .99, 5], 'commissione fissa'); chk([C('fi', 500, 'mi'), C('fi', 5000, 'mi'), C('fi', 50000, 'mi')] == [2.95, 9.5, 19], 'percentuale con minimo e massimo'); chk([C('int', 1000, 'mi'), C('int', 10000, 'mi')] == [6.5, 27], 'minimo senza massimo')
    ev("$('profCard').open=true;$('brkBox').open=true"); t = tx('brkOut'); names = ev("[...document.querySelectorAll('#brkOut tr td:first-child')].map(e=>e.textContent)"); chk(names == sorted(names) and len(names) == 5 and 'non è una classifica' in t, 'confronto: ordine alfabetico, nessuna classifica'); chk(ev("document.documentElement.scrollWidth<=innerWidth"), 'ci sta su 360 px')
    ev("$('pBkNote').scrollIntoView()"); pg.wait_for_timeout(150); pg.screenshot(path='/tmp/ne2.png')
    use = lambda k: (pg.select_option('#pBk', k), pg.wait_for_timeout(150))
    use('fi'); chk(ev("[$('pPct').value,$('pMin').value,$('pMax').value,$('pBroker').value,$('kMax').value].join('|')") == '0.19|2.95|19|Fineco|19' and 'Fineco' in tx('profSum'), 'broker scelto: riempie profilo e Calcola')
    ev("state.rules={cap:1000,pos:2,risk:1,ven:'mi'};renderRules();applyProfile()"); tb = 500 * ev('tobP()') / 100; vi = lambda v: f'{v:.2f}'.replace('.', ','); f1 = (tx('rulesOut'), ev("$('simCost').value")); chk(vi(5.9 + tb) in f1[0] and 'costi di Fineco' in f1[0] and f1[1] == f'{5.9 + tb:.2f}', 'regole e simulazione usano quel broker')
    # confronto: compare solo sopra l'1%, senza link e senza classifica
    vis2 = lambda q: ev("q=>!!document.querySelector(q)", q); chk(vis2('#rulesOut [data-cfr]') == (ev("rulesCalc(rulesVals()).costPct") > 1), 'pulsante solo se i costi passano l\'1%')
    ev("state.rules={cap:20000,pos:2,risk:1,ven:'mi'};renderRules()"); chk(not vis2('#rulesOut [data-cfr]'), 'costi sotto l\'1%: niente pulsante, anche se superano i 5 euro'); ev("state.rules={cap:400,pos:2,risk:1,ven:'mi'};renderRules()"); chk(vis2('#rulesOut [data-cfr]'), 'costi alti: pulsante')
    ev("document.querySelector('#rulesOut [data-cfr]').click()"); pg.wait_for_timeout(250); t = tx('sheetBody'); nm = ev("[...document.querySelectorAll('#cfrT span:nth-child(odd)')].map(e=>e.textContent.replace(' (il tuo)',''))")
    chk(nm == sorted(nm) and len(nm) == 5 and 'il tuo' in t and 'Nessun compenso' in t and not vis2('#sheetBody a') and ev("document.documentElement.scrollWidth<=innerWidth"), 'scheda: ordine alfabetico, il tuo segnato, nessun link (%s)' % nm); chk('5,90' in t and '3,0%' in t or '2,9' in t or '3%' in t, 'conto giusto per Fineco'); pg.screenshot(path='/tmp/cfr.png')
    ev("cfrOpen(50,'mi')"); chk('nessuno dei cinque' in tx('sheetBody'), 'importo minuscolo: conta l\'importo, non il broker'); ev("document.querySelector('#sheetBody [data-close]').click();state.rules={cap:1000,pos:2,risk:1,ven:'mi'};renderRules()")
    use('int'); chk(vi(13 + tb) in tx('rulesOut') and ev("$('simCost').value") == f'{13 + tb:.2f}', 'cambio broker: cambiano tutti'); mi = ev("minOrd('mi')"); chk(abs(2 * ev("a=>ordCost(a,'mi')", mi) / mi - .01) < 1e-6, 'importo minimo per stare sotto l\'1%% (%.0f)' % mi)
    ev("state.plan.prof=profClean({bk:'alt',fix:0,pct:1});applyProfile()"); chk(ev("minOrd('mi')") is None and 'non si scende mai' in tx('rulesOut'), 'broker troppo caro: lo dice, niente numeri assurdi')
    ev("state.plan.prof=null;profFill()"); use('tr'); pg.fill('#pFix', '7'); pg.wait_for_timeout(100); chk(ev("$('pBk').value") == 'alt' and ev("costi().fix") == 7, 'costo cambiato a mano: diventa «un altro»'); use(''); chk(ev("costi().ex") and ev("$('pFix').value") == '', 'tolto il broker: tornano gli esempi')
    chk(ev("JSON.stringify([profClean({bk:'__proto__'}).bk,profClean({bk:'<b>'}).bk,profClean({bk:{}}).bk])") == '["","",""]', 'broker rovinato: scartato')
    # come entrare
    ev("planView('entryBox')"); chk('Scegli come vuoi entrare' in tx('trancheOut') and '77 volte su 100' in tx('trancheOut') and not ev("!!document.querySelector('#entryPick .on')"), 'nessuna scelta imposta'); pg.click('[data-entry=subito]'); chk('700' in tx('trancheOut'), 'tutto subito')
    pg.click('[data-entry=due]'); t = tx('trancheOut'); chk('350' in t and 'Seconda metà' in t and 'gennaio' not in t.lower().split('entro il')[0], 'due metà'); ev("(()=>{const x=state.items.find(i=>i.t==='SWDA.MI')||state.items.find(i=>i.s==='ETF');x.t='SWDA.MI';x.ac='ETF azionari';x.m.high52=100;x.m.price=94;state.quotes={q:{}};entrySet({t:'SWDA.MI'})})()"); chk('puoi anticipare' in tx('ddOut'), 'calo del 5% dal massimo: lo calcola da solo'); ev("state.items.find(i=>i.t==='SWDA.MI').m.price=98;renderEntry()"); chk('non ha raggiunto' in tx('ddOut'), 'calo piccolo: niente segnale')
    pg.click('[data-entry=rate]'); pg.select_option('#entryN', '6'); pg.click('[data-entryk="1"]'); pg.click('[data-entryk="1"]'); t = tx('trancheOut'); chk('2 rate fatte su 6' in t and '233,33' in t, 'a rate: tiene il conto'); pg.click('[data-entryk="-1"]'); chk('1 rata fatta su 6' in tx('trancheOut') and ev("lsGet('ar_plan',{}).entry.k") == 1, 'si annulla e si salva')
    chk(ev("entryClean({m:'<b>',n:999,k:-5,d:'x',t:'<i>'},{}).m") == '' and ev("entryClean(null,{t1:true}).m") == 'due', 'scelta rovinata scartata, chi aveva già iniziato ritrova le due metà')
    n = ev("document.querySelectorAll('#t-plan .fold:not(#profCard)').length"); pg.click('[data-pl=stressBox]'); chk(n == 7 and ev("[...document.querySelectorAll('#t-plan .fold')].filter(d=>d.open).map(d=>d.id).join()") == 'stressBox' and ev("document.querySelector('#planPick .on').textContent") == 'Crollo', 'Piano: la pillola apre solo il suo riquadro'); chk(all(len(tx(i)) > 8 for i in ('pvAlloc', 'pvEntry', 'pvRules', 'pvSim', 'pvCmp', 'pvStress')) and '−' in tx('pvStress'), 'riquadri chiusi: il dato si legge già'); ev("$('ckBox').open=true;$('ckBox').scrollIntoView()"); pg.click('[data-ck="0"]'); chk('1 di 4' in tx('ckSum') and ev("$('ckBox').open"), 'elenco iniziale: tiene il conto e resta aperto')
    ev("scrollTo(0,0);renderEntry()"); pg.screenshot(path='/tmp/ne3.png', full_page=True)
    # Calcola: uno strumento alla volta
    H1 = "['cvPos','costCard','btpCard'].map(i=>!$(i).hidden)"
    pg.click('button[data-tab=calc]'); chk(ev(H1) == [True, False, False], 'Calcola: si apre sulla posizione'); pg.click('[data-cv=btp]'); chk(ev(H1) == [False, False, True], 'un tocco e sono sui BTP'); pg.click('[data-cv=costi]'); chk(ev(H1) == [False, True, False] and 'Netto, prima del bollo' in ev("document.querySelector('section.tab.on').innerText"), 'un tocco e sono sui costi'); pg.screenshot(path='/tmp/ne5.png')
    ev("goTab('radar');openSheet('NVDA')"); pg.wait_for_timeout(300); pg.click('[data-calc]'); chk(ev(H1) == [True, False, False] and ev("$('cEntry').value") != '', 'dalla scheda di un titolo torna sulla posizione')
    S = ev("['plan','calc','diary'].map(t=>{goTab(t);document.querySelectorAll('details').forEach(d=>d.open=false);return +($('t-'+t).offsetHeight/innerHeight).toFixed(1)})"); chk(max(S) <= 2.5, 'Piano, Calcola e Diario corti: %s schermate' % S)
    ev("goTab('radar');renderRadar()"); chk(ev("$('radarList').children.length") <= 12, 'Radar: 12 titoli, poi «Mostra altri»')
    # tasti rapidi, avvisi a tre livelli, vibrazione, barra
    ev("goTab('plan');planView('allocBox');$('capEdit').open=true;state.plan.capital=1000;syncPlanInputs();renderPlan();window.vb=[];navigator.vibrate=n=>vb.push(n);0"); pg.wait_for_timeout(700)
    pg.click('#capEdit .qk button >> nth=2'); pg.wait_for_timeout(500); chk(ev("state.plan.capital") == 2000 and ev("lsGet('ar_plan',{}).capital") == 2000 and '1.400' in tx('planOut') and ev("vb.length") >= 1, 'tasto rapido: +1.000 €, salvato, con vibrazione')
    pg.click('[data-qk^="pCore|5"]'); pg.wait_for_timeout(100); chk(ev("state.plan.core") == 75 and '105%' in tx('planWarn'), 'tasto +: e avvisa se non fa 100%'); pg.click('[data-qk^="pCore|-5"]'); chk(ev("state.plan.core") == 70, 'tasto −')
    ev("$('pCap').value=0;$('pCap').dispatchEvent(new Event('input'))"); pg.click('#capEdit .qk button >> nth=0'); chk(ev("state.plan.capital") == 0, 'mai sotto zero'); ev("$('pCap').value=1000;$('pCap').dispatchEvent(new Event('input'))")
    ov = ev("""()=>{document.querySelectorAll('details').forEach(d=>d.open=true);const bad=[];for(const t of ['plan','calc','diary']){goTab(t);const V=t==='calc'?['pos','costi','btp']:t==='diary'?['watch','paper','ops','btp','goal']:['x'];for(const v of V){if(t==='calc')calcView(v);if(t==='diary')diaryView(v);document.querySelectorAll('#t-'+t+' .stp,#t-'+t+' .qk').forEach(e=>{if(e.offsetParent&&(e.scrollWidth>e.clientWidth+1||e.getBoundingClientRect().right>e.parentElement.getBoundingClientRect().right+1))bad.push(e.previousElementSibling.id)});if(document.documentElement.scrollWidth>innerWidth)bad.push(t+v)}}document.querySelectorAll('details').forEach(d=>d.open=false);return bad}"""); chk(ov == [], 'nessun tasto esce dal suo spazio %s' % ov)
    ev("state.rules={cap:100,pos:2,risk:1,ven:'mi'};renderRules()"); chk('Costi troppo alti' in tx('rulesOut') and ev("[...document.querySelectorAll('#rulesOut .ins details')].every(d=>!d.open)") and 'Perché?' in tx('rulesOut'), 'avviso: verdetto, numero e spiegazione chiusa')
    ev("openSettings('tocco')"); pg.wait_for_timeout(200); pg.click('[data-tocco]'); pg.wait_for_timeout(200); ev("vb.length=0;closeSheet()"); ev("goTab('calc')"); pg.click('[data-cv=costi]'); chk(ev("vb.length") == 0 and ev("lsGet('ar_tocco',true)") is False, 'vibrazione spenta dalle Impostazioni')
    chk(ev("(()=>{const r=document.querySelector('.tabbar>div').getBoundingClientRect();return r.left>=8&&r.right<=innerWidth-8&&r.bottom<=innerHeight-6&&parseFloat(getComputedStyle(document.body).paddingBottom)>=r.height+20&&[...document.querySelectorAll('.tabbar button')].every(b=>b.offsetHeight>=44)})()"), 'barra staccata dai bordi, tasti alti almeno 44 px, niente resta coperto in fondo')
    # BTP
    ev("goTab('calc');$('btpSave').click()"); chk(ev("btpList().length") == 1 and 'SIMULAZIONE' in tx('btpList') and 'Totale investito' not in tx('btpList') and ev("btpPaper().n") == 0, 'BTP provato: è una simulazione, fuori dai totali')
    pg.click('button[data-tab=diary]'); pg.wait_for_timeout(300); chk(ev("[...document.querySelectorAll('#t-diary .fold')].every(d=>!d.open)") and ev("!$('dv-btp').hidden&&$('dv-watch').hidden"), 'Diario: si apre sul BTP appena salvato, moduli chiusi'); pg.screenshot(path='/tmp/ne4.png')
    pg.click('[data-btp-buy]'); chk('IN CORSO' in tx('btpList') and 'Totale investito' in tx('btpList') and ev("btpPaper().n") == 1 and ev("btpList()[0].sim===undefined"), 'comprato davvero: entra nei totali')
    pg.click('[data-dv=watch]'); pg.click('#dv-watch .fold summary'); pg.fill('#wTk', 'NVDA'); pg.click('#wAdd'); chk(ev("state.watch.some(w=>w.t==='NVDA')"), 'modulo aperto: si aggiunge come prima')
    # un'altra persona
    ev("wipeLocal()"); pg.wait_for_timeout(3500); chk(ev("state.watch.length+btpList().length+state.journal.length+paperList().length") == 0 and ev("costi().ex") and ev("state.plan.capital") == 1000, 'dati cancellati: chi arriva trova tutto vuoto')
    chk(not er, 'nessun errore %s' % er[:3]); b.close()
print('TUTTO OK' if ok else 'ERRORI'); sys.exit(0 if ok else 1)
