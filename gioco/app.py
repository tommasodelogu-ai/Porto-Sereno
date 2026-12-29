"""Classe App e registro delle scene."""
import os
import pygame
import sys
from gioco.nucleo.config import CREAM, ERR, FPS, H, INK, RAD, SEGNO, SMORZ, TOLL, W
from gioco.nucleo.utils import clamp, smooth
from gioco.nucleo.dati import carica_cal, default_profile, livello, load_users, look_of, save_users
from gioco.nucleo.ui import fit, font, panel, text
from gioco.grafica.grafica import make_cornice, make_vignette
from gioco.grafica.mondi import Mondo, Porto
from gioco.hardware.ingressi import Camera, Ingressi, math
from gioco.audio.suoni import Suoni
from gioco.schermate.menu.benvenuto import Welcome
from gioco.schermate.menu.login import Login
from gioco.schermate.menu.nuovo_nome import NuovoNome
from gioco.schermate.menu.avatar import Avatar
from gioco.schermate.menu.salvato import Saved
from gioco.schermate.menu.nuovo_grado import Grado
from gioco.schermate.menu.profilo import Profilo
from gioco.schermate.menu.calibrazione import MenuGioco, Calibrazione
from gioco.schermate.giochi.faro_nave import Briefing, Controllo
from gioco.schermate.giochi.pulizia_vetro import Relax
from gioco.schermate.giochi.gru_container import Sereno
from gioco.medico.area_medico import Medico
from gioco.medico.registro import Registro, CATEG
from gioco.schermate.isola_base import Hub
from gioco.audio.musica import Musica
from gioco.schermate.intro import Intro


# ====================== APPLICAZIONE ======================
TASTI_CLICK = (pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT, pygame.K_RETURN, pygame.K_SPACE)


