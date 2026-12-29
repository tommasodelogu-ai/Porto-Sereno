#!/usr/bin/env python3
"""Porto Sereno v3 - costanti del gioco (riabilitazione del polso). Avvio: main.py (vedi LEGGIMI.md).

Profili utente + 3 attivita' (gru/container, faro, tergicristallo); F2 = suoni e musica on/off.
Flusso:  Ciao! -> Accedi / Nuovo utente -> HUB (scelta attivita' + collegamento sensore) -> gioco
Il sensore WIT Motion (BLE, serve `pip install bleak`) si collega SOLO dal pulsante nell'hub.
Uso:  python3 main.py [--tastiera] [--pi [IP]] [--senza-intro] [--schermo-intero]   (--tastiera: frecce al posto del sensore; --pi: pilota la camera pneumatica
      tramite pi_dac_server.py, da avviare prima sul Raspberry; IP assente = 127.0.0.1; senza --pi la camera e' simulata)
Dati in dati/: utenti.json (anche calibrazioni e carico personalizzato di ogni utente) e pazienti/ (registro del medico)
"""
import array
import asyncio
import atexit
import json
import math
import os
import random
import socket
import struct
import sys
import threading
import time

import pygame

# Cartelle del progetto (questo file e' in gioco/nucleo/, quindi la radice e' due livelli sopra)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HERE = ROOT
DATI_DIR = os.path.join(ROOT, "dati")                 # dati reali: utenti.json e pazienti/
ASSETS_DIR = os.path.join(ROOT, "assets")             # immagini, audio, video
USERS_FILE = os.path.join(DATI_DIR, "utenti.json")

# ====================== PARAMETRI ======================
W, H, FPS = 1280, 720, 60
PITCH_MAX, ZONA_MORTA = 30.0, 5.0
V_VERT, V_ORIZ, ACCEL_ORIZ, TOL, SEGNO = 120.0, 170.0, 600.0, 36, 1
VSPACE = 0.7                    # il magnete (SPAZIO premuto) va al 70% di V_VERT
PESI = {1: ("leggero", 5, 1.0, 1.0), 2: ("medio", 12, 0.8, 0.7), 3: ("pesante", 25, 0.6, 0.5)}
OPZIONI = [("Carico piccolo", "3 container leggeri", 3, [1]), ("Carico medio", "6 container leggeri", 6, [1]),
           ("Carico grande", "10 container leggeri", 10, [1]), ("Merce pesante", "4 container pesanti", 4, [3]),
           ("Carico misto", "8 container, pesi diversi", 8, [1, 2, 3]), ("Maratona", "12 container, pesi diversi", 12, [1, 2, 3])]
CUSTOM, N_OPT, MAX_N, FG_X = len(OPZIONI), len(OPZIONI) + 1, 18, 1100
GROUND, FLOOR_Y, HORIZON = 610, 596, 430
CW, CH, MAG_H, RAIL_Y, CABLE_Y0, VPX = 220, 80, 30, 84, 136, W / 2
L_SAFE, L_MIN, L_START = 210 - MAG_H - CABLE_Y0, 10, 20
QUAY_X, COL0_X, COL_DX = 100, -180, CW + 16
# controllo (faro)
TOLL, SMORZ, DECAY, CONTO_S = 6.0, 10.0, 0.8, 3
VELOCITA = [("Molto lenta", 4.0), ("Lenta", 7.0), ("Media", 11.0), ("Veloce", 16.0), ("Molto veloce", 22.0)]
DURATE = [10, 15, 20, 30, 45, 60]
PIV, RAD = (W // 2, H - 70), 480
# relax (tergicristallo)
DURATA_GIORNO, FASE_INIZIO, HOR = 240.0, 0.12, 420
PERNO, R_IN, R_OUT = (W // 2, H - 44), 90, 1000   # perno al centro, in basso; l'angolo del tergicristallo = angolo del sensore (1:1)
TEMPO_APPANNA, FOG_ALPHA, FOG_COL = 25.0, 225, (205, 216, 226)
VOLUME_SUONI = 0.6             # volume generale degli effetti (0-1). F2 = muto/suoni
SOGLIA_GIORNO = 400.0           # gradi di vetro pulito in un giorno di gioco perche' il giorno conti
# camera pneumatica (SMC ITV, 4-20 mA): il DAC GP8600 e' pilotato da pi_dac_server.py sul Raspberry (UDP)
CAM_PERC = {1: 1.0, 2: 1.75, 3: 3.5}     # Porto Sereno: % della scala 4-20 mA per peso del container
DAC_0, DAC_100 = 13107, 65535            # 4 mA, 20 mA
T_SALITA, T_DISCESA = 0.8, 0.6           # s: rampa di gonfiaggio / sgonfiaggio
CAM_HZ, CAM_WATCHDOG = 25, 0.5           # invii/s; s senza battito dal gioco -> il server sgonfia
RIF_T, RIF_VEL, RIF_MAX = 0.5, 3.0, 10.0  # re-referencing nel gate: s fermo, gradi/s, tetto offset (gradi)
# Pulisci il vetro (Relax): la camera sale a gradini fino al 5 %, poi sgonfia lenta quando raggiungi un estremo
VETRO_MAX, VETRO_GRADINI = 5.0, 10          # % massima della scala 4-20 mA; numero di gradini (0,5 % ciascuno)
VETRO_TOL = 2.0                             # gradi: distanza dall'estremo (amin o amax calibrato) entro cui scatta lo sgonfiaggio
VETRO_T_GRADINO, VETRO_T_RAMPA = 0.5, 0.2   # s: un nuovo gradino ogni 1 s, raggiunto in 0,2 s
VETRO_T_SGONFIA, VETRO_ATTESA = 3.0, 2.0    # s: durata dello sgonfiaggio; pausa da sgonfia prima di ripartire
# Area medico: una sottocartella per paziente (pazienti/<nome>/scheda.json + sessioni.json)
PAZIENTI_DIR = os.path.join(DATI_DIR, "pazienti")
SESS_MIN_S, RIP_SOGLIA_MAX = 10.0, 15.0     # sessioni sotto i 10 s non si registrano; ampiezza minima (gradi) di un'escursione contata come movimento
CAM_PORT = 5005                             # porta UDP del server (deve coincidere con --port di pi_dac_server.py)


def _host_pi():
    """`--pi` = server sullo stesso Raspberry (127.0.0.1); `--pi 192.168.1.50` = server su un altro Raspberry; variabile CAM_HOST in alternativa."""
    if "--pi" not in sys.argv:
        return os.environ.get("CAM_HOST")
    i = sys.argv.index("--pi")
    return sys.argv[i + 1] if i + 1 < len(sys.argv) and not sys.argv[i + 1].startswith("--") else "127.0.0.1"


CAM_HOST = _host_pi()

INK, CREAM, WHITE, MUSTARD = (45, 53, 70), (245, 240, 230), (255, 253, 248), (222, 168, 84)
BTN, BTN_BORDER, ERR = (236, 226, 204), (190, 178, 150), (190, 70, 60)
CONTAINERS = [(198, 100, 80), (74, 142, 146), (218, 170, 75), (125, 162, 130), (90, 118, 155), (145, 95, 120)]
DEFAULT_CUSTOM = [{"ci": -1, "peso": p} for p in (1, 1, 2, 2, 3, 3)]
