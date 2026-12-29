"""Sensore WIT Motion, tastiera, camera pneumatica."""
import asyncio
import os
import pygame
import socket
import struct
import sys
import threading
import time
from gioco.nucleo.config import (
    CAM_HOST, CAM_HZ, CAM_PORT, CAM_WATCHDOG, DAC_0, DAC_100, PITCH_MAX, ROOT, T_DISCESA, T_SALITA,
)
from gioco.nucleo.utils import clamp, smooth

import subprocess
import atexit
import math


# ====================== INPUT ======================
class InputTastiera:
    def __init__(self):
        self.pitch = 0.0

    def update(self, dt):
        k = pygame.key.get_pressed()
        tg = (PITCH_MAX if (k[pygame.K_DOWN] or k[pygame.K_RIGHT]) else 0) - (PITCH_MAX if (k[pygame.K_UP] or k[pygame.K_LEFT]) else 0)
        self.pitch += clamp(tg - self.pitch, -60 * dt, 60 * dt)


class InputWitMotion:
    """Pitch relativo (gradi) dal WT9011DCL via BLE. Il thread parte appena si crea l'oggetto."""
    UUID_DATI = "0000ffe4-0000-1000-8000-00805f9a34fb"
    UUID_CMD = "0000ffe9-0000-1000-8000-00805f9a34fb"
    CMD = (bytes([0xFF, 0xAA, 0x69, 0x88, 0xB5]), bytes([0xFF, 0xAA, 0x24, 0x01, 0x00]), bytes([0xFF, 0xAA, 0x00, 0x00, 0x00]))
    N_ZERO = 10

    def __init__(self):
        self.pitch, self.pronto, self.fallito = 0.0, False, False
        self.stato_txt = "Sensore: ricerca..."
        self._buf, self._zero, self._rif = bytearray(), [], None
        self._g, self._t_prec = None, 0.0
        threading.Thread(target=lambda: asyncio.run(self._ble()), daemon=True).start()

    def _rx(self, _, data):
        self._buf.extend(data)
        while True:
            i = self._buf.find(b"\x55\x61")
            if i == -1:
                del self._buf[:-1]
                return
            del self._buf[:i]
            if len(self._buf) < 20:
                return
            pk = bytes(self._buf[:20])
            del self._buf[:20]
            # angolo dalla direzione della gravità (sensore "in piedi": a riposo il peso è su -Y)
            ax, ay = struct.unpack("<9h", pk[2:])[0:2]
            # filtro leggero contro i tremolii, come un piccolo smorzatore (circa 0,1 s)
            ora = time.monotonic()
            if self._g is None:
                self._g, self._t_prec = (ax, ay), ora
            dt, self._t_prec = ora - self._t_prec, ora
            k = dt / (0.1 + dt) if dt > 0 else 0.1
            self._g = tuple(g + k * (n - g) for g, n in zip(self._g, (ax, ay)))
            pitch = math.degrees(math.atan2(-self._g[0], -self._g[1]))   # -180..+180, senza rimbalzi
            if self._rif is None:
                self._zero.append(pitch)
                if len(self._zero) == self.N_ZERO:
                    self._rif = sum(self._zero) / self.N_ZERO
                    self.pronto, self.stato_txt = True, "Sensore pronto"
            else:
                self.pitch = (pitch - self._rif + 180) % 360 - 180

    async def _ble(self):
        try:
            from bleak import BleakClient, BleakScanner
            devs = await BleakScanner.discover(timeout=8.0)
            wt = [d for d in devs if d.name and d.name.startswith("WT")]
            if not wt:
                self.stato_txt, self.fallito = "Sensore non trovato: accendilo e riprova", True
                return
            async with BleakClient(wt[0].address) as c:
                for cmd in self.CMD:
                    await c.write_gatt_char(self.UUID_CMD, cmd)
                    await asyncio.sleep(0.1)
                await asyncio.sleep(1.0)
                self.stato_txt = "Sensore: tienilo FERMO (azzeramento)"
                await c.start_notify(self.UUID_DATI, self._rx)
                while c.is_connected:
                    await asyncio.sleep(1)
            self.stato_txt, self.fallito, self.pronto = "Sensore disconnesso", True, False
        except Exception as e:                           # al paziente un messaggio chiaro; il dettaglio in console
            print("[sensore]", repr(e))
            self.stato_txt, self.fallito, self.pronto = "Sensore non raggiungibile: controlla Bluetooth e batteria", True, False


