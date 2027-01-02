# TradingRadar: guida passo passo

## 0. Prima di iniziare (2 min)

Tempo totale la prima volta: circa 40 minuti. Costo: zero, nessuna carta di credito. Meglio farlo da computer, tenendo il telefono accanto.

### 0.1 Cosa ti serve

- Un indirizzo email che controlli (GitHub e Supabase mandano un codice di conferma)
- Il file **TradingRadar.zip** che ti ho mandato in chat, scaricato sul computer
- Un appunto (Note, un file di testo) dove incollare tre valori che raccoglierai strada facendo: **URL Supabase**, **chiave Supabase**, **codice personale**

### 0.2 Come funziona, in due righe

GitHub ospita l'app e ogni 2 ore, nei giorni di mercato, esegue lo scanner che aggiorna i dati. Supabase è la tua memoria online: watchlist, diario e piano restano al sicuro e li ritrovi su qualsiasi dispositivo. Telegram (facoltativo) ti avvisa sul telefono.

## 1. GitHub: la casa dell'app (10 min)

GitHub è gratuito per progetti pubblici. Qui metti i file e accendi il sito.

### 1.1 Crea l'account (salta se ce l'hai)

Vai su **github.com** › **Sign up**. Inserisci email, password e un nome utente: apparirà nell'indirizzo del tuo sito, quindi scegline uno neutro. Conferma l'email con il codice che ti arriva.

### 1.2 Decomprimi il file

Su Mac fai doppio clic su **TradingRadar.zip**. Su Windows tasto destro › **Estrai tutto**. Ottieni una cartella chiamata **tradingradar**: ti serve il suo **contenuto**, non la cartella stessa.

### 1.3 Crea il repository

In alto a destra clicca **+** › **New repository**.

- **Repository name**: `tradingradar`
- **Public** (serve per avere le pagine gratis. Nel repository finiscono solo prezzi pubblici: note e diario stanno su Supabase)
- Non spuntare "Add a README"

Poi **Create repository**.

### 1.4 Carica i file

Nella pagina vuota che si apre clicca il link **uploading an existing file**. Apri la cartella decompressa, seleziona **tutto il contenuto** (Ctrl+A / Cmd+A) e trascinalo nella finestra del browser. Aspetta che finisca il caricamento, poi in basso clicca **Commit changes**.

Su Mac la cartella `.github` è nascosta: premi **Cmd+Maiusc+.** nel Finder per vederla. Se non la carichi, nessun problema: la creiamo al prossimo passaggio.

### 1.5 Controlla i file dei workflow

Nella scheda **Code** del repository apri `.github` › `workflows`. Se vedi `scan.yml`, `quick.yml` e `backtest.yml` passa oltre. Se la cartella non c'è: **Add file** › **Create new file**, nel campo del nome scrivi esattamente `.github/workflows/scan.yml` (scrivendo le barre GitHub crea le cartelle), incolla questo testo e premi **Commit changes**.

Testo di scan.yml:

```
name: TradingRadar scan e pubblicazione

on:
  schedule:
    - cron: "7 7,9,11,13,15,17,19,21 * * 1-5"   # ogni 2 ore nei giorni feriali (orario UTC, copre Milano e Wall Street)
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: write
  pages: write
  id-token: write

concurrency:
  group: pages
  cancel-in-progress: false

jobs:
  build:
    runs-on: ubuntu-latest
    timeout-minutes: 45
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip
          cache-dependency-path: scanner/requirements.txt
      - run: pip install -r scanner/requirements.txt

      - name: Scarica i dati dell'ultima pubblicazione (servono per le novità e per la cache)
        run: |
          mkdir -p data
          URL="https://${GITHUB_REPOSITORY_OWNER}.github.io/${GITHUB_REPOSITORY#*/}"
          for f in market.json insider.json; do curl -fsSL "$URL/data/$f" -o "data/$f" || rm -f "data/$f"; done

      - name: Scansione
        run: python scanner/scan.py
        env:
          SUPABASE_URL: ${{ secrets.SUPABASE_URL }}
          SUPABASE_KEY: ${{ secrets.SUPABASE_KEY }}
          ROOM_CODE: ${{ secrets.ROOM_CODE }}
          SEC_USER_AGENT: ${{ secrets.SEC_USER_AGENT }}
          TG_TOKEN: ${{ secrets.TG_TOKEN }}
          TG_CHAT: ${{ secrets.TG_CHAT }}

      - name: Tiene vivo il repository (GitHub disattiva le schedule dopo 60 giorni senza attività)
        if: github.event_name == 'schedule'
        run: |
          if [ "$(date -u +%d%H)" = "0107" ]; then
            git config user.name "tradingradar-bot"; git config user.email "bot@users.noreply.github.com"
            git commit --allow-empty -m "keepalive $(date -u +%F)" && git push
          fi

      - name: Prepara il sito
        run: |
          mkdir site
          cp index.html manifest.webmanifest sw.js robots.txt icon.svg icon-180.png icon-192.png icon-512.png icon-maskable-512.png site/
          cp -r data site/data
          python tools/harden.py site/index.html   # CSP con impronte degli script, anti-iframe, niente referrer

      - uses: actions/configure-pages@v5
      - uses: actions/upload-pages-artifact@v4
        with:
          path: site

  deploy:
    needs: build
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.deployment.outputs.page_url }}
    steps:
      - id: deployment
        uses: actions/deploy-pages@v4
```

### 1.6 Solo se mancava la cartella: altri due file

Ripeti lo stesso procedimento (Add file › Create new file) per `.github/workflows/quick.yml` e per `.github/workflows/backtest.yml`, incollando i due testi qui sotto. Servono per il controllo dei prezzi ogni 15 minuti e per il backtest settimanale. Se la cartella `.github` era stata caricata, salta questo passaggio.

Testo di quick.yml:

```
name: TradingRadar controllo rapido

# Ogni 15 minuti nelle ore di mercato (UTC) nei giorni feriali: prezzi di watchlist e posizioni aperte,
# avvisi su Telegram quando si tocca uno stop o un target. GitHub può ritardare l'avvio di qualche minuto.
on:
  schedule:
    - cron: "*/15 7-21 * * 1-5"
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: quick
  cancel-in-progress: false

jobs:
  quick:
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip
          cache-dependency-path: scanner/requirements.txt
      - run: pip install -r scanner/requirements.txt
      - name: Controllo rapido
        env:
          SUPABASE_URL: ${{ secrets.SUPABASE_URL }}
          SUPABASE_KEY: ${{ secrets.SUPABASE_KEY }}
          ROOM_CODE: ${{ secrets.ROOM_CODE }}
          TG_TOKEN: ${{ secrets.TG_TOKEN }}
          TG_CHAT: ${{ secrets.TG_CHAT }}
        run: python scanner/scan.py --quick
```

### 1.7 Testo di backtest.yml

Questo è il secondo dei due file del passaggio precedente (`.github/workflows/backtest.yml`). Salta anche questo se la cartella c'era già.

Testo di backtest.yml:

```
name: TradingRadar backtest

# Una volta a settimana (domenica): rilegge 5 anni di storico, misura quanto hanno funzionato i setup e scrive il risultato su Supabase.
on:
  schedule:
    - cron: "17 5 * * 0"
  workflow_dispatch:

permissions:
  contents: read

concurrency:
  group: backtest
  cancel-in-progress: false

jobs:
  backtest:
    runs-on: ubuntu-latest
    timeout-minutes: 40
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip
          cache-dependency-path: scanner/requirements.txt
      - run: pip install -r scanner/requirements.txt
      - name: Backtest
        env:
          SUPABASE_URL: ${{ secrets.SUPABASE_URL }}
          SUPABASE_KEY: ${{ secrets.SUPABASE_KEY }}
          ROOM_CODE: ${{ secrets.ROOM_CODE }}
        run: python scanner/backtest.py
```

### 1.8 Accendi le pagine web

Nel repository clicca **Settings** (scheda in alto) › nel menu a sinistra **Pages** › sotto **Build and deployment**, alla voce **Source** scegli **GitHub Actions**. Non c'è altro da premere: si salva da solo.

## 2. Supabase: la memoria condivisa (10 min)

Supabase è un database gratuito (500 MB, più che sufficienti). Qui stanno watchlist, diario e piano, visibili solo a te.

### 2.1 Crea l'account

Vai su **supabase.com** › **Start your project** › **Continue with GitHub** e autorizza.

### 2.2 Crea il progetto

**New project**. Compila:

- **Name**: `tradingradar`
- **Database password**: premi **Generate a password** e salvala nell'appunto (non ti servirà nell'app, ma non si può rivedere)
- **Region**: West EU (Ireland) o Central EU (Frankfurt)
- Piano: Free

Clicca **Create new project** e aspetta 1-2 minuti, finché compare la dashboard.

### 2.3 Crea la tabella

Menu a sinistra **SQL Editor** › **New query**. Incolla il testo qui sotto e premi **Run** (o Ctrl+Invio). Deve comparire **Success. No rows returned**. Se Supabase chiede una conferma perché la query contiene "drop policy", scegli **Run this query**: è normale.

Testo SQL:

```
-- TradingRadar: tabella personale. Da incollare in Supabase > SQL Editor > Run (si può rilanciare senza danni).
create table if not exists public.ar_docs (
  room text not null,
  col  text not null,
  id   text not null,
  data jsonb not null,
  updated_at timestamptz not null default now(),
  primary key (room, col, id)
);

-- Limiti di forma: anche con il codice giusto si possono scrivere solo le raccolte previste, di dimensione ragionevole.
alter table public.ar_docs drop constraint if exists ar_docs_shape;
alter table public.ar_docs add constraint ar_docs_shape check (
  col in ('journal','watch','settings','quotes','alerts','backtest','extras')
  and length(room) between 20 and 200
  and length(id) between 1 and 80
  and octet_length(data::text) <= 1500000
) not valid;

alter table public.ar_docs enable row level security;

-- Il "codice personale" (room) viaggia nell'intestazione x-room: chi non lo conosce non legge e non scrive nulla.
drop policy if exists "room access" on public.ar_docs;
create policy "room access" on public.ar_docs
  for all to anon
  using      (length(room) >= 20 and room = coalesce((current_setting('request.headers', true)::json)->>'x-room', ''))
  with check (length(room) >= 20 and room = coalesce((current_setting('request.headers', true)::json)->>'x-room', ''));

-- Permessi minimi: solo il ruolo anon (la chiave pubblica dell'app) e solo sulle operazioni che servono.
revoke all on public.ar_docs from anon, authenticated, public;
grant select, insert, update, delete on public.ar_docs to anon;
```

### 2.4 Copia indirizzo e chiave

Clicca l'ingranaggio **Project Settings** (in basso a sinistra) › **API Keys** (nelle versioni più vecchie solo **API**). Copia nell'appunto:

- **Project URL**: tipo `https://abcdefgh.supabase.co` (nelle versioni nuove sta anche in **Data API**)
- la chiave **anon public** (scheda "Legacy API keys") oppure la **Publishable key**, che inizia con `sb_publishable_`

**Non copiare mai** la chiave **service_role** o **secret**: è quella segreta e non va incollata da nessuna parte.

I nomi dei menu cambiano ogni tanto: se non trovi una voce, cerca quella più simile o scrivimi cosa vedi.

## 3. Segreti su GitHub (6 min)

I segreti sono valori che lo scanner può leggere ma che nessuno vede nel repository. Servono per leggere la tua watchlist e per parlare con la SEC.

### 3.1 Genera il codice personale

È la password dei tuoi dati: chi ce l'ha può leggerli e scriverli, quindi non condividerlo. Premi il pulsante, copialo e **salvalo nell'appunto**. Lo userai due volte: qui sotto e nell'app.

Il codice personale è una stringa casuale di almeno 20 caratteri (lettere minuscole e numeri). Puoi generarlo nella pagina interattiva della guida.

### 3.2 Apri la pagina dei segreti

Nel repository: **Settings** › menu a sinistra **Secrets and variables** › **Actions** › **New repository secret**.

### 3.3 Crea questi segreti, uno alla volta

Per ognuno: scrivi il **Name** esattamente come sotto (maiuscole e trattini bassi), incolla il valore in **Secret** e premi **Add secret**.

| Name | Secret (valore) |
|---|---|
| SUPABASE_URL | il Project URL del passo 2.4 |
| SUPABASE_KEY | la chiave anon public / publishable del passo 2.4 |
| ROOM_CODE | il codice personale appena generato |
| SEC_USER_AGENT | TradingRadar Nome Cognome tua@email.it (con i tuoi dati veri) |
La SEC, l'autorità americana che pubblica gli acquisti degli insider, per regola vuole sapere chi scarica i dati: per questo serve nome ed email. Senza questo segreto il resto funziona, ma non vedrai il segnale "Insider".

## 4. Prima accensione (15-25 min (di attesa))

Ora avvii lo scanner a mano per la prima volta. Dopo, va da solo.

### 4.1 Avvia lo scanner

Scheda **Actions** del repository. Se compare un avviso giallo, clicca **I understand my workflows, go ahead and enable them**. A sinistra scegli **TradingRadar scan e pubblicazione** › a destra **Run workflow** › il pulsante verde **Run workflow**.

### 4.2 Aspetta

La prima volta ci vogliono 10-25 minuti (scarica circa mille titoli). Pallino giallo = in corso, spunta verde = fatto, X rossa = errore. Il lavoro è in due blocchi, **build** e **deploy**: devono diventare verdi entrambi. Puoi chiudere la pagina e tornare dopo.

Se vedi la X rossa: clicca sulla riga › **build** › apri il passaggio con la X › copia le ultime righe di testo e incollale a me in chat. Se l'errore è un blocco temporaneo di Yahoo, di solito basta rilanciare dopo un'ora.

### 4.3 Avvia anche il backtest (una volta)

Sempre in **Actions**, a sinistra scegli **TradingRadar backtest** › **Run workflow**. Dura 10-20 minuti e riempie nell'app la scheda **Quanto hanno funzionato i segnali**. Poi si aggiorna da solo ogni domenica. Il **controllo rapido** (prezzi di watchlist e posizioni ogni 15 minuti, con avvisi su stop e target) parte da solo nei giorni di mercato: se vuoi provarlo subito, lancialo a mano allo stesso modo.

Il controllo rapido e il backtest usano Supabase: funzionano solo dopo aver creato i segreti della fase 3.

### 4.4 Apri il tuo sito

Torna in **Settings** › **Pages**: in alto c'è la scritta **Your site is live at** seguita dall'indirizzo, tipo `https://tuonome.github.io/tradingradar/`. Aprilo: in alto a destra deve esserci **Live** in verde al posto di "Dati demo". Salva l'indirizzo nell'appunto.

## 5. Telefono e computer (8 min)

Qui installi l'app sul telefono e, se vuoi, la colleghi al tuo computer.

### 5.1 Installa l'app sul telefono

**iPhone**: apri l'indirizzo in Safari › pulsante Condividi › **Aggiungi alla schermata Home**.
**Android**: apri l'indirizzo in Chrome › menu ⋮ › **Installa app** (o **Aggiungi a schermata Home**).

### 5.2 Collega la sincronizzazione

Apri TradingRadar › ingranaggio in alto a destra. Incolla i tre valori dell'appunto: **URL Supabase**, **chiave**, **codice personale** (lo stesso di prima, non generarne un altro). Premi **Collega**. Deve comparire **Collegato e sincronizzato**.

### 5.3 Altri dispositivi (facoltativo)

Per avere lo stesso diario anche sul computer o su un secondo telefono: nelle impostazioni premi **Copia link per un altro dispositivo**, aprilo lì, controlla che l'indirizzo del progetto sia il tuo e premi **Collega**. Il link contiene chiave e codice: non condividerlo e non pubblicarlo.

### 5.4 Prova che funzioni

