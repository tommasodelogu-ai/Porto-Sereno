"""Schermata per scegliere o modificare l'avatar (Avatar)."""
import math
import pygame
import random
import time
from gioco.nucleo.config import H, W, WHITE
from gioco.nucleo.utils import clamp, mix
from gioco.nucleo.dati import (
    DEF_STYLE, EYES, HAIR, HELMETS, SKINS, STYLES, VESTS, default_profile, idx_of, look_of, norm,
    save_users,
)
from gioco.nucleo.ui import btn, fit, font, txt
from gioco.grafica.grafica import bust_img, draw_body
from gioco.nucleo.scene_base import Scena, fondo


AV_LABELS = ["Sesso", "Colore capelli", "Taglio", "Colore occhi", "Pelle", "Gilet", "Casco"]
AV_Y0, AV_DY = 148, 58


# ---------- AVATAR (TEMA LEGNOSO DEL PORTO) ----------
AV_LABELS = ["Sesso", "Colore capelli", "Taglio", "Colore occhi", "Pelle", "Gilet", "Casco"]
AV_Y0, AV_DY = 148, 58


class Avatar(Scena):
    _BORDO, _SCURO, _OTTONE = (32, 18, 10), (62, 38, 22), (182, 144, 72)
    _CARTA, _MARINA = (238, 226, 200), (28, 52, 76)

    def __init__(self, app, name=None):
        super().__init__(app)
        self.editing = name is None
        if self.editing:
            self.draft = dict(app.user)
        else:
            self.draft = default_profile()
            self.draft["name"] = name
        rng = random.Random(2042)
        self._bacheca = self._fai_bacheca(rng)
        self._bg_busto = self._fai_busto_bg((356, 256))
        self._bg_corpo = self._fai_corpo_bg((356, 138))

    @staticmethod
    def _c(base, dv):
        return tuple(clamp(int(v + dv), 0, 255) for v in base)

    def _chiodo(self, s, x, y, r=5):
        x, y = int(x), int(y)
        pygame.draw.circle(s, (20, 10, 4), (x + 2, y + 2), r + 1)
        pygame.draw.circle(s, self._BORDO, (x, y), r + 1)
        pygame.draw.circle(s, (86, 82, 80), (x, y), r)
        pygame.draw.circle(s, (132, 68, 36), (x + 1, y + 1), max(1, r - 2))
        pygame.draw.circle(s, (176, 174, 170), (x - 1, y - 1), max(1, r // 2))

    def _legno(self, w, h, base, rng, vert=False):
        pw, ph = (max(6, h // 2), max(6, w // 2)) if vert else (max(6, w // 2), max(6, h // 2))
        s = pygame.Surface((pw, ph))
        s.fill(base)
        for y in range(0, ph, 2):
            dv = int(9 * math.sin(y / ph * math.pi) - 4) + rng.randint(-5, 5)
            pygame.draw.line(s, self._c(base, dv), (0, y), (pw, y), 2)
        for _ in range(max(16, ph * 2)):
            y, x0 = rng.randint(1, ph - 2), rng.randint(0, max(1, pw - 10))
            pygame.draw.line(s, self._c(base, rng.choice((-28, -18, -12, 10, 16))),
                             (x0, y), (x0 + rng.randint(14, max(16, pw // 2)), y + rng.randint(-1, 1)), 1)
        s = pygame.transform.scale(s, (h, w) if vert else (w, h))
        return pygame.transform.rotate(s, 90) if vert else s

    def _fai_bacheca(self, rng):
        surf = pygame.Surface((W, H), pygame.SRCALPHA)
        b = 20
        fr = pygame.Rect(46, 36, 1188, 650)
        inn = fr.inflate(-b * 2, -b * 2)
        pygame.draw.rect(surf, (10, 6, 4, 145), fr.move(8, 10), border_radius=8)
        surf.blit(self._legno(fr.w, b, (88, 56, 32), rng), (fr.x, fr.y))
        surf.blit(self._legno(fr.w, b, (74, 48, 28), rng), (fr.x, fr.bottom - b))
        surf.blit(self._legno(b, inn.h, (82, 52, 30), rng, vert=True), (fr.x, inn.y))
        surf.blit(self._legno(b, inn.h, (72, 46, 26), rng, vert=True), (inn.right, inn.y))
        for p1, p2 in ((fr.topleft, inn.topleft), (fr.topright, inn.topright),
                       (fr.bottomleft, inn.bottomleft), (fr.bottomright, inn.bottomright)):
            pygame.draw.line(surf, self._BORDO, p1, p2, 3)
        pygame.draw.rect(surf, self._BORDO, fr, 4)

        hd = inn.h // 7
        toni = ((146, 98, 60), (132, 88, 54), (154, 104, 64), (138, 92, 56))
        for i in range(7):
            y0 = inn.y + i * hd
            dh = inn.bottom - y0 if i == 6 else hd
            surf.blit(self._legno(inn.w, dh, toni[i % 4], rng), (inn.x, y0))
            if i:
                pygame.draw.line(surf, (42, 22, 12), (inn.x, y0), (inn.right, y0), 4)
                pygame.draw.line(surf, (176, 132, 88), (inn.x, y0 + 3), (inn.right, y0 + 3), 1)
        ombra = pygame.Surface(inn.size, pygame.SRCALPHA)
        for sp, al in ((22, 26), (10, 44), (4, 78)):
            pygame.draw.rect(ombra, (20, 10, 4, al), ombra.get_rect(), sp)
        surf.blit(ombra, inn.topleft)
        pygame.draw.rect(surf, self._BORDO, inn, 3)

        for bx, by in ((fr.x + 10, fr.y + 10), (fr.right - 10, fr.y + 10),
                       (fr.x + 10, fr.bottom - 10), (fr.right - 10, fr.bottom - 10)):
            self._chiodo(surf, bx, by, 6)

        tg = pygame.Rect(W // 2 - 280, 16, 560, 68)
        pygame.draw.rect(surf, (18, 9, 4, 150), tg.move(5, 6), border_radius=8)
        pygame.draw.rect(surf, self._MARINA, tg, border_radius=8)
        pygame.draw.rect(surf, self._OTTONE, tg.inflate(-10, -10), 2, border_radius=5)
        pygame.draw.rect(surf, self._BORDO, tg, 3, border_radius=8)
        for cx, cy in ((tg.x + 16, tg.centery), (tg.right - 16, tg.centery)):
            self._chiodo(surf, cx, cy, 4)

        ctrl = pygame.Rect(486, 108, 704, 468)
        pygame.draw.rect(surf, (18, 9, 4, 140), ctrl.move(6, 7), border_radius=12)
        pygame.draw.rect(surf, self._CARTA, ctrl, border_radius=12)
        pygame.draw.rect(surf, (166, 138, 98), ctrl.inflate(-10, -10), 2, border_radius=8)
        pygame.draw.rect(surf, self._BORDO, ctrl, 3, border_radius=12)
        for i in range(len(AV_LABELS)):
            ry = AV_Y0 + i * AV_DY - 4
            if i % 2 == 1:
                pygame.draw.rect(surf, (226, 212, 184), (ctrl.x + 14, ry, ctrl.w - 28, AV_DY - 4), border_radius=8)
        for cx, cy in ((ctrl.x + 16, ctrl.y + 16), (ctrl.right - 16, ctrl.y + 16),
                       (ctrl.x + 16, ctrl.bottom - 16), (ctrl.right - 16, ctrl.bottom - 16)):
            self._chiodo(surf, cx, cy, 4)

        pr = pygame.Rect(92, 108, 372, 468)
        pygame.draw.rect(surf, (18, 9, 4, 145), pr.move(6, 7), border_radius=10)
        pygame.draw.rect(surf, (78, 50, 28), pr, border_radius=10)
        pygame.draw.rect(surf, self._OTTONE, pr.inflate(-8, -8), 2, border_radius=7)
        pygame.draw.rect(surf, self._BORDO, pr, 3, border_radius=10)
        return surf

    @staticmethod
    def _fai_busto_bg(sz):
        w, h = sz
        s = pygame.Surface(sz)
        oriz = int(h * 0.72)
        for y in range(oriz):
            pygame.draw.line(s, mix((88, 144, 184), (242, 212, 172), y / max(1, oriz - 1)), (0, y), (w, y))
        for y in range(oriz, h):
            pygame.draw.line(s, mix((38, 92, 128), (24, 62, 92), (y - oriz) / max(1, h - oriz - 1)), (0, y), (w, y))
        pygame.draw.polygon(s, (108, 134, 152), [(0, oriz), (54, oriz - 18), (126, oriz - 8), (192, oriz)])
        glow = pygame.Surface(sz, pygame.SRCALPHA)
        pygame.draw.circle(glow, (255, 240, 206, 56), (w // 2, int(h * 0.56)), 118)
        s.blit(glow, (0, 0))
        return s

    @staticmethod
    def _fai_corpo_bg(sz):
        w, h = sz
        s = pygame.Surface(sz)
        oriz = int(h * 0.52)
        for y in range(oriz):
            pygame.draw.line(s, mix((98, 154, 192), (222, 206, 184), y / max(1, oriz - 1)), (0, y), (w, y))
        for y in range(oriz, h - 42):
            pygame.draw.line(s, mix((42, 98, 136), (26, 66, 98), (y - oriz) / max(1, h - 42 - oriz)), (0, y), (w, y))
        pygame.draw.rect(s, (152, 114, 78), (0, h - 42, w, 42))
        pygame.draw.line(s, (88, 58, 34), (0, h - 42), (w, h - 42), 3)
        for y in (h - 28, h - 14):
            pygame.draw.line(s, (124, 88, 58), (0, y), (w, y), 2)
        return s

    def rects(self):
        def y(i):
            return AV_Y0 + i * AV_DY
        d = {
            "M": pygame.Rect(690, y(0), 120, 44),
            "F": pygame.Rect(826, y(0), 120, 44),
            "style_prev": pygame.Rect(690, y(2), 46, 44),
            "style_name": pygame.Rect(744, y(2), 210, 44),
            "style_next": pygame.Rect(962, y(2), 46, 44),
            "back": pygame.Rect(92, 598, 176, 54),
            "random": pygame.Rect(286, 598, 224, 54),
            "next": pygame.Rect(930, 598, 260, 54),
        }
        for key, row, lst in (("hair_color", 1, HAIR), ("eye_color", 3, EYES),
                              ("skin", 4, SKINS), ("vest", 5, VESTS), ("helmet", 6, HELMETS)):
            d[key] = [pygame.Rect(690 + i * 50, y(row) + 2, 40, 40) for i in range(len(lst))]
        return d

    def set_gender(self, g):
        d = self.draft
        if d["gender"] != g:
            other = "F" if g == "M" else "M"
            if d["hair_style"] == STYLES[DEF_STYLE[other]]:
                d["hair_style"] = STYLES[DEF_STYLE[g]]
            d["gender"] = g

    def randomize(self):
        d = self.draft
        self.set_gender(random.choice("MF"))
        d["hair_color"], d["hair_style"], d["eye_color"] = random.choice(HAIR)[0], random.choice(STYLES), random.choice(EYES)[0]
        d["skin"], d["vest"], d["helmet"] = random.choice(SKINS)[0], random.choice(VESTS)[0], random.choice(HELMETS)[0]

    def salva(self):
        a = self.app
        d = norm(self.draft)
        d["name"] = self.draft["name"]
        if self.editing:
            a.user.update({k: v for k, v in d.items() if k not in ("created", "last_login", "plays", "prog", "cal", "custom", "celebrato")})
        else:
            d["created"] = d["last_login"] = time.strftime("%Y-%m-%d %H:%M")
            a.users.append(d)
            a.user = d
        self.prossima = ("saved", save_users(a.users))

    def eventi(self, e):
        rs, d = self.rects(), self.draft
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            p = e.pos
            if rs["M"].collidepoint(p):
                self.set_gender("M")
            elif rs["F"].collidepoint(p):
                self.set_gender("F")
            elif rs["style_prev"].collidepoint(p):
                d["hair_style"] = STYLES[(STYLES.index(d["hair_style"]) - 1) % len(STYLES)]
            elif rs["style_next"].collidepoint(p):
                d["hair_style"] = STYLES[(STYLES.index(d["hair_style"]) + 1) % len(STYLES)]
            elif rs["random"].collidepoint(p):
                self.randomize()
            elif rs["next"].collidepoint(p):
                self.salva()
            elif rs["back"].collidepoint(p):
                self.prossima = "hub" if self.editing else "nome"
            else:
                for key, lst in (("hair_color", HAIR), ("eye_color", EYES),
                                 ("skin", SKINS), ("vest", VESTS), ("helmet", HELMETS)):
                    for i, r in enumerate(rs[key]):
                        if r.collidepoint(p):
                            d[key] = lst[i][0]
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_RETURN:
                self.salva()
            elif e.key == pygame.K_ESCAPE:
                self.prossima = "hub" if self.editing else "nome"

    def disegna(self, s):
        a = self.app
        fondo(a, s)
        s.blit(self._bacheca, (0, 0))
        txt(s, "Modifica il tuo personaggio" if self.editing else "Crea il tuo personaggio",
            36, (248, 238, 212), (W // 2, 50), shadow=self._BORDO)

        rs, d, mp = self.rects(), self.draft, a.mpos
        look = look_of(d)

        # 1. Ritratto a mezzo busto in alto: ancorato al bordo inferiore della cornice (non fluttua)
        r_busto = pygame.Rect(100, 116, 356, 256)
        s.blit(self._bg_busto, r_busto.topleft)
        old_clip = s.get_clip()
        s.set_clip(r_busto)
        blink = (a.t % 4.3) < 0.13
        img_b = bust_img(look, 0, True, blink, 6)
        bx = r_busto.centerx - img_b.get_width() // 2
        by = r_busto.bottom - img_b.get_height() + 14
        s.blit(img_b, (bx, by))
        s.set_clip(old_clip)
        pygame.draw.rect(s, self._BORDO, r_busto, 3)

        # 2. Figura intera in basso: appoggiata saldamente sulla banchina con ombra a terra
        r_corpo = pygame.Rect(100, 384, 356, 138)
        s.blit(self._bg_corpo, r_corpo.topleft)
        piedi_y = r_corpo.bottom - 14
        ombra_p = pygame.Surface((68, 16), pygame.SRCALPHA)
        pygame.draw.ellipse(ombra_p, (36, 20, 10, 95), (0, 0, 68, 16))
        s.blit(ombra_p, (r_corpo.centerx - 34, piedi_y - 8))
        draw_body(s, look, r_corpo.centerx, piedi_y, 1, a.t, 4, True)
        pygame.draw.rect(s, self._BORDO, r_corpo, 3)

        # Targhetta nome in ottone/marina sotto l'anteprima
        tr = pygame.Rect(100, 530, 356, 38)
        pygame.draw.rect(s, self._MARINA, tr, border_radius=6)
        pygame.draw.rect(s, self._OTTONE, tr, 2, border_radius=6)
        txt(s, fit(d["name"], font(24, True), tr.w - 24), 24, (248, 240, 220), tr.center)

        # Righe di personalizzazione sulla pergamena destra
        txt(s, "PERSONALIZZA IL LOOK", 16, (118, 78, 42), (512, 126), "midleft")
        for i, lab in enumerate(AV_LABELS):
            txt(s, lab, 23, self._BORDO, (512, AV_Y0 + i * AV_DY + 22), "midleft")

        for g, etich in (("M", "Uomo"), ("F", "Donna")):
            btn(s, rs[g], etich, rs[g].collidepoint(mp), 22, True, d["gender"] == g)

        for key, lst in (("hair_color", HAIR), ("eye_color", EYES),
                         ("skin", SKINS), ("vest", VESTS), ("helmet", HELMETS)):
            cur = idx_of(lst, d[key])
            for i, r in enumerate(rs[key]):
                hov = r.collidepoint(mp)
                rr = r.inflate(6, 6) if hov else r
                if i == cur:
                    pygame.draw.rect(s, self._OTTONE, rr.inflate(8, 8), 4, border_radius=12)
                pygame.draw.rect(s, lst[i][1], rr, border_radius=9)
                pygame.draw.rect(s, self._BORDO if i == cur else (112, 86, 58), rr, 3 if i == cur else 2, border_radius=9)
            tx = 690 + len(lst) * 50 + 8
            txt(s, fit(lst[cur][0], font(19, True), max(40, 1176 - tx)), 19, (86, 54, 30),
                (tx, rs[key][0].centery), "midleft")

        btn(s, rs["style_prev"], "<", rs["style_prev"].collidepoint(mp), 24)
        btn(s, rs["style_next"], ">", rs["style_next"].collidepoint(mp), 24)
        pygame.draw.rect(s, WHITE, rs["style_name"], border_radius=10)
        pygame.draw.rect(s, self._BORDO, rs["style_name"], 3, border_radius=10)
        txt(s, d["hair_style"], 23, self._BORDO, rs["style_name"].center)

        btn(s, rs["back"], "Indietro", rs["back"].collidepoint(mp), 22)
        btn(s, rs["random"], "Sorprendimi", rs["random"].collidepoint(mp), 22)
        btn(s, rs["next"], "Salva" if self.editing else "Avanti", rs["next"].collidepoint(mp), 28, sel=True)
