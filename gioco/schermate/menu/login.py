"""Schermata di scelta utente (Login)."""
import pygame
import time
from gioco.nucleo.config import CREAM, ERR, H, INK, MUSTARD, W, WHITE
from gioco.nucleo.dati import look_of, save_users
from gioco.nucleo.ui import btn, fit, font, panel, pnl, text, txt
from gioco.grafica.grafica import draw_body
from gioco.nucleo.scene_base import Scena, fondo

# Griglia delle tessere utente (3 colonne x 3 righe)
COLS, PER = 3, 9
CARD_W, CARD_H, CARD_GAP = 320, 136, 24


class Login(Scena):
    def __init__(self, app):
        super().__init__(app)
        self.sel = self.page = 0
        self.del_mode, self.conf = False, None

    def npages(self):
        return max(1, (len(self.app.users) + PER - 1) // PER)

    def pu(self):
        return self.app.users[self.page * PER:(self.page + 1) * PER]

    def cards(self, n):
        """Tessere degli utenti; con poche tessere la riga e il blocco sono centrati (niente vuoto a destra e in basso)."""
        out = []
        righe = max(1, (n + COLS - 1) // COLS)
        y0 = 140 if righe >= 3 else 140 + (3 - righe) * (CARD_H + 16) // 2
        for i in range(n):
            nr = min(COLS, n - (i // COLS) * COLS)
            x0 = (W - (nr * CARD_W + (nr - 1) * CARD_GAP)) // 2
            out.append(pygame.Rect(x0 + (i % COLS) * (CARD_W + CARD_GAP), y0 + (i // COLS) * (CARD_H + 16), CARD_W, CARD_H))
        return out

    def btns(self):
        return (pygame.Rect(130, 620, 170, 52), pygame.Rect(W - 130 - 260, 620, 260, 52), pygame.Rect(W // 2 - 150, 620, 60, 52), pygame.Rect(W // 2 + 90, 620, 60, 52))

    def conf_r(self):
        return pygame.Rect(W // 2 - 190, 430, 170, 56), pygame.Rect(W // 2 + 20, 430, 170, 56)

    def click_user(self, idx):
        a = self.app
        if not (0 <= idx < len(a.users)):
            return
        if self.del_mode:
            self.conf = idx
        else:
            a.user = a.users[idx]
            a.user["last_login"] = time.strftime("%Y-%m-%d %H:%M")
            a.salva()
            a.say(f"Ciao, {a.user['name']}!", segue=True)
            self.prossima = "hub"

    def eventi(self, e):
        a = self.app
        if self.conf is not None:
            yes, no = self.conf_r()
            ans = None
            if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                ans = True if yes.collidepoint(e.pos) else False if no.collidepoint(e.pos) else None
            elif e.type == pygame.KEYDOWN:
                ans = True if e.key in (pygame.K_RETURN, pygame.K_y) else False if e.key in (pygame.K_ESCAPE, pygame.K_n) else None
            if ans is not None:
                if ans:
                    gone = a.users.pop(self.conf)
                    ok = save_users(a.users)
                    if ok:
                        from gioco.grafica import mappa_base as mappa
                        from gioco.medico import registro
                        mappa.dimentica_vista(gone["name"])
                        registro.archivia(gone["name"])
                    else:                                # salvataggio fallito: il profilo resta com'era
                        a.users.insert(self.conf, gone)
                    a.say(f"Profilo di {gone['name']} eliminato" if ok else "Non riesco a eliminare il profilo: riprova",
                          not ok, segue=True)
                    self.page, self.sel = min(self.page, self.npages() - 1), 0
                    if not a.users:
                        self.prossima = "welcome"
                self.conf = None
            return
        pu = self.pu()
        rs = self.cards(len(pu))
        back, delb, prev, nxt = self.btns()
        if e.type == pygame.MOUSEMOTION:
            for i, r in enumerate(rs):
                if r.collidepoint(e.pos):
                    self.sel = i
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if back.collidepoint(e.pos):
                self.prossima = "welcome"
            elif delb.collidepoint(e.pos):
                self.del_mode = not self.del_mode
            elif self.npages() > 1 and prev.collidepoint(e.pos):
                self.page, self.sel = (self.page - 1) % self.npages(), 0
            elif self.npages() > 1 and nxt.collidepoint(e.pos):
                self.page, self.sel = (self.page + 1) % self.npages(), 0
            else:
                for i, r in enumerate(rs):
                    if r.collidepoint(e.pos):
                        self.click_user(self.page * PER + i)
                        break
        elif e.type == pygame.KEYDOWN:
            n = len(pu)
            if e.key == pygame.K_ESCAPE:
                self.prossima = "welcome"
            elif n and e.key == pygame.K_LEFT:
                self.sel = max(0, self.sel - 1)
            elif n and e.key == pygame.K_RIGHT:
                self.sel = min(n - 1, self.sel + 1)
            elif n and e.key == pygame.K_UP and self.sel - COLS >= 0:
                self.sel -= COLS
            elif n and e.key == pygame.K_DOWN and self.sel + COLS < n:
                self.sel += COLS
            elif n and e.key == pygame.K_PAGEDOWN and self.npages() > 1:
                self.page, self.sel = (self.page + 1) % self.npages(), 0
            elif n and e.key == pygame.K_PAGEUP and self.npages() > 1:
                self.page, self.sel = (self.page - 1) % self.npages(), 0
            elif n and e.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.click_user(self.page * PER + min(self.sel, n - 1))

    def disegna(self, s):
        a = self.app
        fondo(a, s)
        pnl(s, pygame.Rect(90, 30, 1100, 660), CREAM, 238, 30)
        txt(s, "Elimina un utente" if self.del_mode else "Chi sei?", 52, ERR if self.del_mode else INK, (W // 2, 84))
        pu = self.pu()
        for i, (u, r) in enumerate(zip(pu, self.cards(len(pu)))):
            sel = i == self.sel
            rr = r.inflate(10, 10) if sel else r
            pnl(s, rr, MUSTARD if sel else WHITE, 250, 18, ERR if (self.del_mode and sel) else INK)
            draw_body(s, look_of(u), rr.centerx, rr.y + 98, 1, a.t if sel else 0.0, 3, False)
            txt(s, fit(u["name"], font(24, True), rr.w - 20), 24, INK, (rr.centerx, rr.bottom - 20))
            if self.del_mode:
                pygame.draw.circle(s, ERR, (rr.right - 20, rr.y + 20), 14)
                pygame.draw.line(s, WHITE, (rr.right - 26, rr.y + 14), (rr.right - 14, rr.y + 26), 3)
                pygame.draw.line(s, WHITE, (rr.right - 14, rr.y + 14), (rr.right - 26, rr.y + 26), 3)
        back, delb, prev, nxt = self.btns()
        mp = a.mpos
        btn(s, back, "Indietro", back.collidepoint(mp))
        if self.del_mode:
            btn(s, delb, "Fine", delb.collidepoint(mp), 22, sel=True)
        else:                                           # azione distruttiva: stile diverso (bordo e testo rossi), mai "primaria"
            rr = delb.inflate(6, 4) if delb.collidepoint(mp) else delb
            panel(s, rr, (252, 236, 230) if delb.collidepoint(mp) else CREAM, 245, 14, ERR)
            text(s, "Elimina utenti", font(21, True), ERR, rr.center)
        if self.npages() > 1:
            btn(s, prev, "<", prev.collidepoint(mp))
            btn(s, nxt, ">", nxt.collidepoint(mp))
            txt(s, f"Pagina {self.page + 1}/{self.npages()}", 22, INK, (W // 2, 646), bold=False)
        if self.conf is not None:
            dim = pygame.Surface((W, H), pygame.SRCALPHA)
            dim.fill((20, 24, 40, 150))
            s.blit(dim, (0, 0))
            pnl(s, pygame.Rect(W // 2 - 360, 250, 720, 260), CREAM, 250, 28, ERR)
            txt(s, f"Eliminare {a.users[self.conf]['name']}?", 38, INK, (W // 2, 320))
            txt(s, "Il profilo verrà cancellato da utenti.json", 22, INK, (W // 2, 374), bold=False, alpha=200)
            yes, no = self.conf_r()
            btn(s, yes, "Sì", yes.collidepoint(mp), 28)
            btn(s, no, "No", no.collidepoint(mp), 28)
