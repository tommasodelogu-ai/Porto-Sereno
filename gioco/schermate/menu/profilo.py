"""Bacheca profilo del paziente (Profilo)."""
import math
import pygame
import random
from gioco.nucleo.config import H, W
from gioco.nucleo.utils import clamp, mix, smooth
from gioco.nucleo.dati import LIVELLI, livello, look_of
from gioco.nucleo.ui import btn, fit, font, txt
from gioco.grafica.grafica import bust_img, medaglia
from gioco.nucleo.scene_base import Scena, fondo


class Profilo(Scena):
    CARDS = (
        ("sereno", "tonnellate", "Scarico dei container", "tonnellata scaricata", "tonnellate scaricate", (158, 66, 38), (244, 224, 204)),
        ("controllo", "navi", "Salvataggio della nave", "nave salvata", "navi salvate", (38, 76, 112), (216, 230, 240)),
        ("relax", "giorni", "Pulizia del vetro", "giorno sbrinato", "giorni sbrinati", (34, 98, 90), (212, 234, 226)),
    )
    _BORDO, _SCURO, _OTTONE = (32, 18, 10), (62, 38, 22), (182, 144, 72)
    _CARTA, _MARINA = (228, 212, 178), (28, 52, 76)
    _PAD = 10

    def __init__(self, app):
        super().__init__(app)
        self.t = 0.0
        self.porto_txt = ""
        try:
            from gioco.grafica import mappa_base as mappa
            k = mappa.stadio_di(mappa.progresso_zone(app.user))
            self.porto_txt = f"{mappa.NOMI_STADI[k]}  ·  stadio {k + 1} di {len(mappa.NOMI_STADI)}"
        except Exception:
            pass
        rng = random.Random(1842)
        self._bacheca = self._fai_bacheca(rng)
        foto_pat = self._patina_sale((224, 218), [(0, 0), (224, 0), (224, 218), (0, 218)], rng, 0.75)
        self._foto = tuple(self._fai_foto(app.user, b, foto_pat) for b in (False, True))
        self._ill = {k: self._fai_ill(k, rng) for _, k, *_ in self.CARDS}
        self._gr_bg = self._fai_placca(328, 96, self._MARINA, self._OTTONE, rng, metallo=True, chiodi=(12, 12))
        self._bx_bg = self._fai_placca(328, 66, self._CARTA, self._SCURO, rng, chiodi=(14, 14))
        self._schede = [self._fai_scheda(k, acc, tint, rng) for _, k, _, _, _, acc, tint in self.CARDS]
        dp = str(app.user.get("created", ""))[:10].split("-")
        data_in = f"  ·  In servizio dal {dp[2]}/{dp[1]}/{dp[0]}" if len(dp) == 3 else ""
        self._info = f"Totale partite: {sum(app.user['plays'].values())}{data_in}"
        wi = font(18, False).size(self._info)[0] + 40
        self._ti_bg = self._fai_placca(wi, 42, (58, 38, 24), self._OTTONE, rng, metallo=True, chiodi=(12, 21))

    @staticmethod
    def _c(base, dv):
        return tuple(clamp(int(v + dv), 0, 255) for v in base)

    @staticmethod
    def _mask(sz, pts):
        m = pygame.Surface(sz, pygame.SRCALPHA)
        pygame.draw.polygon(m, (255, 255, 255, 255), pts)
        return m

    @staticmethod
    def _strappo(x, y, w, h, rng, amp=2, passo=24):
        pts = [(x + i, y + rng.randint(-amp, amp)) for i in range(0, w, passo)]
        pts += [(x + w + rng.randint(-amp, amp), y + j) for j in range(0, h, passo)]
        pts += [(x + w - i, y + h + rng.randint(-amp, amp)) for i in range(0, w, passo)]
        return pts + [(x + rng.randint(-amp, amp), y + h - j) for j in range(0, h, passo)]

    def _chiodo(self, s, x, y, r=5, goccia=0):
        x, y = int(x), int(y)
        if goccia:
            d = pygame.Surface((r * 2 + 6, goccia + r + 4), pygame.SRCALPHA)
            pygame.draw.polygon(d, (94, 42, 22, 125), [(r + 1, r), (r + 5, r), (r + 4, goccia), (r + 2, goccia + 2)])
            s.blit(d, (x - r - 3, y))
        pygame.draw.circle(s, (20, 10, 4), (x + 2, y + 2), r + 1)
        pygame.draw.circle(s, self._BORDO, (x, y), r + 1)
        pygame.draw.circle(s, (86, 82, 80), (x, y), r)
        pygame.draw.circle(s, (132, 68, 36), (x + 1, y + 1), max(1, r - 2))
        pygame.draw.circle(s, (168, 166, 162), (x - 1, y - 1), max(1, r // 2))

    def _patina_sale(self, sz, pts, rng, intensita=1.0):
        lay = pygame.Surface(sz, pygame.SRCALPHA)
        for sp, al in ((20, 26), (10, 42), (4, 68)):
            pygame.draw.polygon(lay, (42, 26, 14, int(al * intensita)), pts, sp)
        for _ in range(int(9 * intensita)):
            cx, cy, rx, ry = rng.randint(0, sz[0]), rng.randint(0, sz[1]), rng.randint(14, 46), rng.randint(10, 28)
            col = (228, 224, 210, rng.randint(18, 42)) if rng.random() < 0.58 else (58, 38, 22, rng.randint(14, 30))
            pygame.draw.ellipse(lay, col, (cx - rx, cy - ry, rx * 2, ry * 2))
        for _ in range(int(34 * intensita)):
            lay.fill((236, 232, 220, rng.randint(40, 95)),
                     (rng.randint(2, max(3, sz[0] - 3)), rng.randint(2, max(3, sz[1] - 3)), rng.randint(1, 3), rng.randint(1, 2)))
        lay.blit(self._mask(sz, pts), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        return lay

    def _legno(self, w, h, base, rng, vert=False, giunti=False):
        pw, ph = (max(6, h // 2), max(6, w // 2)) if vert else (max(6, w // 2), max(6, h // 2))
        s = pygame.Surface((pw, ph))
        s.fill(base)
        for y in range(0, ph, 2):
            dv = int(10 * math.sin(y / ph * math.pi) - 5) + rng.randint(-6, 6)
            pygame.draw.line(s, self._c(base, dv), (0, y), (pw, y), 2)
        for _ in range(max(18, ph * 2)):
            y, x0 = rng.randint(1, ph - 2), rng.randint(0, max(1, pw - 10))
            pygame.draw.line(s, self._c(base, rng.choice((-32, -22, -14, 10, 18))),
                             (x0, y), (x0 + rng.randint(14, max(16, pw // 2)), y + rng.randint(-1, 1)), 1)
        sale = pygame.Surface((pw, ph), pygame.SRCALPHA)
        for _ in range(max(6, pw // 36)):
            sx, sy = rng.randint(0, max(1, pw - 20)), rng.randint(1, ph - 2)
            pygame.draw.line(sale, (218, 214, 200, rng.randint(18, 42)), (sx, sy), (sx + rng.randint(12, 46), sy), rng.randint(1, 2))
        s.blit(sale, (0, 0))
        for _ in range(1 if pw < 220 else 2):
            nx, ny = rng.randint(pw // 7, pw - pw // 7), rng.randint(max(4, ph // 4), max(5, ph - ph // 4))
            rx, ry = rng.randint(6, 13), rng.randint(3, max(4, ph // 5))
            pygame.draw.ellipse(s, self._c(base, -36), (nx - rx, ny - ry, rx * 2, ry * 2), 2)
            pygame.draw.ellipse(s, self._c(base, -58), (nx - rx // 2, ny - ry // 2, rx, ry))
        if giunti and pw > 240 and rng.random() < 0.78:
            jx = rng.randint(pw // 5, pw - pw // 5)
            pygame.draw.line(s, self._c(base, -74), (jx, 0), (jx, ph), 2)
            for ox in (-5, 6):
                for oy in (ph // 4, ph * 3 // 4):
                    s.fill((30, 16, 8), (jx + ox, oy, 2, 2))
        s = pygame.transform.scale(s, (h, w) if vert else (w, h))
        return pygame.transform.rotate(s, 90) if vert else s

    def _fai_placca(self, w, h, fill, bordo, rng, metallo=False, chiodi=(12, 12)):
        p = self._PAD
        sz = (w + p * 2, h + p * 2)
        surf = pygame.Surface(sz, pygame.SRCALPHA)
        pts = self._strappo(p, p, w, h, rng)
        pygame.draw.polygon(surf, (18, 9, 4, 150), [(x + 5, y + 6) for x, y in pts])
        pygame.draw.polygon(surf, fill, pts)
        if metallo:
            cor = pygame.Surface(sz, pygame.SRCALPHA)
            for _ in range(14):
                rx = rng.choice((p + rng.randint(0, 26), p + w - rng.randint(0, 26), p + rng.randint(0, w)))
                col = (118, 56, 32, rng.randint(36, 82)) if rng.random() < 0.65 else (82, 118, 108, rng.randint(30, 62))
                pygame.draw.circle(cor, col, (rx, rng.randint(p, p + h)), rng.randint(4, 14))
            cor.blit(self._mask(sz, pts), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            surf.blit(cor, (0, 0))
            pygame.draw.polygon(surf, bordo, self._strappo(p + 5, p + 5, w - 10, h - 10, rng, 1, 26), 2)
        else:
            surf.blit(self._patina_sale(sz, pts, rng, 0.9), (0, 0))
        pygame.draw.polygon(surf, self._BORDO, pts, 3)
        cx, cy = chiodi
        dg = 12 if h >= 50 else 0
        self._chiodo(surf, p + cx, p + cy, 4, dg)
        self._chiodo(surf, p + w - cx, p + cy, 4, dg)
        if h >= 90:
            self._chiodo(surf, p + cx, p + h - cy, 4)
            self._chiodo(surf, p + w - cx, p + h - cy, 4)
        return surf

    def _fai_bacheca(self, rng):
        surf = pygame.Surface((W, H), pygame.SRCALPHA)
        b = 22
        fr = pygame.Rect(88, 52, 1104, 616)
        inn = fr.inflate(-b * 2, -b * 2)
        pygame.draw.rect(surf, (10, 6, 4, 138), fr.move(9, 11), border_radius=6)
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
            surf.blit(self._legno(inn.w, dh, toni[i % 4], rng, giunti=True), (inn.x, y0))
            if i:
                pygame.draw.line(surf, (42, 22, 12), (inn.x, y0), (inn.right, y0), 4)
                pygame.draw.line(surf, (176, 132, 88), (inn.x, y0 + 3), (inn.right, y0 + 3), 1)
        marea = pygame.Surface(inn.size, pygame.SRCALPHA)
        onde = [(x, inn.h - 128 + int(math.sin(x * 0.011) * 10 + math.sin(x * 0.037) * 4)) for x in range(0, inn.w + 20, 16)]
        pygame.draw.polygon(marea, (24, 30, 26, 54), onde + [(inn.w, inn.h), (0, inn.h)])
        pygame.draw.lines(marea, (226, 222, 206, 92), False, onde, 4)
        pygame.draw.lines(marea, (244, 240, 228, 64), False, [(ox, oy - 3) for ox, oy in onde], 2)
        for sp, al in ((24, 30), (12, 48), (4, 86)):
            pygame.draw.rect(marea, (20, 10, 4, al), marea.get_rect(), sp)
        surf.blit(marea, inn.topleft)
        pygame.draw.rect(surf, self._BORDO, inn, 3)
        for bx, by in ((fr.x + 11, fr.y + 11), (fr.right - 11, fr.y + 11), (fr.x + 11, fr.bottom - 11), (fr.right - 11, fr.bottom - 11)):
            self._chiodo(surf, bx, by, 6, 18 if by < 100 else 0)
        tg = self._fai_placca(500, 76, self._MARINA, self._OTTONE, rng, metallo=True, chiodi=(16, 16))
        surf.blit(tg, (390 - self._PAD, 24 - self._PAD))
        return surf

    def _fai_foto(self, u, blink, patina):
        pw, ph = 224, 218
        foto = pygame.Surface((pw, ph), pygame.SRCALPHA)
        pygame.draw.rect(foto, (232, 220, 194), (0, 0, pw, ph), border_radius=2)
        pygame.draw.rect(foto, (118, 96, 70), (0, 0, pw, ph), 2, border_radius=2)
        fx, fy, fw, fh = 16, 16, pw - 32, 152
        sc = pygame.Surface((fw, fh))
        oriz = int(fh * 0.68)
        for y in range(oriz):
            pygame.draw.line(sc, mix((102, 158, 186), (212, 214, 198), y / max(1, oriz - 1)), (0, y), (fw, y))
        pygame.draw.polygon(sc, (116, 140, 150), [(0, oriz), (34, oriz - 14), (84, oriz - 7), (120, oriz)])
        for y in range(oriz, fh):
            pygame.draw.line(sc, mix((42, 92, 126), (24, 58, 86), (y - oriz) / max(1, fh - oriz - 1)), (0, y), (fw, y))
        pygame.draw.rect(sc, (88, 56, 34), (0, fh - 16, fw, 16))
        img = bust_img(look_of(u), 0, True, blink, 4)
        sc.blit(img, (fw // 2 - img.get_width() // 2, fh - img.get_height() + 12))
        foto.blit(sc, (fx, fy))
        pygame.draw.rect(foto, (78, 60, 42), (fx, fy, fw, fh), 2)
        txt(foto, fit(u["name"], font(26, True), pw - 26), 26, (42, 26, 16), (pw // 2, fy + fh + 25))
        foto.blit(patina, (0, 0))
        ang = -2.8
        rot = pygame.transform.rotozoom(foto, ang, 1.0)
        rw, rh = rot.get_size()
        tela = pygame.Surface((rw + 24, rh + 26), pygame.SRCALPHA)
        om = pygame.Surface((pw, ph), pygame.SRCALPHA)
        om.fill((16, 7, 3, 145))
        tela.blit(pygame.transform.rotozoom(om, ang, 1.0), (16, 19))
        tela.blit(rot, (8, 8))
        rad = math.radians(ang)
        self._chiodo(tela, 8 + rw / 2 + (-(ph / 2) + 10) * math.sin(rad),
                     8 + rh / 2 + (-(ph / 2) + 10) * math.cos(rad), 6, 12)
        return tela

    def _fai_ill(self, k, rng):
        iw, ih = 256, 164
        s = pygame.Surface((iw, ih))
        if k == "tonnellate":
            for y in range(106):
                pygame.draw.line(s, mix((72, 112, 146), (226, 178, 132), y / 105), (0, y), (iw, y))
            pygame.draw.rect(s, (48, 88, 120), (0, 98, iw, 34))
            pygame.draw.rect(s, (136, 124, 108), (0, 128, iw, 36))
            pygame.draw.line(s, (58, 48, 40), (0, 128), (iw, 128), 3)
            for rx, ry, rw, rh, c in ((12, 90, 98, 38, (46, 102, 134)), (116, 90, 98, 38, (168, 70, 46)),
                                      (20, 52, 94, 38, (198, 148, 54)), (128, 32, 90, 36, (50, 124, 98))):
                pygame.draw.rect(s, c, (rx, ry, rw, rh), border_radius=2)
                for gx in range(rx + 12, rx + rw - 8, 12):
                    pygame.draw.line(s, self._c(c, -42), (gx, ry + 5), (gx, ry + rh - 5), 3)
                pygame.draw.rect(s, (38, 26, 20), (rx, ry, rw, rh), 3, border_radius=2)
            for cx in (146, 200):
                pygame.draw.line(s, (40, 42, 48), (cx, 0), (cx, 22), 3)
            pygame.draw.rect(s, (214, 166, 48), (134, 18, 78, 12), border_radius=2)
            pygame.draw.rect(s, (38, 28, 22), (134, 18, 78, 12), 2, border_radius=2)
        elif k == "navi":
            for y in range(104):
                pygame.draw.line(s, mix((18, 36, 62), (48, 84, 118), y / 103), (0, y), (iw, y))
            for y in range(102, ih):
                pygame.draw.line(s, mix((24, 58, 90), (14, 36, 62), (y - 102) / max(1, ih - 103)), (0, y), (iw, y))
            pygame.draw.polygon(s, (62, 52, 46), [(0, 122), (20, 99), (64, 103), (84, 128), (0, 130)])
            pygame.draw.polygon(s, (226, 220, 206), [(28, 103), (52, 103), (46, 42), (34, 42)])
            pygame.draw.polygon(s, (176, 56, 46), [(30, 88), (50, 88), (48, 70), (32, 70)])
            pygame.draw.rect(s, (246, 220, 138), (34, 26, 12, 14))
            pygame.draw.polygon(s, (176, 56, 46), [(30, 26), (50, 26), (40, 16)])
            fas = pygame.Surface((iw, ih), pygame.SRCALPHA)
            pygame.draw.polygon(fas, (248, 224, 138, 52), [(42, 32), (iw, 64), (iw, 134)])
            s.blit(fas, (0, 0))
            pygame.draw.rect(s, (166, 56, 44), (156, 60, 14, 22))
            pygame.draw.rect(s, (224, 220, 208), (136, 74, 44, 22), border_radius=2)
            for wx in (143, 155, 167):
                pygame.draw.rect(s, (248, 212, 108), (wx, 80, 7, 8))
            scafo = [(110, 94), (240, 94), (226, 124), (122, 124)]
            pygame.draw.polygon(s, (40, 50, 64), scafo)
            pygame.draw.polygon(s, (164, 54, 46), [(116, 111), (232, 111), (226, 124), (122, 124)])
            pygame.draw.polygon(s, (22, 26, 34), scafo, 3)
            for wy, col in ((124, (24, 66, 100)), (142, (16, 46, 76))):
                pts = [(x, wy + int(math.sin(x * 0.07 + wy) * 5)) for x in range(-4, iw + 10, 10)]
                pygame.draw.polygon(s, col, pts + [(iw + 8, ih), (-4, ih)])
                pygame.draw.lines(s, (148, 190, 210), False, pts, 2)
        else:
            for y in range(98):
                pygame.draw.line(s, mix((66, 142, 186), (192, 220, 226), y / 97), (0, y), (iw, y))
            pygame.draw.circle(s, (244, 210, 96), (198, 48), 21)
            for y in range(96, ih):
                pygame.draw.line(s, mix((32, 128, 152), (18, 78, 110), (y - 96) / max(1, ih - 97)), (0, y), (iw, y))
            pygame.draw.polygon(s, (238, 232, 218), [(140, 92), (140, 60), (160, 90)])
            pygame.draw.polygon(s, (192, 72, 52), [(137, 92), (137, 68), (123, 90)])
            pygame.draw.polygon(s, (82, 50, 30), [(118, 94), (164, 94), (156, 104), (126, 104)])
            brina = pygame.Surface((iw, ih), pygame.SRCALPHA)
            brina.fill((218, 230, 234, 188))
            piv = (128, ih + 10)
            fan = [piv] + [(piv[0] + 160 * math.cos(math.radians(a)), piv[1] - 160 * math.sin(math.radians(a))) for a in range(28, 134, 6)]
            pygame.draw.polygon(brina, (0, 0, 0, 0), fan)
            s.blit(brina, (0, 0))
            ang = math.radians(132)
            pygame.draw.line(s, (34, 36, 42), (piv[0] + 20 * math.cos(ang), piv[1] - 20 * math.sin(ang)),
                             (piv[0] + 148 * math.cos(ang), piv[1] - 148 * math.sin(ang)), 8)
            pygame.draw.rect(s, (58, 38, 24), (0, 0, iw, ih), 8)
        out = pygame.transform.smoothscale(s, (128, 82))
        out.blit(self._patina_sale((128, 82), [(0, 0), (128, 0), (128, 82), (0, 82)], rng, 0.7), (0, 0))
        return out

    def _fai_scheda(self, k, acc, tint, rng):
        w, h, p = 664, 132, self._PAD
        sz = (w + p * 2, h + p * 2)
        surf = pygame.Surface(sz, pygame.SRCALPHA)
        pts = self._strappo(p, p, w, h, rng, 3, 22)
        pygame.draw.polygon(surf, (18, 9, 4, 155), [(x + 6, y + 7) for x, y in pts])
        pygame.draw.polygon(surf, self._CARTA, pts)
        surf.blit(self._patina_sale(sz, pts, rng, 1.05), (0, 0))

        # banda vernice (usura confinata alla meta' destra e al bordo basso per non disturbare il titolo)
        top = pygame.Surface(sz, pygame.SRCALPHA)
        bordo_giu = [(x, p + 34 + rng.randint(-2, 2)) for x in range(p - 6, p + w + 24, 18)]
        banda_col = self._c(acc, -18)
        pygame.draw.polygon(top, banda_col, [(p - 6, p - 6), (p + w + 6, p - 6)] + list(reversed(bordo_giu)))
        for _ in range(14):
            sx = rng.randint(p + 320, p + w - 24) if rng.random() < 0.78 else rng.randint(p + 8, p + w - 24)
            sy = rng.randint(p + 2, p + 29) if sx >= p + 320 else rng.randint(p + 26, p + 32)
            pygame.draw.line(top, self._c(banda_col, rng.choice((-22, -12, 10))),
                             (sx, sy), (sx + rng.randint(10, 38), sy), rng.randint(2, 3))
        for _ in range(8):
            pygame.draw.ellipse(top, (226, 220, 206, rng.randint(32, 68)),
                                (rng.randint(p + 360, p + w - 24), rng.randint(p + 4, p + 26), rng.randint(4, 14), rng.randint(2, 5)))
        top.blit(self._mask(sz, pts), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        surf.blit(top, (0, 0))
        pygame.draw.lines(surf, self._BORDO, False, [(clamp(x, p, p + w), y) for x, y in bordo_giu], 2)

        # riquadri interni puliti per i numeri
        placca_pts = self._strappo(p + 158, p + 46, 368, 72, rng, 2, 26)
        pygame.draw.polygon(surf, (244, 234, 210), placca_pts)
        pygame.draw.polygon(surf, (164, 136, 98), placca_pts, 4)
        pygame.draw.polygon(surf, (104, 76, 48), placca_pts, 2)

        bp_pts = self._strappo(p + w - 126, p + 46, 112, 72, rng, 2, 22)
        pygame.draw.polygon(surf, tint, bp_pts)
        pygame.draw.polygon(surf, self._c(acc, 36), bp_pts, 4)
        pygame.draw.polygon(surf, self._c(acc, -22), bp_pts, 2)

        ix, iy = p + 14, p + 42
        pygame.draw.rect(surf, (24, 12, 6, 120), (ix + 2, iy + 3, 132, 86))
        pygame.draw.rect(surf, self._SCURO, (ix - 3, iy - 3, 134, 88))
        surf.blit(self._ill[k], (ix, iy))
        pygame.draw.rect(surf, self._BORDO, (ix - 3, iy - 3, 134, 88), 3)
        for dx, dy in ((2, 2), (126, 2), (2, 78), (126, 78)):
            self._chiodo(surf, ix + dx, iy + dy, 2)

        pygame.draw.polygon(surf, self._BORDO, pts, 3)
        self._chiodo(surf, p + 17, p + 17, 5, 18)
        self._chiodo(surf, p + w - 17, p + 17, 5, 14)
        return surf

    def rc(self):
        return pygame.Rect(132, 574, 172, 46), pygame.Rect(318, 574, 214, 46)

    def eventi(self, e):
        back, edit = self.rc()
        if e.type == pygame.KEYDOWN and e.key in (pygame.K_ESCAPE, pygame.K_RETURN):
            self.prossima = "hub"
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if back.collidepoint(e.pos):
                self.prossima = "hub"
            elif edit.collidepoint(e.pos):
                self.prossima = ("avatar", None)

    def aggiorna(self, dt):
        self.t += dt

    def disegna(self, s):
        a, t, u = self.app, self.t, self.app.user
        ease, p = smooth(t / 0.9), self._PAD

        fondo(a, s)
        s.blit(self._bacheca, (0, 0))
        txt(s, "Il tuo profilo", 34, (246, 236, 210), (W // 2, 48 if self.porto_txt else 62), shadow=self._BORDO)
        if self.porto_txt:
            txt(s, self.porto_txt, 17, (238, 202, 118), (W // 2, 79))

        foto = self._foto[1 if (t % 4.3) < .13 else 0]
        s.blit(foto, (296 - foto.get_width() // 2, 238 - foto.get_height() // 2))

        lv, fr = livello(u)
        gr = pygame.Rect(132, 376, 328, 96)
        s.blit(self._gr_bg, (gr.x - p, gr.y - p))
        mc = (gr.x + 52, gr.centery)
        if lv > 0:
            medaglia(s, mc, 28, lv, True, t)
        else:
            pygame.draw.circle(s, (20, 38, 56), mc, 26)
            pygame.draw.circle(s, (46, 76, 104), mc, 20, 2)
            pygame.draw.circle(s, self._OTTONE, mc, 26, 2)
        pygame.draw.line(s, (148, 118, 66), (gr.x + 98, gr.y + 14), (gr.x + 98, gr.bottom - 14), 2)
        txt(s, "GRADO ATTUALE", 15, (232, 196, 114), (gr.x + 110, gr.y + 23), "midleft")
        txt(s, fit(LIVELLI[lv], font(20, True), 204), 20, (248, 240, 222), (gr.x + 110, gr.y + 51), "midleft")
        txt(s, f"Grado {lv + 1} di {len(LIVELLI)}", 16, (182, 208, 224), (gr.x + 110, gr.y + 77), "midleft", bold=False)

        bx = pygame.Rect(132, 484, 328, 66)
        s.blit(self._bx_bg, (bx.x - p, bx.y - p))
        bar = pygame.Rect(bx.x + 18, bx.y + 16, bx.w - 36, 15)
        pygame.draw.rect(s, (184, 168, 134), bar)
        if fr * ease > .02:
            pygame.draw.rect(s, (72, 128, 82) if lv == len(LIVELLI) - 1 else (36, 106, 98),
                             (bar.x, bar.y, max(12, int(bar.w * fr * ease)), bar.h))
        pygame.draw.rect(s, self._BORDO, bar, 2)
        max_lv = lv == len(LIVELLI) - 1
        msg = "Grado massimo raggiunto!" if max_lv else fit(f"Prossimo: {LIVELLI[lv + 1]}", font(17, False), bx.w - 28)
        txt(s, msg, 17, (48, 102, 56) if max_lv else (82, 56, 36), (bx.centerx, bx.y + 49), bold=max_lv)

        pl, f_num, f_unit = u["plays"], font(44, True), font(20, True)
        for i, (g, k, titolo, uno, molti, acc, _) in enumerate(self.CARDS):
            rp = smooth((t - .08 - i * .12) / .38)
            if rp <= 0:
                continue
            r = pygame.Rect(484 + int((1 - rp) * 32), 118 + i * 150, 664, 132)
            s.blit(self._schede[i], (r.x - p, r.y - p))
            txt(s, titolo, 21, (255, 250, 236), (r.x + 36, r.y + 17), "midleft", shadow=self._BORDO)
            val = int(u["prog"].get(k, 0) * ease)
            num_txt = str(val)
            txt(s, num_txt, 44, (30, 18, 10), (r.x + 172, r.y + 82), "midleft")
            ux = r.x + 184 + f_num.size(num_txt)[0]
            txt(s, fit(uno if val == 1 else molti, f_unit, max(40, r.x + 516 - ux)), 20, (58, 36, 20), (ux, r.y + 84), "midleft")
            n_part = pl.get(g, 0)
            cx_bp = r.right - 70
            txt(s, str(n_part), 28, self._c(acc, -36), (cx_bp, r.y + 69))
            txt(s, "partita" if n_part == 1 else "partite", 17, (30, 18, 10), (cx_bp, r.y + 98))

        back, edit = self.rc()
        btn(s, back, "Indietro", back.collidepoint(a.mpos))
        btn(s, edit, "Modifica avatar", edit.collidepoint(a.mpos), 21)
        tx = 1148 - (self._ti_bg.get_width() - p * 2)
        s.blit(self._ti_bg, (tx - p, 576 - p))
        txt(s, self._info, 18, (242, 230, 200), (tx + (self._ti_bg.get_width() - p * 2) // 2, 597), bold=False)