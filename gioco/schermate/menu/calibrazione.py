"""MenuGioco e Calibrazione (tema legnoso del porto)."""
import math
import pygame
import random
from gioco.nucleo.config import DURATE, H, VELOCITA, W, WHITE
from gioco.nucleo.utils import clamp
from gioco.nucleo.ui import fit, font, text, txt
from gioco.nucleo.scene_base import Scena, etichetta, stato_sensore


from gioco.schermate.ui_porto import (
    _BORDO,
    _SCURO,
    _OTTONE,
    _CARTA_CHIARA,
    _fai_bacheca,
    _fai_placca,
    _fai_pergamena,
    _bottone_porto,
)


# ====================== MENU / CALIBRAZIONE (controllo + relax) ======================
class MenuGioco(Scena):
    INFO = {
        "controllo": ("Salvataggio della nave", "Esercizio di controllo"),
        "relax": ("Pulizia del vetro", "Esercizio di mobilizzazione"),
    }

    def __init__(self, app, g):
        super().__init__(app)
        self.g, self.sel = g, 0
        self._fr = pygame.Rect(W // 2 - 410, 128, 820, 496)
        self._tg = pygame.Rect(W // 2 - 360, 96, 720, 92)
        self._ctrl = pygame.Rect(268, 206, 744, 384)
        self._velo = pygame.Surface((W, H), pygame.SRCALPHA)
        self._velo.fill((14, 18, 30, 118))
        self._bacheca = self._costruisci_bacheca()

    def _costruisci_bacheca(self):
        rng = random.Random(2401 if self.g == "controllo" else 2402)
        surf = _fai_bacheca(self._fr, 18, 6, rng)
        _fai_pergamena(surf, self._ctrl)
        pygame.draw.line(surf, (176, 146, 102), (310, 266), (970, 266), 2)
        for dx in (310, 970):
            pygame.draw.circle(surf, _OTTONE, (dx, 266), 4)
            pygame.draw.circle(surf, _BORDO, (dx, 266), 4, 1)
        _fai_placca(surf, self._tg)
        return surf

    def rects(self):
        return [pygame.Rect(W // 2 - 170, 292 + i * 96, 340, 74) for i in range(2)]

    def eventi(self, e):
        go = False
        if e.type == pygame.MOUSEMOTION:
            for i, r in enumerate(self.rects()):
                if r.collidepoint(e.pos):
                    self.sel = i
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for i, r in enumerate(self.rects()):
                if r.collidepoint(e.pos):
                    self.sel, go = i, True
        elif e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_UP, pygame.K_DOWN):
                self.sel = 1 - self.sel
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                go = True
            elif e.key == pygame.K_ESCAPE:
                self.prossima = "hub"
        if go:
            self.prossima = ("briefing" if self.g == "controllo" else "relax") if self.sel == 0 else ("calibra", self.g)

    def disegna(self, s):
        """Bacheca in legno del porto sopra il mondo del gioco velato, senza bandella profilo."""
        a, g = self.app, self.g
        a.sfondo_gioco(s, g)
        s.blit(self._velo, (0, 0))
        s.blit(self._bacheca, (0, 0))

        titolo, sub = self.INFO[g]
        f_sz = 48
        while f_sz > 32 and font(f_sz, True).size(titolo)[0] > self._tg.w - 88:
            f_sz -= 2
        txt(s, titolo, f_sz, (248, 238, 212), self._tg.center, shadow=_BORDO)
        txt(s, sub, 24, (118, 78, 42), (W // 2, 238))

        for i, (r, lab) in enumerate(zip(self.rects(), ("GIOCA", "CALIBRA"))):
            sel = i == self.sel
            rr = r.inflate(18, 8) if sel else r
            _bottone_porto(s, rr, lab, 34, sel=sel)

        c = a.cal[g]
        msg = f"Range: {c['amin']:+.0f}° / {c['amax']:+.0f}°"
        if g == "controllo":
            msg += f"   ·   Velocità: {VELOCITA[c['vel']][0]}   ·   Tempo: {c['durata']} s"
        info_r = pygame.Rect(306, 488, 668, 44)
        pygame.draw.rect(s, _CARTA_CHIARA, info_r, border_radius=10)
        pygame.draw.rect(s, (166, 138, 98), info_r, 2, border_radius=10)
        f_info = font(20, True)
        text(s, fit(msg, f_info, info_r.w - 28), f_info, _BORDO, info_r.center)

        if not a.cal_ok[g]:
            f_w = font(18, True)
            avviso = "Non ancora calibrato: valori di prova. Premi CALIBRA."
            r = pygame.Rect(0, 0, min(self._ctrl.w - 48, f_w.size(avviso)[0] + 46), 32)
            r.center = (W // 2, 558)
            pygame.draw.rect(s, (248, 222, 192), r, border_radius=16)
            pygame.draw.rect(s, (176, 86, 40), r, 2, border_radius=16)
            pygame.draw.circle(s, (176, 86, 40), (r.x + 18, r.centery), 9)
            text(s, "!", font(15, True), WHITE, (r.x + 18, r.centery))
            text(s, fit(avviso, f_w, r.w - 42), f_w, (120, 52, 20), (r.centerx + 11, r.centery))

        etichetta(s, "ESC  torna al porto", (W // 2, 656))
        stato_sensore(s, a, H - 24)


class Calibrazione(Scena):
    CX, CY, R = W // 2, 428, 215

    def tasto_click(self, e):                              # le frecce muovono il sensore: click solo su invio
        return e.key == pygame.K_RETURN

    def __init__(self, app, g):
        super().__init__(app)
        c = app.cal[g]
        self.g, self.ctrl = g, g == "controllo"
        self.amin, self.amax = c["amin"], c["amax"]
        self.vel = c.get("vel", 2)
        self.dur_i = DURATE.index(c["durata"]) if c.get("durata") in DURATE else 2
        self.msg = ""
        self._fr = pygame.Rect(148, 26, 984, 650)
        self._tg = pygame.Rect(W // 2 - 220, 10, 440, 62)
        self._ctrl = pygame.Rect(178, 82, 924, 506)
        self._velo = pygame.Surface((W, H), pygame.SRCALPHA)
        self._velo.fill((14, 18, 30, 105))
        self._bacheca = self._costruisci_bacheca()
        self.ricalcola()
        self.btn = [pygame.Rect(W // 2 - 414 + i * 212, 602, 192, 48) for i in range(4)]
        self.sel_v = [pygame.Rect(260, 532, 46, 44), pygame.Rect(312, 532, 240, 44), pygame.Rect(558, 532, 46, 44)]
        self.sel_d = [pygame.Rect(716, 532, 46, 44), pygame.Rect(768, 532, 200, 44), pygame.Rect(974, 532, 46, 44)]

    def _costruisci_bacheca(self):
        rng = random.Random(2480 if self.ctrl else 2481)
        surf = _fai_bacheca(self._fr, 16, 7, rng)
        _fai_pergamena(surf, self._ctrl)
        dial_pts = [(self.CX, self.CY)] + [self.pt(-90 + 180 * i / 48, self.R) for i in range(49)]
        pygame.draw.polygon(surf, _CARTA_CHIARA, dial_pts)
        for frac in (0.5, 0.75):
            rr = int(self.R * frac)
            pygame.draw.arc(surf, (204, 184, 148), (self.CX - rr, self.CY - rr, 2 * rr, 2 * rr), 0, math.pi, 2)
        pygame.draw.arc(surf, _OTTONE, (self.CX - self.R - 5, self.CY - self.R - 5, 2 * (self.R + 5), 2 * (self.R + 5)), 0, math.pi, 2)
        _fai_placca(surf, self._tg)
        return surf

    def pt(self, a, r):
        rad = math.radians(a)
        return self.CX + r * math.sin(rad), self.CY - r * math.cos(rad)

    def ricalcola(self):
        self.wedge = pygame.Surface((W, H), pygame.SRCALPHA)
        pygame.draw.polygon(
            self.wedge,
            (66, 152, 126, 98),
            [(self.CX, self.CY)] + [self.pt(self.amin + (self.amax - self.amin) * i / 24, self.R) for i in range(25)],
        )

    def imposta(self, quale, a):
        a = round(a)
        if quale == 0:
            self.amin = clamp(a, -90, self.amax - 10)
        else:
            self.amax = clamp(a, self.amin + 10, 90)
        self.msg = ""
        self.ricalcola()

    def salva(self):
        if self.amax - self.amin < 10:                      # mai un range sotto i 10 gradi (i giochi dividono per il range)
            return
        c = {"amin": float(self.amin), "amax": float(self.amax)}
        if self.ctrl:
            c.update(vel=int(self.vel), durata=DURATE[self.dur_i])
        self.app.cal[self.g], self.app.cal_ok[self.g] = c, True
        self.app.salva_cal(self.g, c)
        self.prossima = ("menu", self.g)

    def eventi(self, e):
        att = self.app.af if self.app.af is not None else 0.0
        if e.type == pygame.KEYDOWN:
            sh = -1 if e.mod & pygame.KMOD_SHIFT else 1
            if e.key in (pygame.K_1, pygame.K_KP1):
                self.imposta(0, att)
            elif e.key in (pygame.K_2, pygame.K_KP2):
                self.imposta(1, att)
            elif e.key == pygame.K_v and self.ctrl:
                self.vel = (self.vel + sh) % len(VELOCITA)
            elif e.key == pygame.K_t and self.ctrl:
                self.dur_i = (self.dur_i + sh) % len(DURATE)
            elif e.key == pygame.K_RETURN:
                self.salva()
            elif e.key == pygame.K_ESCAPE:
                self.prossima = ("menu", self.g)
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            for i, r in enumerate(self.btn):
                if r.collidepoint(e.pos):
                    if i < 2:
                        self.imposta(i, att)
                    elif i == 2:
                        self.salva()
                    else:
                        self.prossima = ("menu", self.g)
                    return
            if self.ctrl and self.sel_v[0].collidepoint(e.pos):
                self.vel = (self.vel - 1) % len(VELOCITA)
            elif self.ctrl and self.sel_v[2].collidepoint(e.pos):
                self.vel = (self.vel + 1) % len(VELOCITA)
            elif self.ctrl and self.sel_d[0].collidepoint(e.pos):
                self.dur_i = (self.dur_i - 1) % len(DURATE)
            elif self.ctrl and self.sel_d[2].collidepoint(e.pos):
                self.dur_i = (self.dur_i + 1) % len(DURATE)
            else:
                dx, dy = e.pos[0] - self.CX, e.pos[1] - self.CY
                if dy < 0 and math.hypot(dx, dy) < self.R + 30:
                    ang = math.degrees(math.atan2(dx, -dy))
                    self.imposta(0 if abs(ang - self.amin) <= abs(ang - self.amax) else 1, ang)

    def selettore(self, s, rr, label, valore):
        mp = self.app.mpos
        text(s, label, font(20, True), (112, 74, 40), (rr[1].centerx, rr[1].y - 16))
        _bottone_porto(s, rr[0], "<", 24, sel=rr[0].collidepoint(mp))
        pygame.draw.rect(s, _CARTA_CHIARA, rr[1], border_radius=10)
        pygame.draw.rect(s, _BORDO, rr[1], 3, border_radius=10)
        text(s, valore, font(22, True), _BORDO, rr[1].center)
        _bottone_porto(s, rr[2], ">", 24, sel=rr[2].collidepoint(mp))

    def disegna(self, s):
        a, cx, cy, R_ = self.app, self.CX, self.CY, self.R
        mp = a.mpos
        a.sfondo_gioco(s, self.g, calib=True)
        s.blit(self._velo, (0, 0))
        s.blit(self._bacheca, (0, 0))
        txt(s, "Calibrazione", 36, (248, 238, 212), self._tg.center, shadow=_BORDO)
        text(
            s,
            "Range degli angoli" + (", velocità della nave e tempo da mantenere" if self.ctrl else " usati nel gioco"),
            font(21, True),
            (118, 78, 42),
            (W // 2, 114),
        )
        s.blit(self.wedge, (0, 0))
        pygame.draw.arc(s, _BORDO, (cx - R_, cy - R_, 2 * R_, 2 * R_), 0, math.pi, 4)
        pygame.draw.line(s, _BORDO, (cx - R_ - 12, cy), (cx + R_ + 12, cy), 3)
        for g in range(-90, 91, 5):
            lungo = g % 15 == 0
            pygame.draw.line(s, _BORDO, self.pt(g, R_ - (24 if lungo else 13)), self.pt(g, R_), 3 if lungo else 2)
            if g % 30 == 0:
                text(s, f"{g}", font(19, True), _SCURO, self.pt(g, R_ + 22))
        la, lb = clamp(self.amin, -76, 76), clamp(self.amax, -76, 76)   # posizione delle scritte (le linee restano esatte)
        if lb - la < 34:                                                # range stretto: scritte allargate a ventaglio
            c = clamp((la + lb) / 2, -59, 59)
            la, lb = c - 17, c + 17
        for g, lab, gl in ((self.amin, "min", la), (self.amax, "max", lb)):
            pygame.draw.line(s, (184, 72, 48), self.pt(g, 0), self.pt(g, R_ + 8), 5)
            text(s, f"{lab} {g:+.0f}°", font(21, True), (156, 62, 42), self.pt(gl, R_ + 62))
        att = clamp(a.af or 0.0, -90, 90)
        rad = math.radians(att)
        pp = (math.cos(rad) * 9, math.sin(rad) * 9)
        tri = [self.pt(att, R_ - 10), (cx + pp[0], cy + pp[1]), (cx - pp[0], cy - pp[1])]
        pygame.draw.polygon(s, (206, 76, 58), tri)
        pygame.draw.polygon(s, _BORDO, tri, 3)
        pygame.draw.circle(s, _BORDO, (cx, cy), 11)
        pygame.draw.circle(s, _OTTONE, (cx, cy), 6)
        text(s, f"Angolo attuale: {att:+.1f}°", font(26, True), _BORDO, (cx, cy + 36))
        if self.msg:
            text(s, self.msg, font(20, True), (184, 72, 48), (cx, cy + 68))
        if self.ctrl:
            nome, v = VELOCITA[self.vel]
            self.selettore(s, self.sel_v, "Velocità della nave  [V]", f"{nome} ({v:.0f}°/s)")
            self.selettore(s, self.sel_d, "Tempo sulla nave  [T]", f"{DURATE[self.dur_i]} secondi")
        for r, lab in zip(self.btn, ("Minimo [1]", "Massimo [2]", "Salva [INVIO]", "Indietro [ESC]")):
            _bottone_porto(s, r, lab, 21, sel=lab.startswith("Salva") or r.collidepoint(mp))
        stato_sensore(s, a, 700)