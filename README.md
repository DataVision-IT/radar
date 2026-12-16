# TradingRadar

App (PWA) personale: scansiona migliaia di titoli (indici USA ed europei e tutte le azioni USA liquide) e ETF di più classi di attivo (azionari, obbligazioni, oro e materie prime, immobiliare, monetario), con un Panorama che mostra quale classe è forte adesso con dati gratuiti, segnala i setup d'ingresso e quelli precoci (forza relativa, basi strette, acquisti degli insider dalla SEC, conti in arrivo), calcola la posizione dal rischio, tiene watchlist e diario sincronizzati tra i tuoi dispositivi (con tesi obbligatoria, promemoria di raffreddamento dopo una perdita e statistiche sui tuoi trade) e avvisa su Telegram.

**Per installarla segui `GUIDA.md`** (passo passo, circa 40 minuti, tutto gratuito).

Contenuto:
- `index.html`, `manifest.webmanifest`, `sw.js`, icone: l'app.
- `scanner/scan.py`: scansione completa (ogni 2 ore) e controllo rapido (`--quick`, ogni 15 minuti).
- `scanner/insider.py`: acquisti degli insider (Form 4, SEC EDGAR).
- `scanner/backtest.py`: misura sullo storico quanto hanno funzionato i setup.
- `supabase/setup.sql`: tabella dei tuoi dati, con accesso protetto dal codice personale.
- `.github/workflows/`: `scan.yml` (scansione e pubblicazione), `quick.yml` (prezzi e avvisi), `backtest.yml` (ogni domenica).
- `WORKFLOW-DA-COPIARE.txt`: gli stessi tre workflow in chiaro, se la cartella `.github` risulta nascosta al caricamento.

Non è una consulenza finanziaria. I segnali servono a scegliere dove guardare; la decisione e il rischio sono tuoi.

## Sicurezza e note legali
Leggi `SECURITY.md` (cosa è protetto, cosa fare una volta sola, cosa fare se qualcosa trapela). TradingRadar è uno strumento personale a scopo informativo: non è consulenza finanziaria e non garantisce risultati.

## Segnali di uscita
Per ogni posizione aperta nel Diario la scansione (ogni 2 ore) calcola stop mobile (dopo +1R: massimo meno 2 ATR), trend rotto (sotto SMA50: attenzione, sotto SMA200: importante), conti entro 3 giorni e tempo (oltre 60 giorni). Il risultato sta nel documento privato `extras` e compare nella scheda del Diario; Telegram avvisa una volta per motivo. Sono segnali per rivalutare, non ordini.
