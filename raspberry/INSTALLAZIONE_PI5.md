# Porto Sereno sul Raspberry Pi 5 – nota pratica

Il gioco non è ancora stato provato su un Pi 5 vero: questa nota mette insieme quello che serve e cosa misurare.
L'ha preparata Gemini (revisione CONTROLLI I, dicembre 2026) e l'ha ricontrollata Claude sul codice.

## 1. Sistema e pacchetti
- Raspberry Pi OS 64 bit (Bookworm o successivo), con **dissipatore attivo** (sedute lunghe = niente rallentamenti termici).
- Pacchetti di sistema:
  ```bash
  sudo apt update
  sudo apt install -y python3-pygame python3-numpy python3-rpi-lgpio bluetooth bluez
  ```
  - `python3-numpy` serve anche in clinica: senza numpy "Pulizia del vetro" ricade su un metodo più lento (scatti).
  - Sul Pi 5 serve `rpi-lgpio` al posto di `RPi.GPIO` (se c'è `python3-rpi.gpio`, toglierlo prima).
- `bleak` per il sensore (ambiente virtuale che vede i pacchetti di sistema):
  ```bash
  python3 -m venv --system-site-packages .venv && . .venv/bin/activate && pip install bleak
  ```
- Permessi: `sudo usermod -aG bluetooth,gpio,audio $USER` e poi riavviare la sessione.

## 2. Avvio
- In ambulatorio: `python3 main.py --schermo-intero --pi`
  - `--pi` senza indirizzo = server della camera su questo stesso Pi: il gioco avvia da solo `raspberry/pi_dac_server.py`
    (pin GPIO 17/27, indirizzo 0x58; il registro è in `raspberry/dac_server.log`). Non avviarne un secondo a mano.
  - `--pi 192.168.x.y` = server su un altro Raspberry: allora il gioco NON avvia niente in locale.
  - Senza `--pi` la camera è simulata e il server non parte.
  - `--tastiera` per provare senza sensore; `--senza-intro` per saltare l'intro.
- Schermo: uscita HDMI a **1920x1080 o 1280x720 a 60 Hz** (mai 4K a 30 Hz: la scalatura dimezza i fotogrammi).

## 3. Primo avvio: cosa controllare
1. Camera pneumatica, a gioco spento: `python3 raspberry/pi_dac_server.py --test` → gradini 4,00 / 4,16 / 4,28 / 4,56 /
   4,80 mA e ritorno a 4,00 mA (multimetro in serie, GND in comune tra Pi e GP8600, pull-up su SDA/SCL).
2. Sensore WitMotion: un solo sensore acceso nella stanza; "Collega il sensore" nell'hub tenendolo fermo 2 s.
3. Audio: uscita giusta (HDMI/jack/USB), volume basso per i pazienti; F2 silenzia.
4. Salvataggi: creare un profilo di prova, chiudere e riaprire; controllare `dati/utenti.json` e `dati/pazienti/`.
5. All'uscita dal gioco la camera torna a 4 mA prima che il server venga chiuso.

## 4. Misurare le prestazioni
- `python3 test/test_prestazioni.py`: tempi medi e peggiori per scena (sul PC: hub 1,8 ms di media).
  Obiettivo sul Pi: media sotto 14 ms, peggiore sotto 30 ms.
- `vcgencmd measure_temp` e `vcgencmd get_throttled` (deve restare `0x0`) dopo 10 minuti di gioco.
- Prova a mano sullo schermo vero (il test non misura la scalatura del display): camminare nell'hub (zoom 1,10),
  costruzione di un pezzo dell'isola (zoom 1,3-1,5), 2 minuti di "Pulizia del vetro".
- Se lo zoom sfumato è lento (oltre 8 ms) il gioco passa da solo allo zoom a pixel netti, che costa circa 1 ms.

## 5. Punti a rischio individuati (da verificare sul Pi)
- Picco di "Pulizia del vetro" (16-22 ms sul PC, quindi ~50-65 ms sul Pi): sfondo del cielo ricostruito ogni 0,4 s.
  Non toccato perché è dentro le scene degli esercizi: si decide dopo la misura vera.
- Ricomposizione dell'isola quando finisce la costruzione di un pezzo: un solo fotogramma lungo (aloni ora in cache).
- Primo suono di ogni effetto, se manca il file audio già pronto (sintesi in Python): piccolo blocco una volta sola.
