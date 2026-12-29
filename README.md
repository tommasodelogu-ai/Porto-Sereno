# Porto Sereno

Serious game in Python/Pygame per la riabilitazione motoria del polso, con supporto al sensore inerziale **WitMotion WT9011DCL** (Bluetooth Low Energy) e alla camera pneumatica su **Raspberry Pi 5** (DAC DFRobot GP8600, 4–20 mA).

## Avvio rapido

### Su PC (Windows / macOS / Linux, Python 3.10+)
```bash
pip install -r requirements.txt
python main.py --tastiera          # prova senza sensore (frecce al posto del polso)
python main.py                     # con sensore WitMotion (si collega dall'hub)
```
Opzioni utili: `--schermo-intero`, `--senza-intro`.

### Su Raspberry Pi 5 (ambulatorio)
Leggere [raspberry/INSTALLAZIONE_PI5.md](raspberry/INSTALLAZIONE_PI5.md), poi avviare:
```bash
python3 main.py --schermo-intero --pi
```

## Struttura del progetto

- `main.py` — Punto di ingresso del gioco.
- `gioco/` — Codice sorgente del gioco:
  - `app.py` — Loop principale (60 FPS) e gestione delle schermate.
  - `nucleo/` — Configurazione (`config.py`), dati utenti/livelli (`dati.py`), UI base e utilità.
  - `hardware/` — Sensore IMU WitMotion BLE e client UDP per la camera pneumatica (`ingressi.py`).
  - `audio/` — Musica di sottofondo adattiva ed effetti sonori.
  - `grafica/` — Motore grafico, effetti meteo e rendering dell'Isola v8.
  - `medico/` — Registro clinico (`registro.py`) e interfaccia Area Medico (`area_medico.py`).
  - `schermate/` — Intro, hub Isola v8 (`isola_hub.py`), menu/profilo (`menu/`) e i 3 esercizi (`giochi/`).
- `assets/` — Immagini (`isola/`, `giochi/`) e audio (`audio/`).
- `raspberry/` — Server UDP e driver I2C per la camera pneumatica su Raspberry Pi 5.
- `DOVE_MODIFICARE.md` — Guida rapida *"Voglio cambiare X → apro il file Y"*.
