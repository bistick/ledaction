# Changelog

## [1.1.0] - 2026-12-30

### Aggiunto
- **Animazioni GIF native hardware** (`ledaction.play_animation`): protocollo di upload a finestre con ACK verificato (`03 00 <00|02>`, finestre da 12 KiB, CRC32) così l'animazione gira fluida direttamente sul pannello LED senza saturare il Bluetooth.
- **7 scene procedurali in pixel-art** (`animations.py`):
  - `doorbell` (campanella oscillante con onde sonore concentriche),
  - `on_air` (spia REC pulsante + equalizzatore audio neon per call Teams),
  - `fireworks` (fuochi d'artificio multicolore con scie e testo festoso),
  - `vacuum` (robot aspirapolvere con luce frontale che spazza via la polvere),
  - `window_alert` (flussi di vento ciano e bordo d'avviso),
  - `aurora` (onde aurora RGB fluide),
  - `matrix` (pioggia digitale verde stile Matrix).
- Supporto **GIF animate** anche in `ledaction.send_image` e parametro `duration: 0` per animazioni persistenti (es. `ON AIR` finché sei in riunione).
- Nuovi flag CLI in `tools/test_panel.py`: `--animation-sheet` per anteprima storyboard e `--animation` per invio diretto.

## [1.0.0] - 2026-12-30

### Aggiunto
- Integrazione custom **Home Assistant** compatibile **HACS** (`ledaction`) per pannelli LED Bluetooth **Action B.K. Light ACT1033 / ACT1025 (64×16)** e **ACT1026 (32×32)**.
- Trasporto BLE asincrono locale (`FA02` write / `FA03` notify) compatibile sia con adattatore Bluetooth integrato sia con **ESPHome Bluetooth Proxy**, con matching ACK resiliente alle varianti di batch hardware, chunking automatico per MTU e deduplica frame SHA-256.
- Protocollo verificato per frame PNG con CRC32 e **testo scorrevole nativo hardware** (`type-4` route).
- Font bitmap pixel-art integrati (`3×5`, `5×7`, `6×10` e glifi `8×10` per lo scroll nativo) senza sfocature.
- **30 icone pixel-art** (meteo mappato automaticamente dallo stato `weather.*`, energia, casa, batteria, avvisi).
- **7 layout informativi**: `clock`, `clock_temp`, `weather`, `sensor`, `dual_sensor`, `progress`, `text` / `alert`.
- Entità Home Assistant native: `light` (ON/OFF + luminosità 1–100%), `switch` (rotazione automatica), `select` (pagina attiva / `auto`), `number` (intervallo rotazione), `button` (prec, succ, aggiorna, chiudi notifica), `image` (anteprima live matrice LED), `sensor` (stato BLE, pagina corrente, latenza frame ms).
- Servizi HA: `ledaction.notify`, `ledaction.set_pages`, `ledaction.show_sensor`, `ledaction.send_text`, `ledaction.send_image`, `ledaction.clear_notification`.
- Discovery Bluetooth automatica (`LED_BLE*`), config flow e options flow con traduzioni complete in **italiano** e **inglese**.
- Tool CLI standalone (`tools/test_panel.py`) per scansione BLE, anteprima PNG offline e invio diretto da PC.
- Esempi pronti per automazioni (`examples/automations.yaml`) e card Lovelace (`examples/dashboard_card.yaml`).
