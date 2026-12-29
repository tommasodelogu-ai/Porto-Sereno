"""Schermata di conferma dopo aver creato il profilo (Saved)."""
import math
import os
import pygame
import random
from gioco.nucleo.config import ASSETS_DIR, ERR, H, W
from gioco.nucleo.utils import clamp, mix, smooth
from gioco.nucleo.ui import txt
from gioco.nucleo.scene_base import Scena


class Saved(Scena):
    """Schermata di caricamento con intro.jpeg nitida (zero distorsioni), pioggia spessa ed effetti particellari."""
    DURATA = 8.5
    FADE_IN = 0.45
    FADE_OUT = 0.65

    def __init__(self, app, ok=True):
        super().__init__(app)
        self.ok = ok
        self.t = 0.0
        self.uscita = None

        self._bg = self._carica_sfondo(W, H)

        self._ombra_giu = pygame.Surface((W, 136), pygame.SRCALPHA)
        for y in range(136):
            al = int(215 * (y / 135) ** 1.6)
            pygame.draw.line(self._ombra_giu, (6, 10, 18, al), (0, y), (W, y))

        self._fx_surf = pygame.Surface((W, H), pygame.SRCALPHA)
        self._lampo_surf = pygame.Surface((W, H), pygame.SRCALPHA)
        self._velo = pygame.Surface((W, H))
        self._velo.fill((8, 12, 20))

        self._bw, self._bh = 560, 6
        self._track = pygame.Surface((self._bw, self._bh), pygame.SRCALPHA)
        pygame.draw.rect(self._track, (230, 238, 248, 52), (0, 0, self._bw, self._bh), border_radius=3)

        rng = random.Random(42)
        # Pioggia su 3 piani: fondo medio, piano intermedio e gocce spesse in primo piano
        # [x, y, lunghezza, velocita, alpha, spessore]
        self._gocce = [
            [rng.uniform(0, W + 340), rng.uniform(0, H), rng.randint(18, 28), rng.uniform(720, 920), rng.randint(68, 105), 2]
            for _ in range(70)
        ] + [
            [rng.uniform(0, W + 340), rng.uniform(0, H), rng.randint(30, 44), rng.uniform(1020, 1280), rng.randint(115, 165), 3]
            for _ in range(55)
        ] + [
            [rng.uniform(0, W + 340), rng.uniform(0, H), rng.randint(44, 62), rng.uniform(1320, 1600), rng.randint(160, 215), 4]
            for _ in range(28)
        ]

        # Particelle di schiuma e spruzzi trasportati dal vento
        # [x, y, vx, vy, raggio, alpha, fase]
        self._particelle = [
            [rng.uniform(0, W), rng.uniform(H * 0.45, H * 0.96), -rng.uniform(160, 340),
             rng.uniform(-48, 18), rng.randint(2, 5), rng.randint(90, 185), rng.uniform(0, 6.28)]
            for _ in range(65)
        ]

        # Schizzi d'impatto delle gocce nella parte bassa (vita breve, esplodono in 3 micro-gocce)
        # [x, y, eta, durata, scala]
        self._schizzi = [
            [rng.uniform(20, W - 20), rng.uniform(H * 0.64, H * 0.96), rng.uniform(0, 0.45), rng.uniform(0.28, 0.48), rng.uniform(0.8, 1.5)]
            for _ in range(26)
        ]

    def _carica_sfondo(self, tw, th):
        percorso = os.path.join(ASSETS_DIR, "img", "giochi", "intro.jpeg")
        try:
            img = pygame.image.load(percorso).convert()
            iw, ih = img.get_size()
            scala = max(tw / iw, th / ih)
            nw, nh = int(round(iw * scala)), int(round(ih * scala))
            img = pygame.transform.scale(img, (nw, nh))
            r = pygame.Rect((nw - tw) // 2, (nh - th) // 2, tw, th)
            return img.subsurface(r).copy()
        except Exception as ex:
            print("Saved: impossibile caricare intro.jpeg:", ex)
            s = pygame.Surface((tw, th))
            for y in range(th):
                pygame.draw.line(s, mix((12, 20, 36), (26, 46, 72), y / max(1, th - 1)), (0, y), (tw, y))
            return s

    def _intensita_lampo(self):
        c = self.t % 3.8
        if 1.35 <= c <= 1.50:
            return 0.75 * math.sin((c - 1.35) / 0.15 * math.pi)
        if 1.56 <= c <= 1.78:
            return 0.40 * math.sin((c - 1.56) / 0.22 * math.pi)
        return 0.0

    def _progresso(self):
        u = clamp(self.t / max(0.1, self.DURATA - self.FADE_OUT), 0.0, 1.0)
        ondina = 0.02 * math.sin(u * math.pi * 4.0) * (1.0 - u)
        return clamp(u + ondina, 0.0, 1.0)

    def tasto_click(self, e):
        return False

    def eventi(self, e):
        if self.t < 0.5 or self.uscita is not None:
            return
        if (e.type == pygame.MOUSEBUTTONDOWN and e.button == 1) or (
            e.type == pygame.KEYDOWN and e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_ESCAPE)
        ):
            self.uscita = 0.0

    def aggiorna(self, dt):
        self.t += dt
        for g in self._gocce:
            g[0] -= g[3] * 0.34 * dt
            g[1] += g[3] * dt
            if g[1] > H + 60 or g[0] < -60:
                g[0] = (g[0] + W + 380) % (W + 380)
                g[1] = -g[2] - random.uniform(0, 50)

        for pt in self._particelle:
            pt[0] += pt[2] * dt
            pt[1] += (pt[3] + math.sin(self.t * 4.2 + pt[6]) * 38) * dt
            if pt[0] < -16 or pt[1] < H * 0.35 or pt[1] > H + 16:
                pt[0] = W + random.uniform(0, 90)
                pt[1] = random.uniform(H * 0.48, H * 0.96)

        for sc in self._schizzi:
            sc[2] += dt
            if sc[2] >= sc[3]:
                sc[0] = random.uniform(20, W - 20)
                sc[1] = random.uniform(H * 0.64, H * 0.96)
                sc[2] = 0.0
                sc[3] = random.uniform(0.28, 0.48)
                sc[4] = random.uniform(0.8, 1.5)

        if self.uscita is None and self.t >= self.DURATA - self.FADE_OUT:
            self.uscita = 0.0
        if self.uscita is not None:
            self.uscita += dt
            if self.uscita >= self.FADE_OUT:
                self.prossima = "hub"

    def disegna(self, s):
        t = self.t
        lampo = self._intensita_lampo()

        # 1. Sfondo intro.jpeg pulito e nitido (zero distorsioni)
        s.blit(self._bg, (0, 0))

        # 2. Pioggia spessa + particelle di schiuma/spruzzi + schizzi d'impatto
        fx = self._fx_surf
        fx.fill((0, 0, 0, 0))

        for x, y, lun, _, al, spess in self._gocce:
            al_eff = min(235, int(al + lampo * 55))
            x1, y1 = int(x), int(y)
            x2, y2 = int(x - lun * 0.34), int(y + lun)
            pygame.draw.line(fx, (210, 230, 252, al_eff), (x1, y1), (x2, y2), spess)
            if spess >= 3:
                pygame.draw.circle(fx, (235, 245, 255, min(245, al_eff + 25)), (x2, y2), spess // 2)

        for x, y, vx, _, r, al, _ in self._particelle:
            al_eff = min(230, int(al + lampo * 45))
            ix, iy = int(x), int(y)
            pygame.draw.circle(fx, (226, 240, 255, al_eff), (ix, iy), r)
            pygame.draw.line(fx, (210, 230, 252, al_eff // 2), (ix, iy), (int(x - vx * 0.025), iy), max(1, r - 1))

        for x, y, eta, dur, sc in self._schizzi:
            u = clamp(eta / max(0.01, dur), 0.0, 1.0)
            al = int(190 * (1.0 - u))
            if al > 4:
                raggio = (4 + 14 * u) * sc
                salto = math.sin(u * math.pi) * 14 * sc
                for dx_dir in (-1.0, 0.0, 1.0):
                    px = int(x + dx_dir * raggio)
                    py = int(y - salto * (1.0 if dx_dir == 0.0 else 0.72))
                    pygame.draw.circle(fx, (234, 244, 255, al), (px, py), max(1, int(2.5 * (1.0 - u * 0.5))))

        s.blit(fx, (0, 0))

        # 3. Lampo atmosferico discreto
        if lampo > 0.03:
            self._lampo_surf.fill((184, 218, 255, int(42 * lampo)))
            s.blit(self._lampo_surf, (0, 0))

        # 4. Barra di caricamento minimale in basso
        s.blit(self._ombra_giu, (0, H - 136))

        prog = 1.0 if self.uscita is not None else self._progresso()
        bw, bh = self._bw, self._bh
        bar = pygame.Rect((W - bw) // 2, H - 52, bw, bh)
        s.blit(self._track, bar.topleft)

        fw = int(bw * prog)
        if fw > 0:
            col_bar = (242, 206, 118) if self.ok else ERR
            pygame.draw.rect(s, col_bar, (bar.x, bar.y, min(bw, max(bh, fw)), bh), border_radius=3)
            pygame.draw.circle(s, (255, 248, 224) if self.ok else (255, 190, 180), (bar.x + fw, bar.centery), 3)

        if self.ok:
            if prog >= 0.99:
                label = "Profilo salvato!  100%"
            else:
                punti = "." * (int(t * 2.2) % 4)
                label = f"Navigazione verso Porto Sereno{punti}  {int(prog * 100)}%"
            txt(s, label, 19, (242, 238, 226), (W // 2, bar.y - 18), bold=False, shadow=(6, 10, 18))
        else:
            txt(s, "Non riesco a salvare utenti.json (valido solo per questa sessione)", 18, (255, 168, 156),
                (W // 2, bar.y - 18), bold=False, shadow=(6, 10, 18))

        txt(s, "Premi un tasto o clicca per continuare", 14, (200, 212, 226), (W // 2, H - 22), bold=False, alpha=140)

        # 5. Dissolvenza morbida in entrata e in uscita
        a_in = 1.0 - smooth(t / self.FADE_IN)
        a_out = smooth(self.uscita / self.FADE_OUT) if self.uscita is not None else 0.0
        al_v = max(a_in, a_out)
        if al_v > 0.01:
            self._velo.set_alpha(int(255 * al_v))
            s.blit(self._velo, (0, 0))
