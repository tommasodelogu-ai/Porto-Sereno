"""Area medico: interfaccia clinica asettica per elenco pazienti, scheda anagrafica/clinica,
riepilogo per categoria terapeutica (solo sessioni da sensore) e vista dettaglio delle singole sessioni."""
import math
import pygame
from gioco.nucleo.config import PITCH_MAX, W
from gioco.nucleo.utils import clamp, mix
from gioco.nucleo.dati import carica_cal, default_profile
from gioco.nucleo.ui import fit, font, text
from gioco.nucleo.scene_base import Scena, etichetta
from gioco.medico.registro import CATEG, ORDINE, carica_scheda, salva_scheda, sessioni_da_mostrare

# Palette clinica asettica (stile cartella clinica elettronica)
BG_CLINIC = (242, 246, 250)
HEADER_BG = (24, 52, 82)
CARD_BG = (255, 255, 255)
SUB_BG = (248, 250, 252)
BORDER = (210, 220, 230)
BORDER_DARK = (164, 178, 194)
TXT_PRIMARY = (22, 34, 48)
TXT_MUTED = (96, 112, 128)
ACCENT = (30, 98, 168)
ACCENT_LIGHT = (232, 242, 252)
OK_COL = (26, 128, 76)
WARN_COL = (188, 110, 24)
ERR_COL = (186, 46, 46)

COL_CAT = {
    "relax": (28, 124, 132),      # mobilizzazione: teal clinico
    "sereno": (176, 78, 62),      # forza: terracotta clinico sobrio
    "controllo": (46, 94, 158),   # controllo: blu acciaio
}
CAMPI = {"eta": 3, "clinica": 240, "note": 800}
RIGA_X, RIGA_W, RIGA_H, RIGA_DY, LISTA_Y0, LISTA_H = 190, 900, 62, 70, 146, 470
RIGA_GAP_FIX = RIGA_DY - RIGA_H


def fdata(d):
    """'2026-11-26 16:55' -> '26/11/2026 16:55'"""
    try:
        if len(d) < 16:
            return "data non registrata"
        return f"{d[8:10]}/{d[5:7]}/{d[0:4]} {d[11:16]}"
    except Exception:
        return str(d)


def fdata_breve(d):
    """'2026-11-26 16:55' -> '26/11 16:55'"""
    try:
        if len(d) < 16:
            return "--"
        return f"{d[8:10]}/{d[5:7]} {d[11:16]}"
    except Exception:
        return str(d)


def fdurata(sec):
    sec = int(round(max(0.0, float(sec or 0.0))))
    m, s = divmod(sec, 60)
    return f"{m}m {s:02d}s" if m else f"{s}s"


def iniziali(nome):
    parti = [p for p in str(nome or "").strip().split() if p]
    if not parti:
        return "PZ"
    if len(parti) == 1:
        return parti[0][:2].upper()
    return (parti[0][0] + parti[-1][0]).upper()


def righe(msg, f, maxw):
    """A capo automatico, anche per parole piu' lunghe della riga."""
    out = []
    for par in msg.split("\n"):
        cur = ""
        for w in par.split(" "):
            t = (cur + " " + w) if cur else w
            if f.size(t)[0] <= maxw:
                cur = t
                continue
            if cur:
                out.append(cur)
            while f.size(w)[0] > maxw and len(w) > 1:
                n = len(w)
                while n > 1 and f.size(w[:n])[0] > maxw:
                    n -= 1
                out.append(w[:n])
                w = w[n:]
            cur = w
        out.append(cur)
    return out


def _card(s, r, fill=CARD_BG, border=BORDER, bw=1, radius=10):
    pygame.draw.rect(s, fill, r, border_radius=radius)
    pygame.draw.rect(s, border, r, bw, border_radius=radius)


def _btn_clinico(s, r, label, hover=False, primario=False, fs=17):
    if primario:
        bg = (22, 78, 138) if hover else ACCENT
        fg = CARD_BG
        bd = bg
    else:
        bg = ACCENT_LIGHT if hover else CARD_BG
        fg = ACCENT if hover else TXT_PRIMARY
        bd = ACCENT if hover else BORDER_DARK
    pygame.draw.rect(s, bg, r, border_radius=8)
    pygame.draw.rect(s, bd, r, 2 if hover else 1, border_radius=8)
    text(s, label, font(fs, True), fg, r.center)