Nel Diario aggiungi un titolo alla watchlist: lo stato in alto deve dire **Sincronizzato**. Se hai collegato un secondo dispositivo, dopo pochi secondi la voce compare anche lì. Se non succede, vai alla sezione "Se qualcosa non va".

## 6. Telegram (facoltativo) (10 min)

Avvisi sul telefono: nuovo setup d'ingresso, leader precoce, acquisti degli insider, prezzo target raggiunto, ETF in calo del 5%. Un solo messaggio riassuntivo per scansione, solo se c'è una novità. Il primo giro non invia nulla perché non ha un "prima" da confrontare.

### 6.1 Crea il bot

In Telegram cerca **@BotFather** (quello con la spunta blu) › scrivi `/newbot` › dai un nome (es. TradingRadar) › scegli uno username che finisca con `bot`. BotFather risponde con un **token**, una stringa lunga con i due punti: copialo nell'appunto.

### 6.2 Scrivi al bot

Cerca il bot per username, aprilo, premi **Avvia** (Start) e scrivi un messaggio qualsiasi. Senza questo passaggio il bot non può scriverti.

### 6.3 Trova il tuo id

Nel browser apri l'indirizzo seguente, sostituendo `IL_TUO_TOKEN` con il token (resta la parola `bot` davanti):

`https://api.telegram.org/botIL_TUO_TOKEN/getUpdates`

Cerca `"chat":{"id":123456789`: quel numero (nelle chat private è positivo) è il tuo id. Se vedi `{"result":[]}` scrivi un altro messaggio al bot e ricarica.

### 6.4 Aggiungi i due segreti

Come al passo 3: crea `TG_TOKEN` (il token) e `TG_CHAT` (il tuo id).

## 7. Come si usa ogni giorno (3 minuti)

Una routine semplice, che tiene insieme tutto.

### 7.1 La routine

- **Com'è la borsa** in cima al Radar. Se è **Ribassista**: le regole del piano dicono di evitare nuovi ingressi. Se è **Cauto**: valuta di dimezzare il rischio per trade.
- Nel **Diario** i prezzi di watchlist e posizioni si aggiornano ogni 15 minuti circa (c'è scritto quanti minuti fa). Se uno stop o un target viene toccato arriva l'avviso su Telegram e compare il segno rosso o verde sulla posizione.
- Tocca **Precoci**: sono titoli con forza relativa alta e almeno uno tra base stretta, RS sui massimi o acquisti degli insider. Mettili in watchlist: sono quelli da seguire prima che partano.
- Tocca **Segnali** e cerca **DA VALUTARE**. Apri la scheda, guarda se compare **Conti tra X giorni** (meglio aspettare dopo il bilancio), leggi le notizie su un sito serio e poi **Calcola la posizione**.
- Prima di dare l'ordine al broker, nel **Diario** scrivi tesi e stop-loss e premi **Registra operazione**: niente stop scritto, niente ingresso. Dopo una perdita chiusa l'app ti ricorda di aspettare 24 ore.

### 7.1 bis Oggi, riepilogo delle 8 e prova di stress

- **Oggi**: la scheda in cima al Radar mette insieme quello che chiede attenzione: eventi dei prossimi 3 giorni, le tue posizioni aperte (stop o target raggiunti, segnali di uscita), i livelli della watchlist scattati o vicini (entro il 3%) e gli ultimi segnali ENTRA. Tocca una riga per aprire la scheda del titolo. Se non c'è nulla, lo dice.
- **Riepilogo delle 8 su Telegram**: nei giorni feriali, alle 8:00 ora di Roma, arriva un messaggio con le stesse cose. Il workflow «TradingRadar riepilogo del mattino» parte alle 6 e alle 7 UTC per seguire l'ora legale e invia una sola volta al giorno. Per provarlo subito: Actions, riepilogo del mattino, Run workflow, spunta «Invia subito».
- **Prova di stress** (scheda Piano): scrivi quanto hai in azioni/ETF, fondo bilanciato, BTP, monetario e singole azioni. L'app stima la perdita con azioni −10/−20/−30%, tassi +1 punto e i due insieme (come nel 2022), e il guadagno necessario per rientrare. Le ipotesi (calo delle singole azioni ×1,5, durata dei BTP e dell'area obbligazionaria del 60/40) si cambiano sotto «Ipotesi usate». Sono stime semplificate, non previsioni. I numeri restano sul tuo dispositivo.

### 7.2 Il diario che impara

Ogni operazione registra il setup e il regime di mercato del giorno. Quando ne hai chiuse alcune, nel Diario compare la scheda **Cosa insegnano i tuoi trade**: R medio e percentuale di vinti per setup e per mercato, uscite sotto lo stop e confronto tra le operazioni aperte subito dopo una perdita e le altre. Con meno di 30 operazioni sono indizi, non conclusioni.

### 7.3 Cosa significano i segnali precoci

- **Più forte di N su 100** (forza relativa, RS): da 1 a 99, quanto il titolo ha fatto meglio degli altri negli ultimi 3-12 mesi. Sopra 85 sono i leader.
- **Prezzo in fascia stretta** (base stretta): ultimi 20 giorni in un range di al massimo l'8%, vicino ai massimi, in trend rialzista. Spesso precede uno strappo.
- **Forza ai massimi** (RS sui massimi): rispetto all'indice il titolo è già ai massimi, anche se il prezzo non lo è ancora. La forza si vede prima del prezzo.
- **Oscilla sempre meno** (VCP): tre tratti da 20 giorni con oscillazioni sempre più strette e volumi in calo, vicino ai massimi: i venditori si esauriscono.
- **Settore forte**: il titolo appartiene a uno dei tre settori più forti del momento (la riga dei settori è sopra la lista).
- **Dirigenti hanno comprato** (insider): dirigenti e amministratori hanno comprato azioni proprie sul mercato (dati SEC). Pesano di più se sono più persone o se c'è il CEO o il CFO.

Nessuno di questi è una garanzia: sono motivi per guardare un titolo per primo, non per comprarlo ad occhi chiusi.

## 8. Dal segnale all'ordine, ISIN e simulazioni

Come passi da un titolo del Radar a un ordine nell'app della tua banca, e cosa puoi simulare prima.

### 8.1 Dal segnale all'ordine (e perché il conto non è collegato)

- Radar › tocca il titolo › **Calcola la posizione**: ti dà quantità, rischio reale e R:R.
- Tocca **Copia scheda ordine**: ticker, ISIN, quantità, prezzo limite, stop e target.
- Apri l'app della banca, cerca il titolo per **ISIN** (o ticker) e controlla che il nome coincida.
- Inserisci tu un **ordine limite** e, se la banca lo permette, lo stop.
- Torna nel Diario e registra l'operazione con tesi e stop.

**Perché non c'è il collegamento diretto al conto.** Le interfacce aperte delle banche europee (PSD2) servono a leggere i conti e a ordinare bonifici, non a inviare ordini di borsa: per Intesa Sanpaolo ho trovato quelle per i bonifici, nessuna per gli ordini di borsa. Esistono broker con interfacce per gli ordini, ma servirebbe tenere nell'app una chiave che può muovere soldi: un rischio che non vale la comodità, e che andrebbe contro la protezione di tutto il resto. Con Satispay o con la tua banca l'ordine resta un gesto tuo.

### 8.2 ISIN e KID

- **ISIN**: è l'identificativo internazionale del titolo e lo stesso che vedi nella tua app. Per gli ETF principali (SWDA, CSSPX, EIMI, XEON, VWCE) è già inserito e controllato; per le azioni lo aggiunge lo scanner quando Yahoo lo fornisce, altrimenti nella scheda trovi l'avviso di cercarlo tu.
- **KID**: il documento sintetico di costi, rischio e orizzonte, obbligatorio per ETF e fondi, **non per le azioni**. Dalla scheda di un ETF il link porta a justETF, dove trovi anche il KID.
- **ETF americani (SPY, QQQ e simili)**: senza KID i broker europei non li fanno comprare ai privati. Nel Radar servono come riferimento; per investire usa l'equivalente UCITS.

### 8.3 Il simulatore del Satellite

Nel Piano trovi **Simulazione del Satellite**. Rimescola migliaia di volte i risultati dei segnali (dal backtest settimanale, oppure uno scenario che scrivi tu) per mostrare un media, uno brutto, uno buono, il calo massimo e le serie di perdite. Cambia i **costi a operazione**: con importi piccoli le commissioni possono bastare da sole a rendere il piano in perdita. Non è una previsione: il backtest non include fallimenti, costi reali e tasse.

### 8.4 Quanti titoli guarda lo scanner

- Indici principali (S&P 500, 400 e 600, Nasdaq-100), indici europei (FTSE MIB, DAX, MDAX, CAC 40, AEX, SMI, IBEX 35, OMX Copenhagen 25) e **tutte le azioni quotate negli USA**, escluse quelle con prezzo sotto 2 o con meno di 2 milioni di scambi al giorno.
- Le quotate da meno di 210 giorni di borsa non hanno abbastanza storia e vengono saltate. Le liste europee da Wikipedia sono "al meglio": se una pagina cambia forma, quell'indice viene saltato e lo vedi nel log.
- La scansione ora può durare 15-25 minuti. Se vuoi tornare alla versione leggera, nel file `scan.yml`, sotto `env:` del passaggio Scansione, aggiungi `TR_WIDE: "0"`.

## 9. Sicurezza e note legali (10 min)

Fatto una volta sola. Sono le difese che l'app non può mettere al posto tuo.

### 9.1 Proteggi i tre account

- **GitHub**: Settings › Password and authentication › attiva la verifica in due passaggi, meglio con una **passkey**. Salva i codici di recupero.
- **Supabase**: account (in alto a destra) › Preferences/Security › attiva la verifica in due passaggi.
- **La tua email**: attiva lì la verifica in due passaggi, perché chi la controlla può reimpostare gli altri accessi.

È la difesa più efficace: la maggior parte dei furti di account passa da password riusate.

### 9.2 Chiudi le porte in Supabase

- Authentication › Sign In / Providers › spegni **Allow new users to sign up**: nessuno deve poter creare utenti sul tuo progetto.
- Usa solo la chiave **anon** (o "publishable"). La chiave **service_role** (o "secret") non va mai incollata da nessuna parte, nemmeno qui.
- Il testo SQL che hai eseguito già limita le raccolte ammesse, la dimensione dei dati e i permessi.

### 9.3 Chiudi le porte in GitHub

- Settings › Actions › General: lascia **Fork pull request workflows** con l'approvazione richiesta e non aggiungere collaboratori.
- I segreti (`ROOM_CODE`, token) sono solo in Settings › Secrets: non scriverli mai in file, issue o commenti.
- Il repository è pubblico: vedono codice e log, ma non la tua watchlist né le tue operazioni.

### 9.4 Proteggi il telefono e il PC

- Tieni attivo il blocco schermo del dispositivo.
- In TradingRadar › Impostazioni › **Sicurezza di questo dispositivo** attiva il PIN (da 4 a 12 cifre) e scegli dopo quanto tempo richiederlo. Il PIN nasconde l'app; non cifra i dati, quindi non sostituisce il blocco schermo.
- Il **link di collegamento** per un altro tuo dispositivo contiene chiave e codice personale: aprilo solo sul tuo dispositivo e non incollarlo in chat o email.

### 9.5 Se qualcosa trapela

| Cosa | Cosa fare |
|---|---|
| Codice personale visto da altri | Genera un nuovo codice, cambia il segreto ROOM_CODE e riscollega i dispositivi. Per portare i dati: SQL Editor › update ar_docs set room='NUOVO' where room='VECCHIO'; |
| Token Telegram | BotFather › /revoke, poi aggiorna TG_TOKEN. |
| Chiave Supabase | Settings › API Keys: rigenera e aggiorna app e segreti. |
| Telefono perso | Blocca il dispositivo e cambia il codice personale come sopra. |
Tutti i dettagli e i limiti onesti sono nel file `SECURITY.md`.

### 9.6 Note legali e fiscali, in breve

- **Non è consulenza finanziaria.** TradingRadar è uno strumento personale di studio: l'app lo ricorda con un avviso al primo avvio. Se mai ne darai l'accesso ad altri, i segnali presentati come raccomandazioni di investimento possono rientrare in attività regolate (consulenza in materia di investimenti): in quel caso serve un parere professionale prima.
- **Dati e licenze.** I prezzi di Yahoo Finance via yfinance sono per uso personale e di ricerca: non rivendere i dati e non condividere l'indirizzo del sito. Lo scanner dichiara il tuo contatto alla SEC (`SEC_USER_AGENT`), come richiede.
- **Tasse.** Con il regime amministrato (la tua banca) l'intermediario calcola e versa l'imposta; con il regime dichiarativo (ad esempio Satispay) la dichiarazione è tua. Plusvalenze e minusvalenze di ETF e azioni si compensano con regole particolari: chiedi a un commercialista o a un CAF.
- **Dati personali.** Per uso solo tuo il GDPR non si applica; se un domani l'app tratta dati di altre persone, serviranno informativa e basi giuridiche.
- **Segni di rischio.** Investi solo ciò che puoi permetterti di perdere e controlla costi e tasse reali sul tuo broker prima di operare.

## 10. Se qualcosa non va

I problemi più probabili, in ordine.

### 10.1 Tabella dei problemi

| Cosa vedi | Cosa fare |
|---|---|
| Ancora "Dati demo" | La scansione non è finita o è fallita: guarda la scheda Actions. Controlla anche che in Settings › Pages la Source sia "GitHub Actions" e di aprire l'indirizzo completo, con /tradingradar/ alla fine. |
| Pagina 404 su github.io | Pages non è attivo: rifai il passo 1.8 e rilancia lo scanner. |
| X rossa in Actions | Apri la riga › build › il passaggio con la X e mandami le ultime righe. Se è Yahoo che limita le richieste, rilancia dopo un'ora. |
| "Cloud non raggiungibile" nell'app | URL o chiave sbagliati, oppure il testo SQL non è stato eseguito (rifai 2.3). Se il progetto Supabase è in pausa (dopo 7 giorni di inattività) apri la dashboard e premi Resume project. |
| Nessun segnale "Insider" | Manca SEC_USER_AGENT oppure è presto: servono 2-4 scansioni per scaricare gli ultimi giorni. |
| Telegram non scrive | Devi aver premuto Avvia nella chat con il bot, TG_CHAT deve essere il tuo id numerico e il primo giro non invia nulla. |
| Dopo due mesi non si aggiorna più | GitHub spegne le attività programmate dopo 60 giorni senza attività nel repository. Il workflow principale fa da solo un piccolo commit al mese per evitarlo (vale anche per gli altri due); se capita lo stesso: Actions › il workflow › Enable workflow. |

## 11. Fonti e repository

Cosa c'è dietro e dove allargare ancora, sempre su piani gratuiti.

### 11.1 Già in uso

- **Yahoo Finance** tramite **yfinance** (github.com/ranaroussi/yfinance): prezzi, bilanci, date dei conti. Gratuito ma non ufficiale, quindi con ritardi e qualche buco.
- **SEC EDGAR** (sec.gov): acquisti degli insider dai Form 4. Ufficiale, gratuito, massimo 10 richieste al secondo e nome ed email obbligatori.
- **datasets/s-and-p-500-companies** (GitHub) e Wikipedia per le liste S&P 500, S&P 400 e Nasdaq-100.
- **GitHub Pages + Actions** per ospitare e far girare tutto, **Supabase** per la memoria condivisa (piano gratuito: 500 MB, pausa dopo 7 giorni senza attività).

### 11.2 Da aggiungere dopo, se vuoi allargare

