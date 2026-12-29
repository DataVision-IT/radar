"""Giro a caso sull'app vera: schermate, titoli, calcoli e grafici scelti a sorte, su un telefono da 360 px.
Cerca errori, valori rotti, cose che escono dallo schermo e grafici che TradingView non riconosce.
SITO = indirizzo da provare (predefinito: quello online). SEME = ripete lo stesso giro. Scrive /tmp/giro.txt. Apre tutti i titoli: circa 10 minuti."""
import json, os, random, re, sys, time
from playwright.sync_api import sync_playwright
SITO = os.getenv('SITO', 'https://datavision-it.github.io/radar/'); SEME = os.getenv('SEME') or time.strftime('%Y%m%d%H'); R = random.Random(SEME); N = int(os.getenv('TITOLI', '30')); G = int(os.getenv('GRAFICI', '8'))
guai = {}; fatti = 0
def guaio(dove, cosa):
    guai.setdefault(cosa, []).append(dove)
    if len(guai[cosa]) <= 2: print('GUAIO', dove, '-', cosa, flush=True)
ROTTO = re.compile(r'\b(NaN|undefined|Infinity)\b|\[object |\$\{|null%')
MALE = re.compile(r'simbolo non valido|simbolo non esiste|invalid symbol|symbol doesn.t exist|only available on tradingview|disponibile solo su tradingview', re.I)
GUARDA = """()=>{const T=document.body.innerText,W=innerWidth,o=[];const box=document.querySelector('#sheet.on>div')||document.querySelector('.tab.on')||document.body;
 for(const e of box.querySelectorAll('*')){const r=e.getBoundingClientRect();if(!r.width||!r.height||r.right<=W+1)continue;let p=e,sc=false;while((p=p.parentElement)&&p!==document.body){const s=getComputedStyle(p);if(/auto|scroll|hidden|clip/.test(s.overflowX)&&p!==box){sc=true;break}}if(!sc){o.push((e.className&&e.className.baseVal===undefined?e.tagName+'.'+e.className:e.tagName)+' '+(e.textContent||'').trim().slice(0,30));if(o.length>2)break}}
 return{t:T,larga:document.documentElement.scrollWidth>W+1,fuori:o,vuota:(box.innerText||'').trim().length<15}}"""
def attesa(ora, leggi, dorme=time.sleep, giri=50):
    """Dopo una modifica il sito nuovo arriva in circa dieci minuti: partire prima vuol dire provare quello vecchio e dare un falso allarme."""
    for _ in range(giri):
        try:
            if str(leggi() or '')[:19] > ora: return True
        except Exception as e: print('sito non letto:', type(e).__name__, flush=True)
        dorme(30)
    return False
def sito_del():
    import urllib.request
    with urllib.request.urlopen(SITO + 'data/market.json?v=%d' % time.time(), timeout=30) as f: return json.load(f).get('updated')
if __name__ == '__main__' and os.getenv('MODIFICA'):
    from datetime import datetime, timezone; ora = datetime.fromisoformat(os.environ['MODIFICA'].replace('Z', '+00:00')).astimezone(timezone.utc).isoformat()[:19]      # in UTC, come la data dell'analisi
    print('sito nuovo online' if attesa(ora, sito_del) else 'il sito nuovo non è ancora arrivato: provo quello che c\'è', flush=True)
