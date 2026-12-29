"""Schermata iniziale di benvenuto (Welcome)."""
import math
import pygame
from gioco.nucleo.config import BTN_BORDER, CREAM, INK, MUSTARD, W, WHITE
from gioco.nucleo.dati import HELMETS, SKINS, load_users
from gioco.nucleo.ui import pnl, txt
from gioco.nucleo.scene_base import Scena, fondo, icona_medico


class Welcome(Scena):
    def __init__(self, app):
        super().__init__(app)
        app.users = load_users()
        app.user = None
        self.sel = 1 if not app.users else 0

    def rects(self):
        return [pygame.Rect(W // 2 - 360 + i * 250, 392, 220, 222) for i in range(3)]

    def ok(self):
        return [bool(self.app.users), True, True]

    def act(self, i):
        if i == 0 and self.app.users:
            self.prossima = "login"
        elif i == 1:
            self.prossima = "nome"
        elif i == 2:
            self.prossima = "medico"

    def muovi(self, d):
        ok = self.ok()
        for k in range(1, 4):                       # salta i tasti disabilitati
            j = (self.sel + d * k) % 3
            if ok[j]:
                self.sel = j
                return

    def eventi(self, e):
        rs, ok = self.rects(), self.ok()
        if e.type == pygame.MOUSEMOTION:
            for i, r in enumerate(rs):
                if r.collidepoint(e.pos) and ok[i]:
                    self.sel = i
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for i, r in enumerate(rs):
                if r.collidepoint(e.pos):
                    self.act(i)
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_LEFT:
                self.muovi(-1)
            elif e.key == pygame.K_RIGHT:
                self.muovi(1)
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.act(self.sel)
            elif e.key == pygame.K_ESCAPE:
                self.app.esci()

    def disegna(self, s):
        a = self.app
        fondo(a, s)
        # titolo in alto e pannello compatto in basso: in mezzo si vede il porto
        pnl(s, pygame.Rect(W // 2 - 300, 24, 600, 150), CREAM, 246, 30)
        txt(s, "Ciao!", 84, INK, (W // 2, 86), shadow=BTN_BORDER)
        txt(s, "Ti diamo il benvenuto a Porto Sereno", 28, (130, 66, 22), (W // 2, 146))
        pnl(s, pygame.Rect(W // 2 - 410, 372, 820, 324), CREAM, 246, 30)
        for i, (r, ok, lab) in enumerate(zip(self.rects(), self.ok(), ("Accedi", "Nuovo utente", "Medico"))):
            sel = self.sel == i and ok
            rr = r.inflate(14, 14) if sel else r
            pnl(s, rr, MUSTARD if sel else WHITE, 250 if ok else 120, 26, INK if ok else BTN_BORDER)
            x, y = rr.centerx, rr.y + 92
            if i == 0:
                body = pygame.Rect(x - 46, y + 6, 92, 62)
                pygame.draw.rect(s, WHITE, body, border_top_left_radius=44, border_top_right_radius=44)
                pygame.draw.rect(s, INK, body, 5, border_top_left_radius=44, border_top_right_radius=44)
                pygame.draw.circle(s, SKINS[0][1], (x, y - 30), 28)
                pygame.draw.circle(s, INK, (x, y - 30), 28, 5)
                pygame.draw.polygon(s, HELMETS[0][1], [(x + 30 * math.cos(k * math.pi / 12), y - 34 - 30 * math.sin(k * math.pi / 12)) for k in range(13)])
                pygame.draw.rect(s, INK, (x - 36, y - 38, 72, 9), 3, border_radius=4)
            elif i == 1:
                pygame.draw.circle(s, WHITE, (x, y), 54)
                pygame.draw.circle(s, INK, (x, y), 54, 5)
                pygame.draw.line(s, INK, (x - 26, y), (x + 26, y), 10)
                pygame.draw.line(s, INK, (x, y - 26), (x, y + 26), 10)
            else:
                icona_medico(s, x, y)
            txt(s, lab, 30, INK, (rr.centerx, rr.bottom - 40), alpha=255 if ok else 120)
        n = len(a.users)
        txt(s, "Nessun utente salvato: creane uno nuovo!" if not n else f"{n} utent{'e' if n == 1 else 'i'} salvat{'o' if n == 1 else 'i'}",
            22, INK, (W // 2, 668), bold=False)