- **edgartools** (github.com/dgunning/edgartools): bilanci strutturati e dichiarazioni dei grandi fondi (13F) dalla SEC.
- **Finnhub** (finnhub.io): piano gratuito con circa 60 chiamate al minuto, calendario dei conti e notizie.
- **FinanceToolkit** (github.com/JerBouma/FinanceToolkit) e **OpenBB** (github.com/OpenBB-finance/OpenBB): molti indici di bilancio e fonti dati in un solo pacchetto.
- **ClinicalTrials.gov** (API ufficiale gratuita): fasi e date degli studi clinici, utile per i catalizzatori nel biotech.
- Altre API a limite basso: Alpha Vantage (circa 25 richieste al giorno), Financial Modeling Prep (circa 250 al giorno), Twelve Data (circa 800 al giorno, dati ritardati). I limiti dei piani gratuiti cambiano spesso: controlla prima di dipenderne.

### 11.3 Una nota onesta

Più segnali non significano più certezze. Il radar riduce il rumore e ti porta prima sui titoli giusti, ma non prevede il futuro e non è una consulenza finanziaria personalizzata. Il capitale che decidi di rischiare è tuo: lo stop-loss serve proprio a questo.

### 7.1 ter Regole del mio trading
Nel Piano c'è la scheda **Regole del mio trading**: capitale per il trading, numero massimo di posizioni, rischio per operazione (% del capitale) e dove operi (Milano, borse europee, Stati Uniti). L'app calcola quanto vale ogni posizione, la perdita massima a operazione, il costo di andata e ritorno e quanto può essere stretto lo stop. Se con quel capitale i costi superano l'1% te lo dice. Nel Diario, prima di registrare un'operazione, controlla le regole: se superi il numero di posizioni, il rischio o la dimensione, ti avvisa e devi premere di nuovo per procedere. I costi sono stime con le tariffe lette: verificali sulla schermata d'ordine. Sono regole di gestione del rischio, non consigli su cosa comprare.

### 7.1 quater Prima pagina e tasto indietro
In cima al Radar c'è **In evidenza**: i titoli con segnale d'ingresso, in schede da scorrere di lato, ognuna con prezzo, variazione e grafico degli ultimi 60 giorni. Toccando una scheda si apre il dettaglio completo. Se il mercato è ribassista, lo dice sopra le schede. Il panorama per classe di attivo è ora ripiegato: toccalo per aprirlo. Il tasto indietro del telefono chiude prima la scheda aperta, poi riporta al Radar; solo dalla prima pagina compare la domanda "Uscire da TradingRadar?" con Resta ed Esci. Su alcuni telefoni, dopo Esci, può servire premere indietro un'altra volta.

### 7.1 quinquies ETF: costi, tasse, confronto ed esportazione
Gli ETF UCITS ora mostrano il **costo annuo (TER)** e se **accumulano o distribuiscono** i proventi, nelle etichette della lista e in una scheda "Costi e tasse" con l'effetto sui tuoi soldi. I dati sono letti su justETF (ottobre 2026): vale sempre il KID del fondo. Nel Piano trovi **Confronta due ETF**: scegli due fondi e un importo e vedi costi, rendimenti passati, distanza dal massimo e un grafico a base 100. In Impostazioni, **I tuoi dati** scarica piano, regole, diario e watchlist (JSON) oppure il diario (CSV per Excel); non includono la chiave del cloud né il PIN. Nuovi ETF a Milano, verificati con ISIN: iShares Nasdaq-100 (CSNDX), iShares Core EUR Corporate Bond (IEAC), iShares Euro Govt Bond 1-3 anni (IBGS), Amundi BTP 10 anni (BTP10), Amundi Italy MIB ESG (FMI), Amundi Smart Overnight (SMART).

### 7.1 sexies Portafoglio di prova più chiaro
Sopra i fondi trovi il riepilogo in parole semplici: quanto ha reso, da quanti giorni (con l'avviso che pochi giorni non dicono nulla), **quanta parte è in azioni** e quanto perderesti se le azioni calassero del 20% (stima semplice), e le **commissioni stimate**, non incluse nei risultati. Ogni fondo ha la sua quota di azioni e il confronto con un **mix di riferimento**: la stessa quota di azioni in un ETF mondiale (SWDA) e il resto in monetario (XEON). Nella scheda è la frase «Negli stessi giorni un mix semplice…», con quanto avrebbe reso negli stessi giorni (dal 2/1/2027; prima mostrava solo la differenza, poco chiara). Così XEON non viene più confrontato con l'S&P 500, e un 60/40 con un mix 60/40 invece che con le sole azioni americane.

### 7.1 septies Cercare qualsiasi titolo
L'elenco del Radar mostra i migliori titoli per punteggio, ma la ricerca guarda anche **tutti i titoli analizzati** (circa 3.300). Se scrivi un nome che non è fra i migliori, per esempio Nvidia o Amazon in un mercato debole, sotto compare "Altri titoli analizzati" con prezzo e variazione. Toccando **Segui** il titolo va in watchlist e dopo la prossima scansione (entro un paio d'ore) ha punteggio e grafico completo. I grandi nomi più cercati (Nvidia, Microsoft, Amazon, Apple, Alphabet, Meta, Tesla e altri) restano sempre nei dati.

### 7.1 octies Scheda del titolo: grafico interattivo e verdetto
Aprendo un titolo vedi subito il **grafico interattivo**: trascina il dito per leggere data e prezzo (il prezzo grande in alto si aggiorna), scegli il periodo (1S, 1M, 3M, 6M, 1A, Tutto), attiva Medie e Volumi, oppure tocca l'icona a quattro angoli per lo schermo intero (il tasto indietro lo chiude). Sotto c'è il **verdetto**: se il setup è valido, a che prezzo entri, dove metti lo stop, qual è l'obiettivo e **quando vendere** (stop, obiettivo, trend rotto, conti in arrivo). I dettagli tecnici (score, indicatori, qualità dei dati) sono ripiegati in "Dettagli tecnici e dati". Per gli ETF restano visibili ISIN, costi e tasse e il simulatore di versamenti.

### 7.1 nonies Candele: schermata, statistiche e allenamento

La scheda **Candele** (accanto a Radar) mostra le candele giornaliere chiuse e le figure riconosciute sull'ultima candela: martello, stella cadente, doji, inglobante rialzista e ribassista, candela di forza.

- **Oggi:** elenco dei titoli con una figura, con un mini grafico. Toccando una riga si apre il grafico a candele (trascina il dito per leggere apertura, massimo, minimo, chiusura e forma di ogni seduta), la spiegazione della figura e il contesto. Il contesto va da 0 a 3 punti: movimento precedente opposto, vicino ai minimi o ai massimi di 20 sedute, volume sopra la media. Si può cercare un titolo anche senza figura.
- **Guida:** come si legge una candela e cosa suggerisce, e cosa non dice, ogni figura.
- **Allenati:** casi veri del passato fermati prima della mossa; scegli sale, laterale o scende nelle 5 sedute successive e vedi com'è andata. Il punteggio resta sul telefono (`ar_qz`).
- **Statistiche:** per ogni figura, quante volte il prezzo era più alto dopo 5 sedute, confrontato con una seduta qualunque e con il margine di errore. Dice onestamente quando la differenza è dentro il caso.

