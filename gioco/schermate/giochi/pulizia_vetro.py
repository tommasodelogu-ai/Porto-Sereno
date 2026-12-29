"""Relax (il tergicristallo)."""
import pygame.gfxdraw

import math
import random
from gioco.nucleo.config import (
    CONTO_S, CREAM, FOG_ALPHA, FOG_COL, H, INK, MUSTARD, PERNO, R_IN, R_OUT, SOGLIA_GIORNO,
    TEMPO_APPANNA, VETRO_ATTESA, VETRO_GRADINI, VETRO_MAX, VETRO_TOL, VETRO_T_GRADINO,
    VETRO_T_RAMPA, VETRO_T_SGONFIA, W,
)
from gioco.nucleo.ui import bubble, font, text
from gioco.grafica.grafica import GOCCE_PIOGGIA, VETRO, appanna, condensa, goccia_vetro
from gioco.nucleo.scene_base import Scena, avviso_sensore, etichetta
from gioco.schermate.ui_porto import (
    _is_modalita_menu,
    _bacheca_marina,
    _carica_marinaio,
)


def _barra(s, col, a, b, w):
    """Segmento spesso con i bordi ANTIALIASATI."""
    if w <= 2:
        pygame.draw.aaline(s, col, a, b)
        return
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L * w / 2, dx / L * w / 2
    pts = [(round(a[0] + nx), round(a[1] + ny)), (round(b[0] + nx), round(b[1] + ny)),
           (round(b[0] - nx), round(b[1] - ny)), (round(a[0] - nx), round(a[1] - ny))]
    pygame.gfxdraw.aapolygon(s, pts, col)
    pygame.gfxdraw.filled_polygon(s, pts, col)


def _cerchio(s, col, c, r):
    x, y = round(c[0]), round(c[1])
    pygame.gfxdraw.aacircle(s, x, y, r, col)
    pygame.gfxdraw.filled_circle(s, x, y, r, col)


