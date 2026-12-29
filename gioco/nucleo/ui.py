"""Font, testo, pannelli, pulsanti, fumetti."""
import math
import pygame
from gioco.nucleo.config import BTN, BTN_BORDER, CREAM, INK, MUSTARD, WHITE
from gioco.nucleo.utils import clamp


# ====================== FONT / TESTO / UI ======================
_fonts = {}


def font(size, bold=False):
    if (size, bold) not in _fonts:
        _fonts[(size, bold)] = pygame.font.SysFont("avenirnext,trebuchetms,verdana,dejavusans,arial", size, bold=bold)
    return _fonts[(size, bold)]


def text(s, msg, f, color, pos, anchor="center", shadow=None, alpha=255):
    img = f.render(msg, True, color)
    img.set_alpha(alpha)
    r = img.get_rect(**{anchor: pos})
    if shadow:
        sh = f.render(msg, True, shadow)
        sh.set_alpha(int(alpha * 0.5))
        s.blit(sh, r.move(0, 3))
    s.blit(img, r)
    return r


def txt(s, msg, size, color=INK, pos=(0, 0), anchor="center", bold=True, shadow=None, alpha=255):
    return text(s, msg, font(size, bold), color, pos, anchor, shadow, alpha)


def wrap(msg, f, maxw):
    lines, cur = [], ""
    for w in msg.split():
        t = (cur + " " + w).strip()
        if f.size(t)[0] <= maxw:
            cur = t
        else:
            if cur:                                    # una parola piu' lunga della riga non lascia una riga vuota
                lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def fit(msg, f, maxw):
    if f.size(msg)[0] <= maxw:
        return msg
    while msg and f.size(msg + "...")[0] > maxw:
        msg = msg[:-1]
    return msg + "..."


def panel(s, rect, color=CREAM, alpha=235, radius=18, border=None):
    rect = pygame.Rect(rect)
    sh = pygame.Surface((rect.w + 20, rect.h + 20), pygame.SRCALPHA)
    pygame.draw.rect(sh, (0, 0, 0, int(alpha * 0.2)), (10, 14, rect.w, rect.h), border_radius=radius)
    s.blit(sh, (rect.x - 10, rect.y - 10))
    p = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(p, (*color, int(alpha)), p.get_rect(), border_radius=radius)
    if border:
        pygame.draw.rect(p, border, p.get_rect(), 3, border_radius=radius)
    s.blit(p, rect)


def pnl(s, rect, color=CREAM, alpha=238, radius=24, border=INK):
    panel(s, rect, color, alpha, radius, border)


def button(s, r, label, sel=False, size=26, enabled=True):
    panel(s, r, MUSTARD if sel else BTN, 245 if enabled else 110, 14, INK if sel else BTN_BORDER)
    text(s, label, font(size, True), INK, r.center, alpha=255 if enabled else 110)


def btn(s, r, label, hover=False, size=26, enabled=True, sel=False):
    button(s, r.inflate(10, 6) if (hover and enabled) else r, label, sel or (hover and enabled), size, enabled)


def bubble(s, msg, tip, f, maxw=340, reveal=None):
    lines = wrap(msg, f, maxw)
    r = pygame.Rect(0, 0, max(f.size(l)[0] for l in lines) + 36, len(lines) * f.get_linesize() + 24)
    r.midbottom = (tip[0], tip[1] - 18)
    r.clamp_ip(s.get_rect().inflate(-20, -20))
    panel(s, r, WHITE, 250, 16, INK)
    tx = clamp(tip[0], r.left + 26, r.right - 26)
    pts = [(tx - 11, r.bottom - 2), (tx + 11, r.bottom - 2), (tip[0], tip[1])]
    pygame.draw.polygon(s, WHITE, pts)
    pygame.draw.lines(s, INK, False, [pts[0], pts[2], pts[1]], 3)
    rem = len(msg) if reveal is None else reveal
    for i, l in enumerate(lines):
        y = r.top + 12 + f.get_linesize() * (i + 0.5)
        part = l if rem >= len(l) else l[:max(0, rem)]
        rem -= len(l) + 1
        if part:
            text(s, part, f, INK, (r.centerx - f.size(l)[0] / 2, y), "midleft")
    return r


def shadow(s, x, y, w, a):
    sh = pygame.Surface((int(w), 16), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (30, 30, 40, int(a)), sh.get_rect())
    s.blit(sh, (x - w / 2, y - 8))


def star(s, c, r, color, outline=INK):
    pts = [(c[0] + (r if i % 2 == 0 else r * .45) * math.cos(-math.pi / 2 + i * math.pi / 5),
            c[1] + (r if i % 2 == 0 else r * .45) * math.sin(-math.pi / 2 + i * math.pi / 5)) for i in range(10)]
    pygame.draw.polygon(s, color, pts)
    pygame.draw.polygon(s, outline, pts, 3)


def dashed_rect(s, rect, color, w=3, dash=14, gap=10):
    def seg(a, b):
        L = math.dist(a, b)
        if L <= 0:
            return
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        for i in range(int(L // (dash + gap)) + 1):
            d0, d1 = i * (dash + gap), min(i * (dash + gap) + dash, L)
            pygame.draw.line(s, color, (a[0] + ux * d0, a[1] + uy * d0), (a[0] + ux * d1, a[1] + uy * d1), w)
    x0, y0, x1, y1 = rect.left, rect.top, rect.right, rect.bottom
    seg((x0, y0), (x1, y0)); seg((x1, y0), (x1, y1)); seg((x1, y1), (x0, y1)); seg((x0, y1), (x0, y0))