Dati: lo scanner scrive `data/candles.json` a ogni scansione (figure di oggi, ultime 60 candele per i titoli utili, statistiche, 40 casi per l'allenamento). Nulla dipende dalla watchlist privata. Le regole di riconoscimento sono in `scanner/candele.py` e nella funzione `candPat` di `index.html`: `tests/prova_candele.py` controlla che diano lo stesso risultato.

Limiti: dati giornalieri, non in tempo reale; le statistiche coprono circa un anno; non è un segnale di acquisto o vendita.


### 7.1 decies Informazioni legali (dal 27/12/2026: vedi "Privacy e condizioni" in fondo)
In Impostazioni, sezione "Informazioni legali": cos'è e cosa non è l'app, rischi, interessi e conflitti, fonti dei dati, privacy, costi e tasse, cosa fare se qualcosa non va. Testo in `LEGAL` dentro `index.html`, versione in `LEGAL_VER`: va aggiornato se cambia una fonte, un accordo o il modo in cui l'app tratta i dati. Test: `tests/prova_legale.py`. Valido per l'uso personale: per altri utenti servono termini d'uso, privacy e reclami rivisti da un legale.


### 7.1 undecies Controllo incrociato dei prezzi (Twelve Data)
Facoltativo. Se nei segreti di GitHub c'è `TWELVEDATA_API_KEY` (piano gratuito, uso personale), a ogni scansione `scanner/verifica.py` confronta l'ultima chiusura completa di Yahoo con quella di Twelve Data per al massimo 24 titoli americani: prima le tue posizioni e la tua watchlist, poi i titoli fissati e i 20 migliori per punteggio. Scarto fino allo 0,5% = conferma; fino al 2% = piccolo scarto (può essere un dividendo staccato dopo quella seduta); oltre = avviso nella scheda del titolo. Non include Milano, Europa, ETF UCITS, indici, cambi e cripto: il piano gratuito copre solo gli USA. Limiti rispettati: 8 crediti al minuto (pausa tra gruppi da 8) e 800 al giorno (i titoli già controllati per la stessa seduta non vengono richiesti di nuovo). Senza chiave non succede nulla. La chiave la inserisci tu in GitHub, Settings, Secrets and variables, Actions: mai in chat e mai nell'app. Pubblico: il risultato compare solo sui titoli scelti con criteri pubblici; per quelli della tua watchlist resta nella tua copia privata. Test: `tests/prova_verifica.py`, `tests/prova_verifica_app.py`.

### 7.1 duodecies Aggiornamenti dell'app
Il service worker chiede sempre al server se i file sono cambiati (`cache: "no-cache"`: la cache del browser di GitHub Pages dura 10 minuti e serviva una versione vecchia). Se mentre l'app è aperta arriva una versione nuova, compare "Aggiornamento disponibile · Ricarica". Nelle schede BTP c'è il link alla scheda su Borsa Italiana e il bottone per copiare l'ISIN.

### 7.1 terdecies Bilanci ufficiali dalla SEC
Per i titoli americani i fondamentali (crescita dei ricavi, margine lordo, cassa contro debito) arrivano ora dai bilanci depositati alla SEC (`data.sec.gov`, gratuito, senza chiave), tramite `scanner/secfund.py`. Serve `SEC_USER_AGENT` (nome e email), lo stesso già usato per gli insider. Se manca, o se il titolo non è nella SEC, o se un dato non torna, si usa Yahoo come prima. Nell'app, sotto "Qualità del dato", si legge quando i bilanci vengono dalla SEC. Differenze rispetto a Yahoo: la crescita è sull'ultimo trimestre, oppure anno su anno se l'ultimo documento è il bilancio annuale; il debito non include i leasing operativi, quindi i casi al limite possono dare "cassa maggiore del debito" diverso. Rispetta il limite SEC (circa 6 richieste al secondo), si ferma dopo 15 minuti o se la SEC risponde 403 o 429, e rinnova i dati ogni 3 giorni. Test: `tests/prova_sec.py`.

### 7.1 quaterdecies - Costi del piano di accumulo a confronto
Il simulatore "Rate o tutto subito?" ha un menu "Costi di ogni ordine": stima Intesa, PAC gratis con ordine unico a 1 EUR, Fineco 2,95 EUR a rata, nessun costo, o un importo scelto da te. Le tariffe sono lette sui siti dei broker e su justETF a dicembre 2026 e vanno ricontrollate (costante FEE_SETS in index.html). Gli ISIN delle azioni USA arrivano da Wikidata (scanner/isinwd.py).

### 7.1 quindecies - Grafico dal vivo
Toccando una posizione del portafoglio di prova (o il pulsante nella scheda di un titolo) si apre il grafico di TradingView in un riquadro. Il riquadro si carica solo al tocco; la CSP ammette solo https://s.tradingview.com come frame-src. I prezzi di molte borse sono ritardati, quindi non è un flusso garantito in tempo reale. Il simbolo si ricava dal ticker (tvSymbol in index.html: USA e Milano; le altre borse mostrano solo un avviso).

### 7.1 sexdecies - Icone dei titoli e titoli appena quotati
Accanto al ticker compare un'icona con le iniziali (funzione av in index.html): niente loghi ufficiali, perché sono marchi altrui e servirebbe un servizio esterno che vedrebbe ogni titolo aperto. I titoli fissati (PINNED) con almeno 21 sedute di storia entrano nello scanner anche se recenti (es. ANT, quotata sul Nasdaq da novembre 2026): sotto le 200 sedute hanno l'avviso Quotata da poco e il segnale ENTRA diventa WATCH. La funzione sma usa la media dei giorni disponibili.

### 7.1 septendecies - Salvadanaio, loghi facoltativi, medie sul grafico
- Salvadanaio (scheda Piano): obiettivo di risparmio con versamento mensile e tasso scritto da te; calcolo dei mesi mancanti e degli interessi netti a 12 mesi. Non custodisce denaro (goalCalc in index.html, dati in state.plan.goal).
- Loghi ufficiali: facoltativi. In Impostazioni si incolla il proprio ID cliente pubblico di Brandfetch (non una password); i loghi vengono collegati dal sito di Brandfetch e mai copiati (la CSP ammette solo cdn.brandfetch.io come immagini esterne). Senza ID o senza logo restano le iniziali.
- Grafico dei titoli: le medie SMA 50 e 200 sono accese di default (il pulsante SMA 50/200 le spegne; chiave ar_ich2).

### 7.1 duodevicies - Data dell'ultimo prezzo
Nella scheda di ogni titolo, sotto il prezzo, compare la data della chiusura usata. Se e piu vecchia dell'ultima seduta attesa (venerdi nel weekend, il giorno prima se e prima delle 18:30 ora italiana) compare un avviso. I festivi non sono considerati: in quel caso l'avviso puo essere un falso allarme. Il prezzo del broker resta quello che vale.

### 7.1 undevicies - Equivalente in euro
Per i titoli USA (ticker senza punto) la scheda mostra sotto il prezzo l'equivalente in euro con il cambio euro/dollaro dell'ultima chiusura (campo fx in market.json, letto da Yahoo; se manca resta l'ultimo noto con la sua data). E solo informativo: il prezzo vero e quello del broker, che include il suo spread di cambio.

### 7.1 vicies - Mercato aperto o chiuso
Nella scheda del titolo, sopra il prezzo, compare se la borsa e aperta o chiusa e quando riapre (ora italiana). Orari ordinari: USA 9:30-16:00 (New York), Milano/Francoforte/Parigi/Amsterdam 9:00-17:30, Londra 8:00-16:30. I festivi non sono considerati. Cripto, indici e simboli particolari non hanno etichetta.

### 7.1 unvicies - Grafico del giorno, dopo la chiusura, spiegazione
- Vista 1G: per i titoli in watchlist, nel Diario e nel portafoglio di prova il controllo rapido (ogni 15 minuti nelle ore di mercato) salva le barre a 15 minuti dell'ultima seduta e l'ultimo prezzo fuori orario nei dati privati (Supabase, collezione quotes). Toccando il grafico si vedono giorno e ora italiana. Il portafoglio di prova genera dati ma non avvisi. Gli altri titoli non hanno la vista 1G.
- Prezzo dopo la chiusura o prima dell'apertura mostrato sotto il grafico, con l'avvertenza sui pochi volumi.
- Riquadro Spiega questo titolo in parole semplici: frasi generate dai numeri (medie, RSI, volatilita, massimo annuo, volumi), senza previsioni.

### 7.1 duovicies · Schede più ordinate, conti e dividendi, filtri, BTP nel totale

- **Scheda del titolo, ordine di priorità:** intestazione e prezzo → un solo riquadro di stato (mercato aperto/chiuso, data dell'ultima chiusura con avviso se vecchia, equivalente in euro) → avvisi sui dati (una volta sola, in evidenza) → grafico → verdetto → azioni → "Spiega" → segnali precoci → dettagli. Tolte le ripetizioni: la "sintesi" del riquadro Spiega (c'è già il verdetto), i conti in arrivo nei segnali precoci (li dice il verdetto entro 14 giorni), gli avvisi dato duplicati e la data ripetuta in "Qualità del dato".
- **Conti e dividendi dei tuoi titoli** (Diario, in alto): lo scanner calcola `own_calendar` per watchlist, posizioni e portafoglio di prova (non ETF, non cripto, massimo 40, 45 giorni) e lo scrive solo su Supabase (`extras/latest.cal`), mai nei file pubblici. La vigilia compare nel riepilogo delle 8 su Telegram ("SUI TUOI TITOLI"). Non confondere con "Prossimi eventi che muovono i mercati" (Radar), che sono eventi macro.
- **Filtri sull'elenco del Radar:** trend, RSI, distanza dal massimo a un anno, volumi, più tre preset; il settore resta nei chip. Non dicono se conviene comprare.
- **Portafoglio di prova con BTP:** i BTP della sezione "BTP e titoli di Stato" entrano nello stesso totale (prezzo di mercato se noto, altrimenti quanto pagato; cedole incassate escluse). La quota azionaria e la prova di stress si calcolano sul totale.
- Diario riordinato: conti, watchlist, diario operazioni, portafoglio di prova, BTP, salvadanaio.
- Prove: `prova_calendario.py`, `prova_filtri.py`, `prova_btp_prova.py`.

### 7.1 tervicies · Miglioramenti dal video di prova

- **Apertura:** l'intro resta di circa 4,5 secondi (piace così). Dal video si vedevano blocchi dell'immagine di 385, 172 e 547 millisecondi a 3, 4 e 4,6 secondi: era la sincronizzazione col cloud che ridisegnava tutto durante l'animazione. Ora parte a intro finita (`window.introDone`) e i ridisegni dopo ogni sincronizzazione sono spezzati, uno alla volta. Un tocco salta l'intro.
- **Ricerca:** il ticker esatto esce per primo, poi chi inizia con quelle lettere, poi gli altri; a parità vale l'ordinamento scelto.
- **Radar senza ripetizioni:** "In evidenza" mostra i migliori (con l'etichetta "Nuovo" per i segnali dell'ultima giornata); il riquadro "Per te oggi" ha solo cose personali (eventi vicini, posizioni, watchlist) e non ripete segnali né regime; "Prova dal vivo dei segnali" è chiusa finché non la apri.
- **Scheda del titolo:** tirare giù per chiuderla non ricarica più la pagina (`overscroll-behavior`), e la pagina sotto non scorre mentre la scheda è aperta.
- Prova: `prova_video.py`.
- **Etichette colorate nei riquadri (Base stretta, RS 92, Insider, VCP):** erano storte e sovrapposte perché la classe `hl` era la stessa del carosello "In evidenza" (flex, scorrimento orizzontale). Ora la classe è `hi`.
- **Variazioni in percentuale:** sempre con due decimali (prima `+0,7218%` sotto l'1%).

### 7.1 quatervicies · Swipe tra le sezioni e niente lampo "demo"

- **Swipe laterale:** scorri a sinistra per la sezione successiva, a destra per la precedente (Radar, Candele, Piano, Calcola, Diario), con una breve animazione. Non parte dal carosello "In evidenza", dai chip, dalle tabelle, dal grafico, dai campi di testo, dai bordi dello schermo (gesto "indietro" di Android) né con una scheda aperta. Serve uno spostamento di almeno 70 pixel, più orizzontale che verticale. La barra in basso funziona come prima. Prova: `prova_swipe.py`.
- **Lampo "Modalità demo":** ricaricando l'app (anche con il gesto di tirare giù) per un attimo compariva il banner demo e la scritta "Dati demo" perché erano visibili di partenza. Ora il banner è nascosto e la pastiglia dice "Carico i dati…" finché i dati non sono arrivati; la modalità demo si mostra solo se i dati davvero non ci sono.

### 7.1 quinquevicies · Prova dal vivo più affidabile, bacino più largo

- **Prova dal vivo (5ª, 20ª, 60ª seduta):** durante la seduta Yahoo manda anche la barra di oggi, ancora parziale. Prima il risultato a 5 sedute poteva essere calcolato con quella barra e restare fissato per sempre. Ora (`bar_complete`) un risultato si misura solo con barre definitive: la barra di oggi vale dopo la chiusura della borsa più 15 minuti. Stessa regola per registrare un nuovo segnale. Il prezzo d'ingresso dei segnali ancora senza risultato viene riportato alla chiusura di quel giorno. C'è anche un giro in più alle 22:07 UTC (dopo la chiusura USA), così i risultati escono la sera stessa.
- **Nota onesta nell'app:** se i casi valutati vengono da meno di 5 giorni diversi di segnali, compare un avviso (i casi dello stesso giorno si muovono insieme).
- **Bacino:** aggiunti FTSE 100 (Londra), FTSE Italia Mid Cap, OMX Stockholm 30, OMX Helsinki 25 e BEL 20, con orari di borsa e etichetta mercato aperto/chiuso (anche Zurigo, Madrid, Copenaghen). Le liste che non si leggono vengono saltate senza fermare l'analisi.
- **Verdetto:** con mercato ribassista un setup ENTRA ora si intitola "Setup valido, ma il mercato è ribassista" (colore di attenzione), senza ripetere la frase nell'elenco.
- **Intro:** niente barre di scorrimento e niente scorrimento della pagina mentre gira.
- Prove: `prova_segnali.py`, `prova_universo.py`.

### 7.1 sexvicies · Legenda dei segnali

- Nel Radar, sopra la ricerca, c'è il riquadro a scomparsa "Come leggere i segnali": ENTRA (ci sono le condizioni per valutare l'ingresso), ATTENDI (buon quadro, manca qualcosa), NEUTRO (niente di particolare), EVITA (sotto la media a 200 giorni: non entrare ora). Con mercato ribassista aggiunge la regola "stare fermi o ridurre".
- Le etichette nelle schede sono in italiano: WATCH si legge ATTENDI (il valore interno resta WATCH, quindi dati e filtri non cambiano).

### 7.1 septvicies · Costo di due ordini

- Nel tab Calcola, sotto il calcolatore della posizione, c'è la scheda "Costo di due ordini insieme" (ETF più azione): costo di entrata e uscita (commissione fissa, percentuale, cambio in dollari sull'azione), soglia di pareggio per ciascuno, netto con tasse sul guadagno e rialzo lordo necessario per chiudere a +5% e +10% netto.
- Il calcolo è in `costiCalc()` (funzione pura, testata in `tests/prova_costi.py`). I costi sono valori di esempio modificabili, non quelli di un broker preciso; le tasse sono 26% sul guadagno al netto dei costi. Non include bollo, ritenute sui dividendi esteri né spread denaro/lettera.

### 7.1 octovicies · Profilo (senza account)

- Tab Piano, in cima: scheda a scomparsa "Il tuo profilo (facoltativo)": orizzonte, obiettivo netto, broker (testo libero), commissione fissa e percentuale, cambio in dollari, tasse. Salvato in `state.plan.prof` (stesso archivio privato del piano, `savePlan()`), pulito da `profClean()` (limiti, niente `<` e `>`).
- `applyProfile()` precompila Calcola (capitale del Piano) e il costo dei due ordini; un campo vuoto torna al valore di esempio. Se c'è un obiettivo, il costo dei due ordini mostra il rialzo lordo necessario e il netto annuo equivalente.
- Login con Google o email e regole per utente restano da fare: richiedono Supabase Auth e toccano archivio e Telegram.

### 7.1 novemvicies · Chiudere la scheda con uno swipe

- Con la scheda del titolo aperta, una tirata verso il basso (almeno 110 px, più verticale che diagonale, sotto gli 0,8 secondi) la chiude, ma solo se la scheda è in cima. Non parte da pulsanti, campi, grafico, carosello, tabelle o aree che scorrono di lato. Test in `tests/prova_swipe.py`.

- Controllo incrociato dei prezzi (Twelve Data): richiede il segreto di repository `TWELVEDATA_API_KEY` (Settings, Secrets and variables, Actions, scheda Secrets). Senza, il log della scansione dice "[verifica] TWELVEDATA_API_KEY non impostata: controllo incrociato saltato" e l'app funziona lo stesso.

### 7.1 tricies · Prezzo recente nella scheda e stato del mercato onesto

- Il prezzo in cima alla scheda era la chiusura dell'ultima seduta anche a borsa aperta, con la scritta "qualche minuto di ritardo": sbagliato. Ora `liveQuote(t)` usa il prezzo dell'aggiornamento rapido (quotes/latest) solo a mercato aperto, se ha meno di 150 minuti e c'è la chiusura precedente; la riga di stato dice l'ora e quanti minuti fa. Senza prezzo recente dice "non è in tempo reale". Equivalente in euro calcolato sullo stesso prezzo.
- Limite: il cron di GitHub Actions non rispetta i 15 minuti (nella pratica gira circa ogni ora) e i prezzi recenti esistono solo per watchlist, portafoglio di prova e diario. Per il prezzo vero in tempo reale serve una fonte letta dal telefono (vedi sotto, da fare).

### 7.1 untricies · Controllo rapido in ciclo (prezzi ogni 2 minuti)

- Il cron "ogni 15 minuti" di GitHub Actions nella pratica parte circa ogni ora. Ora `quick.yml` lancia `scan.py --quick-loop` (`quick_loop()`): un solo lavoro resta in vita fino a 55 minuti e ripete `quick_main()` ogni 2 minuti; si ferma dopo le 21:05 UTC, nel fine settimana o a tempo scaduto. Un giro fallito non ferma il ciclo. L'avvio successivo aspetta in coda (`concurrency: quick`, senza cancellare quello in corso). Per un repository pubblico i minuti di Actions sono gratuiti.
- I prezzi recenti riguardano watchlist, portafoglio di prova e diario (archivio privato). Yahoo può avere ritardo proprio (Milano circa 15 minuti). Per partire subito senza aspettare il cron: Actions, "TradingRadar controllo rapido", Run workflow.
- Da fare: prezzi recenti anche per i titoli in evidenza (file pubblico solo con titoli del bacino, mai la watchlist privata) e il listino di Milano in euro (Euronext GEM, codice `1ANT` per Anthropic) come riga a parte.

- Titoli aperti di recente: ogni volta che apri una scheda, il ticker finisce in `state.plan.recent` (massimo 20, archivio privato, `noteRecent()`); `paper_tickers()` li include e il controllo rapido ne scarica il prezzo ogni 2 minuti (senza avvisi). La prima volta che apri un titolo non seguito la scheda dice "non è in tempo reale"; riaprendola dopo qualche minuto compare il prezzo recente.

### 7.1 duotricies · Milano in euro (Euronext Global Equity Market)

- Alcune azioni estere, Anthropic compresa, si negoziano anche a Milano in euro sul Global Equity Market (codice `1ANT`, ISIN US03703U1079): niente cambio. `scanner/gem.py` legge la scheda di Borsa Italiana per ISIN (`https://www.borsaitaliana.it/borsa/azioni/scheda/<ISIN>-BGEM.html`): prezzo, variazione, ora dell'ultimo contratto (ora italiana). Il lettore è stato scritto sulle righe vere della pagina (prova su GitHub del 21/12/2026); se qualcosa non torna restituisce `None`, mai un numero inventato.
- L'app ricorda l'ISIN dei titoli aperti (`state.plan.recentIsin`, insieme a `recent`); `gem_targets()` ne sceglie al massimo 6 e il controllo rapido li legge a ogni giro (pausa di 1 secondo tra una pagina e l'altra), salvando `<TICKER>@GEM` in `quotes/latest` (archivio privato). La scheda mostra "Milano in euro: prezzo (variazione), ultimo contratto alle hh:mm" solo se il dato ha meno di 3 ore. Se il titolo non è quotato a Milano la riga non compare.
- Se Borsa Italiana cambia la pagina, il lettore scarta il dato e la riga sparisce: la prova diagnostica era `.github/workflows/gem-prova.yml` (rimossa), da ricreare per rileggere le etichette dal log.

### 7.1 tertricies · Prezzi più vicini al reale (diretta USA, Milano, etichette)

- **Etichetta su ogni prezzo** (`pxNow()`, `pxInner()`, `paintPx()`): "in diretta", "delle 15:54", "scansione delle 10:57", "chiusura del 21/12" o "ultimo prezzo del 22/12". A borsa aperta la variazione di una seduta passata è grigia, così non sembra quella di oggi. Elenco, In evidenza, scheda e portafoglio di prova usano la stessa funzione e si aggiornano da soli.
- **USA in diretta** (`Live`, facoltativo): il telefono apre un WebSocket con Finnhub usando la chiave gratuita dell'utente (Impostazioni, "Prezzi USA in diretta"). La chiave sta solo in `localStorage` (`ar_fh`): mai nel cloud, nelle esportazioni o nel repository. Massimo 45 titoli (limite del piano 50), solo a borsa USA aperta e app visibile. Scambi lontani oltre il 60% dalla chiusura precedente scartati. CSP: aggiunti `https://finnhub.io` e `wss://ws.finnhub.io`.
- **Milano**: `gem.milano()` legge la scheda di Borsa Italiana (azioni del FTSE MIB in `MI_ISIN`, ETF in `ETF_META`), massimo 8 titoli ogni 2 minuti; `fresher()` tiene lo scambio più recente fra Borsa Italiana e Yahoo. Nella prova del 22/12/2026 l'ultimo scambio di Eni aveva 25 secondi.
- **Controllo rapido** ogni minuto (prima 2), barre da 5 minuti, più i 40 titoli in cima al Radar ogni 5 minuti (`hot_list()`), senza avvisi.
- **Limite per uno store**: Yahoo, Finnhub gratuito e le pagine di Borsa Italiana sono per uso personale. Prima di distribuire l'app servono dati con licenza.
- `quick.yml` parte anche a ogni modifica di `scanner/`: il nuovo giro sostituisce quello in coda, così il codice vecchio non resta in uso per un'altra ora. Fuori orario fa un giro solo.

### 7.1 quatertricies · Sedute mancanti, confronto col caso, scheda in stile quotazione

- **Sedute saltate da Yahoo.** Caso reale del 22/12/2026: SWDA.MI senza la seduta del 18/12, quindi variazione +2,28% invece di +0,3%, e segnali sugli ETF di Milano mai valutati. Ora `series_from_df` non butta le sedute senza volume; `missing_days()` trova quelle assenti (calendario `CHIUSO` per USA e Milano, maggioranza dei titoli per le altre borse) e `repair_days()` le ricostruisce dalle barre orarie. Se non riesce, la scheda lo dichiara in "Attenzione ai dati". Nel log: righe `[sedute]`.
- **L'app sceglie meglio del caso?** `base_all()` calcola, per ogni giorno di segnali e per 5/20/60 sedute, il rendimento del titolo mediano fra tutte le azioni analizzate (minimo 200), più quello dei titoli sopra e sotto la media a 200 giorni. `vsAll` in `signals.json`: quante volte i segnali lo battono (50% = a caso) e di quanti punti.
- **Quanto resta in media per segnale** (`mediaCalc()`, `mediaBlock()` in `index.html`, 26/12/2026): dal registro dei segnali, solo azioni, regola nuova e vecchia separate, da 5 casi in su. Riusciti, guadagno medio quando sale, perdita media quando scende, media, percentuale di pareggio, netto dopo 2 € di costi su 500 € e confronto con l'S&P 500. Serve perché la percentuale di riusciti da sola inganna.
- **Scheda**: variazione anche in valore, valuta, eco radar a ogni cambio (vedi sotto), grafico che arriva fino al prezzo mostrato, minimo e massimo di oggi e 52 settimane; con la chiave Finnhub anche capitalizzazione e 5 notizie (titoli in inglese, fuori dal punteggio).
- **Festività** (`MKT_DAYS`, `mktSoon()`): Milano chiusa il 24, 25 e 31/12 e l'1/1; Wall Street il 24/12 chiude alle 19 italiane. Le date vanno aggiornate ogni anno in `index.html` e in `CHIUSO` (`scan.py`); per il 2027 di Milano manca la conferma di fine dicembre.

### 7.1 quintricies · Eco radar

- A ogni cambio di prezzo vero partono due onde (verde su, rossa giù): `eco()` sul punto accanto al prezzo (`#shEco`) e nell'elenco, `ichEcho()` sull'ultimo punto del grafico. Sostituisce il lampo di colore. Il punto del grafico non pulsa più da solo: se il prezzo è fermo, è fermo anche il punto. Punto verde = in diretta, grigio = prezzo recente. Con "riduci animazioni" del telefono le onde non partono.

### 7.1 sextricies · Le regole provate sul passato

- Il test settimanale (`backtest.yml`) falliva per una divisione per zero (titolo senza volumi per 20 sedute): corretto in `metrics()`. Ora parte anche quando cambia `backtest.py`.
- `states()` ricostruisce ogni settimana che cosa avrebbe detto l'app su circa 1.300 azioni e misura il rendimento a 5, 20 e 60 sedute contro gli altri titoli dello stesso giorno; `states_summary()` separa prima e seconda metà, anni e regimi. Righe `[stati]` nel log.
- **Risultato del 22/12/2026 (dicembre 2022 - dicembre 2026, 60 sedute):** ENTRA +0,47 punti, batte la mediana nel 52,9%; ATTENDI +0,24; NEUTRO +0,67; EVITA -1,14 (sotto in tutti e 4 gli anni). Breakout da solo: -0,61 (49,5%); ritorno sulla media a 50: +0,65 (54,1%). Troppo poche settimane di mercato ribassista per giudicare quel caso.
- Limiti: solo parte tecnica, niente bilanci, costi e tasse; titoli quotati oggi (mancano i falliti); ETF non provati. Nell'app: legenda, "Quanto hanno funzionato in passato".
- Non cambiare le regole inseguendo la migliore della tabella: provandone 14, qualcuna sembra buona per caso. Vale solo ciò che regge in entrambe le metà.

### 7.1 septetricies · Breakout ridimensionato, notizie e rischio di oscillazione

- **Regola ENTRA, versione 2 (dal 22/12/2026):** solo ritorno sulla media a 50 con punteggio da 70. Il breakout con volumi da solo vale ATTENDI (nel test su 4 anni -0,61 punti a 60 sedute, negativo in entrambe le metà). `score()` in `scan.py` e in `index.html` devono restare uguali. Nella prova dal vivo ogni segnale ha `v` (1 o 2) e `byRule` tiene i risultati separati; nel test storico `entra1` è la regola vecchia.
- **Raccolta (`scanner/notizie.py`):** Google News RSS in italiano per i titoli seguiti o aperti di recente (massimo 25, ogni 30 minuti, quelli nuovi subito), solo titolo, fonte, ora e link; salvate in `extras/news`, archivio privato. Con la chiave Finnhub il telefono aggiunge le notizie USA in inglese.
- **"Cosa può muoverlo adesso"** (`moveRisk()`): livello 0, 1 o 2. Il 2 richiede un fatto misurabile: movimento di almeno 2 volte quello medio di un giorno (ATR), conti entro 3 giorni, oppure notizia pesante con molte più notizie del solito. Una notizia pesante da sola vale 1, altrimenti i titoli famosi sarebbero sempre in allarme. Avviso "Prima di comprare" vicino ai pulsanti e sezione in "Per te oggi".
- Le etichette sono parole chiave (`NEWS_CAT`, `NEWS_RUM`): non capiscono il testo, non danno la direzione e non toccano il punteggio.
- L'app rilegge notizie, extra e test storico ogni 90 secondi invece di 8, per consumare meno dati.

### 7.1 duodequadragies · ETF con verdetto proprio, termometro del prezzo, effetto delle notizie

- **ETF: niente ENTRA/EVITA.** `etf_test()` in `backtest.py` (storico massimo, dal 1993 per i più vecchi): negli azionari stare dentro solo sopra la media a 200 giorni ha reso 6,4% l'anno contro 10,1% di chi è rimasto dentro, peggio in 12 su 12; in cambio il calo massimo medio è stato -30,3% invece di -45,7%. Per ETF azionari, bilanciati e obbligazionari l'app mostra TREND SU / TREND GIÙ (`sigBadge()`) e il riquadro `etfVerdict()`: esito di chi ha tenuto 1, 2, 3 anni. Il segnale interno e il registro della prova dal vivo non cambiano. Limiti: valute diverse, niente tasse, fondi americani usati come storico lungo.
- **Termometro del prezzo** (`valOf()`, `valBlock()`, solo USA con chiave Finnhub): prezzo/utili, o prezzo/ricavi se in perdita, contro la mediana della sua storia annuale. Soglie: 1,25 e 0,8 volte. Più i giudizi degli analisti e la variazione nel mese. Fuori dal punteggio: non provato sullo storico.
- **Effetto della notizia** (`newsMove()`): movimento dalla chiusura precedente alla notizia. È una misura, non una prova di causa.
- **Notizie di mercato** (`notizie.MERCATO`): Wall Street, Piazza Affari, Fed, BCE; nelle schede ETF e in "Per te oggi".

### 7.1 untricies · I bilanci servono? Prova storica con i documenti SEC

`scanner/prova_bilanci.py` (workflow `bilanci.yml`, il 3 di ogni mese) rilegge i bilanci SEC usando in ogni giorno **solo ciò che era già depositato** (niente rettifiche successive, dati validi dal giorno dopo il deposito) e confronta i rendimenti con la media delle altre azioni americane di quel giorno. Risultato in `backtest/bilanci`, mostrato nella legenda.

Prima prova (22/12/2026, 814 società, dal dicembre 2017, 60 sedute):

| Gruppo | Differenza | Batte gli altri | Prima / seconda metà |
|---|---|---|---|
| ENTRA con i bilanci | +0,68 | 51,9% | -0,24 / +1,62 |
| ENTRA senza bilanci, stesse società | +0,23 | 50,6% | -0,13 / +0,58 |
| ENTRA tecnico scartato dai bilanci | -0,11 | 48,5% | -0,48 / +0,26 |
| Ricavi oltre +20% e in utile | +1,06 | 51,2% | +0,45 / +1,70 |
| Margine lordo oltre 60% | +0,02 | 48,9% | +0,76 / -0,77 |
| EVITA | -0,16 | 49,6% | +0,19 / -0,54 |

A 20 sedute ENTRA è sotto la media anche con i bilanci (-0,30). La variante con crescita e utile al posto dei bilanci attuali (+0,58, metà +0,18 / +1,01) non è chiaramente migliore: **la regola resta la versione 2**. Il margine lordo non mostra vantaggi. Limiti: società fallite o acquisite assenti, finestre sovrapposte, differenze piccole.

### 7.1 duotricies · Animazione iniziale rifatta

Parte dal logo che Android mostra già all'avvio (stessa misura e posizione), senza farlo sparire e ricomparire. Si animano solo `transform` e `opacity`. I file si scaricano subito, ma i titoli si preparano quando il disegno è finito: prima quel lavoro bloccava il raggio per circa un secondo e mezzo. Un tocco la salta. Corretto anche l'avviso «oggi» su riunioni e conti già passati.

### 7.1 tertricies · Animazione iniziale «La città» e ingresso «Dentro la candela»

Le tre candele del logo diventano grattacieli, l'onda del radar fa sorgere il mercato, poi si entra nella candela d'oro e dentro c'è l'app vera. **Completa** alla prima apertura del giorno, poi solo l'**ingresso rapido**. Un tocco la salta. In Impostazioni > Animazione iniziale si può scegliere anche Eco, La linea, Polvere d'oro, **Classica** (quella di prima, tenuta come riserva) o Nessuna: la scelta vale per il dispositivo. Se il telefono è lento il disegno abbassa da solo la risoluzione; in caso di errore si entra subito nell'app. Prove in `tests/prova_intro.py`.

### 7.1 quatertricies · Serie oro, ogni apertura

Nove animazioni nuove in oro (Goccia radar, Oro liquido, Caveau, Eclissi, Goccia d'oro, Battito, Assemblaggio, Radar d'oro, Flusso di dati), oltre alle quattro precedenti. Principale: **Goccia radar**. L'animazione è completa **a ogni apertura**, anche tornando nell'app dopo più di 5 minuti (mai sopra una scheda aperta o mentre si scrive). «Sorpresa» le percorre tutte prima di ripetersi. Oro liquido è calcolato dalla scheda grafica (WebGL); se manca, parte Goccia d'oro. Resta l'ingresso «Dentro la candela».

### 7.1 quinquiestricies · Seduta mancante a tutta la borsa, pausa sulle notizie

Il 23/12/2026 Yahoo non dava la chiusura del 22/12 per circa 3.000 titoli USA (volume presente, prezzo assente). La riparazione dalle barre orarie si fermava a 400 titoli: ora per i buchi degli ultimi 5 giorni li ripara tutti (gruppi da 300, circa 2 minuti). Notizie: dopo un rifiuto della fonte si aspettano 20 minuti invece di riprovare a ogni giro.

### 7.1 sextricies · Avviso quando i dati non sono affidabili

In cima al Radar compare un avviso **solo se c'è un problema**: chiusura mancante per oltre il 2% dei titoli, analisi ferma da 5 ore (giorni feriali), prezzi recenti fermi da 35 minuti a borsa aperta, notizie ferme da 5 ore, due fonti che non concordano. Lo scanner scrive i conteggi in `market.json` (`salute`). In Impostazioni, sotto «Dati di mercato», c'è lo stato. Con l'app aperta, un'analisi nuova si carica da sola. Prove in `tests/prova_salute.py`.

### 7.1 septricies · Animazione iniziale: ingresso a scelta, logo 2,8 s e ingresso 1 s, candele del marchio

- **Come si entra nella home** (Impostazioni › Animazione iniziale): Porta d'oro, Dentro la candela (predefinito), Onda radar, Giro di radar, Colonne, Taglio, Esplosione di polvere, oppure Sorpresa. La scelta resta sul telefono (`ar_introx`) e vale per tutte le animazioni tranne la Classica, che sfuma.
- Tempi uguali per tutte le animazioni: **logo 2,3 secondi, ingresso in home 1 secondo**. Solo la Rapida è più corta (circa mezzo e mezzo).
- Le candele sono sempre quelle del logo: grigia, bianca e oro. In oro restano luci, scintille e scritta.

**Mercato in parole semplici.** Nella scheda «Com'è la borsa» del Radar, «Cosa vuol dire, in parole semplici» spiega rialzista, cauto e ribassista con un disegno, dice perché oggi è in quello stato (S&P 500 rispetto alle medie a 50 e 200 giorni), traduce i quattro numeri (SMA200, SMA50, massimi, VIX) e ricorda che per ETF di lungo periodo e PAC il semaforo non serve. Prove in `tests/prova_regime.py`.

**Anno per anno.** Nella scheda di ogni titolo: rendimento di ciascun anno solare (dividendi inclusi, fino a 10 anni), media annua composta, anno peggiore e migliore, prezzo medio dell'anno e degli ultimi 12 mesi. L'anno in corso segue il prezzo di adesso ed è fuori dalla media; con meno di 3 anni interi la media non si mostra. Legge Yahoo `scanner/anni.py` (una volta al giorno, solo titoli seguiti o aperti di recente) e salva in `extras/anni`, archivio privato. Prove in `tests/prova_anni.py`.

**Notifiche sul telefono.** In Impostazioni › Notifiche sul telefono, «Attiva le notifiche»: gli stessi avvisi di Telegram arrivano come notifiche dell'app, con il logo, anche ad app chiusa; un tocco apre il titolo. Non serve nessun segreto nuovo: `scanner/notifiche.py` ricava la chiave del server da `TG_TOKEN` (se cambi il token, l'app si riscrive da sola alla prima apertura). L'iscrizione del telefono sta in `alerts/pushdev-…`, la chiave pubblica e le conferme in `alerts/push_srv`, archivio privato. Il testo è cifrato fino al telefono (RFC 8291); si spedisce solo ai servizi di Google, Mozilla, Microsoft e Apple. **Scelte:** cinque interruttori (posizioni, livelli e movimenti, posizioni da rivedere, novità, riepilogo delle 8) valgono solo per il telefono, Telegram riceve tutto (`plan.push.off`). Nella scheda di un titolo, «Avviso rapido» ha anche il movimento in un giorno: sale, scende o entrambi, del 2, 3, 5 o 10% (per gli ETF 1, 2, 3 o 5%) sulla chiusura di ieri, un avviso per gradino (`plan.mv`, massimo 30 titoli). Se non arrivano: Impostazioni di Android › App › TradingRadar › Notifiche attive e Batteria «Senza limitazioni». Prove in `tests/prova_notifiche.py`.

**Impostazioni a elenco.** L'ingranaggio apre una lista di righe in tre gruppi (Il tuo telefono, Dati e collegamenti, Informazioni): icona, nome e stato di oggi. Ogni riga si apre da sola e il tasto indietro del telefono torna alla lista. In `index.html`: `SET` (una voce per riga: nome `n`, icona `i`, stato `s`, contenuto `b`), `SET_G` (gruppi), `openSettings('voce')`. Prove in `tests/prova_impostazioni.py`.

**Grafico dal vivo e ISIN.** Da dicembre 2026 TradingView tiene gli ETF di Milano sotto `EURONEXT:` e le azioni sotto `MIL:` (`tvList`). Se un giorno cambia ancora, sotto il grafico c'è «Prova l'altro codice». Nei riquadri di watchlist, portafoglio di prova e diario c'è l'ISIN: un tocco lo copia.

**Giro a caso.** Ogni notte `giro.yml` apre l'app online su uno schermo da 360 px e prova schermate, 60 titoli di borse diverse, impostazioni, calcolatore con numeri strani e 10 grafici TradingView veri, scelti a sorte (`tests/giro_casuale.py`). Cerca errori, valori rotti, cose fuori dallo schermo, schermate vuote e simboli non riconosciuti. Se trova qualcosa scrive su Telegram. Il numero «seme» permette di ripetere lo stesso giro. Non entra nei dati privati.

**Leggi il grafico.** Sotto il grafico di ogni titolo: andamento, rischio di un calo forte, linea di protezione (SuperTrend 10 sedute, 3 volte l'ATR) e slancio (RSI 14). Pulsanti «Protezione» e «Slancio» sul grafico. Sugli ETF da tenere anni (azionari, bilanciati, obbligazionari) partono spenti e la lettura a breve sta chiusa in basso: prima viene il riquadro sugli anni. Il riquadro dello slancio sta sotto la linea del prezzo, con il valore di oggi; in 1G usa i prezzi della giornata, quindi si muove molto di più.

**Il rischio dipende dall'oscillazione (corretto il 25/12/2026).** La prima versione lo legava alla posizione rispetto a linea e media 200 (14, 18, 25 volte su 100). Lo studio successivo, chiusure dal 2006 su 498 titoli dell'S&P 500, 41 di Milano e 45 ETF, mostra che quella differenza veniva quasi tutta dall'oscillazione: a parità di ATR in % del prezzo, S&P sopra tutto e sotto tutto danno quasi lo stesso numero (es. ATR 2-2,5%: 14 e 16). Per capacità di distinguere (AUC, 0,5 = caso): ATR 0,71, distanza dai massimi 0,64, linea più media 0,57, RSI 0,56, forza a 6 mesi 0,51, volume 0,51. A Milano sotto tutte e due il rischio sale di qualche punto in più, soprattutto nella prima metà del periodo. Quindi il numero viene dalla tabella `RISK` (uguale in `index.html` e `scanner/scan.py`), per fascia di ATR 14. Restano fuori i titoli usciti dagli indici: il rischio vero può essere un po' più alto.

**La direzione non si prevede.** Dopo RSI sopra 70 il titolo sale il 56% delle volte contro il 58% normale; passare in discesa o in salita non cambia il rendimento delle 20 sedute dopo rispetto al mercato (-0,15 e -0,20 punti). Usare i segnali per entrare e uscire ha reso meno che tenere.

**Le quattro strategie classiche (25/12/2026).** Provate su 498 titoli S&P 500 e 41 di Milano dal 2006, entrata alla chiusura del giorno dopo, dopo 20 sedute, quante volte indovinano la direzione (tra parentesi il caso), S&P al rialzo: trend con EMA 21/50, SuperTrend e MACD 56,6% (57,7); supporto a 60 sedute con pin bar o engulfing 58,5% (57,7); ipervenduto con RSI, Bollinger e stocastico 59,3% (57,7); tripla conferma 57,0% (57,7). Contro il mercato tra -0,16 e +0,10 punti, prima dei costi. Al ribasso indovinano tra il 41 e il 44% (42,3). Milano uguale o peggio. Gli indicatori non sono indipendenti: correlazione tra 0,62 e 0,88. Per questo non diventano segnali nell'app.

**Titoli giovani e borsa chiusa (26/12/2026).** Medie, Protezione, Slancio e Volumi compaiono solo se in quella vista disegnano qualcosa (50, 40, 41 sedute; in 1G solo Slancio); sotto le 50 sedute una riga spiega perché mancano. Se il prezzo coincide col massimo o minimo del periodo, l'etichetta lo dice. Notizia uscita a borsa chiusa e mai riaperta (`newsShut()`): «borsa chiusa da allora» invece di +0,00%. Capitalizzazione sempre in miliardi (in italiano «trilione» vale un miliardo di miliardi: non si usa). Prove in `tests/prova_titolo_giovane.py`.

**Livelli coerenti con lo stato (26/12/2026).** `verdictBlock()`: Entri, Stop e Obiettivo sono in vista e colorati solo con DA VALUTARE e mercato non ribassista. Negli altri casi stanno chiusi in «Mostra i livelli ipotetici», grigi, con «Se entrassi a». TREND GIÙ dice invece quanto manca per tornare sopra la media a 200 giorni. Il punto «Trend» riconosce le medie già rotte. Una media che entra nel grafico per meno di metà del periodo non allarga la scala. Prove in `tests/prova_livelli.py`.

**Candele e calcolatore (26/12/2026).** `candles_write()` esclude i fondi monetari (`quasi_fermo()`: classe Monetario o oscillazione sotto lo 0,15%) e toglie la candela non ancora chiusa (`riga_chiusa()`), che prima finiva fra le «chiuse» a borsa aperta e per le cripto. Calcola: `fxFor()` mette il cambio della valuta del titolo (`fx.usd` e `fx.r` da `fx_altre()`, prezzi di Londra in pence); se manca lo chiede invece di usare 1. I costi vengono dalla scheda «Costo di due ordini», non più da una tariffa fissa. Prove in `tests/prova_cambio.py` e `tests/prova_candele_scanner.py`.

**App neutra e schermate corte (26/12/2026).** Chi usa l'app sceglie il broker nel Piano (`BRK`: Directa, Fineco, Intesa, Scalable, Trade Republic, oppure costi scritti a mano): `ordCost()` è l'unico calcolo dei costi e lo usano Calcola, regole, simulazione, portafoglio di prova, BTP e rate. Senza scelta valgono i costi di esempio (`BRK_ES`) e l'app lo dice. Le tariffe sono semplificate e lette a dicembre 2026: vanno ricontrollate, e l'elenco resta in ordine alfabetico, mai una classifica. «Come entrare» (`renderEntry()`): tutto subito, metà e metà, a rate; nessuna scelta già fatta. BTP salvati da Calcola: `sim:true`, fuori dai totali e dal riepilogo del mattino finché non si tocca «L'ho comprato». Sezioni richiudibili (`.fold`), Calcola a pillole (`calcView()`), Radar da 12 titoli: Piano, Calcola e Diario restano sotto 2,5 schermate. Prove in `tests/prova_neutra.py`.

**Tocchi moderni (26/12/2026).** Riquadri con sfumatura e bordo alto luminoso, barra in basso staccata e sfocata, apertura morbida (`interpolate-size`, solo dove il browser la supporta). `quickInit()` mette i tasti rapidi sotto i campi (`QUICK`, `STEP`), `conta()` fa scorrere i numeri, `ins()` è l'avviso a tre livelli (verdetto, numero, «Perché?»), `tocco()` la micro-vibrazione, che si spegne da Impostazioni › Vibrazione al tocco. Tutto rispetta «riduci animazioni».

**Controllo prima dell'ordine (26/12/2026).** `chkCalc()` in Calcola › Controllo e dal pulsante nella scheda: costi (con bollo e gestione), riserva, peso sul capitale, uscita (stop) o tempo, momento. Verde, giallo, rosso con regole fisse; una risposta mancante è gialla, mai verde. Il verdetto è il peggiore dei cinque e non è un consiglio. `BOLLO` 0,2% l'anno compare anche in «Costi e tasse» e BTP. «Per te oggi» riassume l'ultima seduta dei titoli seguiti ed elenca quelli senza novità. Prove in `tests/prova_controllo.py`.

**Andamento dei titoli seguiti.** Lo scanner scrive `an` (`k` 0 in salita, 1 incerto, 2 in discesa; `d` da quando; `a` oscillazione) solo su sedute chiuse. L'app lo mostra nella watchlist e in «Per te oggi» se è cambiato da meno di 4 giorni. `trend_alerts` avvisa (Telegram e notifica, tipo `andamento`) quando un'azione seguita passa da salita a discesa o viceversa, o quando l'oscillazione supera il 3% (si riarma sotto il 2,7%). Niente ETF e niente posizioni aperte, che hanno già i loro avvisi. Prove in `tests/prova_lettura_grafico.py` e `tests/prova_andamento.py`.

### 7.1 octotricies · Apertura con rete lenta, prezzi USA della watchlist

- **Apertura.** Prima il logo aspettava la rete (6,7 secondi misurati sul telefono). Ora la rete ha un quarto di secondo: poi si entra con l'ultima analisi salvata sul telefono, il cartellino in alto dice «Aggiorno», e quella nuova prende il suo posto appena arriva. Notizie e prezzi dal cloud si chiedono già durante il disegno. Se la pagina stessa tarda oltre 1,5 secondi si apre la copia salvata.
- **Causa vera del blocco (trovata il 23/12 sera).** A borse chiuse l'app cercava la prossima apertura un quarto d'ora alla volta, per ogni titolo e creando ogni volta un formattatore di date: 7-9 secondi di blocco sul telefono, di più prima delle feste. Ora il calcolo è uno per borsa al minuto e i formattatori si riusano. I tempi dell'ultima apertura sono in Impostazioni › Animazione iniziale.
- **Fuori orario.** Nella scheda e nella watchlist, a borsa USA chiusa, una riga a parte con il prezzo prima dell'apertura o dopo la chiusura. Non entra in segnali, risultati e avvisi.
- Se stai leggendo più in basso e arrivano notizie o un'analisi nuova, la pagina non salta (`fermaVista`).
- **Prezzi USA fermi alle 15:55.** Scaricando insieme Milano e New York, Yahoo dà un indice con un solo fuso e l'orario di seduta veniva letto in quello sbagliato. Prezzi recenti e avvisi Telegram sui titoli USA seguiti si basavano quindi su un prezzo vecchio. Ora ogni titolo è letto nel suo fuso e il registro riporta l'età del prezzo USA più vecchio. Prova: `tests/prova_apertura.py`.
- A pari punteggio nel Radar vengono prima gli ENTRA, poi i titoli con i bilanci, poi la forza relativa. Il punteggio non cambia.

### 7.1 novetricies · Scheda «Per decidere»

Nella scheda del titolo, sotto livelli e uscita: **obiettivo degli analisti** (minimo, medio, massimo) confrontato con il prezzo di adesso, **giudizi**, **prossimi conti** e **quanto può costare** su 1.000 € (giornata normale e calo peggiore dell'ultimo anno). Avvisa se gli analisti dicono compra ma il prezzo ha già superato il loro obiettivo, e se tra loro c'è poco accordo. Fonte: Yahoo (`scanner/analisti.py`, fino a 15 titoli per giro, una lettura al giorno) per titoli seguiti o aperti di recente; Finnhub dal telefono per gli USA. Dati privati, non entrano nel punteggio. Prova: `tests/prova_analisti.py`.

**Data attesa e asta di chiusura (25/12/2026).** L'avviso «ultimo prezzo del…» confronta la data del titolo con l'ultima seduta attesa per la sua borsa (`data_attesa`): Milano e Francoforte chiuse il 24 dicembre non sono un dato in ritardo. Per le borse europee i primi 10 minuti dopo l'orario sono l'asta di chiusura: è il prezzo ufficiale, non un «Fuori orario».

**Etichette descrittive (25/12/2026).** Nell'app: DA VALUTARE (interno `ENTRA`), DA SEGUIRE (`WATCH`), NEUTRO, TREND GIÙ (`EVITA`). Descrivono la situazione, non dicono cosa fare: i segnali non hanno ancora dimostrato di battere una scelta a caso. Dati, regole, filtri e test usano i nomi interni, che restano gli stessi anche nelle sezioni più vecchie di questa guida.

**Scala del grafico (25/12/2026).** Comanda il prezzo: medie e linea di protezione allargano la scala al massimo del 30% per parte, il resto esce dal riquadro e la legenda scrive il valore con «più in alto» o «più in basso».

**Mezze giornate USA (25/12/2026).** Il 24 dicembre, il giorno dopo il Ringraziamento e la vigilia del 4 luglio New York chiude alle 13 (`usa_mezza_giornata`): dopo quell'ora è «Dopo la chiusura». La percentuale fuori orario è calcolata sul prezzo mostrato in alto.

**Titoli mancanti, controllo del 25/12/2026.** Tre buchi chiusi. (1) Il filtro sulla parola «depositary» toglieva quasi tutte le società estere quotate a New York (SK hynix, Sony, BHP, Vale, NetEase...): ora restano fuori solo privilegiate, SPAC, fondi e le società che abbiamo già con la quotazione europea (`DOPPIONI`). (2) Servivano 210 sedute di storia, tranne che per i titoli fissati: mancavano tutte le quotazioni del 2026, SpaceX compresa. Ora bastano 40 sedute se si scambiano almeno 50 milioni al giorno (`storia_minima`), con l'avviso «Quotata da poco» e senza segnali. (3) `NOTI` e il FTSE MIB restano sempre in elenco, anche con punteggio basso. Aggiunti 11 ETF UCITS quotati a Milano per tema, fattore e area. Prove in `tests/prova_titoli.py`.

**Titoli di Trade Republic (25/12/2026).** `scanner/trade.py`, una volta alla settimana (`trade.yml`, domenica) o a mano, legge l'elenco ufficiale italiano in PDF (circa 14.500 strumenti), traduce gli ISIN in codici di borsa con OpenFIGI (solo quelli nuovi: la prima volta serve circa un'ora) e tiene la borsa dove si scambia davvero. Il risultato è privato: `extras/trade` (elenco) e `extras/trade_figi` e `extras/trade_vol` (memoria delle traduzioni e degli scambi), mai nella sincronizzazione normale perché pesano circa 1 MB; l'app legge il primo solo quando cerchi qualcosa.
Lo scanner (`load_trade`, `add_trade`) aggiunge le azioni con almeno 5 milioni di dollari scambiati al giorno (anche Tokyo, Hong Kong, Sydney, Toronto, Oslo, Vienna, Lisbona, Varsavia) e fino a 150 ETF di Milano con almeno 0,3 milioni, mai a leva o inversi; la classe si ricava dal nome. Mette il segno `tr` e l'ISIN ufficiale sui titoli presenti nell'elenco. Le azioni entrate solo così (`TRADE_NEW`) restano fuori dalla prova dal vivo dei segnali, per non cambiare il confronto in corso. Un titolo che segui viene analizzato anche se poco scambiato o quotato da poco.
Nell'app: interruttore «Solo titoli su Trade Republic» nel Radar (acceso), ricerca su tutto l'elenco con «Segui», e nella scheda la riga che dice se il titolo c'è. Se l'elenco manca o è costruito a metà (serve almeno il 95% dei prezzi letti), tutto funziona come prima e il giro dopo riprende da dove si era fermato. Prove in `tests/prova_trade.py`.

**Scheda ETF, 26/12/2026.** Per gli ETF da tenere anni (azionari, bilanciati, obbligazioni) in cima c'è il costo annuo al posto del punteggio, che misura solo il breve; il punteggio resta nell'elenco, dove serve per l'ordine. Le notizie di mercato non mostrano più quelle sulle cripto (`CRY_RE`, `CRIPTO`). "Anno per anno" viene preparato in anticipo per tutti gli ETF di Milano dell'elenco, 8 letture a giro. Un titolo senza dati alla fonte non ferma più gli altri: si riprova il giorno dopo.

## Edizione pubblica (in prova)

Indirizzo: quello del sito con `prova/` in fondo. Si ricava da sola a ogni pubblicazione con `tools/pubblica.py`: stesso codice, quindi una correzione vale per tutte e due.

- **Ha:** Piano (ripartizione, broker, entrata, regole, simulazione, crollo), Calcola (Controllo, posizione, costi, BTP), Diario (operazioni, BTP, obiettivo), quattro passi per cominciare, cinque domande per chi prova.
- **Non ha:** Radar, Candele, watchlist, portafoglio di prova, confronto ETF, notizie, prezzi, notifiche, sincronizzazione. Nessun titolo o ETF suggerito.
- **Niente cifre già scritte:** capitale, percentuali, regole, costi e ipotesi partono vuoti; finché manca un dato l'app lo chiede e non calcola. Restano solo l'aliquota del 26%, il cambio 1 per i titoli in euro e le ipotesi tecniche della prova di crollo.
- **Esempio già compilato** (`ES`): nomi e numeri inventati, tenuti in memoria. Finché è acceso i dati veri non si leggono e non si scrivono; una striscia in alto lo ricorda. Da "Guarda un esempio" o Impostazioni › Esempio già compilato.
- **Copia:** si scarica e si ricarica (Impostazioni › Copia e cancellazione). Il file viene ripulito valore per valore e chiede conferma prima di sostituire.
- **Parole difficili:** il ? accanto ai campi apre la spiegazione (`GLOS`).
- Provata a 320 e 280 px e senza rete.
- **Controllo:** titolo, tipo, borsa e prezzo si scrivono a mano. Al posto di "Momento" c'è "Motivo" (l'ho studiato, sta salendo tanto, me l'hanno detto).
- **Privacy:** la pagina può collegarsi solo al suo sito (CSP), e l'archivio è separato (`tp_*` invece di `ar_*`): sullo stesso telefono non si mescola con la personale.
- **Limiti:** il codice dei segnali è ancora nel file, spento. Prima della vendita va tolto e l'edizione va spostata in un indirizzo suo.
- Prova automatica: `tests/prova_pubblica.py`.

**Elenco del Radar, 26/12/2026.** Il bordo a sinistra ha lo stesso colore dell'etichetta (trend lungo, non la giornata). L'interruttore "Solo titoli su Trade Republic" sta dentro Filtri e c'è solo se nel Piano il broker è Trade Republic (`brTR()`): con un altro broker non nasconde niente. Per gli ETF le targhette sono tre: costo, proventi, distanza dal massimo.

## Attendibilità, controllo del 26/12/2026

- **Prezzi:** 14 azioni di Milano su 14 uguali a Borsa Italiana (al massimo 0,08%), 40 americane su 40 con Twelve Data. Simulatore controllato con la formula esatta: differenze sotto mezzo punto.
- **Difetto trovato:** 460 azioni su 483 erano senza bilanci e quasi nessuna aveva la data dei conti. Yahoo chiude quelle pagine (HTTP 401) dopo migliaia di prezzi scaricati. Ora `scanner/aziende.py` le legge **per prime**, prima dei prezzi; se poi mancano si usano i prospetti contabili (`da_prospetti`).
- **Punteggio:** chi non ha bilanci prende metà dei 40 punti, quindi al massimo 80. Prima il punteggio veniva riportato a 100 e i titoli senza bilanci finivano in cima.
- **Se la fonte tace, l'app lo dice:** avviso in cima al Radar oltre il 50% di dati mancanti, riga "Data dei prossimi conti non letta" nella scheda, luce gialla nel Controllo.
- Bilanci appena arrivati non fanno partire un avviso di segnale nuovo. La lettura fatta solo perché segui un titolo non compare nel file pubblico.
- **Porta:** sul sito, un telefono senza il collegamento privato vede solo il rimando alla versione di prova (`CHIUSA`). I file dei dati restano raggiungibili da chi ne conosce l'indirizzo: per chiuderli davvero serve spostare l'edizione pubblica in un archivio separato.
- Prova automatica: `tests/prova_porta.py`.

**Storico dei segnali, corretto il 26/12/2026.** La colonna "Extra" confrontava operazioni chiuse anche dopo pochi giorni con l'S&P 500 tenuto sempre 60 sedute: era sbagliata. Ora l'indice si misura negli stessi giorni dell'operazione (`spy_stesso_periodo`). Se il prezzo apre sotto lo stop si conta la perdita vera, anche oltre 1 R. La colonna che conta è "Sul caso": quanto R in più di un titolo qualsiasi comprato negli stessi giorni; sotto 0,05 è "pari". Sotto la tabella il vantaggio è tradotto in euro con le regole del Piano e messo contro i costi. Prova: `tests/prova_storico.py`. La colonna S&P è una media (prima era il valore di mezzo, sempre negativo quando gli stop sono più del 50%). Un anno con pochi giorni non conta come anno.

**In evidenza, 26/12/2026.** Con i bilanci letti le azioni DA VALUTARE sono diventate 53 (70 hanno la figura e i bilanci, 17 restano sotto 70 punti). Il titolo della sezione dice quanti passano il primo filtro; ogni riquadro mostra "Occhio" se la società vende in perdita, ha ricavi in calo, i conti entro 14 giorni, la data dei conti da verificare o oscillazioni sopra il 5% al giorno (`deboli`). Più di 20 segnali lo stesso giorno non sono "Nuovi". La regola del segnale non è cambiata: prima di cambiarla va provata sullo storico.

**Sequenza obbligatoria dei controlli (dal 26/12/2026).** Chiesta dall'utente: le incongruenze le deve trovare il controllo, non lui.

1. Ogni notte, prima del giro a caso, `scanner/coerenza.py` rifà i conti dai dati grezzi e li confronta con quelli dell'app: prezzi fermi o indietro, prezzo diverso dal grafico, bilanci o calendario mancanti, salto improvviso dei DA VALUTARE, tabelle dei segnali diverse dal registro, indice misurato su date diverse, rendimenti impossibili, storico con misure non confrontabili. Poi il giro a caso confronta etichetta e punteggio dell'app con quelli del programma e guarda anche il riquadro dello storico. Se qualcosa non torna arriva un messaggio Telegram con scritto cosa.
2. Prima di pubblicare: tutte le prove passano, altrimenti non si pubblica.
3. Dopo aver cambiato un calcolo: si leggono i numeri veri e si rifà il conto a mano su almeno un caso.
4. Ogni errore nuovo trovato da chiunque diventa un controllo in più in `tests/prova_coerenza.py`.

**Prova dal vivo.** Una sola misura in tutta la sezione, la media (prima la tabella in alto usava la mediana e il testo sotto la media: −2,67 e −2,2 per la stessa cosa). L'indice si misura sulle stesse date del titolo, non sullo stesso numero di sedute, perché le Borse hanno feste diverse. Per un giudizio servono 20 giorni diversi di segnali (prima 5, troppo pochi).

**Correzioni del 26/12/2026, sera.**

- **Notizie di omonimi.** Per i nomi che sono anche altro (Leonardo, Ferrari, Generali, Apple, Lazio...) valgono solo i titoli che parlano di affari, o di una fonte finanziaria; se il nome è attaccato a un cognome si parla di una persona e si scarta. Se un nome mai visto dà meno di un titolo su tre che parla di affari, il filtro si accende da solo (`AMBIGUI`, `PERSONE`, `AFFARI`, `persona`). Una sola parola del nome non basta più senza contesto. Scartati anche certificati e pagine fisse. Provato su 119 società vere.
- **Candele.** Sotto 0,6 volte l'oscillazione media niente figure (gli ETF poco scambiati ne disegnavano per caso). Martello solo dopo un ribasso, stella cadente solo dopo un rialzo. Nomi tagliati a parola intera.
- **Grafico intero per tutti.** I titoli fuori dai primi avevano solo 60 giorni. Ora la storia sta in `data/s/TICKER.json` e si scarica aprendo la scheda.
- **Borse.** Amsterdam non si chiama più Parigi. Le feste di 16 Borse, dai calendari Euronext e Cboe Europe, sono uguali nell'app e nel programma (`MKT_DAYS`, `CHIUSO`): prima il 25 dicembre contava come giorno di borsa.
- **Calcio.** Juventus, Lazio, Manchester United, Borussia Dortmund, Ajax e Celtic sono nell'elenco, con un avviso. Il "balzo del lunedì" si vede in Italia (Lazio 1,6% contro 0,9% degli altri giorni, Juventus 0,8 contro 0,6), quasi per niente altrove.
- **Il giro notturno era cieco.** Da quando la copia personale ha la porta, il controllo si fermava lì e diceva che andava tutto bene. Ora entra, apre **tutti** i titoli e se non ne trova dà errore. Conta anche grafici corti, prezzi indietro e nomi tagliati.
- **Bilanci: il giro a vuoto.** Un titolo mai letto ha un punteggio provvisorio più alto: entrava in elenco, veniva letto, scendeva e al suo posto ne entrava un altro mai letto. Risultato: sempre 121 azioni su 415 senza bilanci. Ora `data/aziende.json` ricorda per 12 giorni i dati di chi è già stato letto e la lista dei prossimi 250 da leggere (`con_memoria`, `memoria`, `prossimi`). I titoli letti solo perché li segui tu non ci finiscono.

**Ordine delle liste, 27/12/2026.** Diario › Watchlist, Prova e Operazioni hanno «Ordina»: aggiunti di recente (come prima), nome, variazione di oggi, più vicini all'avviso, risultato, prima le aperte, oppure «A mano». A mano le schede diventano righe basse: si trascina la maniglia o si usano le frecce, poi Fatto. La scelta sta in `plan.ord`, quindi segue sincronizzazione e copia dei dati. Un titolo nuovo entra in cima. Prova: `tests/prova_ordine.py`.

**Privacy e condizioni, 27/12/2026.** Una sola voce in Impostazioni con quattro schede: Privacy, Termini, Rimborsi, Responsabilità (`LEGAL`, `openLegal(scheda)`). In cima tre righe, sotto i dettagli chiusi. Ha assorbito «Avvertenze e fonti». Le due edizioni hanno testi diversi: la pubblica non nomina servizi che non usa. Nella pubblica l'avviso iniziale porta alle condizioni, e ricompare se cambia `LEGAL_VER`.

Prima di vendere mancano, da scrivere con un legale: nome e contatto di chi vende, partita IVA, prezzo e rinnovo, recesso (funzione di recesso nell'app se si vende senza store) e rimborsi, legge e reclami. I testi di oggi valgono per una prova gratuita.

**Prezzo, cassa libera e settore: provati, non entrano nel punteggio (27/12/2026).** 816 società americane, dal 2018, rendimento a 60 sedute contro la media delle altre. Regole scelte prima di guardare i risultati (`prova_bilanci.py`).

- Regola di oggi (ENTRA con i bilanci): +0,78 punti, batte la metà nel 51,9% dei casi, 7 anni buoni su 9.
- La stessa con i quattro controlli nuovi al posto dei bilanci (`entra_n`): −0,60 punti, 49,7%, 4 anni su 9. Peggiora.
- Solo «a buon prezzo» (`entra_v`): −0,40. Solo «margine sopra il settore» (`entra_s`): −0,03.
- Solo «molta cassa libera» (`entra_l`): +0,50, 54,2%, 6 anni su 9, ma −8 punti nel 2020. Da ricontrollare ogni mese, non basta per cambiare.
- I segnali tecnici che i bilanci di oggi scartano (`entra_x`): −1,44 punti, 46,7%. Quindi il filtro attuale serve.

Limite: mancano le società fallite o acquisite, e provando tante regole una buona per caso capita.

**Confronta con altri broker, 27/12/2026.** Pulsante in Costi e tasse, Regole del trading e Controllo, solo se comprare e vendere costa più dell'1% (non una soglia in euro: 5 € su 10.000 non sono tanti). Apre lo stesso ordine con i cinque broker, in ordine alfabetico, senza link e senza compensi (`cfrBtn`, `cfrOpen`). Dice anche quando cambiare non serve, perché conta l'importo.

### Grafico: oggi, 5 anni e tutto lo storico (28/12/2026)

- **1G per ogni titolo che apri:** il giro rapido scarica la giornata anche per gli ultimi 6 titoli aperti, non solo per quelli seguiti. Compare da sola a scheda aperta.
- **5A e Tutto:** `scanner/lungo.py` legge tutta la vita in borsa del titolo. Cinque anni con una chiusura a settimana; «Tutto» al massimo 520 punti, con massimo e minimo sempre inclusi. Dividendi inclusi. Fasce rosse: 2000, 2008, Covid, 2022 (dal massimo al minimo dell'S&P 500). Prima dell'arrivo dei dati il pulsante «Tutto» non c'è.
- **Dove stanno i dati:** un documento per titolo privato su Supabase (`extras/lungo-SIGLA`), scaricato solo quando apri la scheda. Fino al 30/12/2026 solo i titoli aperti o seguiti, poi anche tutti gli altri del Radar, pochi per giro; si rileggono ogni 6 giorni. Prima, «Tutto» mostrava solo un anno.

### Ricerca in alto e parole semplici (28/12/2026)

La ricerca sta in cima al Radar. Mentre si scrive, il resto della pagina si nasconde e i risultati compaiono subito sotto; i filtri accesi non tolgono risultati; ✕ o il tasto indietro riportano alla pagina di prima. Nei testi: punteggio, punto d'ingresso, slancio, "Ultima settimana" al posto di score, setup, momentum, "Ultimi 1S". La riga "Milano in euro" dice da quale chiusura parte la percentuale, perché Milano e New York hanno festivi e orari diversi. Regola: ogni schermata si guarda con gli occhi di chi apre l'app per la prima volta (`tests/prova_ricerca.py`).

### Studia l'ETF (27/12/2026)

Nella scheda di un ETF: **Cosa c'è dentro** (azioni/obbligazioni, primi dieci titoli, settori, quanti euro su 1.000 vanno nel primo, avviso se somiglia a un ETF che segui già) e **Nel momento peggiore** (calo più forte con i dividendi, tempo per recuperare, chi l'ha tenuto cinque anni per ogni giorno d'ingresso possibile). In **Confronta due ETF** ci sono i titoli in comune e il calo più forte. Lo scanner (`dentro.py`) legge pochi ETF per giro, prima quelli che segui, e li rilegge ogni due settimane; dati privati in `extras/dentro`, solo per uso personale. Limiti: niente Paesi (la fonte non li dà), somiglianza misurata solo sui primi dieci titoli, e quasi tutti gli ETF europei sono nati dopo il 2008: la scheda lo scrive.

### Conti rifatti da zero (27/12/2026)

`tests/prova_conti.py` rifà ogni calcolatore con un secondo programma e altri metodi, su più di mille casi a sorte, a ogni prova prima di pubblicare. Corretto in quell'occasione:

- **Tassa sugli acquisti di azioni italiane (Tobin tax):** mancava. `tobP(data)`: 0,1% fino al 2025, 0,2% nel 2026, 0,4% dal 2027. Il 2027 è confermato: legge di bilancio approvata in via definitiva dal Senato il 29/12/2026 (0,4% in borsa, 0,8% fuori borsa, non usato). Vale per società con sede in Italia oltre 500 milioni, solo su chi compra, non su ETF e titoli di Stato.
- **Tasse sugli acquisti degli altri Paesi (29/12/2026):** tabella `TOB`: Francia 0,4% e Spagna 0,2% (società oltre 1 miliardo), Regno Unito 0,5%, Irlanda 1% (oltre 1 miliardo). Decide la sede (prime due lettere dell'ISIN), non la Borsa. Compare in Calcola › Controllo, nel calcolo della posizione e nel conto di pratica. **Non si aggiornano da sole**: le cambia la legge. Il controllo notturno avvisa il lunedì se nessuno le riguarda da più di sei mesi (`TASSE_VISTE` in `scanner/coerenza.py`). Non contate: società estere comprate a New York, fuori borsa. Il valore della società non è controllato: per quelle piccole il costo mostrato può essere più alto del vero.
- **BTP sopra 100:** la perdita a scadenza riduceva la tassa sulle cedole. Non è ammesso: cedole e perdite sono redditi diversi per il fisco. Ora la tassa è piena e la perdita è scritta a parte.
- **ETF:** le commissioni non riducono la tassa sul guadagno.
- Giorni del rateo contati interi (il cambio dell'ora spostava qualche millesimo), numero di azioni quando la divisione è esatta, avviso di rischio uguale ovunque (2%).

**Come guadagna l'app: decisioni del 27/12/2026.**

- **Versione gratuita:** link pagati ai broker, pronti ma spenti (`AFF`). Per accenderli: contratti, partita IVA, `LEGAL_VER` nuovo. Regole nel commento sopra `AFF`; `tests/prova_pubblica.py` le controlla.
- **Parte a pagamento:** da decidere con la prova di gennaio. Nelle domande c'è «Per quale parte pagheresti?». Restano gratis per tutti il Controllo prima di comprare, i costi e l'esportazione dei propri dati: non si fa pagare la sicurezza e non si tengono in ostaggio i dati.
- **Licenza col marchio del cliente:** senza link pagati. Dal 27/12/2026 c'è la copia dimostrativa in `/radar/demo/` con il marchio inventato «Studio Esempio». Per un cliente: cartella `marchi/NOME/` con `marchio.json` (nome, motto, colori, logo, prefisso dell'archivio, contatti: whatsapp e telefono solo cifre, email, orari; quelli vuoti non compaiono), `python tools/icone_marchio.py marchi/NOME`, poi `python tools/pubblica.py DEST marchi/NOME`. In queste copie niente domande di prova e niente link ai broker; c'è «Manda un riepilogo»: il cliente sceglie cosa mettere, vede il testo, lo corregge e lo invia lui. Chi lo riceve diventa responsabile di quei dati: va scritto nel contratto.
- Un blocco scritto solo nell'app si aggira, perché il codice è leggibile. Il pagamento vero passa dallo store o da un controllo su un server: si costruisce dopo aver scelto dove si vende.

### Controllo dal video (28/12/2026)

- **Gli anni passati non si salvavano:** l'archivio accetta solo le raccolte scritte in `supabase/setup.sql` e `lungo` non c'era. Ora gli storici stanno in `extras`. `tests/prova_registri.py` blocca la pubblicazione se il codice usa una raccolta non ammessa, e il controllo della notte avvisa se gli storici restano fermi.
- **Intro:** fondo e bordi dello stesso nero delle barre del telefono (#0b0b0d) in tutte le animazioni, lampo compreso.
- **Riquadro attorno all'icona all'avvio:** è l'icona installata il 16/12 (#111114). Quella giusta è online dal 23/12: arriva quando Chrome aggiorna l'app installata, o reinstallandola.
- **Elenco dei titoli in parole comuni**, niente quadrato azzurro al tocco, punto verde solo per i prezzi in diretta.
- **Tokyo e Hong Kong senza la chiusura di oggi:** la fonte dava gli scambi ma non il prezzo e il controllo confrontava solo i titoli fra loro. Ora un giorno con scambi e senza prezzo si ricostruisce dalle barre orarie (`SENZA_CHIUSURA`), per ogni Borsa. Può scostarsi di pochi millesimi dalla chiusura ufficiale, che la sostituisce appena arriva.

### Fin dove può arrivare, e la pagella (29/12/2026)

- **Cosa dice:** nella scheda di ogni titolo o ETF, la fascia di prezzo più probabile fra una settimana (5 sedute) e un mese (21), e quanto diventerebbero i tuoi soldi. Non dice se salirà.
- **Calcolo:** `scanner/fascia.py`. Oscillazione delle ultime 250 sedute chiuse (40% e 30% medie che pesano di più il periodo recente, 30% tutto l'anno, salti smussati), moltiplicata per i gradini di `TAB`, diversi per sei fasce di oscillazione. Lo scanner scrive l'oscillazione in `vg`; l'app usa la stessa tabella (un test le confronta).
- **Prova sul passato:** 857 titoli ed ETF, regola imparata fino al 2018, provata su circa 300.000 casi dal 2019. Promesso 90 su 100: riuscito 89,5 a una settimana e 88,6 a un mese. Promesso 50: 48,4 e 47,9. Sbaglia nei crolli: previsioni a un mese di febbraio 2020 riuscite 21 su 100, febbraio e marzo 2025 circa 76. Mancano le società fallite.
- **Pagella dal vivo:** `data/previsioni.json` tiene le previsioni in attesa, `data/pagella.json` il riassunto che legge l'app. Una previsione scritta non si cambia e si misura una volta sola; un titolo sparito finisce fra i «persi». Solo titoli già pubblici. Il controllo della notte avvisa se, dopo 20 giorni diversi, il 90 promesso esce da 80-97.
- Prova: `tests/prova_fascia.py`.

**Assistenza nella copia dei consulenti, 29/12/2026.** Impostazioni › «Parla con il tuo consulente»: WhatsApp, chiamata, mail e «Manda un riepilogo». Nella demo i pulsanti dicono che è una dimostrazione. Nell'app personale non c'è.

### Mercati e conto di pratica (29/12/2026)

- **Mercati** (scheda nel Radar, chiusa): indici, materie prime e valute da `scanner/mercati.py` → `data/mercati.json`; cripto dall'elenco. Solo da guardare: niente CFD, niente segnali. Le variazioni delle materie prime si calcolano sul contratto in uso confrontato con se stesso (la serie continua salta da una scadenza all'altra); se non si riesce, non si mostrano. La variazione a un anno resta sulla serie continua. Se la fonte salta la chiusura di un indice si usa l'ultima barra oraria (con il fuso di quella Borsa).
- **Conto di pratica** (Diario › Prova): soldi finti, 10.000 € o la cifra scelta (`plan.praC`). Si compra ai prezzi veri, non più di quanto c'è; «Vendi» chiede conferma e mette l'operazione in `plan.paperCh` (ultime 60) con commissioni del broker scelto, Tobin tax e tasse stimate (26%, cripto 33%; per gli ETF le commissioni non riducono la tassa).
- Prova: `tests/prova_mercati.py`.
- **Cerca cosa comprare (29/12/2026):** nel conto di pratica c'è la stessa ricerca del Radar (`trovaItems`, `trovaTesto`, `trovaRk`): nome, sigla, ISIN, più parole in qualunque ordine, e parole di tutti i giorni (`SINO`: oro, petrolio, cripto, mondo…). Trova l'elenco, tutti i titoli analizzati (`data/index.json`) e l'elenco di Trade Republic. Un titolo mai letto resta «In attesa del prezzo» (`plan.paperAtt`) e si compra da solo al primo prezzo. Prova: `tests/prova_pratica.py`.
- **Mercati ogni pochi minuti, con il controllo (29/12/2026):** `mercati_vivi` nel giro rapido scrive in `quotes/mercati` prezzo, chiusura ufficiale prima e ora (`vivo`), circa ogni tre minuti nei giorni di borsa. L'app mostra il più recente e l'ora accanto. A ogni scansione `verifica` confronta ogni mercato con un testimone nella stessa seduta: indici e materie prime con un fondo che li segue (`TESTE`, soglie misurate su sei mesi), valute con i cambi della BCE. Se non torna: «da verificare» nell'app e avviso dal controllo della notte. FRED non risponde dai server di GitHub; Twelve Data dà le materie prime solo a pagamento.

### Da tenere d'occhio (29/12/2026)

- **Termometro della paura** (VIX): calmo sotto 18, nervoso da 18, agitato da 25. Provato sull'S&P 500 dal 1998: calo oltre il 3% nella settimana dopo 4, 14 e 27 volte su 100; oltre il 5%: 1, 3 e 12. Anche da agitato la settimana mediana è positiva: serve a sapere quanto si rischia, non a vendere. Si aggiorna ogni tre minuti circa (`quotes/mercati`, `^VIX`).
- **Cinque temi** (`scanner/temi.py` → `data/temi.json`): AI e chip, tassi, guerre e petrolio, Cina, banche. Ognuno è misurato con un fondo: «si muove forte» se in 5 sedute va nel verso cattivo oltre 1,65 volte il suo normale. Notizie da Google News degli ultimi due giorni; se il titolo parla di voci, fonti o ipotesi porta «Non confermata» (al massimo due per tema).
- **Avviso** su Telegram e telefono quando il VIX arriva a 25, una volta sola; torna a poter avvisare dopo essere sceso sotto 20.
- Calendario: aggiunti i dati sul lavoro USA 2027 (BLS). Prova: `tests/prova_temi.py`.

**Radar in tre pagine (29/12/2026).** Sotto la ricerca ci sono tre pulsanti: **Oggi** (in evidenza, per te oggi, appuntamenti), **Mercato** (com'è la borsa, da tenere d'occhio, mercati) e **Titoli** (elenco con filtri, come leggere i segnali, prove sui segnali). L'app si apre sempre su Oggi; il tasto indietro torna a Oggi, poi chiede se uscire. La ricerca funziona da ogni pagina. Il VIX sta solo nel termometro della paura: se il termometro manca, torna nella scheda della borsa. Prova: `tests/prova_radar.py`.

**Cosa può muoverlo adesso (29/12/2026).** Il rosso «Può muoversi molto» ora richiede un fatto misurabile: movimento doppio del normale, conti entro 3 giorni, oppure almeno due notizie pesanti sullo stesso argomento mentre se ne parla molto più del solito. Una causa o un'acquisizione da poco (meno di un ventesimo di un giorno di scambi, e sotto i 10 milioni) non conta: `newsSoldi`, `newsPiccola`, etichetta «Cifra piccola per questa società». In cima stanno le notizie che spiegano l'etichetta. «Cause e regole» si chiama «Cause e indagini», «Niente di particolare» si chiama «Nessun segnale dal grafico». La cronaca locale (rapine, bancomat) è esclusa in `scanner/notizie.py` (`CRONACA`). Azioni: notizie sulla società. ETF: notizie e appuntamenti di tutto il mercato.

**Notizie filtrate (29/12/2026).** `livello()` in `scanner/notizie.py`: 2 = fatto che riguarda l'azienda, 1 = commento sul prezzo (si mostra solo se non c'è quasi altro), 0 = scartata (annunci di lavoro, mostre, premi, cronaca, sport per Ferrari e squadre, videogiochi, serie tv). Metà dei sei posti va ai fatti grossi degli ultimi 7 giorni, il resto ai più freschi. «Se ne parla molto più del solito» conta solo i fatti. Provato sui titoli veri di circa 25 società. Nelle carte in evidenza «Nuovo» è diventato «In lista dal GG/MM»: il giorno in cui il titolo ha passato il filtro.

**Le scelte del Radar, in prova (30/12/2026).** Riquadro in cima a Radar › Oggi, solo nell'edizione personale. `scanner/scelti.py`, dati privati in `extras/scelti`, prova `tests/prova_scelti.py`.
- **Regola:** fra le azioni americane ed europee che si muovono fra l'1% e il 3% al giorno, le tre salite di più nell'ultimo anno (senza l'ultimo mese) in rapporto a quanto ballano. Niente scelte se il mercato è ribassista. Durano 21 sedute.
- **Esame:** 822 azioni, 416 mila casi dal 2010. In 21 sedute +2,0 / +2,0 / +2,2% contro +0,8 / +1,1 / +0,8% della media (2010-15, 2016-20, 2021-26); meglio del titolo di mezzo 53-56 volte su 100; oltre −10% 8-12 volte su 100. La vecchia regola, ridotta ai primi tre, valeva una moneta (48-49). Una macchina addestrata sugli stessi dati (13-14 anni in avanti) non ha fatto meglio: +1,05% contro +1,05% dal 2020. Limiti: solo titoli ancora quotati, costi esclusi, molte varianti provate.
- **Controlli** (non provati sul passato): conti entro 7 giorni, bilanci, analisti, notizie e voci cattive, Trade Republic, titoli che si muovono insieme. Gli scartati si seguono lo stesso, per sapere se scartarli è servito. Se manca un controllo si aspetta il giro dopo.
- **Per una settimana** (`candidati_sett`, dati in `extras/scelti` › `sett`): fra il quinto più forte dell'anno, chi è sceso di più in 5 sedute. Tre insieme, per 5 sedute. Esame su 13 metodi: +0,33/+0,43/+0,64% contro +0,16/+0,30/+0,17%, meglio del titolo di mezzo 51-54 volte su 100; i costi su importi piccoli mangiano il vantaggio.
- **Ordine:** 1ª, 2ª, 3ª per forza del calcolo al momento della scelta. ISIN da copiare sotto ogni titolo.
- **Studio di ogni sera:** diario delle scelte contro il titolo di mezzo, con la causa; gara fra nove metodi (venti titoli a testa, dopo 1, 5 e 21 sedute: circa 180 casi al giorno). Un metodo diventa sfidante solo con 60 giorni misurati e un vantaggio netto, poi serve l'esame sul passato: la regola non cambia da sola.
- **Se un giorno si vende:** scegliere titoli per il pubblico è una raccomandazione di investimento, con obblighi di trasparenza (MAR art. 20). Prima serve un legale.

**Conferma prima di togliere (30/12/2026).** Ogni × e ogni «Togli/Elimina» (prova, acquisti in attesa, watchlist, avvisi, operazioni, BTP) apre una domanda che dice cosa stai togliendo; «Tieni», il tasto indietro o un tocco fuori lasciano tutto com'era. Quello che togli resta 30 giorni in «Tolti di recente», in fondo alla stessa pagina: «Rimetti» lo riporta uguale (`plan.cest`, al massimo 30 voci, `delChiedi`, `cestRimetti`). Un pulsante nuovo che toglie qualcosa va messo in `DEL_S`: se lo si dimentica `tests/prova_cestino.py` fallisce.
- **Acquisto di prova con un'altra data:** dopo aver scelto il titolo, «Comprato un altro giorno?». Il prezzo è la chiusura di quel giorno e si può cambiare.
- **Cinque ETF da confrontare:** se gli altri sono partiti tutti lo stesso giorno, quello che manca torna con quella data («Rimetti VNGA60 dal …»), così il confronto è alla pari.

**Seguire e tenere a distanza (31/12/2026).** Esame su 831 azioni dal 2009, tre periodi (2010-15, 2016-20, 2021-26), venti varianti della regola «Da valutare».
- **Cosa non sappiamo fare:** la parte grafica di «Da valutare» batte il titolo di mezzo 50-51 volte su 100, circa +0,3% in 21 sedute. Aspettare la risalita o segnalare i nuovi massimi non aiuta. Con S&P sotto la media lunga i segnali non rendono meno in assoluto (+2,0/+0,1/+1,2% contro +1,3/+1,0/+1,0%): per questo niente «stare fermi», solo un avviso.
- **Cosa sappiamo fare:** misurare il rischio. Fra i più scambiati, il 2% che balla di più ha toccato −10% entro un mese 41/40/53 volte su 100, un titolo qualunque 13/13/16, i venti più tranquilli 3/5/6. Rendimento medio simile. Sotto la media a 200 giorni: rendimento uguale, cali forti 12/11/14 contro 7/8/10.
- **«A rischio»** (terza voce delle scelte, `turbolenti` e `allerta` in scelti.py, `lon` in extras/scelti): i cinque più agitati fra i 500 più scambiati, comprabili su Trade Republic. Ogni sera si segnano venti agitati, venti a caso, venti tranquilli e dopo 21 sedute si conta chi ha toccato −10%: l'app mostra i risultati veri da 20 casi in su.
- **Rischio in vista:** «Rischio basso/medio/alto» in ogni riga della lista e in «In evidenza» (stessa tabella `RISK`). In evidenza ordina per forza dell'anno.
- **Stato del mercato:** cambia solo quando l'S&P passa la media a 200 giorni di almeno il 2% (`MARGINE`, `in_discesa`): 1,6 cambi l'anno invece di 5,5.
- **Da riguardare a fine gennaio:** i segnali con punteggio da 80 in su (55 su 100 contro 43, ma su 6 giorni).

**Notte degli esami (31/12/2026).** Domanda: come sapere se un titolo è da seguire o no?
- **Sei conferme indipendenti** (`scanner/prova_conferme.py`, workflow `conferme.yml`, ogni tre mesi): forza dell'anno, cassa libera sul prezzo, utili in crescita, reazione agli ultimi conti, cassa sulle attività, niente azioni nuove. Scelte prima di vedere i risultati; 832 società americane, 409 mila casi, solo dati già depositati. **Sul rendimento non reggono:** con l'80% o più delle conferme, in 21 sedute +0,41% nel 2011-15 ma −0,53% nel 2016-20 e −0,10% nel 2021-26. Non sono entrate nell'app come segnale. **Sul rischio sì:** hanno toccato −10% in un mese 24/28/46 volte su 100 con zero conferme, 10/16/20 con sei. Ma il secondo esame (stesse società, a parità di quanto ballano) dice che quasi tutto il merito è dell'oscillazione: aggiungere bilanci e conferme al numero del rischio non lo migliora (0,7561 contro 0,7572). Dopo 12 mesi: fra i più calmi con molte conferme in perdita 16/25/39 su 100 e oltre −30% 1/2/5; fra i più agitati con poche conferme 44/39/54 e 22/20/33.
- **Nuovo numero del rischio** (`rischio` in scelti.py, campo `rk`): da quanto il titolo si è mosso in 21, 63 e 252 sedute. Imparato fino a un anno e misurato sull'anno dopo, 423 mila casi: detto 5/8/17/24/34/44/59, successo 5/8/19/27/36/45/55. VIX, distanza dal massimo, beta e altri dieci dati non lo migliorano: lasciati fuori. Gli ETF restano sulla tabella `RISK`. «A rischio» registra anche il numero detto, così si confronta con quello che succede; `coerenza.py` avvisa se sbaglia di oltre 20 punti.
- **Stime degli analisti** (`leggi_stime`): ogni sera, per i 400 titoli più scambiati, utile previsto per l'anno prossimo oggi e 60 giorni fa. Primo indizio, un mese solo e 2.630 aziende: stime tagliate 40 volte su 100 meglio della media, alzate 55. Gareggiano come «Stime alzate» e «Stime tagliate»; lo storico non si trova gratis, quindi si costruisce da qui.
- **Riga del rischio in cima alla scheda** (`risLine`, 1/1/2027): cosa è successo dopo 12 mesi ai titoli con lo stesso rischio, nel bene e nel male. 391 mila casi, 827 azioni dal 2010. Perdite oltre il 30%: 4/8/15/26 su 100 (fasce fino a 10, 11-20, 21-39, da 40). Guadagni oltre il 30%: 17/24/34/39. Essere semplicemente in perdita dopo un anno invece cambia poco (34/38/38/44): per questo la riga non dice «in perdita una volta su due». Mancano le aziende fallite, quindi le perdite vere sono un po' di più.
