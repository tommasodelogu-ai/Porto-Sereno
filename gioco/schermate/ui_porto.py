"""Componenti grafici condivisi (tema legnoso/marinaresco) e busto del marinaio per le scene."""
from collections import deque
from functools import lru_cache
from pathlib import Path

import math
import pygame
from gioco.nucleo.config import H, W
from gioco.nucleo.utils import clamp
from gioco.nucleo.ui import font, text

BOCCA_POS = (0.55, 0.565)
BOCCA_DIM = (0.09, 0.025)
BARBA_SHIFT_MAX = 3

# ---------- palette marinaresca (bacheche HUD) ----------
LEGNO_SCURO = (52, 31, 18)
LEGNO_MEDIO = (108, 66, 36)
OTTONE = (196, 152, 78)
OTTONE_LUCE = (246, 224, 152)
BLU_NAUTICO = (38, 68, 96)
PERGAMENA = (232, 212, 172)
PERGAMENA_SCURA = (214, 188, 144)
PERGAMENA_BORDO = (176, 140, 88)

# ---------- palette legnosa del porto (menu e calibrazione) ----------
_BORDO = (32, 18, 10)
_SCURO = (62, 38, 22)
_OTTONE = (182, 144, 72)
_OTTONE_LUCE = (252, 234, 174)
_CARTA = (238, 226, 200)
_CARTA_CHIARA = (248, 240, 222)
_MARINA = (28, 52, 76)


def _col(base, dv):
    return tuple(clamp(int(v + dv), 0, 255) for v in base)