if 'aspetta' in sys.argv: sys.exit()
with sync_playwright() as p:
    b = p.chromium.launch(); c = b.new_context(viewport={'width': 360, 'height': 780}, locale='it-IT', timezone_id='Europe/Rome', service_workers='block'); c.add_init_script("window.PROVA_HOST='controllo'"); pg = c.new_page(); qui = ['apertura']
    pg.on('pageerror', lambda e: guaio(qui[0], 'errore: ' + str(e)[:140])); pg.on('dialog', lambda d: d.dismiss())
    def vai(dove, js=None, attesa=350):
        global fatti; qui[0] = dove; fatti += 1
        try:
            if js: pg.evaluate(js)
            pg.wait_for_timeout(attesa); g = pg.evaluate(GUARDA)
        except Exception as e: return guaio(dove, 'non si apre: ' + str(e).split('\n')[0][:120])
        m = ROTTO.search(g['t'])
        if m: i = max(0, m.start() - 40); guaio(dove, 'valore rotto: …%s…' % ' '.join(g['t'][i:m.end() + 20].split()))
        if g['larga']: guaio(dove, 'la pagina si allarga oltre lo schermo')
        for f in g['fuori']: guaio(dove, 'esce dallo schermo: ' + f)
        if g['vuota']: guaio(dove, 'schermata vuota')
    pg.goto(SITO + ('&' if '?' in SITO else '?') + 'nointro'); [None for _ in range(120) if not pg.evaluate("typeof state!=='undefined'&&!!state.items&&state.items.length>20") and not pg.wait_for_timeout(500)]; pg.wait_for_timeout(2500)   # niente wait_for_function: la CSP dell'app vieta eval
    if pg.evaluate("state.data&&state.data.source==='demo'") and 'github.io' in SITO: guaio('apertura', 'dati demo al posto di quelli veri')
    if pg.evaluate("state.items.length") < 100: guaio('apertura', 'nessun titolo caricato: il controllo non sta guardando niente')   # dal 26/12/2026 la porta privata lo fermava, e lui diceva che andava tutto bene
    I = pg.evaluate("state.items.map(i=>({t:i.t,s:i.s,isin:i.isin||''}))"); print('seme', SEME, '-', len(I), 'titoli in elenco')
    # l'app deve dire le stesse cose del programma che prepara i dati (coerenza.py lascia qui i valori rifatti a parte)
    try: CO = json.load(open('/tmp/coerenza.json'))
    except (OSError, ValueError): CO = {}
    if CO.get('sig'):
        A = {t: [s, n] for t, s, n in pg.evaluate("state.items.filter(i=>i.sc).map(i=>[i.t,i.sc.signal,i.sc.total])")}; D = [t for t in A if t in CO['sig'] and A[t] != CO['sig'][t]]
        print('etichette confrontate:', sum(t in A for t in CO['sig']), 'diverse:', len(D))
        if len(D) > 3: guaio('elenco', 'etichetta o punteggio diversi tra app e programma: %d (%s)' % (len(D), ', '.join(D[:4])))
    if CO.get('bt'): pg.evaluate("b=>{state.bt=b;renderBt()}", CO['bt'])   # il test sul passato è nell'archivio privato: senza, quel riquadro non veniva mai guardato
    # gruppi diversi, così capitano anche le borse e i tipi rari
    gr = {}
    for x in I: gr.setdefault(('ETF ' if x['s'] == 'ETF' else '') + (x['t'].rsplit('.', 1)[1] if re.search(r'\.[A-Z]{1,2}$', x['t']) else 'USA' if '-USD' not in x['t'] else 'cripto'), []).append(x)
    for v in gr.values(): R.shuffle(v)
    scelti = []
    while len(scelti) < min(N, len(I)):
        for k in sorted(gr):
            if gr[k] and len(scelti) < N: scelti.append(gr[k].pop())
    print('gruppi:', ', '.join(sorted(gr)))
    pos = [{'id': 'g%d' % i, 't': x['t'], 'price': 10 + i, 'amt': 1000, 'date': '2026-12-%02d' % (1 + i)} for i, x in enumerate(scelti[:6])]
    pg.evaluate("([p,w])=>{state.plan.paper=p;state.watch=w.map(t=>({t,note:'prova',target:1,addedAt:new Date().toISOString()}));renderDiary();renderPaper()}", [pos, [x['t'] for x in scelti[6:12]]])
    T = pg.evaluate("[...document.querySelectorAll('.tab')].map(e=>e.id.slice(2))"); R.shuffle(T)
    for v in ('merc', 'tit', 'oggi'):      # le tre pagine del Radar
        pg.evaluate("goTab('radar')"); vai('Radar, pagina ' + v, "radView('%s')" % v, 400); pg.evaluate("document.querySelectorAll('.tab.on details').forEach(d=>d.open=true)"); vai('Radar, pagina %s, tutto aperto' % v)
    for t in T:
        vai('scheda ' + t, "goTab(%r)" % t, 700); pg.evaluate("document.querySelectorAll('.tab.on details').forEach(d=>d.open=true)"); vai('scheda %s, tutto aperto' % t)
    corti = []; indietro = []
    for x in scelti:
        vai('titolo ' + x['t'], "openSheet(%r)" % x['t'], 260)
        try: u = pg.evaluate("async t=>{const x=state.items.find(i=>i.t===t);for(let k=0;k<25&&!x.c;k++)await new Promise(r=>setTimeout(r,80));return[!!x.c,!!document.querySelector('#shSt .warn-t'),x.n]}", x['t'])
        except Exception: u = [True, False, '']
        if not u[0]: corti.append(x['t'])
        if u[1]: indietro.append(x['t'])
        if u[2].count('(') > u[2].count(')'): guaio('titolo ' + x['t'], 'nome tagliato a metà')
        pg.evaluate("document.querySelectorAll('#sheet details').forEach(d=>d.open=true)"); vai('titolo %s, tutto aperto' % x['t'], attesa=120); pg.evaluate("closeSheet()")
    print('grafico corto:', len(corti), 'prezzo indietro:', len(indietro))
    if len(corti) > max(2, len(scelti) * .02): guaio('schede', 'grafico fermo a 60 giorni su %d titoli (%s)' % (len(corti), ', '.join(corti[:5])))
    if len(indietro) > max(3, len(scelti) * .05): guaio('schede', 'prezzo più vecchio dell\'ultima seduta su %d titoli (%s)' % (len(indietro), ', '.join(indietro[:5])))
    for k in pg.evaluate("Object.keys(SET)"): vai('impostazioni ' + k, "openSettings(%r)" % k, 200)
    vai('impostazioni', "openSettings()"); pg.evaluate("closeSheet()"); pg.evaluate("goTab('calc')")
    for _ in range(12):
        ids = pg.evaluate("[...document.querySelectorAll('.tab.on input[type=number]')].filter(e=>e.offsetParent&&e.id).map(e=>e.id)")
        if not ids: break
        i = R.choice(ids); v = R.choice(['', '0', '-5', '1', '99999999', '0.0001', '12.5'])
        vai('calcolatore %s = "%s"' % (i, v), "(()=>{const e=$(%r);e.value=%r;e.dispatchEvent(new Event('input',{bubbles:true}));e.dispatchEvent(new Event('change',{bubbles:true}))})()" % (i, v), 60)
    # grafici veri: almeno uno per tipo di borsa, poi a caso
    if G and SITO.startswith('https'):
        visti = set(); L = []
        for x in scelti:
            s = pg.evaluate("t=>{const x=state.items.find(i=>i.t===t),l=tvList(x);return l[0]||''}", x['t']); k = (s.split(':')[0] if ':' in s else 'USA', x['s'] == 'ETF')
            if s and k not in visti: visti.add(k); L.insert(0, (x['t'], s))
            elif s: L.append((x['t'], s))
        for t, s in L[:G]:
            q = c.new_page(); fatti += 1
            try:
                q.goto('https://s.tradingview.com/widgetembed/?symbol=%s&interval=D&theme=dark&style=1&locale=it&allow_symbol_change=0' % s.replace(':', '%3A'), timeout=45000); q.wait_for_timeout(7000)
                tx = ' '.join(f.evaluate("document.body?document.body.innerText:''") for f in q.frames); m = MALE.search(tx)
                if m: guaio('grafico di %s (%s)' % (t, s), 'TradingView: ' + m.group(0).lower())
                elif len(tx.strip()) < 20: print('non leggibile', t, s)
                else: print('grafico ok', t, s)
            except Exception as e: print('grafico non raggiunto', t, type(e).__name__)
            q.close()
    b.close()
print('%d schermate provate, %d problemi diversi' % (fatti, len(guai)))
with open('/tmp/giro.txt', 'w') as f:
    if guai: f.write('TradingRadar: controllo a caso\n\n%d schermate provate, qualcosa non va:\n' % fatti + '\n'.join('- %s (%s%s)' % (k, v[0], ' e altre %d' % (len(v) - 1) if len(v) > 1 else '') for k, v in list(guai.items())[:12]) + '\n\nSeme %s' % SEME)
sys.exit(1 if guai else 0)