class Camera:
    """Camera pneumatica: rampa nel main thread; invio del valore al server del Raspberry (pi_dac_server.py, UDP) in un thread."""
    def __init__(self):
        self.pct, self._a, self._b, self._t, self._T = 0.0, 0.0, 0.0, 1.0, 1.0
        self._raw, self._beat, self._stop = DAC_0, time.monotonic(), False
        self._ack, self._ok, self._t0, self.sock = None, None, time.monotonic(), None
        if CAM_HOST:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.sock.setblocking(False)
        else:
            print("[camera] nessun --pi: camera SIMULATA (usa --pi per pilotare il server sul Raspberry)")
        self._th = threading.Thread(target=self._loop, daemon=True)
        self._th.start()
        atexit.register(self.spegni)
        self._proc = None
        self._log = None
        self._avvia_server()
        atexit.register(self.chiudi)
        

    @property
    def a_regime(self):                 # True quando la rampa e' finita (camera ferma al valore target)
        return self._t >= self._T

    def vai(self, pct, T=None):         # nuovo target (%); la rampa riparte dal valore attuale; T = durata rampa (s)
        if pct != self._b:
            self._a, self._b, self._t = self.pct, pct, 0.0
            self._T = T if T else (T_SALITA if pct > self.pct else T_DISCESA)

    def update(self, dt):               # una volta per frame; fa anche da battito per il watchdog
        self._beat = time.monotonic()
        self._t = min(self._t + dt, self._T)
        self.pct = self._a + (self._b - self._a) * smooth(self._t / self._T)
        self._raw = int(round(DAC_0 + self.pct / 100 * (DAC_100 - DAC_0)))

    def _loop(self):
        while not self._stop:
            now = time.monotonic()
            raw = DAC_0 if now - self._beat > CAM_WATCHDOG else self._raw
            if self.sock:                       # invio continuo: fa da battito per il watchdog del server
                try:
                    self.sock.sendto(str(raw).encode(), (CAM_HOST, CAM_PORT))
                except OSError:
                    pass
                try:
                    while self.sock.recv(16):   # risposte "ok" del server
                        self._ack = now
                except OSError:
                    pass
                ok = None if (self._ack is None and now - self._t0 < 2.0) else (self._ack is not None and now - self._ack < 1.5)
                if ok is not None and ok != self._ok:
                    self._ok = ok
                    print(f"[camera] server Raspberry collegato ({CAM_HOST}:{CAM_PORT})" if ok else
                          "[camera] il server Raspberry non risponde: e' avviato? (python3 pi_dac_server.py)")
            time.sleep(1 / CAM_HZ)

    def spegni(self):                   # all'uscita: ferma il thread, poi 4 mA (si puo' chiamare piu' volte)
        self._stop = True
        self._th.join(0.3)
        if self.sock:
            try:
                for _ in range(3):              # UDP puo' perdere pacchetti: ripeto 4 mA
                    self.sock.sendto(str(DAC_0).encode(), (CAM_HOST, CAM_PORT))
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    def _avvia_server(self):
        if sys.platform != "linux" or CAM_HOST not in ("127.0.0.1", "localhost"):   # solo con --pi e server su questo Pi
            return
        candidati = [
            os.path.join(ROOT, "raspberry", "pi_dac_server.py"),   # posizione nel progetto riordinato
            os.path.join(ROOT, "pi_dac_server.py"),
            os.path.join(os.path.dirname(ROOT), "pi_dac_server.py"),
        ]
        server_path = next((p for p in candidati if os.path.exists(p)), None)
        if not server_path:
            print("pi_dac_server.py non trovato: avvio automatico saltato.")
            return
        log_path = os.path.join(os.path.dirname(server_path), "dac_server.log")
        try:
            self._log = open(log_path, "w")
            self._proc = subprocess.Popen(
                [sys.executable, server_path],
                cwd=os.path.dirname(server_path),
                stdout=self._log,
                stderr=subprocess.STDOUT,
            )
            time.sleep(0.3)
            if self._proc.poll() is not None:
                print("pi_dac_server.py si e' chiuso subito: controlla", log_path)
        except Exception as ex:
            print("Impossibile avviare pi_dac_server.py:", ex)

    def chiudi(self):
        try:
            self.vai(0.0)
            self.update(1.0)
            time.sleep(0.1)
        except Exception:
            pass
        self.spegni()                                   # 4 mA inviati PRIMA di chiudere il server
        if getattr(self, "_proc", None) is not None:
            if self._proc.poll() is None:
                self._proc.terminate()
                try:
                    self._proc.wait(timeout=2.0)
                except subprocess.TimeoutExpired:
                    self._proc.kill()
            self._proc = None
        if getattr(self, "_log", None) is not None:
            try:
                self._log.close()
            except Exception:
                pass
            self._log = None


class Ingressi:
    """Sorgente unica del pitch: tastiera oppure sensore (collegato solo su richiesta, dall'hub)."""
    def __init__(self, tastiera):
        self.kb, self.wit, self.tastiera = InputTastiera(), None, tastiera

    @property
    def pitch(self):
        return self.kb.pitch if self.tastiera else (self.wit.pitch if self.wit else 0.0)

    @property
    def pronto(self):
        return True if self.tastiera else bool(self.wit and self.wit.pronto)

    @property
    def stato_txt(self):
        if self.tastiera:
            return "Controllo da tastiera (frecce)"
        return self.wit.stato_txt if self.wit else "Sensore non collegato: collegalo dall'hub"

    @property
    def cerca(self):
        return bool(self.wit and not self.wit.fallito and not self.wit.pronto)

    def connetti(self):
        if self.wit is None or self.wit.fallito:
            self.wit = InputWitMotion()
        self.tastiera = False

    def update(self, dt):
        if self.tastiera:
            self.kb.update(dt)