def _chiodo(s, x, y, r=5):
    x, y = int(x), int(y)
    pygame.draw.circle(s, (20, 10, 4), (x + 2, y + 2), r + 1)
    pygame.draw.circle(s, _BORDO, (x, y), r + 1)
    pygame.draw.circle(s, (86, 82, 80), (x, y), r)
    pygame.draw.circle(s, (132, 68, 36), (x + 1, y + 1), max(1, r - 2))
    pygame.draw.circle(s, (176, 174, 170), (x - 1, y - 1), max(1, r // 2))


def _legno(w, h, base, rng, vert=False):
    pw, ph = (max(6, h // 2), max(6, w // 2)) if vert else (max(6, w // 2), max(6, h // 2))
    s = pygame.Surface((pw, ph))
    s.fill(base)
    for y in range(0, ph, 2):
        dv = int(9 * math.sin(y / ph * math.pi) - 4) + rng.randint(-5, 5)
        pygame.draw.line(s, _col(base, dv), (0, y), (pw, y), 2)
    for _ in range(max(16, ph * 2)):
        y, x0 = rng.randint(1, ph - 2), rng.randint(0, max(1, pw - 10))
        pygame.draw.line(
            s,
            _col(base, rng.choice((-28, -18, -12, 10, 16))),
            (x0, y),
            (x0 + rng.randint(14, max(16, pw // 2)), y + rng.randint(-1, 1)),
            1,
        )
    s = pygame.transform.scale(s, (h, w) if vert else (w, h))
    return pygame.transform.rotate(s, 90) if vert else s


def _fai_bacheca(fr, b, n_assi, rng):
    surf = pygame.Surface((W, H), pygame.SRCALPHA)
    inn = fr.inflate(-b * 2, -b * 2)
    pygame.draw.rect(surf, (10, 6, 4, 155), fr.move(8, 10), border_radius=8)
    surf.blit(_legno(fr.w, b, (88, 56, 32), rng), (fr.x, fr.y))
    surf.blit(_legno(fr.w, b, (74, 48, 28), rng), (fr.x, fr.bottom - b))
    surf.blit(_legno(b, inn.h, (82, 52, 30), rng, vert=True), (fr.x, inn.y))
    surf.blit(_legno(b, inn.h, (72, 46, 26), rng, vert=True), (inn.right, inn.y))
    for p1, p2 in (
        (fr.topleft, inn.topleft),
        (fr.topright, inn.topright),
        (fr.bottomleft, inn.bottomleft),
        (fr.bottomright, inn.bottomright),
    ):
        pygame.draw.line(surf, _BORDO, p1, p2, 3)
    pygame.draw.rect(surf, _BORDO, fr, 4)

    hd = inn.h // n_assi
    toni = ((146, 98, 60), (132, 88, 54), (154, 104, 64), (138, 92, 56))
    for i in range(n_assi):
        y0 = inn.y + i * hd
        dh = inn.bottom - y0 if i == n_assi - 1 else hd
        surf.blit(_legno(inn.w, dh, toni[i % 4], rng), (inn.x, y0))
        if i:
            pygame.draw.line(surf, (42, 22, 12), (inn.x, y0), (inn.right, y0), 4)
            pygame.draw.line(surf, (176, 132, 88), (inn.x, y0 + 3), (inn.right, y0 + 3), 1)

    ombra = pygame.Surface(inn.size, pygame.SRCALPHA)
    for sp, al in ((22, 26), (10, 44), (4, 78)):
        pygame.draw.rect(ombra, (20, 10, 4, al), ombra.get_rect(), sp)
    surf.blit(ombra, inn.topleft)
    pygame.draw.rect(surf, _BORDO, inn, 3)

    off = max(8, b // 2)
    for bx, by in (
        (fr.x + off, fr.y + off),
        (fr.right - off, fr.y + off),
        (fr.x + off, fr.bottom - off),
        (fr.right - off, fr.bottom - off),
    ):
        _chiodo(surf, bx, by, 6)
    return surf


def _fai_placca(surf, tg):
    pygame.draw.rect(surf, (18, 9, 4, 155), tg.move(5, 6), border_radius=8)
    pygame.draw.rect(surf, _MARINA, tg, border_radius=8)
    pygame.draw.rect(surf, _OTTONE, tg.inflate(-10, -10), 2, border_radius=5)
    pygame.draw.rect(surf, _BORDO, tg, 3, border_radius=8)
    for cx, cy in ((tg.x + 18, tg.centery), (tg.right - 18, tg.centery)):
        _chiodo(surf, cx, cy, 4)


def _fai_pergamena(surf, r):
    pygame.draw.rect(surf, (18, 9, 4, 145), r.move(6, 7), border_radius=12)
    pygame.draw.rect(surf, _CARTA, r, border_radius=12)
    pygame.draw.rect(surf, (166, 138, 98), r.inflate(-10, -10), 2, border_radius=8)
    pygame.draw.rect(surf, _BORDO, r, 3, border_radius=12)
    for cx, cy in (
        (r.x + 16, r.y + 16),
        (r.right - 16, r.y + 16),
        (r.x + 16, r.bottom - 16),
        (r.right - 16, r.bottom - 16),
    ):
        _chiodo(surf, cx, cy, 4)


def _bottone_porto(s, r, label, size=24, sel=False, enabled=True):
    r = pygame.Rect(r)
    sh = pygame.Surface((r.w + 8, r.h + 10), pygame.SRCALPHA)
    pygame.draw.rect(sh, (18, 9, 4, 120 if enabled else 60), (4, 5, r.w, r.h), border_radius=12)
    s.blit(sh, (r.x - 2, r.y - 1))
    if sel and enabled:
        fill, inner_b, brd, fg = (232, 180, 76), _OTTONE_LUCE, _BORDO, _BORDO
    elif enabled:
        fill, inner_b, brd, fg = _CARTA_CHIARA, (206, 182, 140), (112, 78, 46), _BORDO
    else:
        fill, inner_b, brd, fg = (214, 202, 178), (186, 170, 144), (132, 108, 82), (120, 96, 72)
    pygame.draw.rect(s, fill, r, border_radius=12)
    pygame.draw.rect(s, inner_b, r.inflate(-6, -6), 2, border_radius=9)
    pygame.draw.rect(s, brd, r, 3, border_radius=12)
    text(s, label, font(size, True), fg, r.center, alpha=255 if enabled else 150)


def _is_modalita_menu(app):
    """Rileva se e' attiva la modalita' menu' (target anziani) rispetto alla modalita' isola."""
    for attr in ("modalita", "mode", "modalita_hub", "hub_mode", "stile_hub", "interfaccia"):
        v = getattr(app, attr, None)
        if isinstance(v, str):
            vl = v.lower().replace("ù", "u")
            if "menu" in vl:
                return True
            if "isola" in vl:
                return False
    for attr in ("solo_menu", "modalita_menu", "usa_menu", "menu_semplice"):
        v = getattr(app, attr, None)
        if isinstance(v, bool):
            return v
    u = getattr(app, "user", None)
    if isinstance(u, dict):
        for k in ("modalita", "mode", "hub", "stile_hub", "interfaccia"):
            v = u.get(k)
            if isinstance(v, str):
                vl = v.lower().replace("ù", "u")
                if "menu" in vl:
                    return True
                if "isola" in vl:
                    return False
        for k in ("modalita_menu", "usa_menu", "menu_semplice"):
            v = u.get(k)
            if isinstance(v, bool):
                return v
    return False


def _bacheca_marina(s, rect, alpha=238, radius=18):
    """Bacheca in stile marinaresco: cornice in legno scuro, interno pergamena calda e chiodini in ottone."""
    r = pygame.Rect(rect)
    surf = pygame.Surface((r.w + 8, r.h + 8), pygame.SRCALPHA)
    pygame.draw.rect(surf, (18, 22, 28, int(alpha * 0.38)), (4, 5, r.w, r.h), border_radius=radius)
    pygame.draw.rect(surf, (*LEGNO_SCURO, alpha), (0, 0, r.w, r.h), border_radius=radius)
    inner1 = pygame.Rect(4, 4, max(2, r.w - 8), max(2, r.h - 8))
    pygame.draw.rect(surf, (*LEGNO_MEDIO, alpha), inner1, border_radius=max(4, radius - 3))
    inner2 = pygame.Rect(8, 8, max(2, r.w - 16), max(2, r.h - 16))
    pygame.draw.rect(surf, (*PERGAMENA, alpha), inner2, border_radius=max(4, radius - 6))
    pygame.draw.rect(surf, (*PERGAMENA_BORDO, min(255, alpha)), inner2, 2, border_radius=max(4, radius - 6))
    if r.w >= 90 and r.h >= 44:
        off = 15 if r.h >= 70 else 12
        for cx, cy in ((off, off), (r.w - off, off), (off, r.h - off), (r.w - off, r.h - off)):
            pygame.draw.circle(surf, (*LEGNO_SCURO, alpha), (cx, cy), 4)
            pygame.draw.circle(surf, (*OTTONE, alpha), (cx, cy), 3)
            pygame.draw.circle(surf, (*OTTONE_LUCE, alpha), (cx - 1, cy - 1), 1)
    s.blit(surf, (r.x, r.y))


def _e_barba(c):
    r, g, b, a = c
    return a >= 128 and min(r, g, b) >= 130 and (r - b) < 35 and (max(r, g, b) - min(r, g, b)) < 55


@lru_cache(maxsize=2)
def _carica_marinaio(max_w, max_h):
    """Carica il busto del marinaio in trasparenza e genera il frame con bocca/barba animata."""
    percorso = None
    for radice in [Path.cwd()] + list(Path(__file__).resolve().parents[:4]):
        for nome in ("marinaio.png", "marinaio.webp", "marinaio.jpg"):
            p = radice / "assets" / "img" / "giochi" / nome
            if p.is_file():
                percorso = str(p)
                break
        if percorso:
            break
    if not percorso:
        return None, None
    try:
        raw = pygame.image.load(percorso).convert_alpha()
    except Exception:
        return None, None

    sw, sh = raw.get_size()
    k = max(1, max(sw, sh) // 256)
    w, h = max(1, sw // k), max(1, sh // k)
    img = pygame.transform.scale(raw, (w, h))

    bg = img.get_at((0, 0))
    if bg.a >= 40:
        vis, coda = bytearray(w * h), deque()

        def e_sfondo(x, y):
            r, g, b, a = img.get_at((x, y))
            return a < 40 or abs(r - bg.r) + abs(g - bg.g) + abs(b - bg.b) < 48 or min(r, g, b) > 236

        bordi = [(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)]
        for x, y in bordi:
            if not vis[y * w + x] and e_sfondo(x, y):
                vis[y * w + x] = 1
                coda.append((x, y))
        while coda:
            x, y = coda.popleft()
            img.set_at((x, y), (0, 0, 0, 0))
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < w and 0 <= ny < h and not vis[ny * w + nx] and e_sfondo(nx, ny):
                    vis[ny * w + nx] = 1
                    coda.append((nx, ny))

    rects = pygame.mask.from_surface(img, 30).get_bounding_rects()
    if not rects:
        return None, None
    bb = max(rects, key=lambda r: r.w * r.h)
    rit = img.subsurface(pygame.Rect(bb.x, bb.y, bb.w, max(1, int(bb.h * 0.60))).clip(img.get_rect())).copy()
    sc = min(max_w / rit.get_width(), max_h / rit.get_height())
    fermo = pygame.transform.scale(rit, (max(1, round(rit.get_width() * sc)), max(1, round(rit.get_height() * sc))))

    parla = fermo.copy()
    pw, ph = parla.get_size()
    mw, mh = max(6, int(pw * BOCCA_DIM[0])), max(3, int(ph * BOCCA_DIM[1]))
    mx, my = int(pw * BOCCA_POS[0]) - mw // 2, max(0, int(ph * BOCCA_POS[1]) - mh // 2)
    x0, x1 = max(0, int(pw * (BOCCA_POS[0] - 0.14))), min(pw - 1, int(pw * (BOCCA_POS[0] + 0.14)))
    cx, rx, y1 = pw * BOCCA_POS[0], max(1.0, (x1 - x0) / 2.0), min(ph - 1, my + int(ph * 0.25))

    for x in range(x0, x1 + 1):
        shift = round(BARBA_SHIFT_MAX * math.cos(min(1.0, abs(x - cx) / rx) * math.pi / 2))
        if shift <= 0:
            continue
        ys, vuoti = [], 0
        for y in range(my, y1 + 1):
            if _e_barba(fermo.get_at((x, y))):
                ys.append(y)
                vuoti = 0
            elif ys:
                vuoti += 1
                if vuoti >= 3:
                    break
            elif y > my + int(ph * 0.08):
                break
        for y in reversed(ys):
            if y + shift < ph:
                parla.set_at((x, y + shift), fermo.get_at((x, y)))

    pygame.draw.rect(parla, (46, 22, 22), (mx, my, mw, mh))
    if mh >= 4:
        pygame.draw.rect(parla, (116, 48, 44), (mx + 2, my + mh - 2, max(1, mw - 4), 2))
    return fermo, parla


def _disegna_marinaio(s, fermo, parla, cx, t, talk=False, slide=0.0):
    dx = 20 if cx < W // 2 else -20
    if not fermo:
        return (cx + dx, round(H - 210 + slide))
    img = parla if (talk and int(t * 7.0) % 2 == 0) else fermo
    r = img.get_rect(midbottom=(cx, H + round(slide)))
    s.blit(img, r)
    return (r.centerx + dx, r.top + int(r.h * 0.12))