class Medico(Scena):
    def tasto_click(self, e):
        return self.campo is None

    def __init__(self, app, paziente=None, ritorno="welcome"):
        super().__init__(app)
        self.ritorno, self.diretto = ritorno, paziente is not None
        self.sel, self.scroll = 0, 0
        self.campo, self.sporco, self.idle, self.salvato_t, self.salvato_ok = None, False, 0.0, 0.0, True
        self.nome = None
        # Stato vista dettaglio sessioni
        self.dettaglio_cat = None
        self.det_sel = 0
        self.det_scroll = 0
        if paziente is not None:
            self.apri(paziente)

    # ---------- dati ----------
    def apri(self, nome):
        self.nome = nome
        self.scheda = carica_scheda(nome)
        # Solo sessioni da sensore: le prove da tastiera non compaiono nell'area medico
        self.sess = sessioni_da_mostrare(nome, solo_sensore=True)
        self.utente = next((u for u in self.app.users if u["name"] == nome), None) or default_profile()
        self.campo, self.sporco = None, False
        self.dettaglio_cat, self.det_sel, self.det_scroll = None, 0, 0

    def apri_dettaglio(self, g):
        self.fuoco(None)
        self.dettaglio_cat = g
        self.det_sel = 0
        self.det_scroll = 0

    def salva(self):
        if self.nome is not None and self.sporco:
            self.salvato_ok, self.salvato_t, self.sporco = salva_scheda(self.nome, self.scheda), 2.5, False

    def fuoco(self, k):
        if k != self.campo:
            self.salva()
        self.campo = k
        if k:
            pygame.key.set_repeat(350, 40)
        else:
            pygame.key.set_repeat()

    def indietro(self):
        self.fuoco(None)
        if self.dettaglio_cat is not None:
            self.dettaglio_cat = None
            return
        if self.nome is not None and not self.diretto:
            self.nome = None
        else:
            self.prossima = self.ritorno

    def sessioni_cat(self, g):
        return [x for x in self.sess if x["gioco"] == g]

    # ---------- geometria ----------
    def ordinati(self):
        return sorted(self.app.users, key=lambda u: u["name"].lower())

    def riga_r(self, i):
        return pygame.Rect(RIGA_X, LISTA_Y0 + i * RIGA_DY - self.scroll, RIGA_W, RIGA_H)

    def area_lista(self):
        return pygame.Rect(RIGA_X - 8, LISTA_Y0 - 6, RIGA_W + 16, LISTA_H + 12)

    def scorri(self, d=0):
        mx = max(0, len(self.app.users) * RIGA_DY - RIGA_GAP_FIX - LISTA_H)
        self.scroll = int(clamp(self.scroll + d, 0, mx))

    def vedi(self):
        y = self.sel * RIGA_DY
        if y < self.scroll:
            self.scroll = y
        elif y + RIGA_H > self.scroll + LISTA_H:
            self.scroll = y + RIGA_H - LISTA_H
        self.scorri()

    def back_header(self):
        return pygame.Rect(24, 13, 130, 38)

    def campi_r(self):
        return {
            "eta": pygame.Rect(38, 206, 92, 36),
            "clinica": pygame.Rect(38, 274, 344, 120),
            "note": pygame.Rect(38, 426, 344, 240),
        }

    def cat_r(self, i):
        return pygame.Rect(420, 82 + i * 204, 836, 192)

    def det_btn_r(self, i):
        r = self.cat_r(i)
        return pygame.Rect(r.right - 122, r.y + 12, 108, 30)

    def det_tab_r(self, i):
        return pygame.Rect(420 + i * 276, 78, 264, 38)

    def det_list_area(self):
        return pygame.Rect(28, 130, 366, 560)

    def det_row_r(self, i):
        return pygame.Rect(36, 138 + i * 64 - self.det_scroll, 350, 56)

    def det_panel_r(self):
        return pygame.Rect(420, 130, 832, 560)

    # ---------- eventi ----------
    def eventi(self, e):
        if self.nome is None:
            self.eventi_lista(e)
        elif self.dettaglio_cat is not None:
            self.eventi_dettaglio(e)
        else:
            self.eventi_scheda(e)

    def eventi_lista(self, e):
        us = self.ordinati()
        back, area = self.back_header(), self.area_lista()
        if e.type == pygame.MOUSEWHEEL:
            self.scorri(-e.y * 60)
        elif e.type == pygame.MOUSEMOTION and area.collidepoint(e.pos):
            for i in range(len(us)):
                if self.riga_r(i).collidepoint(e.pos):
                    self.sel = i
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if back.collidepoint(e.pos):
                self.indietro()
            elif area.collidepoint(e.pos):
                for i, u in enumerate(us):
                    if self.riga_r(i).collidepoint(e.pos):
                        self.apri(u["name"])
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.indietro()
            elif us and e.key == pygame.K_UP:
                self.sel = max(0, self.sel - 1)
                self.vedi()
            elif us and e.key == pygame.K_DOWN:
                self.sel = min(len(us) - 1, self.sel + 1)
                self.vedi()
            elif us and e.key in (pygame.K_RETURN, pygame.K_SPACE):
                self.apri(us[min(self.sel, len(us) - 1)]["name"])

    def eventi_scheda(self, e):
        cr = self.campi_r()
        if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.back_header().collidepoint(e.pos):
                self.indietro()
                return
            for i, g in enumerate(ORDINE):
                if self.det_btn_r(i).collidepoint(e.pos):
                    self.apri_dettaglio(g)
                    return
            self.fuoco(next((k for k, r in cr.items() if r.collidepoint(e.pos)), None))
        elif e.type == pygame.KEYDOWN:
            k = self.campo
            if k is None:
                if e.key == pygame.K_ESCAPE:
                    self.indietro()
                return
            v = self.scheda[k]
            if e.key == pygame.K_ESCAPE:
                self.fuoco(None)
            elif e.key == pygame.K_TAB:
                ks = list(cr)
                self.fuoco(ks[(ks.index(k) + 1) % len(ks)])
            elif e.key == pygame.K_BACKSPACE:
                self.scheda[k], self.sporco, self.idle = v[:-1], True, 0.0
            elif e.key == pygame.K_RETURN:
                if k == "eta":
                    self.fuoco(None)
                elif len(v) < CAMPI[k]:
                    self.scheda[k], self.sporco, self.idle = v + "\n", True, 0.0
            elif e.unicode and e.unicode.isprintable() and len(v) < CAMPI[k] and (k != "eta" or e.unicode.isdigit()):
                if e.unicode == " " and k == "eta":
                    return
                self.scheda[k], self.sporco, self.idle = v + e.unicode, True, 0.0

    def eventi_dettaglio(self, e):
        ss = list(reversed(self.sessioni_cat(self.dettaglio_cat)))
        area = self.det_list_area()
        mx = max(0, len(ss) * 64 - 8 - (area.h - 16))
        if e.type == pygame.MOUSEWHEEL and area.collidepoint(self.app.mpos):
            self.det_scroll = int(clamp(self.det_scroll - e.y * 56, 0, mx))
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            if self.back_header().collidepoint(e.pos):
                self.indietro()
                return
            for i, g in enumerate(ORDINE):
                if self.det_tab_r(i).collidepoint(e.pos):
                    self.apri_dettaglio(g)
                    return
            if area.collidepoint(e.pos):
                for i in range(len(ss)):
                    if self.det_row_r(i).collidepoint(e.pos):
                        self.det_sel = i
                        return
        elif e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                self.indietro()
            elif ss and e.key == pygame.K_UP:
                self.det_sel = max(0, self.det_sel - 1)
                self._det_vedi(area, mx)
            elif ss and e.key == pygame.K_DOWN:
                self.det_sel = min(len(ss) - 1, self.det_sel + 1)
                self._det_vedi(area, mx)

    def _det_vedi(self, area, mx):
        y = self.det_sel * 64
        if y < self.det_scroll:
            self.det_scroll = y
        elif y + 56 > self.det_scroll + area.h - 16:
            self.det_scroll = y + 56 - (area.h - 16)
        self.det_scroll = int(clamp(self.det_scroll, 0, mx))

    def aggiorna(self, dt):
        self.salvato_t = max(0.0, self.salvato_t - dt)
        if self.sporco:
            self.idle += dt
            if self.idle > 1.5:
                self.salva()

    # ---------- disegno ----------
    def _header(self, s, titolo, sottotitolo="", back_lab="Indietro"):
        pygame.draw.rect(s, HEADER_BG, (0, 0, W, 64))
        pygame.draw.line(s, (16, 36, 58), (0, 64), (W, 64), 2)
        b = self.back_header()
        hov = b.collidepoint(self.app.mpos)
        pygame.draw.rect(s, (42, 76, 114) if hov else (34, 64, 98), b, border_radius=8)
        pygame.draw.rect(s, (128, 162, 196) if hov else (74, 106, 140), b, 1, border_radius=8)
        text(s, back_lab, font(17, True), CARD_BG, b.center)
        text(s, titolo, font(24, True), CARD_BG, (176, 24 if sottotitolo else 32), "midleft")
        if sottotitolo:
            text(s, sottotitolo, font(14), (186, 206, 226), (176, 46), "midleft")

    def disegna(self, s):
        s.fill(BG_CLINIC)
        if self.nome is None:
            self.disegna_lista(s)
        elif self.dettaglio_cat is not None:
            self.disegna_dettaglio(s)
        else:
            self.disegna_scheda(s)

    def disegna_lista(self, s):
        self._header(s, "Area Medico", "Elenco cartelle cliniche pazienti")
        us = self.ordinati()
        _card(s, pygame.Rect(160, 88, 960, 560), CARD_BG, BORDER, 1, 12)
        text(s, f"Pazienti registrati ({len(us)})", font(19, True), TXT_PRIMARY, (190, 116), "midleft")
        if not us:
            text(s, "Nessun paziente registrato", font(20), TXT_MUTED, (W // 2, 340))
            return
        area, old = self.area_lista(), s.get_clip()
        s.set_clip(area)
        for i, u in enumerate(us):
            r = self.riga_r(i)
            if r.bottom < area.top or r.top > area.bottom:
                continue
            sel = (i == self.sel)
            _card(s, r, ACCENT_LIGHT if sel else SUB_BG, ACCENT if sel else BORDER, 2 if sel else 1, 8)
            # Badge iniziale asettico
            badge = pygame.Rect(r.x + 14, r.centery - 20, 40, 40)
            pygame.draw.rect(s, ACCENT if sel else (74, 102, 130), badge, border_radius=20)
            text(s, iniziali(u["name"]), font(16, True), CARD_BG, badge.center)
            text(s, fit(u["name"], font(21, True), r.w - 320), font(21, True), TXT_PRIMARY, (r.x + 70, r.centery), "midleft")
            ul = u.get("last_login")
            st = f"Ultimo accesso: {fdata(ul)}" if ul else "Nessun accesso"
            text(s, st, font(14), TXT_MUTED, (r.right - 20, r.centery), "midright")
        s.set_clip(old)
        mx = len(us) * RIGA_DY - RIGA_GAP_FIX
        if mx > LISTA_H:
            tr = pygame.Rect(area.right + 6, area.y, 7, area.h)
            pygame.draw.rect(s, (222, 230, 238), tr, border_radius=4)
            h = max(30, int(tr.h * LISTA_H / mx))
            y = tr.y + int((tr.h - h) * self.scroll / (mx - LISTA_H))
            pygame.draw.rect(s, BORDER_DARK, (tr.x, y, tr.w, h), border_radius=4)

    def campo_testo(self, s, k, r, etichetta):
        foc = (self.campo == k)
        text(s, etichetta, font(14, True), TXT_MUTED, (r.x, r.y - 12), "midleft")
        pygame.draw.rect(s, CARD_BG if foc else SUB_BG, r, border_radius=8)
        pygame.draw.rect(s, ACCENT if foc else BORDER_DARK, r, 2 if foc else 1, border_radius=8)
        f = font(16)
        v = self.scheda[k] + ("|" if foc and int(self.app.t * 2) % 2 == 0 else " " if foc else "")
        if not v.strip() and not foc:
            vuoto = "--" if k == "eta" else "Clicca per inserire..."
            text(s, vuoto, font(15), (148, 160, 174), (r.x + 12, r.y + 18), "midleft")
            return
        ls, lh = righe(v, f, r.w - 22), f.get_linesize() + 1
        maxl = max(1, (r.h - 14) // lh)
        for j, l in enumerate(ls[-maxl:]):
            text(s, l, f, TXT_PRIMARY, (r.x + 11, r.y + 8 + j * lh), "topleft")
        if len(ls) > maxl:
            text(s, "...", font(14), TXT_MUTED, (r.right - 10, r.y + 8), "topright")

    def disegna_scheda(self, s):
        self._header(s, f"Cartella clinica — {self.nome}", "Dati acquisiti esclusivamente tramite sensore")
        # Pannello sinistro anagrafica + note cliniche
        left = pygame.Rect(24, 82, 376, 616)
        _card(s, left, CARD_BG, BORDER, 1, 10)
        badge = pygame.Rect(38, 98, 52, 52)
        pygame.draw.rect(s, HEADER_BG, badge, border_radius=26)
        text(s, iniziali(self.nome), font(20, True), CARD_BG, badge.center)
        text(s, fit(self.nome, font(22, True), 270), font(22, True), TXT_PRIMARY, (104, 114), "midleft")
        ul = self.utente.get("last_login")
        text(s, f"Ultimo accesso: {fdata(ul)}" if ul else "Nessun accesso", font(13), TXT_MUTED, (104, 138), "midleft")
        pygame.draw.line(s, BORDER, (38, 166), (386, 166), 1)

        cr = self.campi_r()
        self.campo_testo(s, "eta", cr["eta"], "Età (anni)")
        self.campo_testo(s, "clinica", cr["clinica"], "Situazione clinica")
        self.campo_testo(s, "note", cr["note"], "Note mediche")

        if self.sporco:
            text(s, "Salvataggio automatico in corso...", font(13), TXT_MUTED, (38, 682), "midleft")
        elif self.salvato_t > 0:
            col = OK_COL if self.salvato_ok else ERR_COL
            msg = "Modifiche salvate" if self.salvato_ok else "Errore nel salvataggio"
            text(s, msg, font(13, True), col, (38, 682), "midleft")

        for i, g in enumerate(ORDINE):
            self.card_cat(s, g, i, self.cat_r(i))

    def fascia_rom(self, s, x0, y, w, lo, hi, col):
        """Barra ROM -90..+90 rispetto alla verticale (0 deg)."""
        def px(ang):
            return x0 + (clamp(ang, -90, 90) + 90) / 180 * w
        pygame.draw.rect(s, (230, 236, 242), (x0, y, w, 12), border_radius=6)
        if lo is not None and hi is not None:
            pygame.draw.rect(s, col, (px(lo), y, max(4, px(hi) - px(lo)), 12), border_radius=6)
        pygame.draw.line(s, TXT_PRIMARY, (px(0), y - 3), (px(0), y + 15), 2)

    def _grafico_barre(self, s, rect, valori, col, titolo, unita=""):
        """Grafico a barre clinico con asse verticale graduato (0, meta', max) e griglia orizzontale."""
        text(s, titolo, font(13, True), TXT_MUTED, (rect.x, rect.y - 12), "midleft")
        # Area interna lasciando spazio a sinistra per l'asse Y
        ay_w = 34
        gx = rect.x + ay_w
        gw = rect.w - ay_w - 4
        gy = rect.y + 4
        gh = rect.h - 22
        base = gy + gh

        if not valori:
            pygame.draw.rect(s, SUB_BG, (gx, gy, gw, gh), border_radius=6)
            pygame.draw.rect(s, BORDER, (gx, gy, gw, gh), 1, border_radius=6)
            text(s, "Nessun dato", font(13), TXT_MUTED, (gx + gw // 2, gy + gh // 2))
            return

        vmax = max(valori)
        # Scala arrotondata pulita per l'asse Y
        if vmax <= 0:
            top = 10.0
        elif vmax <= 10:
            top = float(math.ceil(vmax))
        elif vmax <= 50:
            top = float(math.ceil(vmax / 5.0) * 5)
        else:
            top = float(math.ceil(vmax / 10.0) * 10)

        # Griglia orizzontale e tacche asse Y (0, meta', top)
        for frac in (0.0, 0.5, 1.0):
            yy = int(base - gh * frac)
            pygame.draw.line(s, (226, 232, 238), (gx, yy), (gx + gw, yy), 1)
            val_tick = top * frac
            lab = f"{val_tick:.0f}" if top >= 10 else f"{val_tick:.1f}"
            text(s, lab, font(11), TXT_MUTED, (gx - 5, yy), "midright")

        # Assi X e Y
        pygame.draw.line(s, BORDER_DARK, (gx, gy), (gx, base), 1)
        pygame.draw.line(s, BORDER_DARK, (gx, base), (gx + gw, base), 1)

        # Barre (massimo 10 ultime sessioni)
        n = len(valori)
        slot = gw / 10.0
        bw = max(6, int(slot - 4))
        for i, v in enumerate(valori):
            h = max(2, int(gh * clamp(v / top, 0.0, 1.0))) if v > 0 else 2
            bx = int(gx + i * slot + (slot - bw) / 2)
            pygame.draw.rect(s, col, (bx, base - h, bw, h), border_radius=2)

        sub = f"Ultime {n} sessioni" + (f" ({unita})" if unita else "")
        text(s, sub, font(11), TXT_MUTED, (gx + gw // 2, base + 12))

    def card_cat(self, s, g, idx, r):
        cat, nome = CATEG[g]
        col = COL_CAT[g]
        ss = self.sessioni_cat(g)
        _card(s, r, CARD_BG, BORDER, 1, 10)
        # Barra laterale colorata sobria
        pygame.draw.rect(s, col, (r.x, r.y + 8, 5, r.h - 16), border_radius=3)

        # Intestazione card + pulsante Dettaglio
        f_chip = font(13, True)
        chip = pygame.Rect(r.x + 18, r.y + 12, f_chip.size(cat.upper())[0] + 20, 24)
        pygame.draw.rect(s, col, chip, border_radius=6)
        text(s, cat.upper(), f_chip, CARD_BG, chip.center)
        text(s, nome, font(18, True), TXT_PRIMARY, (chip.right + 12, chip.centery), "midleft")

        btn_det = self.det_btn_r(idx)
        _btn_clinico(s, btn_det, "Dettaglio", btn_det.collidepoint(self.app.mpos), primario=False, fs=14)
        pygame.draw.line(s, BORDER, (r.x + 18, r.y + 46), (r.right - 14, r.y + 46), 1)

        # --- Colonna 1: Sessioni (dato principale; niente partite e niente ripetizioni qui) ---
        n_sess = len(ss)
        text(s, str(n_sess), font(44, True), TXT_PRIMARY, (r.x + 22, r.y + 86), "midleft")
        text(s, "sessione" if n_sess == 1 else "sessioni", font(14, True), TXT_MUTED, (r.x + 22, r.y + 116), "midleft")
        tmin = round(sum(float(x.get("durata_s", 0)) for x in ss) / 60.0, 1)
        text(s, f"Durata tot.: {tmin:.1f} min" if ss else "Nessuna sessione", font(13), TXT_MUTED, (r.x + 22, r.y + 142), "midleft")
        text(s, f"Ultima: {fdata_breve(ss[-1]['data'])}" if ss else "Ultima: --", font(13), TXT_MUTED, (r.x + 22, r.y + 162), "midleft")

        # --- Colonna 2: ROM (+ Forza per l'esercizio di forza) ---
        gx, gw = r.x + 206, 326
        if g == "sereno":
            lo, hi, et, ok = -PITCH_MAX, PITCH_MAX, "ROM target", True
        else:
            c, ok = carica_cal(g, self.utente)
            lo, hi, et = c["amin"], c["amax"], "ROM calibrato"

        if g == "sereno":
            # Riquadro compatto Forza attivata (max storico e ultima sessione)
            f_vals = [x["forza_max"] for x in ss if "forza_max" in x]
            unita = next((x.get("unita_forza") for x in reversed(ss) if x.get("unita_forza")), "kg")
            f_box = pygame.Rect(gx, r.y + 54, gw, 42)
            _card(s, f_box, SUB_BG, BORDER, 1, 6)
            f_max_str = f"{max(f_vals):.1f} {unita}" if f_vals else "--"
            f_ult_str = f"{ss[-1]['forza_max']:.1f} {unita}" if (ss and "forza_max" in ss[-1]) else "--"
            text(s, "Forza max:", font(13, True), TXT_MUTED, (f_box.x + 10, f_box.centery), "midleft")
            text(s, f_max_str, font(15, True), col, (f_box.x + 90, f_box.centery), "midleft")
            text(s, "Ultima:", font(13, True), TXT_MUTED, (f_box.x + 186, f_box.centery), "midleft")
            text(s, f_ult_str, font(15, True), TXT_PRIMARY, (f_box.x + 244, f_box.centery), "midleft")

            y_rom = r.y + 114
            text(s, "ROM ultima sessione", font(13, True), TXT_MUTED, (gx, y_rom), "midleft")
            if ss:
                u = ss[-1]
                text(s, f"{u['angolo_min']:+.0f}° / {u['angolo_max']:+.0f}°  ({u['rom_gradi']:.0f}°)",
                     font(13, True), TXT_PRIMARY, (gx + gw, y_rom), "midright")
                self.fascia_rom(s, gx, y_rom + 12, gw, u["angolo_min"], u["angolo_max"], col)
            else:
                text(s, "--", font(13), TXT_MUTED, (gx + gw, y_rom), "midright")
                self.fascia_rom(s, gx, y_rom + 12, gw, None, None, col)
            for ang in (-90, 0, 90):
                text(s, f"{ang:+d}°" if ang else "0°", font(11), TXT_MUTED, (gx + (ang + 90) / 180 * gw, y_rom + 34))
        else:
            text(s, et, font(13, True), TXT_MUTED, (gx, r.y + 66), "midleft")
            text(s, f"{lo:+.0f}° / {hi:+.0f}°" if ok else "non calibrato", font(13, True), TXT_PRIMARY, (gx + gw, r.y + 66), "midright")
            self.fascia_rom(s, gx, r.y + 78, gw, lo if ok else None, hi, col)

            text(s, "ROM ultima sessione", font(13, True), TXT_MUTED, (gx, r.y + 118), "midleft")
            if ss:
                u = ss[-1]
                text(s, f"{u['angolo_min']:+.0f}° / {u['angolo_max']:+.0f}°  ({u['rom_gradi']:.0f}°)",
                     font(13, True), TXT_PRIMARY, (gx + gw, r.y + 118), "midright")
                self.fascia_rom(s, gx, r.y + 130, gw, u["angolo_min"], u["angolo_max"], mix(col, CARD_BG, 0.35))
            else:
                text(s, "--", font(13), TXT_MUTED, (gx + gw, r.y + 118), "midright")
                self.fascia_rom(s, gx, r.y + 130, gw, None, None, col)
            for ang in (-90, 0, 90):
                text(s, f"{ang:+d}°" if ang else "0°", font(11), TXT_MUTED, (gx + (ang + 90) / 180 * gw, r.y + 152))

        # --- Colonna 3: Grafico a barre con asse Y ---
        gr_r = pygame.Rect(r.x + 560, r.y + 68, 260, 114)
        ult = ss[-10:]
        if g == "sereno" and any("forza_max" in x for x in ult):
            vals = [float(x.get("forza_max", 0.0)) for x in ult]
            unita = next((x.get("unita_forza") for x in reversed(ult) if x.get("unita_forza")), "kg")
            self._grafico_barre(s, gr_r, vals, col, "Forza max per sessione", unita)
        else:
            vals = [float(x.get("rom_gradi", 0.0)) for x in ult]
            self._grafico_barre(s, gr_r, vals, col, "ROM raggiunto per sessione", "°")

    # ---------- vista dettaglio sessioni ----------
    def disegna_dettaglio(self, s):
        g = self.dettaglio_cat
        cat, nome = CATEG[g]
        col = COL_CAT[g]
        self._header(s, f"Dettaglio sessioni — {self.nome}", f"{cat} ({nome})", back_lab="Scheda")

        # Tab categorie in alto a destra
        for i, cg in enumerate(ORDINE):
            tr = self.det_tab_r(i)
            att = (cg == g)
            hov = tr.collidepoint(self.app.mpos)
            bg = COL_CAT[cg] if att else (ACCENT_LIGHT if hov else CARD_BG)
            fg = CARD_BG if att else TXT_PRIMARY
            _card(s, tr, bg, COL_CAT[cg] if att else BORDER_DARK, 1, 8)
            text(s, CATEG[cg][0].replace("Esercizio di ", "").capitalize(), font(15, True), fg, tr.center)

        ss = list(reversed(self.sessioni_cat(g)))  # dalla piu' recente
        area = self.det_list_area()
        _card(s, area, CARD_BG, BORDER, 1, 10)
        text(s, f"Sessioni registrate ({len(ss)})", font(16, True), TXT_PRIMARY, (area.x + 14, area.y - 18), "midleft")

        if not ss:
            text(s, "Nessuna sessione da sensore", font(16), TXT_MUTED, area.center)
            _card(s, self.det_panel_r(), CARD_BG, BORDER, 1, 10)
            text(s, "Seleziona una sessione per visualizzare i dati clinici.", font(16), TXT_MUTED, self.det_panel_r().center)
            return

        self.det_sel = int(clamp(self.det_sel, 0, len(ss) - 1))
        old = s.get_clip()
        s.set_clip(area.inflate(-4, -4))
        for i, x in enumerate(ss):
            rr = self.det_row_r(i)
            if rr.bottom < area.top or rr.top > area.bottom:
                continue
            sel = (i == self.det_sel)
            _card(s, rr, ACCENT_LIGHT if sel else SUB_BG, col if sel else BORDER, 2 if sel else 1, 8)
            num_s = len(ss) - i
            text(s, f"Sessione #{num_s}", font(15, True), TXT_PRIMARY, (rr.x + 12, rr.y + 18), "midleft")
            text(s, fdata(x["data"]), font(13), TXT_MUTED, (rr.x + 12, rr.y + 39), "midleft")
            text(s, f"ROM {x['rom_gradi']:.0f}°", font(14, True), col, (rr.right - 12, rr.y + 18), "midright")
            text(s, fdurata(x["durata_s"]), font(13), TXT_MUTED, (rr.right - 12, rr.y + 39), "midright")
        s.set_clip(old)

        # Pannello destro: dettaglio completo della sessione selezionata
        pr = self.det_panel_r()
        _card(s, pr, CARD_BG, BORDER, 1, 10)
        sel_x = ss[self.det_sel]
        num_s = len(ss) - self.det_sel

        text(s, f"Sessione #{num_s}  —  {fdata(sel_x['data'])}", font(22, True), TXT_PRIMARY, (pr.x + 24, pr.y + 28), "midleft")
        pygame.draw.line(s, BORDER, (pr.x + 24, pr.y + 54), (pr.right - 24, pr.y + 54), 1)

        # KPI principali della sessione (qui compaiono le Ripetizioni!)
        kpis = [
            ("Ripetizioni", str(sel_x["ripetizioni"])),
            ("Durata", fdurata(sel_x["durata_s"])),
            ("ROM totale", f"{sel_x['rom_gradi']:.1f}°"),
            ("ROM min / max", f"{sel_x['angolo_min']:+.0f}° / {sel_x['angolo_max']:+.0f}°"),
        ]
        if g == "sereno":
            unita = sel_x.get("unita_forza", "kg")
            fmax = f"{sel_x['forza_max']:.1f} {unita}" if "forza_max" in sel_x else "--"
            kpis.append(("Forza max", fmax))
        elif "rom_target_pct" in sel_x:
            kpis.append(("ROM vs calibrato", f"{sel_x['rom_target_pct']:.0f}%"))

        kw = (pr.w - 48 - (len(kpis) - 1) * 12) // len(kpis)
        for i, (lab, val) in enumerate(kpis):
            kr = pygame.Rect(pr.x + 24 + i * (kw + 12), pr.y + 72, kw, 76)
            _card(s, kr, SUB_BG, BORDER, 1, 8)
            text(s, lab, font(13, True), TXT_MUTED, (kr.x + 12, kr.y + 20), "midleft")
            text(s, val, font(20, True), col if i == 0 else TXT_PRIMARY, (kr.x + 12, kr.y + 50), "midleft")

        # Barra ROM dettagliata
        y_b = pr.y + 178
        text(s, "Escursione articolare (ROM rispetto alla verticale 0°)", font(15, True), TXT_PRIMARY, (pr.x + 24, y_b), "midleft")
        self.fascia_rom(s, pr.x + 24, y_b + 18, pr.w - 48, sel_x["angolo_min"], sel_x["angolo_max"], col)
        for ang in (-90, -45, 0, 45, 90):
            ax = pr.x + 24 + (ang + 90) / 180 * (pr.w - 48)
            text(s, f"{ang:+d}°" if ang else "0°", font(12), TXT_MUTED, (ax, y_b + 42))

        # Indicatori biomeccanici e clinici avanzati
        y_m = pr.y + 252
        text(s, "Indicatori biomeccanici della sessione", font(16, True), TXT_PRIMARY, (pr.x + 24, y_m), "midleft")
        metriche = []
        if "velocita_media_gradi_s" in sel_x:
            metriche.append(("Velocità angolare media", f"{sel_x['velocita_media_gradi_s']:.1f} °/s"))
        if "velocita_picco_gradi_s" in sel_x:
            metriche.append(("Velocità angolare di picco", f"{sel_x['velocita_picco_gradi_s']:.1f} °/s"))
        if "fluidita_pct" in sel_x:
            metriche.append(("Indice di fluidità (smoothness)", f"{sel_x['fluidita_pct']:.0f}%"))
        if "affaticamento_pct" in sel_x:
            metriche.append(("Indice di affaticamento", f"{sel_x['affaticamento_pct']:.0f}%"))
        if "simmetria_pct" in sel_x:
            metriche.append(("Simmetria rispetto a 0°", f"{sel_x['simmetria_pct']:.0f}%"))
        if "forza_media" in sel_x:
            unita = sel_x.get("unita_forza", "kg")
            metriche.append(("Forza media attivata", f"{sel_x['forza_media']:.1f} {unita}"))
        if "precisione_pct" in sel_x:
            metriche.append(("Precisione traiettoria", f"{sel_x['precisione_pct']:.0f}%"))
        if "errore_medio_gradi" in sel_x:
            metriche.append(("Errore medio", f"{sel_x['errore_medio_gradi']:.1f}°"))
        if "range_calibrato" in sel_x:
            rc = sel_x["range_calibrato"]
            metriche.append(("ROM calibrato in seduta", f"{rc[0]:+.0f}° / {rc[1]:+.0f}°"))

        if not metriche:
            text(s, "Nessun indicatore avanzato registrato per questa sessione.", font(14), TXT_MUTED, (pr.x + 24, y_m + 34), "midleft")
        else:
            col_w = (pr.w - 64) // 2
            for i, (lab, val) in enumerate(metriche[:10]):
                cx = pr.x + 24 + (i % 2) * (col_w + 16)
                cy = y_m + 28 + (i // 2) * 48
                mr = pygame.Rect(cx, cy, col_w, 40)
                _card(s, mr, SUB_BG, BORDER, 1, 6)
                text(s, lab, font(14), TXT_MUTED, (mr.x + 12, mr.centery), "midleft")
                text(s, val, font(15, True), TXT_PRIMARY, (mr.right - 12, mr.centery), "midright")