# ====================== RELAX (il tergicristallo) ======================
class Relax(Scena):
    def tasto_click(self, e):
        return False

    def in_gioco(self):
        return self.fase == "gioco"

    def __init__(self, app):
        super().__init__(app)
        self.mod_menu = _is_modalita_menu(app)
        self.t = self.acc = self.percorso = 0.0
        self.th = self.a_min = self.a_max = self.prec = None
        self.fog = pygame.Surface((W, H), pygame.SRCALPHA)
        self.fog.fill((*FOG_COL, 255))
        condensa(self.fog)
        for _ in range(90):
            x, y, r = random.randint(30, W - 30), random.randint(30, H - 30), random.randint(2, 5)
            goccia_vetro(self.fog, x, y, r)
        self.fog.fill((255, 255, 255, FOG_ALPHA), special_flags=pygame.BLEND_RGBA_MIN)
        # In modalita' menu' il marinaio compare molto meno spesso
        self.worker_t = random.uniform(60, 90) if self.mod_menu else random.uniform(15, 30)
        self.worker_state, self.worker_msg = "hidden", ""
        self.worker_slide, self.worker_anim_t, self.worker_reveal = 250.0, 0.0, 0
        self.marinaio_fermo, self.marinaio_parla = _carica_marinaio(240, 245)
        self.giorno, self.pulito_g, self.contato, self.msg_t = app.porto.giorno, 0.0, False, 0.0
        self.fase, self.tc = "conto", 0.0
        self.cam_fase, self.cam_t, self.armato = "su", 0.0, False
        app.gioca("relax")

    def scegli_frase(self):
        if self.mod_menu:
            # Modalita' menu' (target anziani): poche indicazioni chiare e utili
            frasi = [
                "Muovi il polso lentamente da un lato all'altro.",
                "Ottimo lavoro, continua con calma.",
                "Premi ESC quando vuoi tornare al menù.",
            ]
            self.worker_msg = random.choice(frasi)
            return
        p = self.app.porto
        fase, meteo, buio = p.fase, p.meteo, p.cielo[2]
        frasi = ["Che pace oggi al porto.", "Fai con calma, un bel respiro e via.", "La pulizia del vetro è un'arte zen."]
        if any(n["tipo"] == "crociera" for n in p.navi):
            frasi += ["Hai visto? È arrivata una nave da crociera!", "Chissà quanta gente su quel transatlantico."]
        if meteo == "pioggia":
            frasi += ["Accidenti che acquazzone!", "Piove a dirotto, meno male che c'è il vetro.", "Tempo da lupi oggi al porto."]
        elif meteo == "neve":
            frasi += ["Brrr, si gela oggi!", "Nevica! Speriamo che la condensa non ghiacci.", "Oggi per lavorare servono due cappotti."]
        elif 0.15 < fase < 0.6:
            frasi += ["Una bellissima giornata di sole!", "Guarda che cielo limpido oggi."]
        if buio > 0.6:
            frasi += ["Che tranquillità stanotte.", "Il mare di notte ha sempre il suo fascino.", "Turno di notte? Ti tengo compagnia."]
        self.worker_msg = random.choice(frasi)

    def risultato(self):
        return {"gioco": "relax", "durata_s": round(self.t, 1), "angolo_min": round(self.a_min or 0.0, 1),
                "angolo_max": round(self.a_max or 0.0, 1), "percorso_gradi": round(self.percorso)}

    def eventi(self, e):
        if e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE:
            self.app.ultimo = self.risultato()
            self.prossima = ("menu", "relax")

    def pulisci(self, th0, th1):
        lo, hi = min(th0, th1) - .4, max(th0, th1) + .4
        n = max(1, int((hi - lo) / 2.5) + 1)
        for i in range(n):
            a0 = math.radians(lo + (hi - lo) * i / n)
            a1 = math.radians(lo + (hi - lo) * (i + 1) / n + .15)
            pts = [(PERNO[0] + r * math.cos(a), PERNO[1] - r * math.sin(a)) for r, a in ((R_IN, a0), (R_OUT, a0), (R_OUT, a1), (R_IN, a1))]
            pygame.draw.polygon(self.fog, (*FOG_COL, 0), pts)

    def camera(self, dt, af):
        cam, c = self.app.cam, self.app.cal["relax"]
        raggiunto = af >= c["amax"] - VETRO_TOL or af <= c["amin"] + VETRO_TOL
        if not raggiunto:
            self.armato = True
        if self.cam_fase == "su":
            if not self.armato:
                return
            self.cam_t += dt
            k = min(VETRO_GRADINI, int(self.cam_t / VETRO_T_GRADINO) + 1)
            cam.vai(k * VETRO_MAX / VETRO_GRADINI, VETRO_T_RAMPA)
            if raggiunto:
                self.cam_fase = "giu"
        elif self.cam_fase == "giu":
            cam.vai(0.0, VETRO_T_SGONFIA)
            if cam.a_regime and cam.pct < 0.05:
                self.cam_fase, self.cam_t = "attesa", 0.0
        else:
            self.cam_t += dt
            if self.cam_t >= VETRO_ATTESA:
                self.cam_fase, self.cam_t, self.armato = "su", 0.0, False

    def aggiorna(self, dt):
        a = self.app
        self.t += dt
        af = a.af if a.af is not None else 0.0
        if self.prec is None:
            self.prec = af
        a.suoni.loop("mare", True, 0.22)
        a.suoni.loop("pioggia", a.porto.meteo == "pioggia", 0.3)
        ncr = sum(1 for n in a.porto.navi if n["tipo"] == "crociera")
        if ncr > getattr(self, "_ncr", ncr):
            a.suoni.play("corno", 0.6, 5.0)
        self._ncr = ncr
        if self.fase == "conto":
            self.tc += dt
            nb = int(self.tc)
            if nb != getattr(self, "_nb", -1) and nb <= CONTO_S:
                self._nb = nb
                a.suoni.play("via" if nb >= CONTO_S else "conto")
            self.prec = af
            self.th = 90.0 - af
            if self.tc >= CONTO_S + 0.8:
                self.fase = "gioco"
            return
        mov = abs(af - self.prec)
        self.prec = af
        self.percorso += mov
        self.a_min = af if self.a_min is None else min(self.a_min, af)
        self.a_max = af if self.a_max is None else max(self.a_max, af)
        th = 90.0 - af
        self.pulisci(th if self.th is None else self.th, th)
        self.th = th
        self.camera(dt, af)
        g = a.porto.giorno
        if g != self.giorno:
            self.giorno, self.pulito_g, self.contato = g, 0.0, False
        self.pulito_g += mov
        self.msg_t = max(0.0, self.msg_t - dt)
        if not self.contato and self.pulito_g >= SOGLIA_GIORNO:
            self.contato, self.msg_t = True, 4.0
            a.add("giorni", 1)
            a.suoni.play("sbrinato")
        self.acc += dt
        n = int(self.acc * 255 / TEMPO_APPANNA)
        if n >= 1:
            self.acc -= n * TEMPO_APPANNA / 255
            appanna(self.fog, n)
        if self.worker_state == "hidden":
            self.worker_t -= dt
            if self.worker_t <= 0:
                self.worker_state, self.worker_anim_t = "entering", 0.0
                self.scegli_frase()
        elif self.worker_state == "entering":
            self.worker_slide = max(0.0, self.worker_slide - 400 * dt)
            if self.worker_slide <= 0:
                self.worker_state, self.worker_anim_t = "talking", 0.0
        elif self.worker_state == "talking":
            self.worker_anim_t += dt
            self.worker_reveal = int(1e9) if self.mod_menu else int(self.worker_anim_t * 25)
            durata_msg = 3.8 if self.mod_menu else max(4.0, len(self.worker_msg) * 0.08)
            if self.worker_anim_t > durata_msg:
                self.worker_state = "leaving"
        else:
            self.worker_slide += 400 * dt
            if self.worker_slide >= 250:
                pausa = random.uniform(90, 130) if self.mod_menu else random.uniform(25, 50)
                self.worker_state, self.worker_t = "hidden", pausa

    def _disegna_marinaio(self, s, cx, talk=False, slide=0.0):
        if not self.marinaio_fermo:
            return (cx - 20, int(H - 210 + slide))
        img = self.marinaio_parla if (talk and int(self.worker_anim_t * 6.0) % 2 == 0) else self.marinaio_fermo
        r = img.get_rect(midbottom=(cx, H + round(slide)))
        s.blit(img, r)
        return (r.centerx - 20, r.top + int(r.h * 0.12))

    def tergicristallo(self, s):
        th = math.radians(self.th)
        d = (math.cos(th), -math.sin(th))
        n = (-d[1], d[0])
        def pt(r, o=0.0):
            return (PERNO[0] + d[0] * r + n[0] * o, PERNO[1] + d[1] * r + n[1] * o)

        def om(p):
            return (p[0] + 7, p[1] + 9)
        vecchio = s.get_clip()
        s.set_clip(VETRO)
        _barra(s, (40, 52, 60), om(pt(0)), om(pt(R_OUT)), 14)
        _barra(s, (34, 38, 46), pt(0), pt(R_IN), 15)
        _barra(s, (168, 178, 192), pt(0, -2), pt(R_IN, -2), 7)
        _barra(s, (226, 232, 240), pt(8, -4), pt(R_IN - 6, -4), 2)
        _barra(s, (24, 26, 32), pt(R_IN), pt(R_OUT), 18)
        _barra(s, (70, 76, 90), pt(R_IN, -3), pt(R_OUT, -3), 7)
        _barra(s, (120, 128, 142), pt(R_IN, -5), pt(R_OUT, -5), 2)
        for k in range(1, 6):
            gx, gy = [round(v) for v in pt(R_IN + (R_OUT - R_IN) * k / 6 * 0.55, -3)]
            pygame.gfxdraw.aacircle(s, gx, gy, 4, (96, 102, 116))
            pygame.gfxdraw.filled_circle(s, gx, gy, 4, (96, 102, 116))
        s.set_clip(vecchio)

    def perno(self, s):
        _cerchio(s, (30, 20, 12), (PERNO[0] + 3, PERNO[1] + 4), 24)
        _cerchio(s, INK, PERNO, 22)
        _cerchio(s, (176, 132, 58), PERNO, 19)
        _cerchio(s, (228, 188, 96), (PERNO[0] - 2, PERNO[1] - 2), 14)
        _cerchio(s, (255, 236, 170), (PERNO[0] - 6, PERNO[1] - 6), 5)
        _cerchio(s, MUSTARD, PERNO, 7)
        pygame.draw.circle(s, INK, PERNO, 7, 2)

    def pioggia_sul_vetro(self, s):
        if self.app.porto.meteo != "pioggia":
            return
        g = getattr(self, "_gocce", None)
        if g is None:
            r = random.Random(4242)
            g = self._gocce = [[r.uniform(60, W - 60), r.uniform(50, H - 120), r.uniform(6, 22), self.t - r.uniform(0, 6), r.randint(0, 2)] for _ in range(34)]
        th = self.th if self.th is not None else 90.0
        for d in g:
            x, y0, v, t0, k = d
            y = y0 + v * (self.t - t0)
            ang = math.degrees(math.atan2(PERNO[1] - y, x - PERNO[0]))
            if y > H - 40 or (abs(ang - th) < 3.5 and math.hypot(x - PERNO[0], y - PERNO[1]) > R_IN):
                d[1], d[3] = 40 + (x * 7.3 + self.t * 53) % (H * 0.55), self.t
                continue
            img = GOCCE_PIOGGIA[k]
            s.blit(img, (int(x) - img.get_width() // 2, int(y) - img.get_height() + 6))

    def disegna(self, s):
        a = self.app
        a.porto.disegna(s)
        s.blit(self.fog, (0, 0))
        self.pioggia_sul_vetro(s)
        a.finitura(s)
        self.tergicristallo(s)
        s.blit(a.cornice, (0, 0))
        self.perno(s)
        r = pygame.Rect(0, 0, 308, 64)
        r.bottomright = (min(W - 44, VETRO.right - 14), min(H - 40, VETRO.bottom - 12))
        _bacheca_marina(s, r, 234, 14)
        text(s, "Escursione", font(18, True), INK, (r.x + 18, r.y + 20), "midleft")
        text(s, f"{(a.af or 0.0):+.0f}°", font(18, True), INK, (r.right - 18, r.y + 20), "midright")
        bx0, bx1, by = r.x + 22, r.right - 22, r.y + 44
        pygame.draw.line(s, (200, 190, 170), (bx0, by), (bx1, by), 8)
        u = a.u_fascio("relax")
        pygame.draw.circle(s, INK, (bx0 + u * (bx1 - bx0), by), 10)
        pygame.draw.circle(s, MUSTARD, (bx0 + u * (bx1 - bx0), by), 6)
        if self.worker_state != "hidden":
            talk = (not self.mod_menu) and self.worker_state == "talking" and self.worker_anim_t < len(self.worker_msg) / 25.0 + 1.0
            tip = self._disegna_marinaio(s, W - 180, talk=talk, slide=self.worker_slide)
            if self.worker_state == "talking":
                bubble(s, self.worker_msg, (tip[0] - 20, tip[1] + 10), font(24 if self.mod_menu else 22), 340, reveal=self.worker_reveal)
        etichetta(s, "ESC  menù", (90, H - 20), 17)
        avviso_sensore(s, a)
        if self.fase == "conto":
            if self.tc < CONTO_S:
                text(s, str(CONTO_S - int(self.tc)), font(190, True), CREAM, (W // 2, 330), shadow=INK)
            else:
                text(s, "VIA!", font(150, True), MUSTARD, (W // 2, 330), shadow=INK)
            hint = "Muovi il polso per pulire il vetro" if self.mod_menu else "Preparati: sta per partire"
            text(s, hint, font(28), CREAM, (W // 2, 450), shadow=INK)
        if self.msg_t > 0:
            pr = pygame.Rect(0, 0, 420, 56)
            pr.midtop = (W // 2, max(44, VETRO.y + 14))
            _bacheca_marina(s, pr, int(244 * min(1, self.msg_t)), 16)
            text(s, "Giorno sbrinato!", font(26, True), INK, pr.center, alpha=int(255 * min(1, self.msg_t)))
