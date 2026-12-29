"""Schermata per inserire il nome di un nuovo utente (NuovoNome)."""
import pygame
from gioco.nucleo.config import CREAM, ERR, INK, MUSTARD, W, WHITE
from gioco.nucleo.dati import MAX_NAME, default_profile, look_of
from gioco.nucleo.ui import btn, bubble, font, pnl, txt
from gioco.grafica.grafica import draw_body
from gioco.nucleo.scene_base import Scena, fondo
from gioco.medico.registro import cartella


class NuovoNome(Scena):
    def tasto_click(self, e):                              # si sta scrivendo: click solo su invio, non a ogni tasto/spazio
        return e.key == pygame.K_RETURN

    def __init__(self, app):
        super().__init__(app)
        self.name, self.err = "", ""

    def r(self):
        return pygame.Rect(W // 2 - 300, 250, 600, 76), pygame.Rect(W // 2 - 110, 380, 220, 66), pygame.Rect(250, 550, 170, 52)

    def avanti(self):
        n = self.name.strip()
        if not n:
            return
        if any(u["name"].lower() == n.lower() for u in self.app.users):
            self.err = "Esiste già un utente con questo nome"
            return
        if any(cartella(u["name"]) == cartella(n) for u in self.app.users):   # "Mario Rossi" e "Mario-Rossi" avrebbero
            self.err = "Troppo simile a un altro utente"                     # la stessa cartella clinica
            return
        self.prossima = ("avatar", n)

    def eventi(self, e):
        tb, nxt, back = self.r()
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_BACKSPACE:
                self.name, self.err = self.name[:-1], ""
            elif e.key == pygame.K_RETURN:
                self.avanti()
            elif e.key == pygame.K_ESCAPE:
                self.prossima = "welcome"
            elif e.unicode and len(self.name) < MAX_NAME and (e.unicode.isalnum() or e.unicode in " '-._"):
                if e.unicode == " " and (not self.name or self.name.endswith(" ")):
                    return
                self.name, self.err = self.name + e.unicode, ""
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if nxt.collidepoint(e.pos):
                self.avanti()
            elif back.collidepoint(e.pos):
                self.prossima = "welcome"

    def disegna(self, s):
        a = self.app
        fondo(a, s)
        pnl(s, pygame.Rect(210, 80, 860, 540), CREAM, 238, 30)
        txt(s, "Inserisci il tuo nome", 56, INK, (W // 2, 170))
        tb, nxt, back = self.r()
        pygame.draw.rect(s, WHITE, tb, border_radius=18)
        pygame.draw.rect(s, MUSTARD, tb, 5, border_radius=18)
        if self.name:
            txt(s, self.name + ("|" if int(a.t * 2) % 2 == 0 else " "), 44, INK, (tb.x + 24, tb.centery), "midleft")
        else:
            txt(s, "Mario Rossi", 44, INK, (tb.x + 24, tb.centery), "midleft", alpha=80)
        if self.err:
            txt(s, self.err, 24, ERR, (W // 2, 352))
        btn(s, nxt, "Avanti!", nxt.collidepoint(a.mpos), 32, bool(self.name.strip()))
        btn(s, back, "Indietro", back.collidepoint(a.mpos))
        draw_body(s, look_of(default_profile()), 960, 590, -1, a.t, 4, False)
        bubble(s, "Come ti chiami?", (960, 590 - 124), font(24, True), 260)
