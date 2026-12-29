"""Hub classico a riquadri (solo ripiego se mancano gli asset dell'isola)."""
import math
import pygame
from gioco.nucleo.config import BTN_BORDER, CONTAINERS, CREAM, H, INK, MUSTARD, W
from gioco.nucleo.dati import STAT, lab_stat
from gioco.nucleo.ui import btn, fit, font, pnl, txt
from gioco.grafica.grafica import card_profilo, draw_container
from gioco.nucleo.scene_base import Scena, fondo, icona_medico
from gioco.schermate.menu.costanti_menu import GIOCHI


class HubClassico(Scena):
    """Hub a riquadri (versione precedente): usato solo se mancano le immagini della mappa (vedi scene/hub.py)."""
    def __init__(self, app):
        super().__init__(app)
        self.sel = 0

    def banners(self):
        return [pygame.Rect(W // 2 - 450, 180 + i * 140, 900, 120) for i in range(3)]

    def rc(self):
        return (pygame.Rect(24, 20, 330, 124), pygame.Rect(W - 24 - 300 + 16, 56, 268, 44), pygame.Rect(W - 24 - 300 + 16, 106, 268, 30),
                pygame.Rect(W // 2 - 450, 630, 260, 48), pygame.Rect(W // 2 + 190, 630, 260, 48))

    def r_medico(self):
        return pygame.Rect(W - 24 - 64, H - 84, 64, 64)

    def eventi(self, e):
        a = self.app
        card, conn, tast, edit, logout = self.rc()
        if e.type == pygame.MOUSEMOTION:
            for i, r in enumerate(self.banners()):
                if r.collidepoint(e.pos):
                    self.sel = i
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            p = e.pos
            if card.collidepoint(p):
                self.prossima = "profilo"
            elif conn.collidepoint(p):
                if not (a.inp.pronto and not a.inp.tastiera) and not a.inp.cerca:
                    a.inp.connetti()
            elif tast.collidepoint(p):
                a.inp.tastiera = not a.inp.tastiera
            elif edit.collidepoint(p):
                self.prossima = ("avatar", None)
            elif logout.collidepoint(p):
                self.prossima = "welcome"
            elif self.r_medico().collidepoint(p):
                self.prossima = ("medico", a.user["name"], "hub")      # scheda del paziente in uso, "Indietro" torna qui
            else:
                for i, r in enumerate(self.banners()):
                    if r.collidepoint(p):
                        g = GIOCHI[i][0]
                        self.prossima = ("menu", g) if g in ("controllo", "relax") else g
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_UP:
                self.sel = (self.sel - 1) % 3
            elif e.key == pygame.K_DOWN:
                self.sel = (self.sel + 1) % 3
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                g = GIOCHI[self.sel][0]
                self.prossima = ("menu", g) if g in ("controllo", "relax") else g
            elif e.key == pygame.K_ESCAPE:
                self.prossima = "welcome"

    def art(self, s, k, art):
        old = s.get_clip()
        s.set_clip(art)
        t = self.app.t
        if k == "sereno":
            pygame.draw.rect(s, (242, 195, 150), art)
            pygame.draw.rect(s, (200, 190, 170), (art.x, art.bottom - 20, art.w, 20))
            for x, y, c in ((14, 50, 0), (100, 50, 1), (14, 18, 2)):
                draw_container(s, pygame.Rect(art.x + x, art.bottom - 20 - 40 + (y - 50), 80, 30), CONTAINERS[c])
            hx = art.x + 150 + math.sin(t * 1.2) * 20
            pygame.draw.line(s, (70, 82, 100), (hx, art.y), (hx, art.y + 24), 3)
            pygame.draw.rect(s, (60, 64, 76), (hx - 12, art.y + 24, 24, 8), border_radius=3)
        elif k == "controllo":
            pygame.draw.rect(s, (12, 28, 58), art)
            piv = (art.centerx, art.bottom - 6)
            th = math.radians(-60 + 120 * (.5 + .5 * math.sin(t * 1.1)))
            tip = (piv[0] + 130 * math.sin(th), piv[1] - 110 * math.cos(th))
            pygame.draw.polygon(s, (70, 80, 90), [piv, (tip[0] - 28, tip[1]), (tip[0] + 28, tip[1])])
            pygame.draw.circle(s, (255, 242, 200), (int(tip[0]), int(tip[1])), 22)
            pygame.draw.polygon(s, (170, 120, 110), [(tip[0] - 24, tip[1] + 3), (tip[0] + 20, tip[1] + 3), (tip[0] + 30, tip[1] + 11), (tip[0] - 24, tip[1] + 19)])
            pygame.draw.circle(s, (230, 226, 216), piv, 10)
        else:
            pygame.draw.rect(s, (205, 216, 226), art)
            piv, L = (art.centerx, art.bottom - 8), 120
            th = 90 + 62 * math.sin(t * 1.1)
            dr = 1 if math.cos(t * 1.1) >= 0 else -1
            pts = [piv] + [(piv[0] + L * math.cos(math.radians(a)), piv[1] - L * math.sin(math.radians(a))) for a in (th - dr * 34 + dr * 34 * j / 6 for j in range(7))]
            pygame.draw.polygon(s, (150, 196, 222), pts)
            pygame.draw.line(s, INK, piv, (piv[0] + L * math.cos(math.radians(th)), piv[1] - L * math.sin(math.radians(th))), 5)
        s.set_clip(old)
        pygame.draw.rect(s, INK, art, 4, border_radius=6)

    def disegna(self, s):
        a = self.app
        fondo(a, s)
        card, conn, tast, edit, logout = self.rc()
        mp = a.mpos
        card_profilo(s, a, card, None, card.collidepoint(mp))
        txt(s, "Porto Sereno", 56, INK, (W // 2, 70), shadow=BTN_BORDER)
        txt(s, "Scegli un'attività", 24, INK, (W // 2, 118), bold=False)
        # pannello sensore
        sp = pygame.Rect(W - 24 - 300, 20, 300, 124)
        pnl(s, sp, CREAM, 240, 20, INK)
        inp = a.inp
        ok = inp.pronto and not inp.tastiera
        txt(s, fit(inp.stato_txt, font(16, False), 280), 16, INK, (sp.x + 16, sp.y + 30), "midleft", bold=False)
        pygame.draw.circle(s, (110, 200, 130) if inp.pronto else MUSTARD if inp.cerca else (200, 130, 110), (sp.right - 22, sp.y + 14), 7)
        lab = "Sensore collegato" if ok else "Ricerca in corso..." if inp.cerca else "Collega il sensore"
        btn(s, conn, lab, conn.collidepoint(mp), 22, not ok and not inp.cerca, sel=ok)
        btn(s, tast, "Usa la tastiera: " + ("SÌ" if inp.tastiera else "NO"), tast.collidepoint(mp), 17)
        for i, (r, (k, nome, sub)) in enumerate(zip(self.banners(), GIOCHI)):
            sel = self.sel == i
            rr = r.inflate(16, 10) if sel else r
            pnl(s, rr, MUSTARD if sel else CREAM, 245, 26, INK)
            self.art(s, k, pygame.Rect(rr.x + 22, rr.y + 14, 220, rr.h - 28))
            txt(s, nome, 44, INK, (rr.x + 268, rr.y + 42), "midleft")
            txt(s, sub, 24, INK, (rr.x + 268, rr.y + 88), "midleft", bold=False)
            kk, lb = STAT[k]
            txt(s, f"{a.user['prog'][kk]} {lab_stat(kk, a.user['prog'][kk], lb)}", 22, INK, (rr.right - 190, rr.centery), "midright", bold=False, alpha=200)
            txt(s, "GIOCA >", 30, INK, (rr.right - 30, rr.centery), "midright")
        btn(s, edit, "Modifica avatar", edit.collidepoint(mp), 22)
        btn(s, logout, "Cambia utente", logout.collidepoint(mp), 22)
        rm = self.r_medico()
        pnl(s, rm, MUSTARD if rm.collidepoint(mp) else CREAM, 245, 16, INK)
        icona_medico(s, rm.centerx, rm.centery - 2, 0.42)
        if rm.collidepoint(mp):
            txt(s, "Area medico", 18, CREAM, (rm.centerx, rm.y - 14), shadow=INK)
        txt(s, "Clicca il tuo profilo per vedere i progressi", 18, CREAM, (W // 2, H - 16), bold=False, shadow=INK)
