"""Sereno (la gru con i container, menu in tema legnoso del porto)."""
import math
import pygame
import random
from gioco.nucleo.config import (
    ACCEL_ORIZ, CABLE_Y0, CAM_PERC, CH, COL0_X, CONTAINERS, CUSTOM, CW, FG_X, FLOOR_Y, GROUND, H,
    HORIZON, INK, L_SAFE, L_START, MAG_H, MAX_N, MUSTARD, N_OPT, OPZIONI, PESI, PITCH_MAX, QUAY_X,
    RAIL_Y, SEGNO, TOL, VSPACE, V_ORIZ, V_VERT, W, WHITE, ZONA_MORTA,
)
from gioco.nucleo.utils import clamp, mix, smooth, velocita
from gioco.nucleo.dati import load_custom, save_custom
from gioco.nucleo.ui import bubble, dashed_rect, fit, font, shadow, text, txt
from gioco.grafica.grafica import (
    draw_body, draw_container, draw_floor, make_bg, make_cloud, make_far_port, nave_sovrastruttura,
    ormeggio, pixella,
)
from gioco.nucleo.scene_base import Scena, avviso_sensore, etichetta, stato_sensore
from gioco.grafica import risorse
from gioco.schermate.ui_porto import (
    _BORDO,
    _SCURO,
    _OTTONE,
    _OTTONE_LUCE,
    _CARTA_CHIARA,
    _fai_bacheca,
    _fai_placca,
    _fai_pergamena,
    _bottone_porto,
    _is_modalita_menu,
    _bacheca_marina,
    _carica_marinaio,
    _disegna_marinaio,
)

OGNI_QUANTI = 4                       # modalita' isola: il marinaio ricompare 1 container ogni 4
OGNI_QUANTI_MENU = 10                 # modalita' menu': il marinaio compare molto meno spesso
FPS_FONDALE = 3


def carica_fondale():
    """Fondale illustrato se presente in assets/img/giochi/; altrimenti None (fallback da codice)."""
    pan = risorse.immagine("img", "giochi", "fondale_panorama.png")
    if pan:
        luc = [risorse.immagine("img", "giochi", "fondale_panorama", f"luccichio_{i}.png", alpha=True) for i in range(12)]
        return "panorama", pan, [l for l in luc if l]
    cielo = risorse.immagine("img", "giochi", "fondale_cielo.png")
    costa = risorse.immagine("img", "giochi", "fondale_costa.png", alpha=True)
    mare = risorse.immagine("img", "giochi", "fondale_mare.png")
    if not (cielo and costa and mare):
        return None
    luc = [risorse.immagine("img", "giochi", "fondale_mare", f"luccichio_{i}.png", alpha=True) for i in range(12)]
    return "strati", cielo, costa, mare, [l for l in luc if l]


