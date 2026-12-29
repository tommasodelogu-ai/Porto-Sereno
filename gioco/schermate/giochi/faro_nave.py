"""Briefing e Controllo (il faro)."""
import math
import pygame
import random
from gioco.nucleo.config import CONTO_S, CREAM, DECAY, H, INK, MUSTARD, VELOCITA, W
from gioco.nucleo.utils import clamp, smooth
from gioco.nucleo.ui import bubble, button, font, text
from gioco.grafica.grafica import confetti, draw_device_icon
from gioco.nucleo.scene_base import Scena, avviso_sensore, etichetta, stato_sensore
from gioco.schermate.ui_porto import (
    OTTONE,
    BLU_NAUTICO,
    _is_modalita_menu,
    _bacheca_marina,
    _carica_marinaio,
    _disegna_marinaio,
)


# ====================== CONTROLLO (il faro) ======================
class Briefing(Scena):
    def __init__(self, app):
        super().__init__(app)
        c = app.cal["controllo"]
        self.mod_menu = _is_modalita_menu(app)
        if self.mod_menu:
            # Modalita' menu' (target anziani): istruzioni brevi, chiare e dirette
            self.pagine = [
                f"Muovi il polso per spostare la luce del faro (range {c['amin']:+.0f}° / {c['amax']:+.0f}°).",
                f"Tieni la luce sulla nave per {c['durata']} secondi. Premi INVIO o clicca per iniziare.",
            ]
        else:
            self.pagine = [
                "Una nave si è persa in mare, nel buio della notte! Aiutala a tornare in porto: illuminala con il faro.",
                f"Muovi il sensore e il cerchio di luce del faro si sposterà sul mare, entro il range che hai calibrato ({c['amin']:+.0f}° / {c['amax']:+.0f}°). Prova subito: guarda il fascio muoversi!",
                f"Tra poco la nave partirà e navigherà avanti e indietro lungo la sua rotta tratteggiata. Tieni il cerchio di luce SU DI LEI per {c['durata']} secondi in tutto.",
                "Se la perdi, il tempo accumulato scende: segui la nave con più precisione che puoi. Pronto? Cominciamo!",
            ]
        self.i, self.reveal, self.t = 0, (1e9 if self.mod_menu else 0.0), 0.0
        self.marinaio_fermo, self.marinaio_parla = _carica_marinaio(265, 275)

    def eventi(self, e):
        avanti = False
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.prossima = ("menu", "controllo")
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                avanti = True
            elif e.key in (pygame.K_LEFT, pygame.K_BACKSPACE) and self.i > 0:
                self.i, self.reveal = self.i - 1, 1e9
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            avanti = True
        if avanti:
            if int(self.reveal) < len(self.pagine[self.i]):
                self.reveal = 1e9
            elif self.i < len(self.pagine) - 1:
                self.i, self.reveal = self.i + 1, (1e9 if self.mod_menu else 0.0)
            else:
                self.prossima = "controllo"

    def aggiorna(self, dt):
        self.t += dt
        self.reveal += 30 * dt

    def disegna(self, s):
        a = self.app
        a.sfondo_gioco(s, "controllo")
        msg = self.pagine[self.i].replace("Pronto? Cominciamo!", "Ci sei? Cominciamo!")
        talk = (not self.mod_menu) and (self.reveal < len(msg) + 30.0)
        tip = _disegna_marinaio(s, self.marinaio_fermo, self.marinaio_parla, 330, self.t, talk=talk)
        bubble(s, msg, tip, font(30 if self.mod_menu else 28), 620, reveal=int(self.reveal))
        if (self.mod_menu and self.i == 0) or (not self.mod_menu and self.i == 1):
            draw_device_icon(s, (930, 440), self.t, 255, 1.9, True)
        aiuto = ("INVIO / clic: " + ("inizia" if self.i == len(self.pagine) - 1 else "avanti")
                 + ("     freccia sinistra: indietro" if self.i > 0 else "") + "     ESC: menù")
        r = pygame.Rect(0, 0, font(20, True).size(aiuto)[0] + 64, 52)
        r.midtop = (W // 2, 36)
        _bacheca_marina(s, r, 238, 16)
        text(s, aiuto, font(20, True), INK, r.center)
        n_pag = len(self.pagine)
        x0 = W // 2 - (n_pag - 1) * 10
        for k in range(n_pag):
            pygame.draw.circle(s, OTTONE if k == self.i else CREAM, (x0 + k * 20, 108), 6 if k == self.i else 4)
        stato_sensore(s, a, 128, sempre=False)


class Controllo(Scena):
    def in_gioco(self):
        return self.fase == "gioco"

    def tasto_click(self, e):
        return e.key == pygame.K_RETURN and self.fase == "fine" and self.t_fine > 1.5

    def __init__(self, app):
        super().__init__(app)
        c = app.cal["controllo"]
        self.mod_menu = _is_modalita_menu(app)
        self.rng, self.durata = c["amax"] - c["amin"], c["durata"]
        self.v_gradi = VELOCITA[c["vel"]][1]
        self.vel_u, self.tol_u = self.v_gradi / self.rng, app.tol_u()
        self.fase, self.t, self.tc, self.t_fine = "conto", 0.0, 0.0, 0.0
        self.u, self.dir = 0.5, random.choice((-1, 1))
        self.prog = self.t_gioco = self.t_lit = self.err_sum = 0.0
        self.lit, self.lit_k, self.a_min, self.a_max, self.fn, self.ris = False, 0.0, None, None, None, None
        self.marinaio_fermo, self.marinaio_parla = _carica_marinaio(230, 240)
        app.gioca("controllo")

    def risultato(self, ok):
        tg = max(self.t_gioco, 1e-6)
        return {"gioco": "controllo", "completato": ok, "durata_s": round(self.t_gioco, 1), "tempo_richiesto_s": self.durata,
                "velocita_gradi_s": self.v_gradi, "precisione_pct": round(100 * self.t_lit / tg), "errore_medio_gradi": round(self.err_sum / tg, 1),
                "angolo_min": round(self.a_min or 0.0, 1), "angolo_max": round(self.a_max or 0.0, 1)}

    def th(self):
        return self.app.cal["controllo"]["amin"] + self.u * self.rng

    def btn_fine(self):
        return [pygame.Rect(W // 2 - 310 + i * 320, 500, 300, 56) for i in range(2)]

    def eventi(self, e):
        if e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                if self.fase != "fine":
                    self.app.ultimo = self.risultato(False)
                self.prossima = ("menu", "controllo")
            elif e.key == pygame.K_RETURN and self.fase == "fine" and self.t_fine > 1.5:
                self.prossima = "controllo"
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.fase == "fine" and self.t_fine > 1.5:
            for i, r in enumerate(self.btn_fine()):
                if r.collidepoint(e.pos):
                    self.prossima = ("controllo", ("menu", "controllo"))[i]

    def aggiorna(self, dt):
        a = self.app
        self.t += dt
        af = a.af if a.af is not None else 0.0
        self.a_min = af if self.a_min is None else min(self.a_min, af)
        self.a_max = af if self.a_max is None else max(self.a_max, af)
        ub = a.u_fascio("controllo")
        err_u = abs(ub - self.u)
        self.lit = err_u <= self.tol_u or self.fase == "fine"
        self.lit_k += ((1.0 if self.lit else 0.0) - self.lit_k) * min(1.0, 8 * dt)
        lit0 = getattr(self, "_lit0", None)
        if self.fase == "gioco" and lit0 is not None and self.lit != lit0:
            a.suoni.play("trovata" if self.lit else "persa", 0.7, 0.8)
        self._lit0 = self.lit
        a.suoni.loop("mare", True, 0.22)
        if self.fase == "conto":
            self.tc += dt
            nb = int(self.tc)
            if nb != getattr(self, "_nb", -1) and nb <= CONTO_S:
                self._nb = nb
                a.suoni.play("via" if nb >= CONTO_S else "conto")
            if self.tc >= CONTO_S + 0.8:
                self.fase = "gioco"
        elif self.fase == "gioco":
            f = 0.3 + 0.7 * smooth(min(self.u, 1 - self.u) / 0.10)
            self.u += self.dir * self.vel_u * f * dt
            if self.u >= 1.0:
                self.u, self.dir = 1.0, -1
            elif self.u <= 0.0:
                self.u, self.dir = 0.0, 1
            self.t_gioco += dt
            self.err_sum += err_u * self.rng * dt
            if self.lit:
                self.t_lit += dt
                self.prog = min(self.durata, self.prog + dt)
            else:
                self.prog = max(0.0, self.prog - DECAY * dt)
            if self.prog >= self.durata:
                self.fase = "fine"
                self.fn = list(a.mondo.nave_xy(self.th(), self.dir))
                self.ris = a.ultimo = self.risultato(True)
                a.add("navi", 1)
                a.suoni.play("vittoria")
        else:
            self.t_fine += dt
            r = math.radians(self.fn[2])
            self.fn[0] += math.cos(r) * 150 * dt
            self.fn[1] += math.sin(r) * 150 * dt

    def disegna(self, s):
        a = self.app
        nave = tuple(self.fn) if self.fase == "fine" else a.mondo.nave_xy(self.th(), self.dir)
        a.disegna_mondo(s, lit=self.lit_k, nave=nave)
        s.blit(a.vig, (0, 0))
        r = pygame.Rect(W // 2 - 268, 38, 536, 70)
        _bacheca_marina(s, r, 238, 16)
        text(s, "Nave in salvo", font(20, True), INK, (r.x + 20, r.y + 22), "midleft")
        text(s, f"{self.prog:.1f} / {self.durata} s", font(20, True), INK, (r.right - 20, r.y + 22), "midright")
        bx0, bx1, by = r.x + 20, r.right - 20, r.y + 49
        pygame.draw.rect(s, (200, 190, 170), (bx0, by - 6, bx1 - bx0, 12), border_radius=6)
        w = int((bx1 - bx0) * clamp(self.prog / self.durata, 0, 1))
        if w > 0:
            pygame.draw.rect(s, (120, 200, 140) if self.lit else MUSTARD, (bx0, by - 6, w, 12), border_radius=6)
        if self.fase == "gioco":
            if self.lit:
                msg_ok = "Luce sulla nave" if self.mod_menu else "Sulla nave!"
                text(s, msg_ok, font(30, True), (170, 235, 170), (W // 2, 132), shadow=INK)
            else:
                msg_no = "Segui la nave con la luce" if self.mod_menu else "La nave si è allontanata: ritrovala!"
                text(s, msg_no, font(30, True), (255, 214, 150), (W // 2, 132), shadow=INK)
        elif self.fase == "conto":
            if self.tc < CONTO_S:
                text(s, str(CONTO_S - int(self.tc)), font(190, True), CREAM, (W // 2, 330), shadow=INK)
            else:
                text(s, "VIA!", font(150, True), MUSTARD, (W // 2, 330), shadow=INK)
            hint = "Punta la luce sulla nave" if self.mod_menu else "Metti la luce sulla nave: sta per partire"
            text(s, hint, font(28), CREAM, (W // 2, 450), shadow=INK)
        riepilogo = self.fase == "fine" and self.t_fine > 1.5
        rb = pygame.Rect(W - 352, H - 104, 308, 64)
        if not riepilogo:
            self.indicatore(s, rb)
        etichetta(s, "ESC  menù", (90, H - 20), 17)
        if self.fase != "fine":
            avviso_sensore(s, a, 160)
        if self.fase == "fine":
            self.riepilogo(s)

    def indicatore(self, s, rb):
        """Indicatore dell'escursione: pallino rosso = nave, pallino giallo = fascio del faro."""
        a = self.app
        _bacheca_marina(s, rb, 234, 14)
        text(s, "Escursione", font(18, True), INK, (rb.x + 18, rb.y + 20), "midleft")
        text(s, f"{(a.af or 0.0):+.0f}°", font(18, True), INK, (rb.right - 18, rb.y + 20), "midright")
        x0, x1, yb = rb.x + 22, rb.right - 22, rb.y + 44
        pygame.draw.line(s, (200, 190, 170), (x0, yb), (x1, yb), 8)
        pygame.draw.circle(s, INK, (int(x0 + self.u * (x1 - x0)), yb), 9)
        pygame.draw.circle(s, (214, 84, 70), (int(x0 + self.u * (x1 - x0)), yb), 5)
        ub = a.u_fascio("controllo")
        pygame.draw.circle(s, INK, (int(x0 + ub * (x1 - x0)), yb), 10)
        pygame.draw.circle(s, MUSTARD, (int(x0 + ub * (x1 - x0)), yb), 6)

    def riepilogo(self, s):
        """Coriandoli e, dopo 1,5 s, la bacheca marinaresca con i risultati."""
        confetti(s, self.t_fine, min(140, int(self.t_fine * 60)))
        if self.t_fine > 1.5:
            _disegna_marinaio(s, self.marinaio_fermo, self.marinaio_parla, W - 140, self.t, talk=False)
            p = pygame.Rect(W // 2 - 360, 150, 720, 430)
            _bacheca_marina(s, p, 248, 24)
            titolo = "Esercizio completato!" if self.mod_menu else "Nave in salvo!"
            sub = "La nave è tornata in porto." if self.mod_menu else "Grazie al tuo faro è tornata in porto."
            text(s, titolo, font(54 if self.mod_menu else 60, True), INK, (W // 2, 214))
            text(s, sub, font(26), BLU_NAUTICO, (W // 2, 270))
            ris = self.ris
            for i, (k, v) in enumerate((("Tempo totale", f"{ris['durata_s']:.0f} s"), ("Precisione (luce sulla nave)", f"{ris['precisione_pct']}%"),
                                        ("Errore medio", f"{ris['errore_medio_gradi']:.1f}°"))):
                y = 330 + i * 46
                text(s, k, font(28), INK, (p.x + 80, y), "midleft")
                text(s, v, font(30, True), INK, (p.right - 80, y), "midright")
            for r, lab in zip(self.btn_fine(), ("Rigioca [INVIO]", "Menù [ESC]")):
                button(s, r, lab, False, 26)
