"""Intro breve all'avvio (qualsiasi tasto o clic la salta).

- Se esistono i fotogrammi assets/video/intro/0001.jpg ... (estratti dal video Veo con strumenti/prepara_intro.py) li
  riproduce a 24 fotogrammi al secondo, caricandone uno alla volta: niente decodifica video, poca memoria.
- Altrimenti: il porto illustrato appare tra le nuvole con una lenta discesa della "telecamera" e il titolo.
Finisce sempre con una dissolvenza verso la schermata di benvenuto.
"""
import os
import pygame
import random
from gioco.nucleo.config import ASSETS_DIR, CREAM, H, INK, W
from gioco.nucleo.utils import smooth
from gioco.nucleo.ui import txt
from gioco.nucleo.scene_base import Scena
from gioco.grafica import isola as I

FPS_VIDEO = 24
MARGINE_X, MARGINE_Y = 520, 200                 # gli strati di nuvole sono piu' grandi dello schermo


def _sbuffo(R, col):
    """Un batuffolo con i bordi sfumati (gradiente radiale: si disegna dall'esterno verso il centro)."""
    s = pygame.Surface((2 * R, 2 * R), pygame.SRCALPHA)
    for rr in range(R, 0, -2):
        u = rr / R
        pygame.draw.circle(s, (*col, int(235 * (1 - u * u) ** 1.6)), (R, R), rr)
    return s


def _nuvola(r, sbuffi):
    """Una nuvola fatta di batuffoli: prima l'ombra azzurrina (piu' in basso), poi la parte illuminata."""
    w = r.randint(420, 680)
    h = w // 2
    pad = 180                                          # margine: nessun batuffolo viene tagliato
    c = pygame.Surface((w + 2 * pad, h + 2 * pad), pygame.SRCALPHA)
    pos = []
    for _ in range(16):
        x = r.uniform(0.1, 0.9) * w
        cima = 1 - abs(x / w - 0.5) * 1.6                 # piu' alta al centro
        y = h * (0.75 - 0.45 * cima * r.uniform(0.5, 1.0))
        pos.append((x + pad, y + pad, r.randint(int(h * 0.30), int(h * 0.48))))
    for nome, dy in (("ombra", 0.22), ("luce", 0.0)):
        for x, y, rad in pos:
            img = pygame.transform.smoothscale(sbuffi[nome], (2 * rad, 2 * rad))
            c.blit(img, (int(x - rad), int(y - rad + rad * dy)))
    return c


class Intro(Scena):
    def __init__(self, app):
        super().__init__(app)
        self.t, self.fine = 0.0, None
        cart = os.path.join(ASSETS_DIR, "video", "intro")
        self.frames = sorted(os.path.join(cart, f) for f in os.listdir(cart) if f.endswith(".jpg")) if os.path.isdir(cart) else []
        self.frame_i, self.frame_img = -1, None
        self.durata = len(self.frames) / FPS_VIDEO if self.frames else 5.2
        self.mappa = None
        self._zoom_img, self._zoom_t = None, -1.0
        if not self.frames and I.disponibile():
            try:
                self.mappa = I.componi(I.meta()["passi"])[0]
            except Exception as ex:                             # immagini rovinate: resta l'intro col solo titolo
                print("Intro senza isola:", ex)
        if self.mappa is not None:
            r = random.Random(3)
            sbuffi = {"luce": _sbuffo(90, (252, 252, 255)), "ombra": _sbuffo(90, (198, 210, 230))}
            # 12 nuvole morbide che si aprono verso i lati, raccolte in DUE strati (uno va a sinistra, l'altro a destra):
            # a ogni fotogramma si fanno solo 2 blit invece di 12 (conta sul Raspberry)
            self.strati = []
            for lato in (-1, 1):
                st = pygame.Surface((W + 2 * MARGINE_X, H + 2 * MARGINE_Y), pygame.SRCALPHA)
                for i in range(6):
                    c = _nuvola(r, sbuffi)
                    x, y = r.uniform(-260, W - 260), r.uniform(-160, H - 160)
                    st.blit(c, (x - 180 + MARGINE_X, y - 180 + MARGINE_Y))
                self.strati.append([st, lato * 340])
        self.velo = pygame.Surface((W, H))
        self.velo.fill((14, 18, 30))
        self.ombra_titolo = pygame.Surface((W, 280), pygame.SRCALPHA)   # sfumatura scura dietro al titolo: si legge sempre
        for y in range(280):
            pygame.draw.line(self.ombra_titolo, (12, 18, 34, int(170 * (1 - y / 280) ** 1.6)), (0, y), (W, y))

    def tasto_click(self, e):
        return False

    def eventi(self, e):
        if e.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN) and self.fine is None and self.t > 0.3:
            self.fine = 0.0

    def aggiorna(self, dt):
        self.t += dt
        if self.fine is None and self.t >= self.durata:
            self.fine = 0.0
        if self.fine is not None:
            self.fine += dt
            if self.fine >= 0.5:
                self.prossima = "welcome"

    def disegna(self, s):
        if self.frames:
            i = min(len(self.frames) - 1, int(self.t * FPS_VIDEO))
            if i != self.frame_i:
                try:
                    self.frame_img = pygame.image.load(self.frames[i]).convert()
                except Exception:
                    self.frame_img = None
                self.frame_i = i
            if self.frame_img is not None:
                s.blit(self.frame_img, (0, 0))
            else:
                s.fill((14, 18, 30))
        elif self.mappa is not None:
            k = smooth(min(1.0, self.t / 4.2))
            zoom = 1.35 - 0.35 * k                            # la telecamera scende dolcemente sul porto
            w, h = int(W / zoom), int(H / zoom)
            cx, cy = 650 - (650 - W / 2) * k, 330 - (330 - H / 2) * k
            r = pygame.Rect(0, 0, w, h)
            r.center = (int(cx), int(cy))
            r.clamp_ip(pygame.Rect(0, 0, W, H))
            if self._zoom_img is None or self.t - self._zoom_t >= 1 / 30:   # lo zoom si ricalcola 30 volte al secondo
                self._zoom_img = pygame.transform.smoothscale(self.mappa.subsurface(r), (W, H))
                self._zoom_t = self.t
            s.blit(self._zoom_img, (0, 0))
            a_nuv = int(255 * (1 - k)) // 8 * 8
            if a_nuv > 0:
                for st, v in self.strati:
                    st.set_alpha(a_nuv)
                    s.blit(st, (int(v * k * 1.6) - MARGINE_X, -MARGINE_Y))
            a = smooth((self.t - 1.6) / 1.0)
            if a > 0:
                self.ombra_titolo.set_alpha(int(255 * a))
                s.blit(self.ombra_titolo, (0, 0))
                txt(s, "Porto Sereno", 96, CREAM, (W // 2, 92), shadow=INK, alpha=int(255 * a))
                txt(s, "un porto che cresce con te", 30, CREAM, (W // 2, 160), bold=False, shadow=INK, alpha=int(255 * smooth((self.t - 2.3) / 1.0)))
        else:
            s.fill((14, 18, 30))
            txt(s, "Porto Sereno", 96, CREAM, (W // 2, H // 2), shadow=INK)
        a0 = 1 - smooth(self.t / 0.6)                          # dissolvenza in entrata e in uscita
        a1 = smooth(self.fine / 0.5) if self.fine is not None else 0
        a = max(a0, a1)
        if a > 0.01:
            self.velo.set_alpha(int(255 * a))
            s.blit(self.velo, (0, 0))