# ====================== SERENO (la gru con i container) ======================
class Sereno(Scena):
    INTRO_ISOLA = [
        "Ciao! Sposta i container tra la nave e la banchina.",
        "Ruota il polso per muovere il magnete: segui le frecce, al bersaglio scende da solo.",
    ]
    INTRO_MENU = [
        "Ruota il polso e segui le frecce gialle per spostare il container.",
    ]

    def __init__(self, app):
        super().__init__(app)
        self.mod_menu = _is_modalita_menu(app)
        self.INTRO = self.INTRO_MENU if self.mod_menu else self.INTRO_ISOLA
        self.canvas = pygame.Surface((W, H))
        self.fondale = carica_fondale()
        if not self.fondale:
            self.bg, self.far = make_bg(), make_far_port()
            self.clouds = [(make_cloud(260 + 40 * i, 110, i), i * 390, 40 + (i * 53) % 150, 0.1 + 0.03 * i) for i in range(5)]
        self.marinaio_fermo, self.marinaio_parla = _carica_marinaio(240, 245)
        self.opt, self.t, self.menu_sel = 1, 0.0, 0
        self.custom, self.sel = load_custom(app.user), 0
        self._init_bacheche()
        self.new_session()
        self.set("menu")

    def _init_bacheche(self):
        self._velo = pygame.Surface((W, H), pygame.SRCALPHA)
        self._velo.fill((14, 18, 30, 118))

        # Menu principale (identico a MenuGioco di scene_calibrazione)
        self._fr_m1 = pygame.Rect(W // 2 - 410, 128, 820, 496)
        self._tg_m1 = pygame.Rect(W // 2 - 360, 96, 720, 92)
        self._ctrl_m1 = pygame.Rect(268, 206, 744, 384)
        b1 = _fai_bacheca(self._fr_m1, 18, 6, random.Random(2403))
        _fai_pergamena(b1, self._ctrl_m1)
        pygame.draw.line(b1, (176, 146, 102), (310, 266), (970, 266), 2)
        for dx in (310, 970):
            pygame.draw.circle(b1, _OTTONE, (dx, 266), 4)
            pygame.draw.circle(b1, _BORDO, (dx, 266), 4, 1)
        _fai_placca(b1, self._tg_m1)
        self._bach_m1 = b1

        # Menu 2 (scelta sessione)
        self._fr_m2 = pygame.Rect(W // 2 - 440, 38, 880, 646)
        self._tg_m2 = pygame.Rect(W // 2 - 220, 14, 440, 64)
        self._ctrl_m2 = pygame.Rect(W // 2 - 410, 92, 820, 566)
        b2 = _fai_bacheca(self._fr_m2, 16, 7, random.Random(2404))
        _fai_pergamena(b2, self._ctrl_m2)
        _fai_placca(b2, self._tg_m2)
        self._bach_m2 = b2

        # Menu 3 (carico personalizzato)
        P = pygame.Rect(W // 2 - 460, 22, 920, 676)
        self._tg_m3 = pygame.Rect(P.centerx - 270, 10, 540, 60)
        self._ctrl_m3 = pygame.Rect(P.x + 22, 78, P.w - 44, P.h - 74)
        b3 = _fai_bacheca(P, 16, 7, random.Random(2405))
        _fai_pergamena(b3, self._ctrl_m3)
        _fai_placca(b3, self._tg_m3)
        self._bach_m3 = b3

        # Recap finale
        self._fr_rc = pygame.Rect(W // 2 - 380, H // 2 - 220, 760, 440)
        self._tg_rc = pygame.Rect(W // 2 - 290, H // 2 - 248, 580, 74)
        self._ctrl_rc = pygame.Rect(W // 2 - 348, H // 2 - 158, 696, 348)
        b4 = _fai_bacheca(self._fr_rc, 18, 5, random.Random(2406))
        _fai_pergamena(b4, self._ctrl_rc)
        _fai_placca(b4, self._tg_rc)
        self._bach_rc = b4

    def in_gioco(self):
        return self.state in ("descend", "lift", "transport", "lower", "ritorno")

    @property
    def is_scarico(self):
        return self.task["scarico"]

    @property
    def target_lv(self):
        return len(self.task["dst"])

    @property
    def l_pick(self):
        return GROUND - len(self.task["src"]) * CH - MAG_H - CABLE_Y0

    @property
    def l_land(self):
        return GROUND - (self.target_lv + 1) * CH - MAG_H - CABLE_Y0

    # ---------- sessione ----------
    def opz(self, i):
        if i < len(OPZIONI):
            return OPZIONI[i]
        cnt = [sum(1 for x in self.custom if x["peso"] == p) for p in (1, 2, 3)]
        nomi = (("leggero", "leggeri"), ("medio", "medi"), ("pesante", "pesanti"))
        parti = [f"{c} {nomi[k][0 if c == 1 else 1]}" for k, c in enumerate(cnt) if c]
        return ("Personalizzato", f"{len(self.custom)} container: " + ", ".join(parti), len(self.custom), None)

    def lista_carico(self, r):
        if self.opt == CUSTOM:
            return [{"c": CONTAINERS[x["ci"]] if x["ci"] >= 0 else r.choice(CONTAINERS), "peso": x["peso"]} for x in self.custom]
        _, _, n, pesi = OPZIONI[self.opt]
        return [{"c": r.choice(CONTAINERS), "peso": r.choice(pesi)} for _ in range(n)]

    def new_session(self):
        r = random.Random()
        lista = self.lista_carico(r)

        lista_sx, lista_dx = lista[0::2], lista[1::2]
        dx = CW + 24

        ship_out = [list(reversed(lista_sx[3 * j:3 * j + 3])) for j in range(math.ceil(len(lista_sx) / 3))]
        quay_out = [list(reversed(lista_dx[3 * j:3 * j + 3])) for j in range(math.ceil(len(lista_dx) / 3))]
        nc_sx, nc_dx = len(ship_out), len(quay_out)
        ship_in = [[] for _ in range(nc_dx)]
        quay_in = [[] for _ in range(nc_sx)]

        ship_in_x = [COL0_X - j * dx for j in range(nc_dx)]
        ship_out_x = [COL0_X - (nc_dx + j) * dx for j in range(nc_sx)]
        min_ship_x = COL0_X - max(0, nc_sx + nc_dx - 1) * dx
        span = (QUAY_X + 230) - min_ship_x
        quay_in_x = [x + span for x in ship_out_x]
        quay_out_x = [x + span for x in ship_in_x]

        self.ship_x0 = min_ship_x - 420
        self.xmin = min_ship_x - 250
        max_quay_x = max(quay_in_x + quay_out_x)
        self.xmax = max_quay_x + 500

        self.stacks = (list(zip(ship_out_x, ship_out)) + list(zip(ship_in_x, ship_in))
                       + list(zip(quay_in_x, quay_in)) + list(zip(quay_out_x, quay_out)))

        scarichi = [{"scarico": True, "src": ship_out[j], "src_x": ship_out_x[j], "dst": quay_in[j], "dst_x": quay_in_x[j]}
                    for j in range(nc_sx) for _ in ship_out[j]]
        carichi = [{"scarico": False, "src": quay_out[j], "src_x": quay_out_x[j], "dst": ship_in[j], "dst_x": ship_in_x[j]}
                   for j in range(nc_dx) for _ in quay_out[j]]
        self.tasks = []
        for i in range(max(len(scarichi), len(carichi))):
            if i < len(scarichi):
                self.tasks.append(scarichi[i])
            if i < len(carichi):
                self.tasks.append(carichi[i])

        self.n_tasks, self.idx = len(self.tasks), 0
        self.tonnellate, self.carry = 0, None
        self.setup_task(0)
        self.tx = self.pick_x

        base = max_quay_x + 450
        self.decor = [(base + k * 400 + r.randint(-60, 60), r.choice([1, 1, 2]), [r.choice(CONTAINERS) for _ in range(2)]) for k in range(5)]
        self.vx = self.sway = self.vL = self.pitch = 0.0
        self.L, self.attached = L_START, False
        self.cam_x = self.tx - W / 2
        self.wx, self.worker_walk = self.pick_x - 270, False
        self.intro_i, self.particles, self.shake = 0, [], 0.0
        self.fw_msg, self.fw_t, self.fw_vis, self.fw_on = "", 0.0, 0.0, False

    def setup_task(self, idx):
        self.task = self.tasks[idx]
        self.pick_x = self.task["src_x"]
        self.target_x = self.task["dst_x"]

    def set(self, st):
        self.state, self.state_t = st, 0.0
        if st == "recap":
            self.app.suoni.play("stelle")

    def go_menu(self):
        self.new_session()
        self.set("menu")

    def start_game(self):
        self.mod_menu = _is_modalita_menu(self.app)
        self.INTRO = self.INTRO_MENU if self.mod_menu else self.INTRO_ISOLA
        self.new_session()
        self.cam_x = COL0_X - 250
        self.app.gioca("sereno")
        self.set("intro")

    def next_container(self):
        self.idx += 1
        self.setup_task(self.idx)
        self.set("ritorno")

    def menu_box(self):
        return self._fr_m1

    def menu_rects(self):
        return [pygame.Rect(W // 2 - 170, 292 + i * 96, 340, 74) for i in range(2)]

    def opt_rects(self):
        return [pygame.Rect(W // 2 - 380, 120 + i * 58, 760, 52) for i in range(N_OPT)]

    def back_rect(self):
        return pygame.Rect(W // 2 + 30, 585, 260, 56) if self.opt == CUSTOM else pygame.Rect(W // 2 - 130, 585, 260, 56)

    def edit_rect(self):
        return pygame.Rect(W // 2 - 290, 585, 260, 56)

    def ed_rects(self):
        P = pygame.Rect(W // 2 - 460, 22, 920, 676)
        return {"panel": P, "minus": pygame.Rect(P.x + 330, 100, 52, 44), "plus": pygame.Rect(P.x + 470, 100, 52, 44),
                "fill": [pygame.Rect(P.x + 250 + i * 130, 160, 120, 44) for i in range(4)],
                "chips": [pygame.Rect(P.x + 40 + (i % 6) * 142, 224 + (i // 6) * 104, 130, 92) for i in range(len(self.custom))],
                "peso": [pygame.Rect(P.x + 110 + i * 120, 536, 112, 44) for i in range(3)],
                "cols": [pygame.Rect(P.x + 600 + i * 40, 543, 32, 32) for i in range(7)],
                "left": pygame.Rect(P.x + 214, 596, 130, 44), "right": pygame.Rect(P.x + 354, 596, 130, 44),
                "done": pygame.Rect(P.right - 300, 596, 260, 52)}

    def next_intro(self):
        self.intro_i += 1
        self.state_t = 0.0
        if self.intro_i >= len(self.INTRO):
            self.set("descend")

    def set_n(self, n):
        n = clamp(n, 1, MAX_N)
        while len(self.custom) < n:
            self.custom.append({"ci": -1, "peso": self.custom[-1]["peso"] if self.custom else 1})
        del self.custom[n:]
        self.sel = min(self.sel, n - 1)

    def close_editor(self):
        save_custom(self.app, self.custom)
        self.new_session()
        self.set("menu2")

    def edit_event(self, key, click, uni):
        cs = self.custom
        if key in (pygame.K_ESCAPE, pygame.K_RETURN):
            self.close_editor()
            return
        if key == pygame.K_LEFT:
            self.sel = max(0, self.sel - 1)
        elif key == pygame.K_RIGHT:
            self.sel = min(len(cs) - 1, self.sel + 1)
        elif key == pygame.K_UP:
            self.sel = max(0, self.sel - 6)
        elif key == pygame.K_DOWN:
            self.sel = min(len(cs) - 1, self.sel + 6)
        elif uni in ("1", "2", "3"):
            cs[self.sel]["peso"] = int(uni)
        elif uni in ("+", "="):
            self.set_n(len(cs) + 1)
        elif uni in ("-", "_"):
            self.set_n(len(cs) - 1)
        if not click:
            return
        R_ = self.ed_rects()
        if R_["minus"].collidepoint(click):
            self.set_n(len(cs) - 1)
        elif R_["plus"].collidepoint(click):
            self.set_n(len(cs) + 1)
        elif R_["done"].collidepoint(click):
            self.close_editor()
        for i, r in enumerate(R_["fill"]):
            if r.collidepoint(click):
                for x in cs:
                    x["peso"] = i + 1 if i < 3 else random.choice((1, 2, 3))
        for i, r in enumerate(R_["chips"]):
            if r.collidepoint(click):
                self.sel = i
        for i, r in enumerate(R_["peso"]):
            if r.collidepoint(click):
                cs[self.sel]["peso"] = i + 1
        for i, r in enumerate(R_["cols"]):
            if r.collidepoint(click):
                cs[self.sel]["ci"] = i if i < len(CONTAINERS) else -1
        for r, d in ((R_["left"], -1), (R_["right"], 1)):
            j = self.sel + d
            if r.collidepoint(click) and 0 <= j < len(cs):
                cs[self.sel], cs[j] = cs[j], cs[self.sel]
                self.sel = j

    # ---------- eventi ----------
    def tasto_click(self, e):
        return self.state in ("menu", "menu2", "menu3", "intro", "recap")

    def eventi(self, e):
        st = self.state
        key = e.key if e.type == pygame.KEYDOWN else None
        uni = e.unicode if e.type == pygame.KEYDOWN else ""
        click = e.pos if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1 else None
        go = key == pygame.K_RETURN
        if st == "menu":
            if e.type == pygame.MOUSEMOTION:
                for i, r in enumerate(self.menu_rects()):
                    if r.collidepoint(e.pos):
                        self.menu_sel = i
            act = self.menu_sel if go else None
            if key in (pygame.K_UP, pygame.K_DOWN):
                self.menu_sel = 1 - self.menu_sel
            elif key == pygame.K_ESCAPE:
                self.prossima = "hub"
            if click:
                for i, r in enumerate(self.menu_rects()):
                    if r.collidepoint(click):
                        act = i
            if act == 0:
                self.start_game()
            elif act == 1:
                self.set("menu2")
        elif st == "menu2":
            if key in (pygame.K_UP, pygame.K_DOWN):
                self.opt = (self.opt + (1 if key == pygame.K_DOWN else -1)) % N_OPT
                self.new_session()
            if click:
                for i, r in enumerate(self.opt_rects()):
                    if r.collidepoint(click):
                        if i == self.opt == CUSTOM:
                            self.set("menu3")
                            return
                        if i != self.opt:
                            self.opt = i
                            self.new_session()
                if self.opt == CUSTOM and self.edit_rect().collidepoint(click):
                    self.set("menu3")
                    return
            if key == pygame.K_RETURN and self.opt == CUSTOM:
                self.set("menu3")
            elif key in (pygame.K_RETURN, pygame.K_ESCAPE) or (click and self.back_rect().collidepoint(click)):
                self.set("menu")
        elif st == "menu3":
            self.edit_event(key, click, uni)
        else:
            if key == pygame.K_ESCAPE:
                self.go_menu()
            elif st == "intro" and (go or click or key == pygame.K_SPACE):
                self.next_intro()
            elif st == "recap" and go:
                self.start_game()
            elif st == "recap" and click:
                nuova, menu = self.recap_rects()
                if nuova.collidepoint(click):
                    self.start_game()
                elif menu.collidepoint(click):
                    self.go_menu()

    # ---------- logica ----------
    def move_horiz(self, p, dt, mult=1.0):
        v = velocita(p, V_ORIZ * mult)
        a = ACCEL_ORIZ * mult * dt
        self.vx += clamp(v - self.vx, -a, a)
        self.tx = clamp(self.tx + self.vx * dt, self.xmin, self.xmax)

    def burst(self, x, y, n, col, up=60):
        for _ in range(n):
            a, sp = random.uniform(math.pi, 2 * math.pi), random.uniform(30, 120)
            self.particles.append([x, y, math.cos(a) * sp, math.sin(a) * sp - up * .3, 0.0, random.uniform(.5, 1.0), random.uniform(4, 9), col])

    def aggiorna(self, dt):
        self.t += dt
        self.state_t += dt
        st = self.state

        p = SEGNO * self.app.inp.pitch
        self.pitch = p
        cam = self.app.cam if self.is_scarico else None

        if st in ("menu", "menu2", "menu3"):
            self.cam_x = COL0_X - 250
            self.L = L_START + 6 * math.sin(self.t * 1.2)
        else:
            self.cam_x += (self.tx - W / 2 - self.cam_x) * min(1, 4 * dt)

        if st == "intro":
            if self.state_t > (3.5 if self.mod_menu else 4.0):
                self.next_intro()
        elif st == "ritorno":
            d = self.pick_x - self.tx
            sp = clamp(math.copysign(max(abs(d) * 5.0, 40), d) if abs(d) > 2 else 0.0, -1100, 1100)
            self.tx += sp * dt
            self.vx = sp
            self.L += clamp(L_START - self.L, -400 * dt, 400 * dt)
            if abs(d) <= 2 and abs(self.L - L_START) < 1:
                self.tx, self.vx = self.pick_x, 0.0
                self.set("descend")
        elif st == "descend":
            self.vL = V_VERT * VSPACE * 10.0
            self.L = min(self.l_pick, self.L + self.vL * dt)
            if self.L >= self.l_pick:
                src = self.task["src"]
                self.burst(self.tx, GROUND - len(src) * CH, 10, (255, 230, 150))
                self.app.suoni.play("aggancio")
                self.carry, self.attached = src.pop(), True
                self.set("lift")
        elif st == "lift":
            self.vL = -V_VERT * VSPACE * 4.0
            self.L = max(L_SAFE, self.L + self.vL * dt)
            if self.L <= L_SAFE + 0.01:
                self.set("transport")
        elif st == "transport":
            prima = self.tx - self.target_x
            self.move_horiz(p, dt, mult=2.0)
            dx = self.tx - self.target_x
            if abs(dx) <= TOL or prima * dx <= 0:
                self.vx = 0.0
                self.set("lower")
        elif st == "lower":
            prog = min(1.0, self.state_t / 0.15)
            self.vL = (self.l_land - L_SAFE) / 0.15
            self.L = L_SAFE + (self.l_land - L_SAFE) * prog
            self.tx += (self.target_x - self.tx) * prog
            if prog >= 1.0:
                self.vL = 0.0
                peso_t = PESI[self.carry["peso"]][1]
                self.app.add("tonnellate", peso_t)
                self.tonnellate += peso_t
                y = GROUND - self.target_lv * CH
                self.task["dst"].append(self.carry)
                self.carry, self.attached = None, False
                self.burst(self.target_x - CW / 2, y, 8, (225, 215, 195))
                self.burst(self.target_x + CW / 2, y, 8, (225, 215, 195))
                self.shake = 7
                self.app.suoni.play("impatto")
                self.set("landed")
        elif st == "landed":
            self.vL = -V_VERT * 4.0
            self.L = max(L_SAFE, self.L + self.vL * dt)
            if self.state_t > 0.5:
                if self.idx + 1 < self.n_tasks:
                    self.next_container()
                else:
                    self.set("recap")

        if cam:
            cam.vai(CAM_PERC[self.carry["peso"]] if self.carry else 0.0)

        sw = self.show_marinaio()
        msg = self.worker_text() if sw else None
        if msg and msg != self.fw_msg:
            self.fw_msg, self.fw_t = msg, 0.0
        self.fw_t += dt
        self.fw_on = bool(msg)
        self.fw_vis = clamp(self.fw_vis + (4 * dt if sw else -4 * dt), 0.0, 1.0)
        self.sway += (clamp(-self.vx * 0.06, -10, 10) - self.sway) * min(1, 3 * dt)
        tw = self.pick_x - 270 if st in ("intro", "descend", "lift", "ritorno") else self.tx
        self.wx += clamp(tw - self.wx, -260 * dt, 260 * dt)
        self.worker_walk = abs(tw - self.wx) > 2
        for q in self.particles:
            q[0] += q[2] * dt; q[1] += q[3] * dt; q[3] += 90 * dt; q[4] += dt
        self.particles = [q for q in self.particles if q[4] < q[5]]
        mov = (st == "transport" and abs(self.vx) > 12) or (st in ("descend", "lift", "lower") and abs(self.vL) > 1)
        self.app.suoni.loop("motore", mov, 0.35)
        self.shake = max(0.0, self.shake - 20 * dt)

    def show_worker(self):
        return self.state in ("intro", "descend", "lift", "ritorno", "transport")

    def show_marinaio(self):
        if self.state == "intro":
            return True
        ogni = OGNI_QUANTI_MENU if self.mod_menu else OGNI_QUANTI
        return self.state == "transport" and self.idx > 0 and self.idx % ogni == 0

    def worker_text(self):
        st = self.state
        if st == "intro":
            return self.INTRO[min(self.intro_i, len(self.INTRO) - 1)]
        if self.mod_menu:
            if st == "transport":
                dx = self.tx - self.target_x
                if abs(dx) <= TOL:
                    return "Fermo qui."
                return "Sposta a destra." if dx < 0 else "Sposta a sinistra."
            return None
        if st == "ritorno":
            return "Prossimo container!"
        if st in ("descend", "lift"):
            return "Aggancio..."
        if st == "transport":
            dx = self.tx - self.target_x
            a = abs(dx)
            if a <= TOL:
                return "Centrato!"
            if dx * (self.target_x - self.pick_x) < 0:
                if a > 250:
                    return "Verso la banchina!" if self.is_scarico else "Verso la nave!"
                return "Ci siamo quasi..."
            return "Torna indietro."
        return None

    # ---------- disegno ----------
    def hills(self, s, par, amp, color, seed):
        pts = [(0, HORIZON + 4)]
        for x in range(0, W + 16, 16):
            wx = x + self.cam_x * par
            pts.append((x, HORIZON - amp * (1 + .55 * math.sin(wx * .004 + seed) + .3 * math.sin(wx * .011 + seed * 2) + .15 * math.sin(wx * .027))))
        pts.append((W, HORIZON + 4))
        pygame.draw.polygon(s, color, pts)

    def _fondale(self, s, cam, t):
        if self.fondale[0] == "panorama":
            _, pan, luc = self.fondale
            x = -int(clamp((pan.get_width() - W) / 2 + (cam - (COL0_X - 250)) * .06, 0, pan.get_width() - W))
            s.blit(pan, (x, 0))
            if luc:
                f = luc[int(t * FPS_FONDALE) % len(luc)]
                s.blit(f, (x, H - f.get_height()))
            return
        _, cielo, costa, mare, luc = self.fondale
        s.blit(cielo, (0, 0))
        cw = costa.get_width()
        off = -(cam * .2) % cw
        for x in (off - cw, off, off + cw):
            if x < W and x + cw > 0:
                s.blit(costa, (int(x), HORIZON - 4 - costa.get_height() + 4))
        mw = mare.get_width()
        off = -(cam * .4) % mw
        f = luc[int(t * FPS_FONDALE) % len(luc)] if luc else None
        for x in (off - mw, off, off + mw):
            if x < W and x + mw > 0:
                xi = int(x)
                s.blit(mare, (xi, HORIZON - 4))
                if f:
                    s.blit(f, (xi, HORIZON - 4))

    def _fondale_codice(self, s, cam, t):
        s.blit(self.bg, (0, 0))
        for i, (img, wx, y, par) in enumerate(self.clouds):
            s.blit(img, ((wx + t * 7 * (1 + i * .2) - cam * par) % (W + 600) - 300, y))
        self.hills(s, .12, 34, (172, 204, 200), 1.3)
        fw = self.far.get_width()
        off = -(cam * .2) % fw
        s.blit(self.far, (off - fw, HORIZON + 4 - self.far.get_height()))
        s.blit(self.far, (off, HORIZON + 4 - self.far.get_height()))
        self.hills(s, .25, 24, (139, 184, 180), 4.1)
        for i in range(7):
            y = HORIZON + 22 + i * 24
            pygame.draw.lines(s, mix((92, 170, 186), WHITE, .28), False, [(x, y + math.sin((x + cam * (.4 + i * .08)) * .02 + t * 1.2 + i) * (2 + i * .5)) for x in range(0, W + 20, 20)], 2)

    def draw_world(self, s):
        cam, t, vig = self.cam_x, self.t, self.app.vig
        if self.fondale:
            self._fondale(s, cam, t)
        else:
            self._fondale_codice(s, cam, t)
        for i in range(3):
            gx = (i * 420 + t * 28 - cam * .3) % (W + 200) - 100
            gy = 150 + i * 46 + math.sin(t * 1.3 + i) * 10
            w = math.sin(t * 7 + i * 2) * 6
            pygame.draw.lines(s, WHITE, False, [(gx - 12, gy - w), (gx, gy), (gx + 12, gy - w)], 3)
        qx, sx0 = QUAY_X - cam, self.ship_x0 - cam
        for i in range(4):
            y = FLOOR_Y + 24 + i * 28
            pygame.draw.lines(s, (92, 160, 178), False, [(x, y + math.sin((x + cam) * .02 + t * 1.5 + i) * 3) for x in range(0, W + 20, 20)], 2)
        prua_x = sx0 - 750
        pygame.draw.polygon(s, (45, 55, 65), [(sx0 + 250, FLOOR_Y), (prua_x, FLOOR_Y), (prua_x - 100, H - 40), (sx0 + 250, H - 40)])
        pygame.draw.line(s, WHITE, (prua_x, FLOOR_Y), (sx0 + 250, FLOOR_Y), 4)
        pygame.draw.line(s, (70, 84, 100), (prua_x - 18, FLOOR_Y + 16), (sx0 + 250, FLOOR_Y + 16), 3)
        for px in range(int(prua_x) + 60, int(sx0 + 230), 90):
            if -20 < px < W + 20:
                pygame.draw.circle(s, (200, 204, 214), (px, FLOOR_Y + 40), 10)
                pygame.draw.circle(s, (255, 226, 150), (px, FLOOR_Y + 40), 7)
        pygame.draw.polygon(s, (160, 50, 45), [(prua_x - 100, H - 40), (sx0 + 250, H - 40), (sx0 + 250, H), (prua_x - 130, H)])
        a_, b_ = max(0, sx0 + 50), min(W, qx)
        if b_ > a_:
            draw_floor(s, a_, b_, (128, 148, 168), (98, 116, 136), (88, 106, 126), cam, 140)
            pygame.draw.rect(s, (84, 102, 122), (a_, FLOOR_Y, b_ - a_, 8))
            pygame.draw.line(s, (235, 235, 235), (a_, FLOOR_Y - 34), (b_, FLOOR_Y - 34), 3)
            for wx in range(int(self.ship_x0) + 20, QUAY_X, 70):
                if a_ <= wx - cam <= b_:
                    pygame.draw.line(s, (235, 235, 235), (wx - cam, FLOOR_Y - 34), (wx - cam, FLOOR_Y), 3)
        a_ = max(0, qx)
        if a_ < W:
            draw_floor(s, a_, W, (200, 190, 170), (164, 154, 134), (150, 140, 120), cam, 160, mark=(226, 196, 92))
            pygame.draw.rect(s, (150, 140, 120), (a_, FLOOR_Y, W - a_, 8))
            pygame.draw.rect(s, (100, 90, 80), (qx - 7, FLOOR_Y, 14, H - FLOOR_Y))
            pygame.draw.rect(s, (130, 120, 104), (qx - 7, FLOOR_Y, 3, H - FLOOR_Y))
            ormeggio(s, qx, t)
        bx = self.ship_x0 + 80 - cam
        if -300 < bx < W:
            nave_sovrastruttura(s, bx, t)
        for k in range(max(0, int((cam - 300) // 900) - 1), int((cam - 300) // 900) + 3):
            cx = k * 900 + 300 - cam
            if -200 < cx < W + 200:
                for layer in (0, 1):
                    ox, oy = (16, -10) if layer == 0 else (0, 0)
                    col = (150, 164, 182) if layer == 0 else (124, 140, 160)
                    for dx in (-60, 44):
                        pygame.draw.rect(s, col, (cx + dx + ox, RAIL_Y + oy, 16, FLOOR_Y - RAIL_Y))
                        if layer:
                            pygame.draw.rect(s, (150, 166, 186), (cx + dx, RAIL_Y, 4, FLOOR_Y - RAIL_Y))
                            pygame.draw.rect(s, (96, 110, 130), (cx + dx + 12, RAIL_Y, 4, FLOOR_Y - RAIL_Y))
                    for y in range(RAIL_Y + 40, FLOOR_Y - 80, 120):
                        pygame.draw.line(s, col, (cx - 44 + ox, y + oy), (cx + 44 + ox, y + 120 + oy), 5)
                        pygame.draw.line(s, col, (cx + 44 + ox, y + oy), (cx - 44 + ox, y + 120 + oy), 5)
        pygame.draw.rect(s, (150, 170, 192), (0, RAIL_Y - 8, W, 8))
        pygame.draw.rect(s, (86, 104, 126), (0, RAIL_Y, W, 14))
        pygame.draw.rect(s, (130, 150, 172), (0, RAIL_Y, W, 3))
        pygame.draw.rect(s, (66, 82, 102), (0, RAIL_Y + 14, W, 3))
        for x, h, cols in self.decor:
            sx_ = x - cam
            if -CW < sx_ < W + CW:
                for i in range(h):
                    draw_container(s, (sx_ - 88, FLOOR_Y + 8 - (i + 1) * 64, 176, 64), mix(cols[i], (190, 200, 210), .22), shade=.15)

        st = self.state
        if st not in ("menu", "menu2", "menu3", "landed", "recap"):
            ok = abs(self.tx - self.target_x) <= TOL and st in ("transport", "lower")
            gx, gy = self.target_x - cam, GROUND - (self.target_lv + 1) * CH
            pulse = .5 + .5 * math.sin(t * 3)
            col = mix(WHITE, (120, 220, 140) if ok else MUSTARD, .5 + .5 * pulse)
            gdx, gdy = max(6, round(CW * .07)), max(4, round(CW * .05))
            gh = pygame.Surface((CW + gdx, CH + gdy), pygame.SRCALPHA)
            pygame.draw.rect(gh, (*col, 70), (0, gdy, CW, CH), border_radius=6)
            pygame.draw.polygon(gh, (*col, 45), [(0, gdy), (CW, gdy), (CW + gdx, 0), (gdx, 0)])
            pygame.draw.polygon(gh, (*col, 38), [(CW, gdy), (CW + gdx, 0), (CW + gdx, CH), (CW, CH + gdy)])
            s.blit(gh, (gx - CW / 2, gy - gdy))
            dashed_rect(s, pygame.Rect(gx - CW / 2, gy, CW, CH), col, 4)
            if self.target_lv == 0:
                pygame.draw.rect(s, mix(col, (200, 186, 160), .35), (gx - CW / 2, GROUND, CW, 10), border_radius=4)

        if st in ("lift", "transport"):
            self.draw_floor_arrows(s)

        for sx_world, colm in self.stacks:
            x_ = sx_world - cam
            if -CW < x_ < W + CW and colm:
                shadow(s, x_ + 6, GROUND + 5, CW * 1.12, 85)
                for i, c in enumerate(colm):
                    glow = (.5 + .5 * math.sin(t * 4)) if (colm is self.task["src"] and i == len(colm) - 1 and st in ("intro", "descend", "ritorno")) else 0
                    draw_container(s, (x_ - CW / 2, GROUND - (i + 1) * CH, CW, CH), c["c"], glow, .13 * (c["peso"] - 1), PESI[c["peso"]][1])

        tsx = self.tx - cam
        mx, top = tsx + self.sway, CABLE_Y0 + self.L
        if self.attached:
            cy_ = top + MAG_H + CH
            shadow(s, mx, GROUND + 4, CW * (.55 + .4 * (cy_ / GROUND)), 70 * (cy_ / GROUND))
        r = pygame.Rect(0, 0, 124, 44)
        r.midtop = (tsx, RAIL_Y + 8)
        for dxw in (-42, 42):
            pygame.draw.circle(s, (50, 58, 70), (tsx + dxw, RAIL_Y + 8), 9)
        pygame.draw.polygon(s, (94, 150, 164), [(r.x, r.y), (r.right, r.y), (r.right + 12, r.y - 8), (r.x + 12, r.y - 8)])
        pygame.draw.polygon(s, (36, 74, 86), [(r.right, r.y), (r.right + 12, r.y - 8), (r.right + 12, r.bottom - 8), (r.right, r.bottom)])
        pygame.draw.rect(s, (47, 93, 107), r, border_radius=9)
        pygame.draw.rect(s, (70, 124, 138), (r.x, r.y, r.w, 10), border_radius=7)
        pygame.draw.rect(s, (205, 232, 236), (tsx - 16, r.y + 14, 32, 18), border_radius=4)
        pygame.draw.circle(s, (255, 120, 90) if int(t * 2) % 2 else (120, 60, 50), (tsx + 48, r.y + 10), 5)
        for kx in (-26, 26):
            pygame.draw.line(s, (40, 46, 58), (tsx + kx, r.bottom - 6), (mx + kx * .8, top + 2), 3)
            pygame.draw.line(s, (120, 130, 150), (tsx + kx - 1, r.bottom - 6), (mx + kx * .8 - 1, top + 2), 1)
        if self.attached:
            c = self.carry
            draw_container(s, (mx - CW / 2, top + MAG_H, CW, CH), c["c"], 0, .13 * (c["peso"] - 1), PESI[c["peso"]][1])
        body = pygame.Rect(0, 0, 76, MAG_H)
        body.midtop = (mx, top)
        pygame.draw.polygon(s, (118, 132, 154), [(body.x, body.y), (body.right, body.y), (body.right + 8, body.y - 6), (body.x + 8, body.y - 6)])
        pygame.draw.polygon(s, (52, 60, 76), [(body.right, body.y), (body.right + 8, body.y - 6), (body.right + 8, body.bottom - 6), (body.right, body.bottom)])
        pygame.draw.rect(s, (74, 85, 104), body, border_radius=8)
        pygame.draw.rect(s, (110, 124, 146), (body.x + 5, body.y + 4, body.w - 10, 6), border_radius=3)
        pygame.draw.rect(s, (214, 84, 70), (body.x, body.bottom - 9, body.w, 9), border_radius=4)
        pygame.draw.circle(s, (120, 220, 140) if self.attached else MUSTARD, (body.right - 12, body.y + 14), 4)
        for q in self.particles:
            pygame.draw.circle(s, q[7], (q[0] - cam, q[1]), max(1, q[6] * (1 - q[4] / q[5])))
        pixella(s)
        s.blit(vig, (0, 0))

    def draw_floor_arrows(self, s):
        gx, tsx = self.target_x - self.cam_x, self.tx - self.cam_x
        y = min(GROUND + 34, H - 24)
        verso = 1 if gx >= tsx else -1
        passo, scorre = 84, (self.t * 40) % 84
        fine = abs(gx - tsx)
        d = CW / 2 + passo - scorre
        velo = pygame.Surface((W, 60), pygame.SRCALPHA)
        while d < fine:
            x = gx - verso * d
            a = int(255 * clamp(min(d - CW / 2, fine - d) / passo, 0, 1))
            punti = [(x - verso * 13, 9), (x + verso * 13, 30), (x - verso * 13, 51)]
            for col, sp in (((120, 85, 30), 16), ((255, 215, 60), 10)):
                pygame.draw.lines(velo, (*col, a), False, punti, sp)
                for q in punti:
                    pygame.draw.circle(velo, (*col, a), q, sp // 2)
            d += passo
        s.blit(velo, (0, y - 30))

    def draw_gauge(self, s):
        if self.state != "transport":
            return
        r = pygame.Rect(24, H - 88, 326, 68)
        _bacheca_marina(s, r, 238, 16)
        text(s, "Inclinazione", font(20, True), INK, (r.x + 20, r.y + 20), "midleft")
        text(s, f"{self.pitch:+.0f}°", font(20, True), INK, (r.right - 20, r.y + 20), "midright")
        bx0, bx1, by = r.x + 22, r.right - 22, r.y + 46
        pygame.draw.line(s, (200, 190, 170), (bx0, by), (bx1, by), 8)
        cx, half = (bx0 + bx1) / 2, (bx1 - bx0) / 2
        dz = half * ZONA_MORTA / PITCH_MAX
        pygame.draw.line(s, (150, 200, 160), (cx - dz, by), (cx + dz, by), 8)
        mxp = cx + clamp(self.pitch / PITCH_MAX, -1, 1) * half
        pygame.draw.circle(s, INK, (mxp, by), 10)
        pygame.draw.circle(s, MUSTARD if abs(self.pitch) >= ZONA_MORTA else (120, 200, 140), (mxp, by), 6)

    def draw_menu(self, s):
        s.blit(self._velo, (0, 0))
        s.blit(self._bach_m1, (0, 0))
        txt(s, "Scarico dei container", 46, (248, 238, 212), self._tg_m1.center, shadow=_BORDO)
        txt(s, "Segui le frecce", 24, (118, 78, 42), (W // 2, 238))
        for i, (r, lab) in enumerate(zip(self.menu_rects(), ("GIOCA", "MENÙ"))):
            sel = i == self.menu_sel
            rr = r.inflate(18, 8) if sel else r
            _bottone_porto(s, rr, lab, 34, sel=sel)
        info_r = pygame.Rect(306, 488, 668, 44)
        pygame.draw.rect(s, _CARTA_CHIARA, info_r, border_radius=10)
        pygame.draw.rect(s, (166, 138, 98), info_r, 2, border_radius=10)
        f_info = font(21, True)
        msg = f"Sessione: {self.opz(self.opt)[0]}   ·   {self.opz(self.opt)[1]}"
        text(s, fit(msg, f_info, info_r.w - 28), f_info, _BORDO, info_r.center)
        etichetta(s, "ESC  torna al porto", (W // 2, 656))
        stato_sensore(s, self.app, H - 24)

    def draw_menu2(self, s):
        mp = self.app.mpos
        s.blit(self._velo, (0, 0))
        s.blit(self._bach_m2, (0, 0))
        txt(s, "Menù", 38, (248, 238, 212), self._tg_m2.center, shadow=_BORDO)
        for i, r in enumerate(self.opt_rects()):
            o = self.opz(i)
            sel = i == self.opt
            hov = r.collidepoint(mp)
            fill = (232, 180, 76) if sel else (_CARTA_CHIARA if hov else (244, 234, 212))
            brd = _BORDO if (sel or hov) else (166, 138, 98)
            pygame.draw.rect(s, fill, r, border_radius=12)
            if sel:
                pygame.draw.rect(s, _OTTONE_LUCE, r.inflate(-6, -6), 2, border_radius=9)
            pygame.draw.rect(s, brd, r, 3 if sel else 2, border_radius=12)
            text(s, o[0], font(26, True), _BORDO, (r.x + 24, r.centery), "midleft")
            text(s, o[1], font(20, True), _SCURO, (r.right - 24, r.centery), "midright")
        if self.opt == CUSTOM:
            text(s, "Clicca di nuovo la riga o premi INVIO per modificare il carico", font(19, True), (118, 78, 42), (W // 2, 552))
            r = self.edit_rect()
            _bottone_porto(s, r, "Modifica", 28, sel=True)
        r = self.back_rect()
        _bottone_porto(s, r, "Indietro", 28, sel=r.collidepoint(mp))

    def draw_menu3(self, s):
        mp = self.app.mpos
        R_ = self.ed_rects()
        P = R_["panel"]
        cs = self.custom
        n = len(cs)
        s.blit(self._velo, (0, 0))
        s.blit(self._bach_m3, (0, 0))
        txt(s, "Carico personalizzato", 34, (248, 238, 212), self._tg_m3.center, shadow=_BORDO)
        text(s, "Numero di container", font(24, True), _BORDO, (P.x + 40, R_["minus"].centery), "midleft")
        _bottone_porto(s, R_["minus"], "-", 30, sel=R_["minus"].collidepoint(mp), enabled=n > 1)
        text(s, str(n), font(38, True), _BORDO, ((R_["minus"].right + R_["plus"].left) / 2, R_["minus"].centery))
        _bottone_porto(s, R_["plus"], "+", 30, sel=R_["plus"].collidepoint(mp), enabled=n < MAX_N)
        text(s, f"max {MAX_N}", font(19, True), (118, 78, 42), (R_["plus"].right + 16, R_["plus"].centery), "midleft")
        text(s, "Riempi tutti con:", font(22, True), _BORDO, (P.x + 40, R_["fill"][0].centery), "midleft")
        for r_, lab in zip(R_["fill"], ("Leggeri", "Medi", "Pesanti", "Misti")):
            _bottone_porto(s, r_, lab, 22, sel=r_.collidepoint(mp))
        for i, (r_, c) in enumerate(zip(R_["chips"], cs)):
            sel = i == self.sel
            fill = (232, 180, 76) if sel else _CARTA_CHIARA
            pygame.draw.rect(s, fill, r_, border_radius=12)
            if sel:
                pygame.draw.rect(s, _OTTONE_LUCE, r_.inflate(-6, -6), 2, border_radius=9)
            pygame.draw.rect(s, _BORDO if sel else (166, 138, 98), r_, 3 if sel else 2, border_radius=12)
            text(s, str(i + 1), font(19, True), _BORDO, (r_.x + 12, r_.y + 14), "midleft")
            col = CONTAINERS[c["ci"]] if c["ci"] >= 0 else (166, 166, 170)
            draw_container(s, (r_.x + 22, r_.y + 34, 86, 30), col, 0, .13 * (c["peso"] - 1))
            if c["ci"] < 0:
                text(s, "?", font(24, True), WHITE, (r_.x + 65, r_.y + 51))
            text(s, f"{PESI[c['peso']][0]} {PESI[c['peso']][1]} t", font(17, True), _SCURO, (r_.centerx, r_.bottom - 13))
        c = cs[self.sel]
        text(s, "Peso:", font(22, True), _BORDO, (P.x + 40, R_["peso"][0].centery), "midleft")
        for i, r_ in enumerate(R_["peso"]):
            _bottone_porto(s, r_, PESI[i + 1][0].capitalize(), 20, sel=c["peso"] == i + 1)
        text(s, "Colore:", font(22, True), _BORDO, (R_["cols"][0].x - 14, R_["cols"][0].centery), "midright")
        for i, r_ in enumerate(R_["cols"]):
            on = c["ci"] == (i if i < len(CONTAINERS) else -1)
            pygame.draw.rect(s, CONTAINERS[i] if i < len(CONTAINERS) else (166, 166, 170), r_, border_radius=8)
            pygame.draw.rect(s, _BORDO if on else (166, 138, 98), r_.inflate(8, 8) if on else r_, 4 if on else 2, border_radius=10)
            if i == len(CONTAINERS):
                text(s, "?", font(22, True), WHITE, r_.center)
        text(s, f"Ordine (n. {self.sel + 1}):", font(22, True), _BORDO, (R_["left"].x - 14, R_["left"].centery), "midright")
        _bottone_porto(s, R_["left"], "< Prima", 20, sel=R_["left"].collidepoint(mp), enabled=self.sel > 0)
        _bottone_porto(s, R_["right"], "Dopo >", 20, sel=R_["right"].collidepoint(mp), enabled=self.sel < n - 1)
        _bottone_porto(s, R_["done"], "Fine", 28, sel=True)
        text(s, "Divisi tra nave e banchina.  Frecce: seleziona   1/2/3: peso   +/-: quantità   INVIO: fine", font(18, True), (118, 78, 42), (P.centerx, P.bottom - 24))

    def recap_rects(self):
        r = pygame.Rect(W // 2 - 360, H // 2 - 210, 720, 420)
        return pygame.Rect(r.centerx - 310, r.bottom - 92, 300, 58), pygame.Rect(r.centerx + 10, r.bottom - 92, 300, 58)

    def draw_recap(self, s):
        t = self.state_t
        dim = pygame.Surface((W, H), pygame.SRCALPHA)
        dim.fill((14, 18, 30, int(145 * clamp(t / 0.4, 0, 1))))
        s.blit(dim, (0, 0))
        s.blit(self._bach_rc, (0, 0))

        r = pygame.Rect(W // 2 - 360, H // 2 - 210, 720, 420)
        txt(s, "Sessione completata!", 38, (248, 238, 212), self._tg_rc.center, shadow=_BORDO)
        text(s, f"{self.n_tasks} container spostat{'o' if self.n_tasks == 1 else 'i'}", font(24, True), (118, 78, 42), (r.centerx, r.y + 92))

        pygame.draw.line(s, _OTTONE, (r.x + 54, r.y + 126), (r.right - 54, r.y + 126), 2)
        box = pygame.Rect(r.x + 54, r.y + 160, r.w - 108, 96)
        pygame.draw.rect(s, _CARTA_CHIARA, box, border_radius=12)
        pygame.draw.rect(s, (166, 138, 98), box, 2, border_radius=12)
        text(s, "Tonnellate scaricate", font(28, True), _BORDO, (box.x + 28, box.centery), "midleft")
        text(s, f"{self.tonnellate} t", font(42, True), (184, 72, 48), (box.right - 28, box.centery), "midright")

        mp = self.app.mpos
        for i, (rr, lab) in enumerate(zip(self.recap_rects(), ("Nuova sessione [INVIO]", "Menù [ESC]"))):
            _bottone_porto(s, rr, lab, 22, sel=(i == 0) or rr.collidepoint(mp))

    def draw_fg(self, c):
        st = self.state
        if self.fw_vis <= 0 or st in ("recap", "menu", "menu2", "menu3"):
            return
        e = smooth(self.fw_vis)
        msg = self.fw_msg
        talk = (not self.mod_menu) and self.fw_on and self.fw_t < len(msg) / 38.0 + 0.5
        tip = _disegna_marinaio(c, self.marinaio_fermo, self.marinaio_parla, FG_X, self.t, talk=talk, slide=(1 - e) * 350)
        if self.fw_on and e > .95:
            rev = int(1e9) if self.mod_menu else int(self.fw_t * 38)
            bubble(c, msg, (tip[0] - 40, tip[1] + 8), font(30 if self.mod_menu else 28), 420, rev)

    def disegna(self, screen):
        c, st = self.canvas, self.state
        self.draw_world(c)
        if st == "menu":
            self.draw_menu(c)
        elif st == "menu2":
            self.draw_menu2(c)
        elif st == "menu3":
            self.draw_menu3(c)
        else:
            if self.show_worker():
                face = 1
                if st == "transport":
                    face = 1 if self.target_x >= self.tx else -1
                elif st == "ritorno" and self.worker_walk:
                    face = 1 if self.pick_x - 270 > self.wx else -1
                draw_body(c, self.app.look, self.wx - self.cam_x, 668, face, self.t, 3, self.worker_walk)
            self.draw_fg(c)
            self.draw_gauge(c)
            if st in ("descend", "lift", "transport", "lower", "ritorno", "landed"):
                avviso_sensore(c, self.app)
            if st == "intro":
                etichetta(c, "SPAZIO, INVIO o clic per continuare", (W // 2, H - 24), 19)
            if st == "recap":
                self.draw_recap(c)
        ox, oy = (random.uniform(-1, 1) * self.shake, random.uniform(-1, 1) * self.shake) if self.shake else (0, 0)
        screen.blit(c, (ox, oy))