class App:
    def __init__(self, tastiera):
        pygame.mixer.pre_init(44100, -16, 2, 2048)
        pygame.init()
        self.suoni = Suoni()
        self.musica = Musica(self.suoni)
        intero = any(x in sys.argv for x in ("--schermo-intero", "--fullscreen"))
        # schermo intero: il gioco resta 1280x720 e pygame lo scala allo schermo (anche i clic del mouse).
        # Scalatura LINEARE (non "a blocchi"): sui televisori grandi l'immagine resta liscia, senza pixel quadrati.
        os.environ["SDL_RENDER_SCALE_QUALITY"] = "linear"
        self.screen = pygame.display.set_mode((W, H), (pygame.FULLSCREEN | pygame.SCALED) if intero else 0)
        pygame.display.set_caption("Porto Sereno")
        self.clock, self.inp = pygame.time.Clock(), Ingressi(tastiera)
        self.porto, self.mondo, self.vig, self.cornice = Porto(), Mondo(), make_vignette(), make_cornice()
        self.users, self.user, self.af, self.ultimo = load_users(), None, None, None
        self.t, self.mpos, self.toast = 0.0, (0, 0), None
        self.cam = Camera()
        self.registro = Registro(self)
        self.vai("intro" if "--senza-intro" not in sys.argv else "welcome")

    @property
    def user(self):
        return self._user

    @user.setter
    def user(self, u):
        """Ogni volta che cambia l'utente si caricano le SUE calibrazioni (nessun utente = valori di prova)."""
        self._user = u
        self.cal, self.cal_ok = {}, {}
        for g in ("controllo", "relax"):
            self.cal[g], self.cal_ok[g] = carica_cal(g, u)

    def salva_cal(self, g, c):
        if self.user is not None:
            self.user.setdefault("cal", {})[g] = c
            self.salva()

    @property
    def look(self):
        return look_of(self.user if self.user else default_profile())

    # --- profilo / progressi ---
    def salva(self):
        if self.user in self.users:
            save_users(self.users)

    def add(self, k, n):
        if self.user is None:
            return
        self.user["prog"][k] = self.user["prog"].get(k, 0) + n
        self.salva()

    def gioca(self, g):
        if self.user is None:
            return
        self.user["plays"][g] = self.user["plays"].get(g, 0) + 1
        self.salva()

    def say(self, msg, err=False, secs=3.0, segue=False):
        """Avviso breve in sovrimpressione. segue=True: l'avviso e' fatto per la schermata in cui si sta andando
        (es. "Ciao, Nome!" prima della mappa); tutti gli altri spariscono al cambio di schermata."""
        self.toast = [msg, err, secs, self.t, segue]

    def esci(self):
        self.registro.chiudi()
        self.cam.chiudi()
        pygame.quit()
        sys.exit()

    # --- angolo / fascio ---
    def angolo(self):
        return SEGNO * self.inp.pitch

    def aggiorna_angolo(self, dt):
        a = clamp(self.angolo(), -90, 90)
        self.af = a if self.af is None else self.af + (a - self.af) * min(1.0, SMORZ * dt)

    def u_fascio(self, g):
        c = self.cal[g]
        return clamp(((self.af or 0.0) - c["amin"]) / (c["amax"] - c["amin"]), 0.0, 1.0)

    def tol_u(self):
        c = self.cal["controllo"]
        return clamp(TOLL / (c["amax"] - c["amin"]), 0.03, 0.25)

    def r_luce(self):
        c = self.cal["controllo"]
        return RAD * math.radians(self.tol_u() * (c["amax"] - c["amin"]))

    def disegna_mondo(self, s, th_nave=None, d=1, lit=0.0, nave=None, luce=True, arco=True):
        c, m = self.cal["controllo"], self.mondo
        if nave is None and th_nave is not None:
            nave = m.nave_xy(th_nave, d)
        th_l = c["amin"] + self.u_fascio("controllo") * (c["amax"] - c["amin"]) if luce else None
        m.disegna(s, (c["amin"], c["amax"]) if arco else None, nave, lit, th_l, self.r_luce())

    def finitura(self, s):
        s.blit(self.vig, (0, 0))
        self.porto.velo(s)

    def sfondo_gioco(self, s, g, calib=False):
        if g == "controllo":
            c = self.cal[g]
            self.disegna_mondo(s, th_nave=(c["amin"] + c["amax"]) / 2, luce=not calib, arco=not calib)
            s.blit(self.vig, (0, 0))
        else:
            self.porto.disegna(s)
            self.finitura(s)

    # --- scene ---
    def vai(self, nome, *args):
        self.registro.chiudi()                                  # salva la sessione di gioco appena finita (se c'era)
        if nome == "hub" and self.user is None:                 # la mappa ha sempre bisogno di un utente
            nome, args = "welcome", ()
        if self.toast and not (self.toast[4] and self.t - self.toast[3] < 0.1):   # resta solo un avviso nato per la
            self.toast = None                                                       # scena nuova ("Ciao, Nome!")
        self.cam.vai(0.0)                                       # cambiando scena la camera non resta gonfia
        self.suoni.ferma_loop()                                 # le scene riaccendono i loro suoni continui
        if nome == "hub" and self.user is not None:             # rientrando in home dopo un nuovo grado: prima la festa
            lv = livello(self.user)[0]
            if lv > self.user.get("celebrato", lv):
                nome, args = "grado", (lv,)
        if nome == "saved":
            self.suoni.play("ok")
        sc = {"welcome": Welcome, "login": Login, "nome": NuovoNome, "avatar": Avatar, "saved": Saved, "grado": Grado, "hub": Hub, "profilo": Profilo,
              "sereno": Sereno, "menu": MenuGioco, "calibra": Calibrazione, "briefing": Briefing, "controllo": Controllo, "relax": Relax, "medico": Medico, "intro": Intro}
        self.scena = sc[nome](self, *args)
        self._ingresso = 0.0 if getattr(self, "_iride", False) else None   # dopo l'iride dell'hub: la scena appare in dissolvenza
        self._iride = False
        if nome in CATEG:
            self.registro.apri(nome, self.scena)

    def run(self):
        while True:
            dt = min(self.clock.tick(FPS) / 1000, 0.05)
            self.t += dt
            self.mpos = pygame.mouse.get_pos()
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    self.esci()
                if e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                    self.suoni.play("click")
                elif e.type == pygame.KEYDOWN and e.key == pygame.K_F2:
                    self.say("Suoni spenti" if self.suoni.muta() else "Suoni accesi")
                elif e.type == pygame.KEYDOWN and e.key in TASTI_CLICK and self.scena.tasto_click(e):
                    self.suoni.play("click")                        # stesso suono del mouse per frecce, invio e spazio
                self.scena.eventi(e)
            self.passo(dt)
            pygame.display.flip()

    def passo(self, dt):
        self.inp.update(dt)
        self.aggiorna_angolo(dt)
        self.mondo.aggiorna(dt)
        self.porto.aggiorna(dt)
        self.scena.aggiorna(dt)
        self.musica.aggiorna(dt, self.scena)
        self.registro.aggiorna(dt, self.af)
        self.cam.update(dt)
        self.scena.disegna(self.screen)
        if getattr(self, "_ingresso", None) is not None:   # solo grafica: velo scuro che si apre in 0,35 s
            self._ingresso += dt
            if self._ingresso >= 0.35:
                self._ingresso = None
            else:
                if not hasattr(self, "_velo_ingresso"):
                    self._velo_ingresso = pygame.Surface((W, H))
                    self._velo_ingresso.fill((14, 18, 30))
                self._velo_ingresso.set_alpha(int(255 * (1 - smooth(self._ingresso / 0.35))))
                self.screen.blit(self._velo_ingresso, (0, 0))
        if self.toast:
            msg, err, left = self.toast[:3]
            self.toast[2] -= dt
            if left <= 0:
                self.toast = None
            else:
                f = font(24, True)
                msg = fit(msg, f, W - 140)
                r = pygame.Rect(0, 0, f.size(msg)[0] + 56, 52)
                # in alto al centro (copre al massimo un titolo per 3 s, mai un pulsante); la mappa lo vuole sotto il titolo
                r.midtop = (W // 2, getattr(self.scena, "zona_avviso", None) or 10)
                al = int(255 * clamp(left / 0.5, 0, 1))
                panel(self.screen, r, CREAM, int(240 * al / 255), 16, ERR if err else INK)
                text(self.screen, msg, f, ERR if err else INK, r.center, alpha=al)
        p = self.scena.prossima
        if p:
            p = (p,) if isinstance(p, str) else p
            if p[0] == "hub" and self.user is None:
                p = ("welcome",)
            self.vai(*p)
