# Dove modificare il codice di Porto Sereno

Guida rapida: **"Voglio cambiare X → apro il file Y"**.

## Schermate di avvio e profilo (`gioco/schermate/menu/`)

| Cosa vuoi cambiare | File da aprire |
|---|---|
| Schermata iniziale (Accedi / Nuovo / Area Medico) | `gioco/schermate/menu/benvenuto.py` |
| Elenco utenti, paginazione ed eliminazione profili | `gioco/schermate/menu/login.py` |
| Inserimento nome per un nuovo utente | `gioco/schermate/menu/nuovo_nome.py` |
| Scelta / modifica aspetto dell'avatar | `gioco/schermate/menu/avatar.py` |
| Schermata di conferma dopo la creazione profilo | `gioco/schermate/menu/salvato.py` |
| Festa "Nuovo grado" quando si sale di livello | `gioco/schermate/menu/nuovo_grado.py` |
| Bacheca personale del paziente (statistiche e foto) | `gioco/schermate/menu/profilo.py` |
| Scelta difficoltà e calibrazione del polso | `gioco/schermate/menu/calibrazione.py` |
| Nomi/sottotitoli dei 3 esercizi mostrati nei menu | `gioco/schermate/menu/costanti_menu.py` |
| Hub classico a riquadri (solo ripiego senza asset isola) | `gioco/schermate/menu/hub_classico.py` |

## Intro, isola v8 e grafica condivisa (`gioco/schermate/` e `gioco/grafica/`)

| Cosa vuoi cambiare | File da aprire |
|---|---|
| Intro iniziale all'avvio | `gioco/schermate/intro.py` |
| **L'isola v8 giocabile** (movimento, telecamera, costruzione 40 fasi, fumetti, bottoni) | `gioco/schermate/isola_hub.py` |
| Funzione `Hub()` che avvia l'isola + logica base sentieri/pedina | `gioco/schermate/isola_base.py` |
| Rendering dell'isola v8 (fasi, luci della notte, finestre, fascio faro) | `gioco/grafica/isola.py` |
| Classe base di disegno della mappa e sfondo dei menu | `gioco/grafica/mappa_base.py` |
| Bacheche in legno, pulsanti tema porto e busto animato del marinaio | `gioco/schermate/ui_porto.py` |
| Effetti grafici generici, meteo (pioggia/neve/foschia) | `gioco/grafica/grafica.py` |
| Sfondi e mondi dei minigiochi | `gioco/grafica/mondi.py` |
| Caricamento e cache delle immagini | `gioco/grafica/risorse.py` |

## I 3 esercizi (`gioco/schermate/giochi/`)

| Esercizio | File da aprire |
|---|---|
| **Salvataggio della nave** (il faro) + briefing | `gioco/schermate/giochi/faro_nave.py` |
| **Pulizia del vetro** (il tergicristallo) | `gioco/schermate/giochi/pulizia_vetro.py` |
| **Scarico dei container** (la gru) | `gioco/schermate/giochi/gru_container.py` |

## Altri moduli principali

| Cosa vuoi cambiare | File da aprire |
|---|---|
| Avvio, loop principale e collegamento tra le schermate | `gioco/app.py` |
| Costanti globali (risoluzione, FPS, soglie, colori, parametri giochi) | `gioco/nucleo/config.py` |
| Salvataggio/caricamento utenti, livelli e calibrazioni | `gioco/nucleo/dati.py` |
| Componenti UI base (font, pannelli, bottoni, testo) | `gioco/nucleo/ui.py` |
| Classe base `Scena`, sfondo dei menu e avviso sensore | `gioco/nucleo/scene_base.py` |
| Musica di sottofondo (quale brano suona in ogni scena e volumi) | `gioco/audio/musica.py` |
| Effetti sonori e suoni ambientali (mare, pioggia, campana, gabbiani) | `gioco/audio/suoni.py` |
| Sensore WitMotion Bluetooth e camera pneumatica | `gioco/hardware/ingressi.py` |
| Salvataggio e lettura dello storico clinico (`dati/pazienti/`) | `gioco/medico/registro.py` |
| Schermata **Area Medico** | `gioco/medico/area_medico.py` |

## Cartelle esterne al codice di gioco

- `assets/` — Immagini (`isola/`, `giochi/`) e audio (`audio/`).
- `dati/` — Profili utenti (`utenti.json`) e cartelle cliniche dei pazienti.
- `raspberry/` — Server e driver della camera pneumatica sul Raspberry Pi 5.
- `strumenti/` — Script di sviluppo per rigenerare gli asset dell'isola v8, i fondali e l'audio.
- `test/` — Test automatici e tracce di riferimento.
- `analisi_tesi/` — Figure PNG/SVG generate per la tesi.
