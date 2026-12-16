# Sicurezza di TradingRadar

Questo documento dice cosa protegge l'app, cosa devi fare tu e cosa NON è coperto.

## Cosa è protetto
- **Dati privati**: diario, posizioni, watchlist e piano stanno solo nel tuo Supabase, mai nel sito pubblico. Sul sito pubblico (`market.json`) ci sono solo dati di mercato generali.
- **Accesso al database**: ogni riga è legata al tuo codice personale (almeno 20 caratteri casuali) e il database rifiuta chi non lo conosce. Il codice viaggia in un'intestazione della richiesta, non nell'indirizzo, quindi non finisce nei log. Sono ammesse solo le raccolte previste, con limiti di dimensione; il ruolo `authenticated` non ha accesso.
- **Iniezione di codice (XSS)**: ogni testo che arriva da fuori viene reso innocuo prima di apparire; test con dati ostili superati. Sul sito pubblicato in più c'è una Content-Security-Policy che consente solo gli script esatti del sito e le connessioni a questo sito e a Supabase.
- **Clickjacking e referrer**: la pagina si svuota se aperta in un iframe altrui e non invia il referrer; `robots.txt` e `noindex` chiedono ai motori di ricerca di non indicizzarla.
- **Blocco con PIN sul dispositivo** (Impostazioni › Sicurezza): PIN con hash PBKDF2 (250.000 giri), pausa crescente dopo 3 errori, blocco automatico, cancellazione dei dati locali.
- **Segreti**: stanno solo in GitHub Secrets; nei log pubblici non compaiono token né watchlist.
- **Workflow**: permessi minimi dove possibile, solo azioni ufficiali GitHub, nessun trigger da pull request, Dependabot propone gli aggiornamenti delle azioni ogni mese.

## Cosa devi fare tu (10 minuti, una volta)
1. **Verifica in due passaggi** (meglio una passkey) su GitHub, Supabase e sulla email con cui li hai creati. È la difesa più efficace.
2. In Supabase: Authentication › Sign In / Providers › **disattiva "Allow new users to sign up"** e non usare mai la chiave `service_role` (o "secret") da nessuna parte.
3. In GitHub: Settings › Actions › General › **"Fork pull request workflows"**: lascia attivo il blocco dei segreti per i fork; non aggiungere collaboratori.
4. Non pubblicare né inviare a nessuno il **link di collegamento** del dispositivo: contiene chiave e codice personale.
5. Tieni il **blocco schermo** del telefono e del PC attivo; il PIN dell'app si aggiunge, non lo sostituisce.

## Se sospetti una fuga
| Cosa | Cosa fare |
|---|---|
| Codice personale visto da altri | Crea un nuovo codice, cambia il segreto `ROOM_CODE` in GitHub e riscollega i dispositivi. In Supabase SQL Editor: `update ar_docs set room='NUOVO' where room='VECCHIO';` per portare con te i dati. |
| Token Telegram | In BotFather: `/revoke`, poi aggiorna `TG_TOKEN`. |
| Chiave Supabase | Settings › API Keys: rigenera e aggiorna app e segreti. |
| Telefono perso | Blocca il dispositivo da remoto e cambia il codice personale come sopra. |
| Account GitHub o Supabase | Cambia password, esci da tutte le sessioni, rivedi i token. |

## Limiti onesti
- GitHub Pages non permette intestazioni HTTP: la CSP è nella pagina (meta), meno completa di una vera intestazione.
- Il PIN nasconde l'app ma **non cifra** i dati salvati nel browser.
- Chi ottiene sia chiave pubblica sia codice personale legge i tuoi dati: trattali come una password.
- Le azioni dei workflow sono indicate per versione, non fissate a un hash di commit (non era possibile verificarli da qui).
- Il repository è pubblico: chiunque vede il codice e i log di scansione (senza segreti né watchlist).
- Mai eseguito sui servizi reali (Yahoo, SEC, Supabase, GitHub) da dove è stato scritto: il primo giro in Actions è il vero collaudo.
