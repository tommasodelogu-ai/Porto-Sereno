"""Schermata di festa quando si sale di grado (Grado)."""
import math
import pygame
import random
from gioco.nucleo.config import H, W
from gioco.nucleo.utils import clamp, mix, smooth
from gioco.nucleo.dati import LIVELLI, look_of
from gioco.nucleo.ui import btn, fit, font, txt
from gioco.grafica.grafica import bust_img, medaglia
from gioco.nucleo.scene_base import Scena, fondo


class Grado(Scena):
    """Festa per il nuovo grado in tema legnoso del porto: promozione, cambio divisa e medaglia."""
    MSG = {
        1: "Da novizio a mozzo: il viaggio comincia!",
        2: "Ora sei un vero gruista del porto!",
        3: "Al comando della nave: che bravura!",
        4: "Tutto il porto ai tuoi ordini!",
        5: "Una flotta intera naviga con te!",
        6: "Un mantello da vero campione!",
        7: "Sei una leggenda: il grado più alto!",
    }
    _BORDO, _SCURO, _OTTONE = (32, 18, 10), (62, 38, 22), (196, 156, 76)
    _CARTA, _MARINA = (238, 226, 200), (26, 50, 74)

    def __init__(self, app, lv):
        super().__init__(app)
        self.lv, self.t, self.stelle, self.ding = lv, 0.0, False, False
        self.vecchio = min(int(app.user.get("celebrato", lv - 1)), lv - 1)
        app.user["celebrato"] = lv
        app.salva()
        app.suoni.play("vittoria")

        rng = random.Random(3042 + lv)
        self._bacheca = self._fai_bacheca(rng)
        self._bg_ritratto = self._fai_bg_ritratto((252, 238))
        self._velo = pygame.Surface((W, H), pygame.SRCALPHA)
        self._fx = pygame.Surface((W, H), pygame.SRCALPHA)

        # Coriandoli festivi in palette del porto (oro, marina, corallo, crema, ottanio)
        cols = [(242, 198, 72), (214, 78, 58), (64, 152, 198), (246, 238, 214), (78, 176, 134), (248, 154, 82)]
        self.conf = [
            [rng.uniform(0, W), rng.uniform(-H * 0.8, 0), rng.uniform(75, 175),
             rng.uniform(0, 6.28), rng.uniform(1.8, 4.4), rng.choice(cols), rng.randint(6, 11)]
            for _ in range(95)
        ]

        # Scintille dorate che esplodono alla comparsa della medaglia e al cambio divisa
        self._scintille = []
        self._burst_medaglia = False
        self._burst_divisa = False

    @staticmethod
    def _c(base, dv):
        return tuple(clamp(int(v + dv), 0, 255) for v in base)

    def _chiodo(self, s, x, y, r=5):
        x, y = int(x), int(y)
        pygame.draw.circle(s, (20, 10, 4), (x + 2, y + 2), r + 1)
        pygame.draw.circle(s, self._BORDO, (x, y), r + 1)
        pygame.draw.circle(s, (92, 86, 80), (x, y), r)
        pygame.draw.circle(s, (152, 112, 54), (x + 1, y + 1), max(1, r - 2))
        pygame.draw.circle(s, (220, 204, 156), (x - 1, y - 1), max(1, r // 2))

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
        fr = pygame.Rect(150, 46, 980, 628)
        inn = fr.inflate(-b * 2, -b * 2)
        pygame.draw.rect(surf, (8, 5, 3, 175), fr.move(9, 12), border_radius=10)

        surf.blit(self._legno(fr.w, b, (88, 56, 32), rng), (fr.x, fr.y))
        surf.blit(self._legno(fr.w, b, (72, 46, 26), rng), (fr.x, fr.bottom - b))
        surf.blit(self._legno(b, inn.h, (82, 52, 30), rng, vert=True), (fr.x, inn.y))
        surf.blit(self._legno(b, inn.h, (70, 44, 24), rng, vert=True), (inn.right, inn.y))
        for p1, p2 in ((fr.topleft, inn.topleft), (fr.topright, inn.topright),
                       (fr.bottomleft, inn.bottomleft), (fr.bottomright, inn.bottomright)):
            pygame.draw.line(surf, self._BORDO, p1, p2, 3)
        pygame.draw.rect(surf, self._BORDO, fr, 4)

        hd = inn.h // 6
        toni = ((144, 96, 58), (130, 86, 52), (152, 102, 62), (136, 90, 54))
        for i in range(6):
            y0 = inn.y + i * hd
            dh = inn.bottom - y0 if i == 5 else hd
            surf.blit(self._legno(inn.w, dh, toni[i % 4], rng), (inn.x, y0))
            if i:
                pygame.draw.line(surf, (42, 22, 12), (inn.x, y0), (inn.right, y0), 4)
                pygame.draw.line(surf, (176, 132, 88), (inn.x, y0 + 3), (inn.right, y0 + 3), 1)
        ombra = pygame.Surface(inn.size, pygame.SRCALPHA)
        for sp, al in ((24, 28), (12, 46), (4, 82)):
            pygame.draw.rect(ombra, (18, 9, 4, al), ombra.get_rect(), sp)
        surf.blit(ombra, inn.topleft)
        pygame.draw.rect(surf, self._BORDO, inn, 3)

        for bx, by in ((fr.x + 10, fr.y + 10), (fr.right - 10, fr.y + 10),
                       (fr.x + 10, fr.bottom - 10), (fr.right - 10, fr.bottom - 10)):
            self._chiodo(surf, bx, by, 6)

        # Placca titolo in alto (marina e ottone)
        tg = pygame.Rect(W // 2 - 260, 22, 520, 74)
        pygame.draw.rect(surf, (14, 7, 3, 165), tg.move(5, 7), border_radius=10)
        pygame.draw.rect(surf, self._MARINA, tg, border_radius=10)
        pygame.draw.rect(surf, self._OTTONE, tg.inflate(-10, -10), 2, border_radius=6)
        pygame.draw.rect(surf, self._BORDO, tg, 3, border_radius=10)
        for cx, cy in ((tg.x + 18, tg.centery), (tg.right - 18, tg.centery)):
            self._chiodo(surf, cx, cy, 4)

        # Cornice sinistra per il ritratto dell'avatar
        pr = pygame.Rect(226, 122, 268, 254)
        pygame.draw.rect(surf, (16, 8, 4, 150), pr.move(6, 7), border_radius=10)
        pygame.draw.rect(surf, (76, 48, 26), pr, border_radius=10)
        pygame.draw.rect(surf, self._OTTONE, pr.inflate(-8, -8), 2, border_radius=7)
        pygame.draw.rect(surf, self._BORDO, pr, 3, border_radius=10)

        # Piedistallo destro in blu marina e ottone per la medaglia
        mr = pygame.Rect(546, 122, 508, 254)
        pygame.draw.rect(surf, (16, 8, 4, 150), mr.move(6, 7), border_radius=12)
        pygame.draw.rect(surf, (22, 42, 64), mr, border_radius=12)
        pygame.draw.rect(surf, self._OTTONE, mr.inflate(-10, -10), 2, border_radius=8)
        pygame.draw.rect(surf, self._BORDO, mr, 3, border_radius=12)
        for cx, cy in ((mr.x + 16, mr.y + 16), (mr.right - 16, mr.y + 16),
                       (mr.x + 16, mr.bottom - 16), (mr.right - 16, mr.bottom - 16)):
            self._chiodo(surf, cx, cy, 4)

        # Pergamena inferiore per il nuovo titolo, la barra dei gradi e il messaggio
        cart = pygame.Rect(226, 396, 828, 178)
        pygame.draw.rect(surf, (16, 8, 4, 145), cart.move(6, 7), border_radius=12)
        pygame.draw.rect(surf, self._CARTA, cart, border_radius=12)
        pygame.draw.rect(surf, (172, 142, 98), cart.inflate(-10, -10), 2, border_radius=8)
        pygame.draw.rect(surf, self._BORDO, cart, 3, border_radius=12)
        for cx, cy in ((cart.x + 16, cart.y + 16), (cart.right - 16, cart.y + 16),
                       (cart.x + 16, cart.bottom - 16), (cart.right - 16, cart.bottom - 16)):
            self._chiodo(surf, cx, cy, 4)

        return surf

    @staticmethod
    def _fai_bg_ritratto(sz):
        w, h = sz
        s = pygame.Surface(sz)
        oriz = int(h * 0.72)
        for y in range(oriz):
            pygame.draw.line(s, mix((88, 144, 184), (242, 212, 172), y / max(1, oriz - 1)), (0, y), (w, y))
        for y in range(oriz, h):
            pygame.draw.line(s, mix((38, 92, 128), (24, 62, 92), (y - oriz) / max(1, h - oriz - 1)), (0, y), (w, y))
        glow = pygame.Surface(sz, pygame.SRCALPHA)
        pygame.draw.circle(glow, (255, 238, 194, 72), (w // 2, int(h * 0.56)), 104)
        s.blit(glow, (0, 0))
        return s

    def _spara_scintille(self, cx, cy, n=32):
        for _ in range(n):
            ang = random.uniform(0, math.tau)
            vel = random.uniform(95, 290)
            col = random.choice(((255, 234, 142), (248, 200, 74), (255, 250, 224), (232, 168, 56)))
            self._scintille.append([cx, cy, math.cos(ang) * vel, math.sin(ang) * vel - 40,
                                    0.0, random.uniform(0.55, 1.05), random.randint(3, 6), col])

    def rc(self):
        return pygame.Rect(W // 2 - 148, 594, 296, 54)

    def eventi(self, e):
        if self.t < .8:
            return
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE):
            self.prossima = "hub"
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 and self.rc().collidepoint(e.pos):
            self.prossima = "hub"

    def tasto_click(self, e):
        return self.t >= .8 and e.key != pygame.K_ESCAPE

    def aggiorna(self, dt):
        self.t += dt
        if self.t > .75 and not self.stelle:
            self.stelle = True
            self.app.suoni.play("stelle")
        if self.t > .75 and not self._burst_medaglia:
            self._burst_medaglia = True
            self._spara_scintille(800, 248, 36)
        if self.t > 1.55 and not self.ding:
            self.ding = True
            self.app.suoni.play("ding")
        if self.t > 1.55 and not self._burst_divisa:
            self._burst_divisa = True
            self._spara_scintille(360, 248, 32)

        for c in self.conf:
            c[1] += c[2] * dt
            c[3] += c[4] * dt
            if c[1] > H + 20:
                c[0], c[1] = random.uniform(0, W), (random.uniform(-80, -10) if self.t < 10 else H + 100)

        vive = []
        for sp in self._scintille:
            sp[4] += dt
            if sp[4] < sp[5]:
                sp[0] += sp[2] * dt
                sp[1] += sp[3] * dt
                sp[2] *= (1.0 - 1.8 * dt)
                sp[3] += 260 * dt
                vive.append(sp)
        self._scintille = vive

    def disegna(self, s):
        a, t, u = self.app, self.t, self.app.user
        fondo(a, s)

        self._velo.fill((16, 22, 34, int(165 * smooth(t / .45))))
        s.blit(self._velo, (0, 0))

        # Entrata morbida della bacheca dal basso
        e = smooth(t / .52)
        off_y = int((1.0 - e) * 64)
        if e < 0.02:
            return

        s.blit(self._bacheca, (0, off_y))
        txt(s, "NUOVO GRADO!", 40, (250, 232, 174), (W // 2, 59 + off_y), shadow=self._BORDO)

        # 1. Riquadro sinistro: ritratto ancorato al bordo inferiore con cambio divisa
        r_rit = pygame.Rect(234, 130 + off_y, 252, 238)
        s.blit(self._bg_ritratto, r_rit.topleft)
        old_clip = s.get_clip()
        s.set_clip(r_rit)
        lv_mostrato = self.lv if t >= 1.55 else self.vecchio
        img = bust_img(look_of(u, lv_mostrato), 0, True, (t % 4.3) < .13, 6)
        salto = round(math.sin(t * 5.2) * 2) if t >= 1.55 else 0
        s.blit(img, (r_rit.centerx - img.get_width() // 2, r_rit.bottom - img.get_height() + 16 + salto))
        s.set_clip(old_clip)
        pygame.draw.rect(s, self._BORDO, r_rit, 3)

        # Bagliore dorato sul cambio divisa
        fl = 1.0 - abs(t - 1.55) / 0.55
        if fl > 0:
            lamp = pygame.Surface((252, 238), pygame.SRCALPHA)
            lamp.fill((255, 240, 186, int(145 * smooth(fl))))
            s.blit(lamp, r_rit.topleft)

        # Badge "NUOVA DIVISA!" sotto al ritratto dopo lo sblocco
        if t > 1.58:
            al_d = smooth((t - 1.58) / 0.35)
            br = pygame.Rect(r_rit.x + 14, r_rit.bottom - 34, r_rit.w - 28, 28)
            bs = pygame.Surface(br.size, pygame.SRCALPHA)
            pygame.draw.rect(bs, (26, 50, 74, int(235 * al_d)), bs.get_rect(), border_radius=6)
            pygame.draw.rect(bs, (226, 186, 92, int(255 * al_d)), bs.get_rect(), 2, border_radius=6)
            s.blit(bs, br.topleft)
            txt(s, "NUOVA DIVISA SBLOCCATA!", 15, (252, 232, 166), br.center, alpha=int(255 * al_d))

        # 2. Piedistallo destro: raggi rotanti + onda d'urto + medaglia
        mr = pygame.Rect(556, 132 + off_y, 488, 234)
        mc = (mr.centerx, mr.centery)
        ray = pygame.Surface(mr.size, pygame.SRCALPHA)
        rc_loc = (mr.w // 2, mr.h // 2)
        for i in range(14):
            a0 = t * 0.28 + i * math.tau / 14
            pts = [rc_loc] + [(rc_loc[0] + 320 * math.cos(a0 + d), rc_loc[1] + 320 * math.sin(a0 + d)) for d in (0, math.tau / 32)]
            pygame.draw.polygon(ray, (248, 212, 112, 34), pts)
        s.blit(ray, mr.topleft)

        # Onda d'urto dorata quando compare la medaglia
        k = t - 0.55
        if 0.0 < k < 0.75:
            u_ring = k / 0.75
            rad = int(28 + 118 * smooth(u_ring))
            al_r = int(190 * (1.0 - u_ring))
            ring_s = pygame.Surface(mr.size, pygame.SRCALPHA)
            pygame.draw.circle(ring_s, (252, 224, 132, al_r), rc_loc, rad, max(2, int(7 * (1.0 - u_ring))))
            s.blit(ring_s, mr.topleft)

        sc = smooth(k / 0.55)
        if sc > 0:
            rimbalzo = sc + 0.14 * math.sin(clamp(k, 0, 1.4) * 9.0) * (1.0 - sc)
            r_med = max(12, int(92 * rimbalzo))
            medaglia(s, (mc[0], mc[1] - int(math.sin(sc * math.pi) * 26)), r_med, self.lv, True, t)

        # 3. Pergamena inferiore: nome utente, nuovo grado, indicatori di grado e messaggio
        cy0 = 396 + off_y
        txt(s, fit(u["name"], font(24, True), 760), 24, (112, 74, 40), (W // 2, cy0 + 26))
        txt(s, LIVELLI[self.lv], 50, self._MARINA, (W // 2, cy0 + 72), shadow=(255, 248, 232))

        # Barra dei gradi (pallini in ottone)
        n_lv = len(LIVELLI)
        step = 34
        x0 = W // 2 - (n_lv - 1) * step // 2
        py = cy0 + 116
        pygame.draw.line(s, (176, 152, 114), (x0, py), (x0 + (n_lv - 1) * step, py), 4)
        for i in range(n_lv):
            px = x0 + i * step
            if i < self.lv:
                pygame.draw.circle(s, self._OTTONE, (px, py), 8)
                pygame.draw.circle(s, self._BORDO, (px, py), 8, 2)
            elif i == self.lv:
                pul = int(2 * math.sin(t * 6.0))
                pygame.draw.circle(s, (250, 212, 88), (px, py), 11 + pul)
                pygame.draw.circle(s, self._BORDO, (px, py), 11 + pul, 2)
                pygame.draw.circle(s, (255, 250, 224), (px - 2, py - 2), 3)
            else:
                pygame.draw.circle(s, (206, 192, 164), (px, py), 6)
                pygame.draw.circle(s, (132, 108, 78), (px, py), 6, 2)

        txt(s, f"Grado {self.lv + 1} di {n_lv}  ·  {self.MSG.get(self.lv, '')}", 20, self._BORDO,
            (W // 2, cy0 + 150), bold=False)

        # 4. Pulsante Continua
        b = self.rc().move(0, off_y)
        attivo = t > 0.8
        btn(s, b, "Continua  (INVIO)", b.collidepoint(a.mpos) and attivo, 24, attivo, sel=attivo)

        # 5. Scintille dorate + coriandoli sopra tutto
        fx = self._fx
        fx.fill((0, 0, 0, 0))
        for x, y, _, _, eta, dur, sz, col in self._scintille:
            u_s = 1.0 - clamp(eta / dur, 0.0, 1.0)
            pygame.draw.circle(fx, (*col, int(255 * u_s)), (int(x), int(y)), max(1, int(sz * u_s)))
        s.blit(fx, (0, 0))

        for x, y, _, ph, _, col, sz in self.conf:
            if 0 <= y <= H:
                px = x + math.sin(ph) * 14
                pygame.draw.rect(s, col, (int(px), int(y), sz, max(2, int(sz * (.35 + .65 * abs(math.cos(ph)))))))
