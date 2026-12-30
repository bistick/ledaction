# LED Action per Home Assistant (B.K. Light ACT1033 / ACT1025 / ACT1026)

[![Apri in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=bistick&repository=ledaction&category=integration)

Integrazione custom per **Home Assistant** (compatibile **HACS**) per trasformare il pannello LED Bluetooth venduto da **Action** (*B.K. Light ACT1033 64×16*, *ACT1025 64×16* e *ACT1026 32×32*, rilevato come `LED_BLE_*`) in un **pannello informativo domestico locale**, senza cloud e senza usare l'app *iPixel Color*.

Funziona direttamente tramite:
- l'adattatore **Bluetooth integrato** di Home Assistant, oppure
- qualsiasi **ESPHome Bluetooth Proxy** in casa (consigliato se il pannello è lontano dal server HA).

![Anteprima layout pannello LED Action](docs/preview.png)

## Funzionalità principali

- **Carosello informativo automatico** con aggiornamento intelligente (invia un nuovo frame via BLE solo quando i pixel cambiano davvero — deduplica SHA-256).
- **7 layout nitidi in pixel art** (font bitmap custom `3×5`, `5×7`, `6×10` e icone multi-colore senza sfocature):
  - `clock`: orologio grande `HH:MM`, giorno/data in italiano e barra dei 7 giorni della settimana.
  - `clock_temp`: orologio a sinistra + temperatura interna/esterna colorata automaticamente in base ai gradi.
  - `weather`: icona meteo automatica dallo stato `weather.*` di HA + temperatura + umidità.
  - `sensor`: icona pixel-art + etichetta + valore (con colori dinamici a soglia `thresholds`).
  - `dual_sensor`: due righe compatte sovrapposte (es. `PV` / `USO` oppure `IN` / `OUT`).
  - `progress`: barra di progresso con icona (es. batteria accumulo/auto, serbatoio, volume).
  - `text` / `alert`: messaggi liberi o avvisi prioritari con bordo colorato e ritorno automatico al carosello.
- **Notifiche prioritarie** (`ledaction.notify`): interrompono il carosello per N secondi e poi lo ripristinano da sole. Supportano sia rendering PNG nitido sia **scorrimento nativo hardware** del pannello (protocollo `type-4` verificato).
- **Anteprima Live su dashboard** (`image.*_anteprima`): replica in alta risoluzione con effetto matrice LED esattamente ciò che il pannello sta mostrando.
- **Controlli nativi Home Assistant**:
  - `light`: accensione/spegnimento e luminosità hardware (`1–100%`).
  - `switch`: rotazione automatica ON/OFF.
  - `select`: blocca una pagina specifica oppure torna in `auto`.
  - `number`: durata rotazione pagine (`3–300 s`).
  - `button`: precedente, successiva, aggiorna ora, chiudi notifica.
  - `sensor`: stato connessione BLE, pagina corrente, latenza invio frame (ms).
- **Discovery Bluetooth automatica** e **configurazione da interfaccia** (sensori rapidi o JSON personalizzato).

## Installazione in Home Assistant

### Metodo 1: HACS (consigliato)
1. Clicca sul badge **Open in HACS** in alto (oppure apri **HACS → menu `⋮` → Repository personalizzati**, aggiungi `https://github.com/bistick/ledaction` come categoria **Integrazione**).
2. Installa **LED Action (B.K. Light ACT1033)** e riavvia Home Assistant.
3. Vai in **Impostazioni → Dispositivi e servizi**. Se il pannello è acceso ed entro portata Bluetooth, comparirà automaticamente come **Pannello LED Action** (`LED_BLE_*`). Altrimenti clicca **+ Aggiungi integrazione → LED Action**.

### Metodo 2: Copia manuale
1. Copia la cartella `custom_components/ledaction` dentro `/config/custom_components/ledaction` del tuo Home Assistant.
2. Riavvia Home Assistant e configura il pannello in **Impostazioni → Dispositivi e servizi**.

> **Nota importante:** scollega l'app ufficiale *iPixel Color* dallo smartphone prima di configurare Home Assistant — il pannello accetta una sola connessione Bluetooth alla volta.

## Servizi disponibili

- `ledaction.play_animation` — genera e carica una scena **GIF animata nativa** nella memoria del pannello (`doorbell`, `on_air`, `fireworks`, `vacuum`, `window_alert`, `aurora`, `matrix`), con testo opzionale, durata (`0` = persistente) e velocità.
- `ledaction.notify` — mostra una notifica temporanea (`message`, `duration`, `icon`, `color`, `accent_color`, `scroll`, `effect`).
- `ledaction.set_pages` — imposta e salva in memoria persistente la lista delle pagine del carosello.
- `ledaction.show_sensor` — visualizza una scheda sensore al volo.
- `ledaction.send_text` — invia testo libero (PNG nitido o `native_scroll: true`).
- `ledaction.send_image` — ridimensiona e invia un file immagine locale.
- `ledaction.clear_notification` — chiude subito un avviso attivo.

Trovi esempi completi pronti da copiare in:
- [`examples/automations.yaml`](examples/automations.yaml)
- [`examples/dashboard_card.yaml`](examples/dashboard_card.yaml)

## Icone integrate

- **Meteo**: `sun`, `moon`, `partly_cloudy`, `cloud`, `rain`, `storm`, `snow`, `fog`
- **Casa / Energia / Avvisi**: `clock`, `thermometer`, `humidity`, `solar`, `power`, `battery`, `home`, `car`, `wifi`, `bell`, `alert`, `mail`, `calendar`, `trash`, `music`, `youtube`, `heart`, `check`, `cross`, `washing`, `arrow_up`, `arrow_down`

## Tool CLI di test (Windows / Linux / macOS)

Puoi generare anteprime offline o testare il pannello direttamente da PC senza Home Assistant:

```bash
# Genera un foglio PNG con tutti i 7 layout 64x16
python tools/test_panel.py preview --demo-sheet --out demo_sheet.png

# Cerca il pannello via Bluetooth e scopri il MAC
python tools/test_panel.py scan

# Invia un testo scorrevole nativo o imposta la luminosita
python tools/test_panel.py send --address AA:BB:CC:DD:EE:FF --text "CIAO HA!" --native-scroll
python tools/test_panel.py send --address AA:BB:CC:DD:EE:FF --brightness 40
```

## Crediti protocollo

Il protocollo BLE (`FA02` write / `FA03` notify, handshake con matching resiliente agli ACK `ACT1025`/`ACT1033`/`ACT1026`, frame PNG con CRC32 e testo nativo `type-4`) deriva dal lavoro open-source della community:
- [Pupariaa/Bk-Light-AppBypass](https://github.com/Pupariaa/Bk-Light-AppBypass)
- [DigitalRebelSVK/bklight-esp32-clock](https://github.com/DigitalRebelSVK/bklight-esp32-clock)
- [sphings79/ha-ble-led-pixel-display](https://github.com/sphings79/ha-ble-led-pixel-display)
