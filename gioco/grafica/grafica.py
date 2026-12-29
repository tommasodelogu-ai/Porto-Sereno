"""Container, operaio pixel-art, disegni comuni, medaglie e card profilo."""
import math
import os
import pygame
import random
from gioco.nucleo.config import (
    ASSETS_DIR, CONTAINERS, CREAM, CW, FLOOR_Y, FOG_ALPHA, GROUND, H, HORIZON, INK, MUSTARD, VPX,
    W, WHITE,
)
from gioco.nucleo.utils import clamp, mix, smooth
from gioco.nucleo.dati import (
    BOOT, CAPE, GOLD, GOLDD, KERCH, LIVELLI, PANTS, PX_OUT, REFL, SHIRT, STAT, VISOR, lab_stat,
    livello,
)
from gioco.nucleo.ui import fit, font, panel, shadow, star, txt


# ====================== CONTAINER ======================
_cc = {}


def _container_surf(w, h, color, shade, label):
    key = (w, h, color, round(shade, 3), label if w >= CW else None)
    if key in _cc:
        return _cc[key]
    dx, dy = max(8, round(w * .075)), max(5, round(h * .14))
    c = mix(color, (52, 46, 58), shade)
    dark = mix(c, (0, 0, 0), .36)
    deep = mix(c, (0, 0, 0), .52)
    light = mix(c, (255, 255, 255), .32)
    hi = mix(c, (255, 255, 255), .48)
    rib = mix(c, (0, 0, 0), .18)

    surf = pygame.Surface((w + dx + 2, h + dy + 2), pygame.SRCALPHA)
    top = [(0, dy), (w, dy), (w + dx, 0), (dx, 0)]
    side = [(w, dy), (w + dx, 0), (w + dx, h), (w, h + dy)]
    edge = mix(dark, (0, 0, 0), .45)

    # Tetto isometrico con nervature e riflesso sul bordo anteriore
    pygame.draw.polygon(surf, light, top)
    for x in range(12, w - 6, max(10, w // 14)):
        pygame.draw.line(surf, mix(light, c, .48), (x, dy - 1), (x + dx - 1, 1), 2)
        pygame.draw.line(surf, hi, (x + 2, dy - 1), (x + dx + 1, 1), 1)
    pygame.draw.line(surf, hi, (2, dy + 1), (w - 2, dy + 1), 2)

    # Fianco destro in ombra (testata con porte)
    pygame.draw.polygon(surf, dark, side)
    pygame.draw.polygon(surf, deep, [(w + 2, dy + 2), (w + dx - 2, 3), (w + dx - 2, h - 2), (w + 2, h + dy - 3)])
    # Cerniere e aste di chiusura sul fianco destro
    mid_sx, mid_sy = w + dx // 2, dy // 2
    pygame.draw.line(surf, edge, (mid_sx, mid_sy + 2), (mid_sx, mid_sy + h - 2), 1)
    for hy in range(dy + 10, h + dy - 8, max(12, h // 4)):
        pygame.draw.line(surf, mix(light, c, .35), (w + 1, hy), (w + dx - 2, hy - dy + 1), 2)

    pygame.draw.polygon(surf, edge, top, 1)
    pygame.draw.polygon(surf, edge, side, 1)

    # Parete frontale principale con gradiente verticale + occlusione inferiore
    f = pygame.Rect(0, dy, w, h)
    pygame.draw.rect(surf, dark, f, border_radius=3)
    b = f.inflate(-8, -8)
    top_c, bot_c = mix(c, (255, 255, 255), .14), mix(c, (0, 0, 0), .20)
    for i in range(b.h):
        pygame.draw.line(surf, mix(top_c, bot_c, i / max(1, b.h - 1)), (b.left, b.top + i), (b.right - 1, b.top + i))

    # Lamiera grecata 3D (gola in ombra + cresta illuminata)
    step = max(8, b.w // 17)
    for x in range(b.left + 8, b.right - 18, step):
        pygame.draw.line(surf, rib, (x, b.top + 5), (x, b.bottom - 5), 4)
        pygame.draw.line(surf, deep, (x, b.top + 5), (x, b.bottom - 5), 1)
        pygame.draw.line(surf, light, (x + 3, b.top + 5), (x + 3, b.bottom - 5), 2)

    # Longheroni superiore e inferiore con bisello metallico
    pygame.draw.rect(surf, light, (b.left, b.top, b.w, 4), border_radius=2)
    pygame.draw.line(surf, hi, (b.left + 1, b.top + 1), (b.right - 2, b.top + 1), 1)
    pygame.draw.rect(surf, deep, (b.left, b.bottom - 3, b.w, 3), border_radius=1)

    # Fascia grafica e codice matricola stile shipping
    if w >= 120 and h >= 50:
        band_y = b.top + 11
        pygame.draw.rect(surf, (248, 244, 234), (b.left + 10, band_y, 54, 14), border_radius=3)
        code = font(11, True).render("PSCU", True, deep)
        surf.blit(code, code.get_rect(center=(b.left + 37, band_y + 7)))
        # Pittogramma giallo/nero di avviso sul pannello sinistro
        pygame.draw.rect(surf, (238, 188, 68), (b.left + 10, band_y + 18, 14, 14), border_radius=2)
        pygame.draw.rect(surf, deep, (b.left + 10, band_y + 18, 14, 14), 1, border_radius=2)

    # Aste di chiusura verticali (locking bars) con camme e maniglie a destra
    bar_light = mix(light, WHITE, .25)
    for bx in (b.right - 15, b.right - 9):
        pygame.draw.line(surf, deep, (bx + 1, b.top + 4), (bx + 1, b.bottom - 4), 3)
        pygame.draw.line(surf, bar_light, (bx, b.top + 4), (bx, b.bottom - 4), 2)
        for cy_lock in (b.top + 8, b.bottom - 10):
            pygame.draw.rect(surf, edge, (bx - 2, cy_lock, 5, 4), border_radius=1)
        # Maniglia centrale
        my_lock = b.centery + 4
        pygame.draw.rect(surf, edge, (bx - 5, my_lock, 6, 3), border_radius=1)

    # Montanti angolari e blocchi d'angolo ISO (corner castings) con fori twist-lock
    cast = mix(dark, (0, 0, 0), .35)
    cast_hi = mix(light, (180, 190, 200), .35)
    corners = [
        (f.left, f.top),
        (f.right - 11, f.top),
        (f.left, f.bottom - 9),
        (f.right - 11, f.bottom - 9),
    ]
    for cx, cy in corners:
        pygame.draw.rect(surf, cast, (cx, cy, 11, 9), border_radius=2)
        pygame.draw.rect(surf, cast_hi, (cx, cy, 11, 9), 1, border_radius=2)
        pygame.draw.circle(surf, (24, 28, 36), (cx + 5, cy + 4), 2)

    # Contorno netto per staccare bene il volume sullo sfondo
    pygame.draw.rect(surf, edge, f, 1, border_radius=3)

    # Targhetta peso ben leggibile al centro
    if label is not None and w >= CW:
        lb = pygame.Rect(0, 0, 68, 30)
        lb.center = (w // 2 - 6, dy + h // 2 + 4)
        pygame.draw.rect(surf, deep, lb.move(2, 2), border_radius=6)
        pygame.draw.rect(surf, (252, 246, 232), lb, border_radius=6)
        pygame.draw.rect(surf, mix(c, INK, .55), lb, 2, border_radius=6)
        img = font(20, True).render(f"{label} t", True, INK)
        surf.blit(img, img.get_rect(center=lb.center))

    _cc[key] = (surf, dx, dy)
    return _cc[key]


def draw_container(s, rect, color, glow=0.0, shade=0.0, label=None):
    r = pygame.Rect(rect)
    surf, dx, dy = _container_surf(r.w, r.h, color, shade, label)
    s.blit(surf, (r.x, r.y - dy))
    if glow > 0:
        pts = [
            (r.x, r.y),
            (r.x + dx, r.y - dy),
            (r.right + dx, r.y - dy),
            (r.right + dx, r.bottom - dy),
            (r.right, r.bottom),
            (r.x, r.bottom),
        ]
        pygame.draw.polygon(s, mix(WHITE, (255, 214, 90), glow), pts, 4)


_px = {}


def R(s, c, x, y, w, h):
    s.fill(c, (x, y, w, h))


def outline(surf, col=PX_OUT):
    out = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
    sil = pygame.mask.from_surface(surf).to_surface(setcolor=(*col, 255), unsetcolor=(0, 0, 0, 0))
    for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        out.blit(sil, (dx, dy))
    out.blit(surf, (0, 0))
    return out


def body_native(look, kind, f):
    key = ("w", look, kind, f)
    if key in _px:
        return _px[key]
    gender, hair, style, eye, (sk, skd), (vest, vestd), (hel, held, hell), rank = look
    fem = gender == "F"
    s = pygame.Surface((24, 32), pygame.SRCALPHA)
    oy = -1 if (kind == "idle" and f == 1) or (kind == "walk" and f in (1, 3)) else 0
    la, ra = [(0, 0), (2, 0), (0, 0), (0, 2)][f] if kind == "walk" else (0, 0)
    if rank >= 6:                                                 # mantello dietro la schiena
        R(s, CAPE, 3, 13 + oy, 18, 15)
        R(s, GOLD, 3, 13 + oy, 1, 15)
        R(s, GOLD, 20, 13 + oy, 1, 15)
    for x0, lift in ((8, la), (13, ra)):
        R(s, PANTS, x0, 22, 3, 6 - lift)
        R(s, BOOT, x0, 28 - lift, 4, 2)
    if style == 3:
        R(s, hair, 6, 6 + oy, 3, 11)
    elif style == 4:
        for rx, ry, rw, rh in ((6, 6, 2, 2), (5, 8, 2, 3), (4, 10, 2, 3), (5, 13, 1, 1)):
            R(s, hair, rx, ry + oy, rw, rh)
    elif style == 5:
        R(s, hair, 6, 6 + oy, 3, 5)
        R(s, hair, 7, 11 + oy, 2, 1)
    R(s, vest, 7, 13 + oy, 10, 9)
    R(s, vestd, 15, 13 + oy, 2, 9)
    if rank < 3:                                                  # gilet da lavoro con strisce riflettenti
        R(s, REFL, 7, 16 + oy, 10, 1)
        R(s, REFL, 7, 19 + oy, 10, 1)
    R(s, SHIRT, 10, 12 + oy, 4, 1)
    if rank in (1, 2):                                            # Mozzo, Gruista: fazzoletto rosso al collo
        R(s, KERCH, 9, 13 + oy, 6, 1); R(s, KERCH, 10, 14 + oy, 4, 1); R(s, KERCH, 11, 15 + oy, 2, 1)
    elif rank >= 3:                                               # dal Capitano: giacca con camicia bianca e bottoni dorati
        R(s, WHITE, 10, 13 + oy, 4, 1); R(s, WHITE, 11, 14 + oy, 2, 1)
        for bx, by in ((9, 16), (14, 16), (9, 19), (14, 19)):
            R(s, GOLD, bx, by + oy, 1, 1)
    if rank >= 4:                                                 # nastrini di merito sul petto
        R(s, KERCH, 12, 15 + oy, 1, 1); R(s, (80, 130, 220), 13, 15 + oy, 1, 1)
    if rank >= 7:
        R(s, GOLD, 13, 17 + oy, 2, 2); R(s, (255, 244, 170), 13, 17 + oy, 1, 1)
    if fem:
        R(s, vestd, 7, 21 + oy, 10, 1)
    sw = [0, 1, 0, -1][f] if kind == "walk" else 0
    man = vest if rank >= 3 else SHIRT                            # maniche: da Capitano nel colore della giacca
    R(s, man, 5, 14 + oy + sw, 2, 6)
    R(s, sk, 5, 20 + oy + sw, 2, 2)
    R(s, man, 17, 14 + oy - sw, 2, 6)
    R(s, sk, 17, 20 + oy - sw, 2, 2)
    if rank >= 4:                                                 # spalline e polsini dorati
        eh = 2 if rank >= 5 else 1
        R(s, GOLD, 5, 13 + oy, 3, eh); R(s, GOLD, 16, 13 + oy, 3, eh)
        R(s, GOLD, 5, 19 + oy + sw, 2, 1); R(s, GOLD, 17, 19 + oy - sw, 2, 1)
    R(s, sk, 8, 6 + oy, 8, 7)
    R(s, skd, 8, 12 + oy, 8, 1)
    R(s, skd, 16, 9 + oy, 1, 2)
    for ex in (11, 14):
        R(s, PX_OUT, ex, 8 + oy, 1, 1)
        R(s, eye, ex, 9 + oy, 1, 1)
        if fem:
            R(s, PX_OUT, ex - 1, 7 + oy, 1, 1)
    R(s, (200, 86, 100) if fem else PX_OUT, 13, 11 + oy, 2, 1)
    if style == 1:
        R(s, hair, 8, 6 + oy, 2, 3)
    elif style == 2:
        R(s, hair, 8, 6 + oy, 2, 6); R(s, hair, 10, 6 + oy, 6, 1)
    elif style == 3:
        R(s, hair, 8, 6 + oy, 2, 7); R(s, hair, 10, 6 + oy, 6, 1)
    elif style == 4:
        R(s, hair, 8, 6 + oy, 2, 3); R(s, hair, 10, 6 + oy, 6, 1)
    elif style == 5:
        R(s, hair, 8, 6 + oy, 2, 4); R(s, hair, 10, 6 + oy, 2, 1); R(s, hair, 13, 6 + oy, 2, 1)
    if rank >= 3:                                                 # berretto da capitano (stesso colore dell'elmetto scelto)
        R(s, hel, 9, 2 + oy, 6, 1); R(s, hel, 8, 3 + oy, 8, 1)
        R(s, held if rank < 4 else GOLD, 7, 4 + oy, 10, 1)
        R(s, VISOR, 6, 5 + oy, 13, 1)
        R(s, GOLD, 10 if rank >= 5 else 11, 3 + oy, 4 if rank >= 5 else 2, 1)
        if rank >= 7:
            R(s, (120, 184, 96), 6, 3 + oy, 1, 2); R(s, (120, 184, 96), 17, 3 + oy, 1, 2)
    else:
        R(s, hel, 10, 2 + oy, 4, 1); R(s, hel, 8, 3 + oy, 8, 1); R(s, hel, 7, 4 + oy, 10, 1)
        R(s, held, 6, 5 + oy, 13, 1); R(s, hell, 9, 3 + oy, 2, 1)
        if rank == 2:                                             # Gruista: lampada sull'elmetto
            R(s, (255, 244, 170), 11, 2 + oy, 2, 1)
    _px[key] = outline(s)
    return _px[key]


def bust_native(look, mouth, happy, blink):
    key = ("b", look, mouth, happy, blink)
    if key in _px:
        return _px[key]
    gender, hair, style, eye, (sk, skd), (vest, vestd), (hel, held, hell), rank = look
    fem = gender == "F"
    s = pygame.Surface((52, 56), pygame.SRCALPHA)
    cx, BROW, PINK = 26, (120, 84, 64), (255, 150, 140)
    if rank >= 6:                                                 # mantello dietro le spalle
        pygame.draw.polygon(s, CAPE, [(cx - 14, 38), (cx + 14, 38), (cx + 25, 56), (cx - 25, 56)])
        for sx in (-1, 1):
            pygame.draw.line(s, GOLD, (cx + sx * 14, 38), (cx + sx * 25, 56), 2)
    for sx in (-1, 1):
        sh, hand = (cx + sx * 13, 43), (cx + sx * 16, 58)
        pygame.draw.line(s, SHIRT, sh, hand, 5)
        pygame.draw.circle(s, SHIRT, sh, 3)
        pygame.draw.circle(s, sk, hand, 4)
    pygame.draw.rect(s, SHIRT, (cx - 17, 40, 34, 20), border_radius=8)
    for x0 in (cx - 18, cx + 5):
        pygame.draw.rect(s, vest, (x0, 41, 13, 20), border_radius=5)
        if rank < 3:                                              # gilet da lavoro con strisce riflettenti
            R(s, REFL, x0, 47, 13, 2)
            R(s, REFL, x0, 53, 13, 2)
    R(s, vestd, cx - 6, 41, 1, 20)
    R(s, vestd, cx + 5, 41, 1, 20)
    if rank >= 3:                                                 # giacca chiusa al centro
        R(s, vest, cx - 5, 41, 10, 20)
    if style == 3:
        pygame.draw.rect(s, hair, (cx - 17, 20, 34, 26), border_radius=10)
    elif style == 4:
        pygame.draw.circle(s, hair, (cx + 17, 27), 5)
        pygame.draw.rect(s, hair, (cx + 14, 24, 6, 12), border_radius=3)
        R(s, (210, 70, 70), cx + 13, 25, 3, 2)
    elif style == 5:
        for dx, dy in ((-14, 22), (14, 22), (-13, 29), (13, 29), (-9, 18), (9, 18)):
            pygame.draw.circle(s, hair, (cx + dx, dy), 5)
    R(s, skd, cx - 4, 36, 8, 6)
    if rank in (1, 2):                                            # Mozzo, Gruista: fazzoletto rosso al collo
        tri = [(cx - 8, 37), (cx + 8, 37), (cx, 50)]
        pygame.draw.polygon(s, KERCH, tri)
        pygame.draw.polygon(s, (140, 36, 46), tri, 1)
        pygame.draw.circle(s, (160, 44, 54), (cx, 41), 2)
    elif rank >= 3:                                               # dal Capitano: camicia bianca, risvolti e bottoni dorati
        pygame.draw.polygon(s, WHITE, [(cx - 6, 37), (cx + 6, 37), (cx, 48)])
        pygame.draw.polygon(s, vestd, [(cx - 6, 37), (cx - 9, 37), (cx - 2, 50), (cx, 48)])
        pygame.draw.polygon(s, vestd, [(cx + 6, 37), (cx + 9, 37), (cx + 2, 50), (cx, 48)])
        for bx, by in ((-5, 52), (5, 52), (-5, 56), (5, 56)):
            pygame.draw.circle(s, GOLD, (cx + bx, by), 2)
            R(s, GOLDD, cx + bx, by, 1, 1)
        if rank >= 4:                                             # spalline dorate e nastrini di merito
            fr = 4 if rank >= 5 else 0
            for sx in (-1, 1):
                x0 = cx - 19 if sx < 0 else cx + 10
                R(s, GOLD, x0, 40, 9, 4)
                R(s, GOLDD, x0, 43, 9, 1)
                for k in range(0, fr * 2, 2):
                    R(s, GOLD, x0 + 1 + k, 44, 1, 2)
            for k, c in enumerate((KERCH, (80, 130, 220), GOLD)):
                R(s, c, cx + 7 + k * 3, 46, 3, 2)
        if rank >= 7:                                             # stella d'oro sul petto
            st = [(cx - 9 + (5 if i % 2 == 0 else 2) * math.cos(-math.pi / 2 + i * math.pi / 5),
                   51 + (5 if i % 2 == 0 else 2) * math.sin(-math.pi / 2 + i * math.pi / 5)) for i in range(10)]
            pygame.draw.polygon(s, GOLD, st)
            pygame.draw.polygon(s, GOLDD, st, 1)
    for sx in (-1, 1):
        pygame.draw.circle(s, skd, (cx + sx * 13, 25), 3)
    pygame.draw.circle(s, skd, (cx + 1, 25), 13)
    pygame.draw.circle(s, sk, (cx, 24), 13)
    R(s, PINK, cx - 10, 27, 3, 2)
    R(s, PINK, cx + 7, 27, 3, 2)
    for ex in (cx - 6, cx + 4):
        ey = 23
        R(s, BROW, ex - 2, ey - 7 - (2 if happy else 0), 5, 1)
        if happy:
            R(s, PX_OUT, ex - 2, ey + 1, 1, 2); R(s, PX_OUT, ex - 1, ey, 3, 1); R(s, PX_OUT, ex + 2, ey + 1, 1, 2)
        elif blink:
            R(s, PX_OUT, ex - 1, ey + 1, 3, 1)
        else:
            R(s, PX_OUT, ex - 1, ey - 3, 3, 6)
            R(s, eye, ex - 1, ey - 2, 3, 4)
            R(s, PX_OUT, ex, ey - 1, 1, 2)
            R(s, WHITE, ex - 1, ey - 2, 1, 1)
            if fem:
                R(s, PX_OUT, ex - 2, ey - 3, 1, 1)
    R(s, skd, cx - 4, 27, 2, 2)
    mx, lip = cx - 3, ((196, 84, 98) if fem else PX_OUT)
    if mouth:
        R(s, (125, 42, 52), mx - 3, 31, 6, 1 + mouth)
    elif happy:
        for dx, dy, w in ((-4, 30, 1), (-3, 31, 1), (-2, 32, 4), (2, 31, 1), (3, 30, 1)):
            R(s, lip, mx + dx, dy, w, 1)
    else:
        R(s, lip, mx - 3, 31, 5, 1)
        R(s, lip, mx - 4, 30, 1, 1)
    if style == 1:
        R(s, hair, cx - 13, 22, 3, 6); R(s, hair, cx + 10, 22, 3, 6)
    elif style == 2:
        R(s, hair, cx - 13, 22, 3, 10); R(s, hair, cx + 10, 22, 3, 10); R(s, hair, cx - 11, 21, 23, 3)
    elif style == 3:
        R(s, hair, cx - 14, 22, 4, 14); R(s, hair, cx + 10, 22, 4, 14); R(s, hair, cx - 11, 21, 23, 3)
    elif style == 4:
        R(s, hair, cx - 13, 22, 3, 6); R(s, hair, cx + 10, 22, 3, 6); R(s, hair, cx - 11, 21, 23, 3)
    elif style == 5:
        for dx in (-9, -3, 3, 9):
            pygame.draw.circle(s, hair, (cx + dx, 22), 3)
        for dx in (-12, 12):
            pygame.draw.circle(s, hair, (cx + dx, 27), 3)
    if rank >= 3:                                                 # berretto da capitano (stesso colore dell'elmetto scelto)
        pts = [(cx + 16 * math.cos(a * math.pi / 18), 17 - 12 * math.sin(a * math.pi / 18)) for a in range(19)]
        pygame.draw.polygon(s, hel, pts)
        pygame.draw.rect(s, hel, (cx - 17, 14, 34, 6), border_radius=2)
        R(s, hell, cx - 12, 9, 6, 2)
        band = held if rank < 4 else GOLD
        R(s, band, cx - 17, 16, 34, 3)
        if rank >= 5:
            R(s, GOLDD, cx - 17, 19, 34, 1)
        pygame.draw.rect(s, VISOR, (cx - 16, 19, 32, 4), border_radius=2)
        R(s, (84, 78, 100), cx - 13, 19, 26, 1)
        if rank >= 5:                                             # ricami dorati sulla visiera
            for dx in (-11, -7, -3, 1, 5, 9):
                R(s, GOLD, cx + dx, 21, 2, 1)
        pygame.draw.circle(s, GOLD, (cx, 13), 5 if rank >= 5 else 4)
        pygame.draw.circle(s, GOLDD, (cx, 13), 5 if rank >= 5 else 4, 1)
        R(s, VISOR, cx - 1, 12, 2, 2)
        if rank >= 7:                                             # alloro ai lati del berretto
            for sx in (-1, 1):
                for k in range(4):
                    pygame.draw.circle(s, (120, 184, 96) if k % 2 else (176, 210, 100), (cx + sx * (12 + k * 2), 12 - k * 1 + 3 - (3 if k == 0 else 0)), 2)
    else:
        pts = [(cx + 15 * math.cos(a * math.pi / 18), 20 - 15 * math.sin(a * math.pi / 18)) for a in range(19)]
        pygame.draw.polygon(s, hel, pts)
        pygame.draw.rect(s, hel, (cx - 19, 19, 38, 4), border_radius=2)
        R(s, held, cx - 19, 22, 38, 1); R(s, hell, cx - 2, 5, 4, 14); R(s, hell, cx - 11, 9, 5, 2)
        pygame.draw.circle(s, WHITE, (cx + 9, 12), 2)
        if rank == 2:                                             # Gruista: lampada sull'elmetto
            pygame.draw.rect(s, (70, 70, 84), (cx - 6, 4, 12, 9), border_radius=3)
            pygame.draw.circle(s, (255, 244, 170), (cx, 9), 3)
            pygame.draw.circle(s, GOLDD, (cx, 9), 3, 1)
    _px[key] = outline(s)
    return _px[key]


def body_img(look, kind, f, ps, flip=False):
    key = ("ws", look, kind, f, ps, flip)
    if key not in _px:
        im = pygame.transform.scale(body_native(look, kind, f), (24 * ps, 32 * ps))
        _px[key] = pygame.transform.flip(im, True, False) if flip else im
    return _px[key]


def bust_img(look, mouth, happy, blink, ps):
    key = ("bs", look, mouth, happy, blink, ps)
    if key not in _px:
        _px[key] = pygame.transform.scale(bust_native(look, mouth, happy, blink), (52 * ps, 56 * ps))
    return _px[key]


def draw_body(s, look, x, feet, face=1, t=0.0, ps=3, walk=False):
    shadow(s, x, feet, ps * 19, 80)
    kind, f = ("walk", int(t * 10) % 4) if walk else ("idle", int(t * 2) % 2)
    s.blit(body_img(look, kind, f, ps, face < 0), (x - 12 * ps, feet - 30 * ps))


def draw_bust(s, look, x, top, ps, t=0.0, happy=False, talk=False):
    mouth = int(abs(math.sin(t * 13)) * 3) if talk else 0
    img = bust_img(look, min(mouth, 2), happy, (t % 4.3) < 0.13, ps)
    s.blit(img, (x - img.get_width() // 2, top))


# ====================== DISEGNO COMUNE ======================
_conf = None


def confetti(s, t, n):
    global _conf
    if _conf is None:
        r = random.Random(11)
        cols = [(222, 168, 84), (198, 100, 80), (74, 142, 146), (125, 162, 130), (90, 118, 155), (145, 95, 120), (250, 240, 220)]
        _conf = [(r.uniform(0, W), r.uniform(-300, 0), r.uniform(110, 240), r.uniform(10, 40), r.uniform(0, 6.3), r.uniform(-6, 6), r.choice(cols)) for _ in range(140)]
    for x0, y0, v, amp, ph, rs, col in _conf[:n]:
        y = y0 + t * v
        if y < -20 or y > H + 20:
            continue
        x, a = x0 + math.sin(t * 2 + ph) * amp, ph + t * rs
        ca, sa = math.cos(a), math.sin(a)
        pygame.draw.polygon(s, col, [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in ((-6, -3), (6, -3), (6, 3), (-6, 3))])


def draw_device_icon(s, c, t, alpha=255, sc=1.0, cw=True):
    ph = (t % 2.6) / 2.6
    e = smooth(min(ph / 0.65, 1.0))
    fade = min(1.0, ph / 0.08) * (1.0 if ph < 0.8 else max(0.0, (1.0 - ph) / 0.2))
    tmp = pygame.Surface((110, 110), pygame.SRCALPHA)
    ctr, Rr, col = (55, 55), 40, (214, 120, 40)
    a0, a1 = math.radians(-140), math.radians(-40)
    pts = [(ctr[0] + Rr * math.cos(a0 + (a1 - a0) * i / 12), ctr[1] + Rr * math.sin(a0 + (a1 - a0) * i / 12)) for i in range(13)]
    pygame.draw.lines(tmp, col, False, pts, 4)
    ae, sg = (a1, 1) if cw else (a0, -1)
    P = (ctr[0] + Rr * math.cos(ae), ctr[1] + Rr * math.sin(ae))
    tg = (-math.sin(ae) * sg, math.cos(ae) * sg)
    nm = (-tg[1], tg[0])
    pygame.draw.polygon(tmp, col, [(P[0] + tg[0] * 10, P[1] + tg[1] * 10), (P[0] + nm[0] * 6, P[1] + nm[1] * 6), (P[0] - nm[0] * 6, P[1] - nm[1] * 6)])
    img = pygame.Surface((90, 50), pygame.SRCALPHA)
    pygame.draw.rect(img, (47, 93, 107), (10, 12, 70, 26), border_radius=10)
    pygame.draw.rect(img, (120, 180, 190), (16, 17, 30, 6), border_radius=3)
    pygame.draw.circle(img, MUSTARD, (62, 25), 6)
    img = pygame.transform.rotozoom(img, -90 * e * (1 if cw else -1), sc)
    tmp.blit(img, img.get_rect(center=ctr))
    tmp.set_alpha(int(alpha * fade))
    s.blit(tmp, tmp.get_rect(center=c))


def draw_floor(s, x0, x1, c_back, c_front, line, cam, step=160, mark=None):
    x0, x1 = max(0, int(x0)), min(W, int(x1))
    if x1 <= x0:
        return
    old = s.get_clip()
    s.set_clip(pygame.Rect(x0, FLOOR_Y, x1 - x0, H - FLOOR_Y))
    n = 14
    hh = (H - FLOOR_Y) / n
    for i in range(n):
        pygame.draw.rect(s, mix(c_back, c_front, i / (n - 1)), (x0, FLOOR_Y + i * hh, x1 - x0, hh + 1))
    k = (FLOOR_Y - HORIZON) / (H - HORIZON)
    line_hi = mix(line, WHITE, .22)
    for wx in range(int(cam // step) * step, int(cam) + W + step, step):
        xb = wx - cam
        xb_bot = VPX + (xb - VPX) / k
        pygame.draw.line(s, line, (xb, FLOOR_Y), (xb_bot, H), 2)
        pygame.draw.line(s, line_hi, (xb + 2, FLOOR_Y), (xb_bot + 3, H), 1)
    for f, wd in ((.18, 1), (.52, 2), (.86, 3)):
        fy = FLOOR_Y + (H - FLOOR_Y) * f
        pygame.draw.line(s, line, (x0, fy), (x1, fy), wd)
        pygame.draw.line(s, line_hi, (x0, fy + wd), (x1, fy + wd), 1)
    if mark:
        my = FLOOR_Y + (H - FLOOR_Y) * .42
        pygame.draw.rect(s, mix(mark, (0, 0, 0), .25), (x0, my + 3, x1 - x0, 2))
        pygame.draw.rect(s, mark, (x0, my, x1 - x0, 4))
    s.set_clip(old)


def make_far_port():
    """Porto lontano all'orizzonte (sfondo di Pulizia del vetro, menu classici e Container).
    Se c'e' l'illustrazione assets/img/giochi/orizzonte.png (borgo irlandese) si usa quella."""
    f = os.path.join(ASSETS_DIR, "img", "giochi", "orizzonte.png")
    if os.path.exists(f):
        try:
            return pygame.image.load(f).convert_alpha()
        except Exception:
            pass
    w, h = 1600, 96
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    r = random.Random(7)
    haze = (176, 196, 204)
    # Magazzini e sili portuali in lontananza con sfaccettatura luce/ombra
    x = 20
    while x < w - 120:
        kind = r.choice(("shed", "silo", "stacks"))
        if kind == "shed":
            sw, sh = r.randint(90, 145), r.randint(24, 34)
            wall = mix((135, 152, 166), haze, .55)
            side_w = mix((96, 114, 130), haze, .55)
            roof = mix((168, 182, 194), haze, .48)
            pygame.draw.rect(s, wall, (x, h - sh, sw, sh))
            pygame.draw.polygon(s, side_w, [(x + sw, h - sh), (x + sw + 10, h - sh - 5), (x + sw + 10, h), (x + sw, h)])
            pygame.draw.polygon(s, roof, [(x - 3, h - sh), (x + sw + 2, h - sh), (x + sw + 12, h - sh - 6), (x + 6, h - sh - 6)])
            x += sw + r.randint(45, 95)
        elif kind == "silo":
            for k in range(r.randint(2, 4)):
                sx = x + k * 18
                sh = r.randint(36, 48)
                pygame.draw.rect(s, mix((150, 166, 180), haze, .52), (sx, h - sh, 15, sh))
                pygame.draw.rect(s, mix((106, 122, 138), haze, .52), (sx + 10, h - sh, 5, sh))
                pygame.draw.ellipse(s, mix((176, 190, 202), haze, .45), (sx, h - sh - 4, 15, 8))
            x += 95 + r.randint(40, 85)
        else:
            n, cw = r.randint(3, 5), r.randint(18, 24)
            for i in range(n):
                col = mix(r.choice(CONTAINERS), haze, .60)
                col_d = mix(col, (40, 50, 65), .25)
                for k in range(r.randint(1, 3)):
                    ry = h - (k + 1) * 10
                    pygame.draw.rect(s, col, (x + i * (cw + 2), ry, cw, 9))
                    pygame.draw.rect(s, col_d, (x + i * (cw + 2) + cw - 4, ry, 4, 9))
            x += n * (cw + 2) + r.randint(35, 85)

    # Gru a portale sullo sfondo con tralicci e contrappeso
    cd = mix((86, 106, 126), haze, .46)
    cd_hi = mix((136, 156, 174), haze, .46)
    for cx in range(130, w - 110, 320):
        pygame.draw.rect(s, cd, (cx, 16, 4, h - 16))
        pygame.draw.rect(s, cd, (cx + 28, 16, 4, h - 16))
        for ty in range(24, h - 18, 18):
            pygame.draw.line(s, cd, (cx + 2, ty), (cx + 28, ty + 16), 1)
            pygame.draw.line(s, cd, (cx + 28, ty), (cx + 2, ty + 16), 1)
        pygame.draw.rect(s, cd_hi, (cx - 18, 14, 78, 5))
        pygame.draw.rect(s, cd, (cx - 22, 11, 14, 9))
        pygame.draw.line(s, cd, (cx + 60, 15), (cx + 98, 2), 2)
        pygame.draw.line(s, cd_hi, (cx + 60, 16), (cx + 98, 16), 2)
        pygame.draw.line(s, cd, (cx + 14, 14), (cx + 60, 15), 2)
    return s


_FUMO = {}


def _fumo(r):
    """Batuffolo di fumo con i bordi sfumati, in cache per raggio (pari): pochi blit piccoli per fotogramma."""
    r = max(4, int(r) // 2 * 2)
    img = _FUMO.get(r)
    if img is None:
        img = pygame.Surface((2 * r, 2 * r), pygame.SRCALPHA)
        for k in range(r, 0, -1):
            u = k / r
            pygame.draw.circle(img, (150, 154, 168, int(235 * (1 - u * u) ** 1.2)), (r, r), k)
        _FUMO[r] = img
    return img


def nave_sovrastruttura(s, bx, t):
    """Castello della portacontainer (Scarico dei container): stessa sagoma e stesse misure di prima, con fumo dal
    fumaiolo, oblo', porta stagna, ponte di comando, scialuppa, ringhiera e albero con il radar che gira. Solo grafica."""
    bx = int(round(bx))
    wall, side_c, roof_c = (230, 235, 240), (186, 194, 206), (246, 249, 251)
    for k in range(5):                                          # fumo che sale e si allarga col vento (dietro a tutto)
        ph = (t * 0.2 + k / 5) % 1.0
        img = _fumo(10 + ph * 30)
        img.set_alpha(int(230 * (1 - ph) ** 1.1))
        x = bx + 70 + ph * 130 + math.sin(t * 0.9 + k * 1.7) * 5
        y = 204 - ph * 150
        s.blit(img, (int(x) - img.get_width() // 2, int(y) - img.get_height() // 2))
    # blocco basso (alloggi)
    pygame.draw.polygon(s, side_c, [(bx + 160, 370), (bx + 176, 358), (bx + 176, FLOOR_Y - 12), (bx + 160, FLOOR_Y)])
    pygame.draw.polygon(s, roof_c, [(bx, 370), (bx + 160, 370), (bx + 176, 358), (bx + 16, 358)])
    pygame.draw.rect(s, wall, (bx, 370, 160, FLOOR_Y - 370), border_radius=4)
    pygame.draw.rect(s, (206, 214, 225), (bx + 2, 370, 156, 5))
    for yy in (440, 512):
        pygame.draw.line(s, (208, 215, 225), (bx + 3, yy), (bx + 157, yy), 2)
    for i, yy in enumerate((405, 476, 548)):
        for j, xx in enumerate(range(bx + 22, bx + 120, 30)):
            acceso = (i * 3 + j * 5) % 4 == 0
            pygame.draw.circle(s, (150, 160, 176), (xx, yy), 8)
            pygame.draw.circle(s, (255, 222, 146) if acceso else (72, 98, 126), (xx, yy), 6)
            pygame.draw.circle(s, (255, 250, 228) if acceso else (156, 186, 212), (xx - 2, yy - 2), 2)
    d = pygame.Rect(bx + 126, FLOOR_Y - 66, 26, 58)             # porta stagna
    pygame.draw.rect(s, (150, 158, 172), d, border_radius=8)
    pygame.draw.rect(s, (124, 132, 148), d.inflate(-6, -6), border_radius=6)
    pygame.draw.circle(s, (72, 98, 126), (d.centerx, d.y + 16), 5)
    pygame.draw.rect(s, (60, 66, 78), (d.right - 10, d.centery + 4, 6, 3))
    # blocco alto con il ponte di comando
    pygame.draw.polygon(s, side_c, [(bx + 140, 280), (bx + 154, 270), (bx + 154, 360), (bx + 140, 370)])
    pygame.draw.rect(s, wall, (bx + 20, 280, 120, 90), border_radius=4)
    pygame.draw.rect(s, (48, 66, 90), (bx + 22, 283, 116, 15), border_radius=2)
    for xx in range(bx + 34, bx + 136, 15):
        pygame.draw.line(s, (206, 214, 226), (xx, 283), (xx, 297), 2)
    pygame.draw.line(s, (128, 168, 200), (bx + 25, 286), (bx + 70, 286), 2)
    for wx_ in range(25, 130, 25):
        pygame.draw.rect(s, (255, 240, 180), (bx + wx_, 304, 18, 26), border_radius=2)
        pygame.draw.line(s, (255, 255, 255), (bx + wx_ + 2, 308), (bx + wx_ + 10, 318), 2)
    pygame.draw.polygon(s, (150, 60, 52), [(bx + 20, 270), (bx + 140, 270), (bx + 154, 260), (bx + 34, 260)])
    pygame.draw.rect(s, (180, 70, 60), (bx + 20, 270, 120, 10), border_radius=3)
    # salvagente appeso alla parete
    sx, sy = bx + 139, 456
    pygame.draw.circle(s, (176, 184, 198), (sx + 2, sy + 3), 13)
    for q in range(4):
        pygame.draw.arc(s, (236, 104, 52) if q % 2 == 0 else (250, 248, 244), (sx - 12, sy - 12, 24, 24), q * math.pi / 2, (q + 1) * math.pi / 2 + 0.05, 7)
    pygame.draw.circle(s, (150, 64, 32), (sx, sy), 12, 1)
    # albero con radar che gira e luce di testa
    mx_ = bx + 126
    pygame.draw.line(s, (92, 100, 116), (mx_, 262), (mx_, 196), 3)
    pygame.draw.line(s, (92, 100, 116), (mx_ - 12, 226), (mx_ + 12, 226), 2)
    rw = 17 * math.cos(t * 2.2)
    pygame.draw.line(s, (56, 62, 76), (mx_ - rw, 205), (mx_ + rw, 205), 4)
    pygame.draw.circle(s, (255, 96, 72) if int(t * 1.5) % 2 else (140, 52, 44), (mx_, 194), 3)
    # fumaiolo con la fascia della compagnia
    pygame.draw.rect(s, (46, 50, 60), (bx + 92, 210, 12, 60))
    pygame.draw.rect(s, (60, 65, 75), (bx + 50, 210, 40, 60))
    pygame.draw.rect(s, (180, 70, 60), (bx + 45, 210, 50, 15))
    pygame.draw.rect(s, (236, 196, 84), (bx + 50, 236, 40, 7))
    pygame.draw.rect(s, (190, 150, 60), (bx + 90, 236, 14, 7))
    pygame.draw.ellipse(s, (30, 32, 40), (bx + 50, 204, 40, 12))
    # ringhiera sul bordo del ponte (davanti alla base del blocco alto)
    for xx in range(bx + 3, bx + 160, 13):
        pygame.draw.line(s, (160, 168, 184), (xx, 369), (xx, 355), 2)
    pygame.draw.line(s, (176, 184, 200), (bx + 2, 355), (bx + 158, 355), 2)
    pygame.draw.line(s, (176, 184, 200), (bx + 2, 362), (bx + 158, 362), 1)


def ormeggio(s, qx, t):
    """Bitta d'ormeggio sul bordo della banchina e cima che la lega alla nave (leggero movimento col beccheggio)."""
    x, y = int(qx) + 46, FLOOR_Y + 30
    if not (-80 < x < W + 40):
        return
    sag = 26 + math.sin(t * 1.1) * 3
    a, b = (qx - 70, FLOOR_Y - 34), (x, y - 14)
    pts = [(a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u + sag * 4 * u * (1 - u)) for u in (i / 10 for i in range(11))]
    pygame.draw.lines(s, (120, 96, 60), False, [(px, py + 2) for px, py in pts], 4)
    pygame.draw.lines(s, (214, 184, 124), False, pts, 3)
    pygame.draw.ellipse(s, (120, 110, 96), (x - 18, y + 6, 38, 12))
    pygame.draw.rect(s, (52, 58, 70), (x - 10, y - 14, 20, 26), border_radius=4)
    pygame.draw.rect(s, (84, 92, 106), (x - 8, y - 12, 5, 22), border_radius=2)
    pygame.draw.ellipse(s, (64, 72, 86), (x - 15, y - 21, 30, 12))
    pygame.draw.ellipse(s, (110, 120, 136), (x - 12, y - 20, 24, 8))
    pygame.draw.ellipse(s, (214, 184, 124), (x - 12, y - 10, 24, 8), 3)


try:                                                # numpy e' facoltativo: serve solo a rendere piu' veloce appanna()
    import numpy as _np
    import pygame.surfarray as _surfarray
except Exception:
    _np = None


def appanna(fog, n):
    """Il vetro si riappanna: alfa = min(alfa + n, FOG_ALPHA), colori invariati. Identico al pixel alle due fill a tutto
    schermo dell'originale (BLEND_RGBA_ADD + BLEND_RGBA_MIN), ma tocca solo il canale alfa: da ~9 ms a ~1 ms sul PC,
    niente scatti ogni decimo di secondo sul Raspberry. Senza numpy si usano le due fill di sempre."""
    if _np is not None and 0 < n <= 25:
        try:
            a = _surfarray.pixels_alpha(fog)
            a += n                                      # alfa <= FOG_ALPHA (225) sempre: niente traboccamento
            _np.minimum(a, FOG_ALPHA, out=a)
            del a                                       # sblocca la superficie
            return
        except Exception:
            pass
    fog.fill((0, 0, 0, n), special_flags=pygame.BLEND_RGBA_ADD)
    fog.fill((255, 255, 255, FOG_ALPHA), special_flags=pygame.BLEND_RGBA_MIN)


def condensa(fog):
    """Micro-goccioline di condensa sul vetro appannato: una trama fine e irregolare invece del grigio uniforme.
    Usa un generatore locale (seme fisso): non tocca il random globale da cui dipendono le meccaniche."""
    r = random.Random(31)
    for _ in range(1400):
        x, y = r.randint(30, W - 30), r.randint(30, H - 30)
        if r.random() < 0.55:
            fog.fill((222, 230, 238, 255), (x, y, 2, 2))
        else:
            fog.fill((188, 200, 214, 255), (x, y + 1, 2, 1))
            fog.fill((236, 242, 248, 255), (x, y, 1, 1))


def goccia_vetro(fog, x, y, r):
    """Goccia sul vetro appannato: bordo scuro in alto, luce raccolta in basso (rifrazione) e un puntino di riflesso."""
    pygame.draw.circle(fog, (162, 178, 196, 255), (x, y), r + 1)
    pygame.draw.circle(fog, (196, 210, 224, 255), (x, y + max(1, r // 3)), r)
    pygame.draw.circle(fog, (238, 244, 250, 255), (x, y + max(1, r // 2)), max(1, r - 2))
    pygame.draw.circle(fog, (255, 255, 255, 255), (x - max(1, r // 2), y - max(1, r // 2)), max(1, r // 3))


def _goccia_pioggia(lung, r):
    """Goccia di pioggia che scivola sul vetro: scia sottile in alto e testa tonda con riflesso."""
    img = pygame.Surface((2 * r + 4, lung + 2 * r + 2), pygame.SRCALPHA)
    cx = r + 2
    for k in range(lung):
        u = k / max(1, lung)
        pygame.draw.line(img, (226, 236, 246, int(40 + 70 * u)), (cx, k), (cx, k + 1), max(1, int(1 + u * (r - 1))))
    hy = lung + r
    pygame.draw.circle(img, (120, 140, 166, 170), (cx, hy), r + 1)
    pygame.draw.circle(img, (210, 224, 238, 205), (cx, hy + 1), r)
    pygame.draw.circle(img, (255, 255, 255, 235), (cx - r // 2, hy - r // 2), max(1, r // 3))
    return img


GOCCE_PIOGGIA = []


def prepara_gocce():
    if not GOCCE_PIOGGIA:
        GOCCE_PIOGGIA.extend(_goccia_pioggia(l, r) for l, r in ((18, 3), (30, 4), (44, 5)))


def make_vignette():
    sm = pygame.Surface((64, 36), pygame.SRCALPHA)
    for y in range(36):
        for x in range(64):
            d = math.hypot((x - 31.5) / 32, (y - 17.5) / 18)
            sm.set_at((x, y), (20, 24, 40, int(clamp((d - .62) / .55, 0, 1) ** 1.6 * 95)))
    return pygame.transform.smoothscale(sm, (W, H))


def make_bg():
    s = pygame.Surface((W, H))
    for y in range(H):
        if y < HORIZON:
            k = (y / HORIZON) ** 1.2
            c = mix((116, 134, 168), (244, 198, 154), k)
            if y > HORIZON * 0.58:
                hk = ((y - HORIZON * 0.58) / (HORIZON * 0.42)) ** 1.6
                c = mix(c, (255, 214, 168), hk * 0.32)
        else:
            k = min(1.0, (y - HORIZON) / (GROUND - HORIZON))
            c = mix((64, 128, 144), (32, 74, 92), k)
            if y - HORIZON < 18:
                c = mix(c, (26, 54, 68), (1.0 - (y - HORIZON) / 18.0) * 0.42)
        pygame.draw.line(s, c, (0, y), (W, y))
    glow = pygame.Surface((520, 520), pygame.SRCALPHA)
    for r in range(260, 36, -8):
        k = (260 - r) / 224.0
        pygame.draw.circle(glow, (255, 232, 185, int(2 + (k ** 1.4) * 18)), (260, 260), r)
    s.blit(glow, (940 - 260, 220 - 260))
    pygame.draw.circle(s, (255, 246, 224), (940, 220), 42)
    pygame.draw.circle(s, (255, 238, 202), (940, 220), 37)
    return s


def make_cloud(w, h, seed):
    r = random.Random(seed)
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    puffs = [(r.randint(int(w * .2), int(w * .8)), r.randint(int(h * .38), int(h * .58)), r.randint(int(h * .2), int(h * .34))) for _ in range(7)]
    for px, py, pr in puffs:
        pygame.draw.circle(s, (214, 210, 220, 165), (px, py + 6), pr)
    pygame.draw.rect(s, (214, 210, 220, 165), (int(w * .14), int(h * .52), int(w * .72), int(h * .2)), border_radius=int(h * .1))
    for px, py, pr in puffs:
        pygame.draw.circle(s, (255, 248, 238, 195), (px, py - 2), pr)
    pygame.draw.rect(s, (255, 248, 238, 195), (int(w * .15), int(h * .47), int(w * .7), int(h * .2)), border_radius=int(h * .1))
    return s


VETRO = pygame.Rect(30, 30, W - 60, H - 60)     # vetro della finestra (aggiornato da make_cornice, sempre lo stesso oggetto)


def make_cornice():
    """Cornice della finestra della timoniera (gioco Pulizia del vetro): legno verniciato, guarnizione e rivetti in ottone.
    La finestra trasparente ha ESATTAMENTE la forma di prima (30, 30, W-60, H-60, raggio 40).
    Se c'e' assets/img/giochi/timoniera.png (illustrazione con il vetro trasparente) si usa quella."""
    prepara_gocce()
    VETRO.update(30, 30, W - 60, H - 60)
    f = os.path.join(ASSETS_DIR, "img", "giochi", "timoniera.png")
    if os.path.exists(f):
        try:
            img = pygame.image.load(f).convert_alpha()
            if img.get_size() != (W, H):
                img = pygame.transform.smoothscale(img, (W, H))
            m = pygame.mask.from_surface(img, 127)
            m.invert()
            vetro = max(m.get_bounding_rects(), key=lambda r: r.w * r.h)
            if vetro.w < W * 0.6 or vetro.h < H * 0.6:
                raise ValueError("vetro della timoniera troppo piccolo")
            VETRO.update(vetro)
            ombra = pygame.Surface((W, H), pygame.SRCALPHA)     # ombra morbida del legno sul vetro
            for k in range(12):
                pygame.draw.rect(ombra, (20, 12, 6, int(70 * (1 - k / 12) ** 2)), vetro.inflate(-2 * k, -2 * k), 1, border_radius=max(6, 30 - k))
            ombra.blit(img, (0, 0))
            riflessi_vetro(ombra)
            return ombra
        except Exception as ex:
            print("Cornice illustrata non usata:", ex)
            VETRO.update(30, 30, W - 60, H - 60)
    r = random.Random(12)
    c = pygame.Surface((W, H), pygame.SRCALPHA)
    legno, scuro, chiaro = (112, 70, 42), (70, 42, 26), (156, 104, 64)
    c.fill((*legno, 255))
    for y in range(0, H, 3):                                   # venature (orizzontali sopra/sotto, verticali ai lati)
        col = mix(legno, scuro if r.random() < .5 else chiaro, r.uniform(.05, .35))
        pygame.draw.line(c, (*col, 255), (0, y), (W, y + r.randint(-2, 2)), r.choice((1, 1, 2)))
    for x in list(range(0, 36, 3)) + list(range(W - 36, W, 3)):
        col = mix(legno, scuro if r.random() < .5 else chiaro, r.uniform(.05, .35))
        pygame.draw.line(c, (*col, 255), (x, 30), (x + r.randint(-1, 1), H - 30), r.choice((1, 2)))
    sm = pygame.Surface((W, H), pygame.SRCALPHA)               # smusso: luce in alto a sinistra, ombra in basso a destra
    for k in range(8):
        a = int(70 * (1 - k / 8))
        pygame.draw.line(sm, (255, 230, 190, a), (k, k), (W - k, k))
        pygame.draw.line(sm, (255, 230, 190, a), (k, k), (k, H - k))
        pygame.draw.line(sm, (30, 16, 8, a), (k, H - 1 - k), (W - k, H - 1 - k))
        pygame.draw.line(sm, (30, 16, 8, a), (W - 1 - k, k), (W - 1 - k, H - k))
    c.blit(sm, (0, 0))
    for x in range(70, W - 40, 112):                           # rivetti in ottone (non sotto la scritta "ESC: menu")
        for y in (15, H - 15):
            if y > H // 2 and x < 160:
                continue
            pygame.draw.circle(c, (60, 40, 20, 255), (x + 1, y + 1), 5)
            pygame.draw.circle(c, (214, 170, 84, 255), (x, y), 5)
            pygame.draw.circle(c, (255, 236, 170, 255), (x - 1, y - 2), 2)
    for y in range(90, H - 60, 112):
        for x in (15, W - 15):
            pygame.draw.circle(c, (60, 40, 20, 255), (x + 1, y + 1), 5)
            pygame.draw.circle(c, (214, 170, 84, 255), (x, y), 5)
            pygame.draw.circle(c, (255, 236, 170, 255), (x - 1, y - 2), 2)
    pygame.draw.rect(c, (40, 30, 26, 255), (26, 26, W - 52, H - 52), border_radius=44)          # guarnizione
    pygame.draw.rect(c, (0, 0, 0, 0), (30, 30, W - 60, H - 60), border_radius=40)
    for k in range(14):                                        # ombra morbida della cornice sul vetro
        pygame.draw.rect(c, (20, 14, 10, int(60 * (1 - k / 14) ** 2)), (30 + k, 30 + k, W - 60 - 2 * k, H - 60 - 2 * k), 1, border_radius=max(8, 40 - k))
    riflessi_vetro(c)
    return c


def riflessi_vetro(c):
    """Riflessi del vetro dentro la finestra: due bande chiare diagonali a sinistra, una piu' tenue a destra e una luce
    morbida lungo il bordo alto. Si scrivono direttamente nella cornice (gia' disegnata a ogni fotogramma): costo zero.
    Il vetro e' dove la cornice e' trasparente, qualunque forma abbia."""
    v = VETRO
    rif = pygame.Surface((W, H), pygame.SRCALPHA)
    for x0, larg, a in ((v.x + 120, 80, 20), (v.x + 232, 30, 16), (v.x + 950, 60, 10)):
        for k in range(larg):
            al = int(a * math.sin(math.pi * k / larg) ** 1.5)
            if al > 0:
                pygame.draw.line(rif, (255, 255, 255, al), (x0 + k, v.y), (x0 + k - 260, v.y + 520), 1)
    for k in range(40):
        pygame.draw.line(rif, (255, 255, 255, int(22 * (1 - k / 40) ** 2)), (v.x + 30, v.y + k), (v.right - 30, v.y + k))
    m = pygame.mask.from_surface(c, 250)                    # opaco = legno; il resto e' vetro
    m.invert()
    maschera = m.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0))
    rif.blit(maschera, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    c.blit(rif, (0, 0))
    return c


# medaglie: una per ogni grado oltre il primo (Novizio e' il punto di partenza)
MEDAGLIE = {1: ((176, 112, 64), (222, 160, 108)), 2: ((150, 160, 174), (215, 223, 232)),
            3: ((222, 168, 40), (250, 218, 100)), 4: ((70, 150, 200), (160, 220, 245)),
            5: ((120, 72, 168), (196, 156, 224)), 6: ((176, 40, 62), (240, 124, 134)), 7: ((52, 46, 108), (252, 226, 120))}


def medaglia(s, c, r, liv, on=True, t=0.0, nastro=True):
    """Medaglia del grado `liv` centrata in c, raggio r. on=False: sagoma grigia con '?' (grado non ancora ottenuto)."""
    x, y = c
    colnastro = (190, 60, 55) if on else (200, 194, 182)
    for sg in ((-1, 1) if nastro else ()):                        # nastro a V sotto il disco
        pts = [(x + sg * r * .15, y), (x + sg * r * .75, y), (x + sg * r * 1.05, y + r * 1.55), (x + sg * r * .62, y + r * 1.25), (x + sg * r * .2, y + r * 1.55)]
        pygame.draw.polygon(s, colnastro, pts)
        pygame.draw.polygon(s, INK if on else (170, 162, 148), pts, 2)
    if not on:
        pygame.draw.circle(s, (226, 216, 196), c, r)
        pygame.draw.circle(s, (170, 162, 148), c, r, 3)
        txt(s, "?", max(12, int(r * 1.1)), (170, 162, 148), c)
        return
    scuro, chiaro = MEDAGLIE[liv]
    pygame.draw.circle(s, scuro, c, r)
    pygame.draw.circle(s, chiaro, c, int(r * .82))
    pygame.draw.circle(s, scuro, c, int(r * .82), max(2, int(r * .07)))
    star(s, c, int(r * .55), mix(chiaro, WHITE, .35), scuro)
    for i in range(max(0, liv - 1)):                              # piu' alto il grado, piu' stelline sul bordo in alto
        a = -math.pi / 2 + (i - (liv - 2) / 2) * .55
        pygame.draw.circle(s, scuro, (int(x + r * .68 * math.cos(a)), int(y + r * .68 * math.sin(a))), max(2, int(r * .06)))
    pygame.draw.circle(s, INK, c, r, 3)
    k = (t * .6) % 2.4 - .4                                       # lucentezza che scorre sulla medaglia
    if 0 <= k <= 1:
        old = s.get_clip()
        s.set_clip(pygame.Rect(x - r, y - r, 2 * r, 2 * r))
        pygame.draw.line(s, (255, 255, 255), (x - r + k * 2 * r, y - r), (x - r + k * 2 * r - r * .5, y + r), max(2, int(r * .12)))
        s.set_clip(old)


def card_profilo(s, app, r, gioco=None, hover=False):
    u = app.user
    panel(s, r, MUSTARD if hover else CREAM, 240, 20, INK)
    old = s.get_clip()
    s.set_clip(r.inflate(-6, -6))
    draw_bust(s, app.look, r.x + 66, r.y + 8, 2, app.t)
    s.set_clip(old)
    txt(s, fit(u["name"], font(28, True), r.w - 150), 28, INK, (r.x + 130, r.y + 26), "midleft")
    pr = u["prog"]
    if gioco:
        k, lab = STAT[gioco]
        txt(s, f"{pr[k]}", 40, INK, (r.x + 130, r.y + 70), "midleft")
        txt(s, lab_stat(k, pr[k], lab), 20, INK, (r.x + 130 + font(40, True).size(str(pr[k]))[0] + 8, r.y + 76), "midleft", bold=False)
        txt(s, LIVELLI[livello(u)[0]], 18, INK, (r.x + 130, r.y + 104), "midleft", bold=False, alpha=190)
    else:
        for i, (k, lab) in enumerate((STAT["sereno"], STAT["controllo"], STAT["relax"])):
            txt(s, f"{pr[k]} {lab_stat(k, pr[k], lab)}", 18, INK, (r.x + 130, r.y + 56 + i * 22), "midleft", bold=False)

# ---------------------------------------------------------------- stile G: tutto il mondo sulla stessa griglia pixel
PIXEL_MONDO = False                                  # v4.1: alta definizione (prima: mondo dei giochi su griglia 2x2)
_MEZZA = []


def pixella(s):
    """Riporta il mondo disegnato (cielo, mare, navi, gru...) alla griglia pixel 640x360 della mappa in stile G:
    media dei 2x2 pixel e ingrandimento senza sfumature. Solo grafica (le meccaniche non leggono lo schermo);
    i testi e i pannelli si disegnano DOPO, quindi restano nitidi. ~1 ms per fotogramma."""
    if not PIXEL_MONDO or s.get_size() != (W, H):
        return
    if not _MEZZA:
        _MEZZA.append(pygame.Surface((W // 2, H // 2)).convert())
    m = _MEZZA[0]
    pygame.transform.smoothscale(s, (W // 2, H // 2), m)
    pygame.transform.scale(m, (W, H), s)
