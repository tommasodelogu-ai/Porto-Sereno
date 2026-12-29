"""Porto diurno/notturno e mare di notte."""
import math
import os
import pygame
import random
from gioco.nucleo.config import (
    ASSETS_DIR, CONTAINERS, CREAM, DURATA_GIORNO, FASE_INIZIO, H, HOR, PIV, RAD, W, WHITE,
)
from gioco.nucleo.utils import clamp, mix, smooth
from gioco.grafica.grafica import make_cloud, make_far_port, pixella


# ====================== PORTO DIURNO/NOTTURNO (sfondo hub + relax) ======================
CHIAVI = [
    (0.00, (92, 102, 152), (248, 168, 126), 0.30, 0.90),
    (0.12, (118, 164, 210), (242, 214, 178), 0.00, 0.10),
    (0.30, (110, 170, 218), (212, 232, 240), 0.00, 0.00),
    (0.45, (120, 166, 208), (242, 222, 186), 0.00, 0.08),
    (0.58, (104, 96, 152), (246, 146, 102), 0.15, 0.95),
    (0.70, (36, 44, 88), (146, 96, 118), 0.70, 0.35),
    (0.80, (14, 20, 48), (42, 56, 98), 1.00, 0.00),
    (0.92, (30, 38, 82), (108, 90, 122), 0.80, 0.15),
    (1.00, (92, 102, 152), (248, 168, 126), 0.30, 0.90),
]


def chiave(f):
    for (f0, *a), (f1, *b) in zip(CHIAVI, CHIAVI[1:]):
        if f0 <= f <= f1:
            u = smooth((f - f0) / (f1 - f0))
            return (
                mix(a[0], b[0], u),
                mix(a[1], b[1], u),
                a[2] + (b[2] - a[2]) * u,
                a[3] + (b[3] - a[3]) * u,
            )
    return tuple(CHIAVI[0][1:])


class Porto:
    def __init__(self):
        r = random.Random(5)
        self.t = 0.0
        self.far = make_far_port()

        # Pre-render nuvole (versione soleggiata e nuvolosa) per evitare copie costose ogni frame
        self.clouds = []
        for i in range(5):
            c_sole = make_cloud(260 + 40 * i, 110, i)
            c_meteo = c_sole.copy()
            c_meteo.fill((125, 135, 148, 255), special_flags=pygame.BLEND_RGBA_MULT)
            self.clouds.append((c_sole, c_meteo, i * 390, 38 + (i * 53) % 145))

        # Stelle con dimensione e brillantezza differenziata
        self.stelle = [
            (r.randint(25, W - 25), r.randint(20, HOR - 65), r.uniform(0, 6.3), r.random() > 0.82)
            for _ in range(85)
        ]
        self.stella_cadente = None
        self.t_cadente = r.uniform(10.0, 22.0)

        # Luci del porto sulla banchina con colore caldo variato
        self.luci = [
            (
                r.randint(10, W - 10),
                r.randint(HOR - 58, HOR - 4),
                r.uniform(0, 6.3),
                r.choice([(255, 224, 145), (255, 196, 120), (220, 238, 255)]),
            )
            for _ in range(42)
        ]

        # Alone morbido per sole e luna
        self._glow = pygame.Surface((480, 480), pygame.SRCALPHA)
        for rad in range(240, 36, -8):
            k = (240 - rad) / 204.0
            pygame.draw.circle(self._glow, (255, 228, 175, int(2 + (k ** 1.4) * 24)), (240, 240), rad)

        # Foschia orizzonte per meteo avverso
        self._nebbia = pygame.Surface((W, 180), pygame.SRCALPHA)
        for y in range(180):
            a = int(115 * math.sin(math.pi * y / 180))
            pygame.draw.line(self._nebbia, (150, 162, 176, a), (0, y), (W, y))

        self._velo = pygame.Surface((W, H))
        self.navi, self.gabbiani, self.fumi, self.astro = [], [], [], None
        self.cielo = chiave(self.fase)
        self._bg = self._far_s = None
        self._dip = None                                 # vista dipinta in alta definizione (caricata al primo disegno)
        self._mare = (55, 115, 130)
        self._bg_t = -9.0
        self.t_nave, self.t_gab = 8.0, 6.0
        self.meteo, self.meteo_t, self.particles = "sole", 15.0, []
        self.lampo = 0.0
        self.t_lampo = r.uniform(8.0, 18.0)

        for _ in range(3):
            self.nuova_nave(True)
        self.nuovo_stormo(True)

    @property
    def fase(self):
        return (FASE_INIZIO + self.t / DURATA_GIORNO) % 1.0

    @property
    def giorno(self):
        return int(FASE_INIZIO + self.t / DURATA_GIORNO)

    def nuova_nave(self, iniz=False):
        tipo = random.choices(["cargo", "veliero", "rimorchiatore", "crociera"], weights=[38, 22, 28, 12])[0]
        semi = {"cargo": 140, "veliero": 50, "rimorchiatore": 55, "crociera": 200}[tipo]
        d = random.choice((-1, 1))
        y = HOR + 22 + random.uniform(0, 82)
        sc = 0.55 + (y - HOR - 22) / 82 * 0.42
        x = random.uniform(100, W - 100) if iniz else (-semi * sc - 70 if d > 0 else W + semi * sc + 70)
        v = random.uniform(12, 22) * (0.62 if tipo == "cargo" else 1.0) * (0.6 + sc)
        self.navi.append(
            dict(
                x=x,
                y=y,
                d=d,
                sc=sc,
                tipo=tipo,
                v=v,
                semi=semi,
                seed=random.randint(0, 5),
                t_fumo=random.uniform(0.1, 0.5),
            )
        )

    def nuovo_stormo(self, iniz=False):
        d, y0, v = random.choice((-1, 1)), random.uniform(105, 290), random.uniform(45, 72)
        for k in range(random.randint(2, 5)):
            x = random.uniform(0, W) if iniz else (-40 - k * 52 if d > 0 else W + 40 + k * 52)
            self.gabbiani.append(
                dict(
                    x=x,
                    y=y0 + random.uniform(-26, 26) + abs(k - 1.5) * 9,
                    d=d,
                    v=v * random.uniform(0.92, 1.08),
                    ph=random.uniform(0, 6.3),
                    sz=random.uniform(0.85, 1.3),
                )
            )

    def aggiorna(self, dt):
        self.t += dt
        self.cielo = chiave(self.fase)
        buio = self.cielo[2]

        # Cambio meteo
        self.meteo_t -= dt
        if self.meteo_t <= 0:
            self.meteo = random.choices(["sole", "pioggia", "neve"], weights=[62, 24, 14])[0]
            self.meteo_t = random.uniform(40, 90)

        # Lampi lontani durante la pioggia
        if self.meteo == "pioggia":
            self.t_lampo -= dt
            if self.t_lampo <= 0:
                self.lampo = 1.0
                self.t_lampo = random.uniform(9.0, 22.0)
        self.lampo = max(0.0, self.lampo - dt * 3.5)

        # Stella cadente notturna
        if buio > 0.65 and self.meteo == "sole":
            self.t_cadente -= dt
            if self.t_cadente <= 0 and self.stella_cadente is None:
                sx = random.uniform(W * 0.15, W * 0.85)
                sy = random.uniform(35, HOR * 0.45)
                ang = random.uniform(0.35, 0.75) * random.choice((-1, 1))
                self.stella_cadente = [sx, sy, math.sin(ang) * 520, abs(math.cos(ang)) * 260, 0.55]
                self.t_cadente = random.uniform(14.0, 28.0)
        if self.stella_cadente:
            sc = self.stella_cadente
            sc[0] += sc[2] * dt
            sc[1] += sc[3] * dt
            sc[4] -= dt
            if sc[4] <= 0:
                self.stella_cadente = None

        # Particelle meteo
        if self.meteo == "pioggia":
            for _ in range(14):
                self.particles.append(
                    [random.uniform(-200, W + 200), -10, random.uniform(-220, -110), random.uniform(720, 1020), 0]
                )
        elif self.meteo == "neve" and random.random() < 0.65:
            for _ in range(3):
                self.particles.append(
                    [random.uniform(0, W), -10, random.uniform(-45, 45), random.uniform(55, 115), random.uniform(1.8, 3.8)]
                )
        for p in self.particles:
            if self.meteo == "neve":
                p[0] += (p[2] + math.sin(self.t * 2.2 + p[1] * 0.03) * 22) * dt
            else:
                p[0] += p[2] * dt
            p[1] += p[3] * dt
        self.particles = [p for p in self.particles if p[1] < H]

        # Navi e sbuffi di fumo dai fumaioli
        for n in self.navi:
            n["x"] += n["d"] * n["v"] * dt
            if n["tipo"] != "veliero":
                n["t_fumo"] -= dt
                if n["t_fumo"] <= 0:
                    n["t_fumo"] = random.uniform(0.35, 0.7)
                    fx_off = {"cargo": -105, "crociera": -25, "rimorchiatore": -15}[n["tipo"]]
                    fy_off = {"cargo": -78, "crociera": -116, "rimorchiatore": -54}[n["tipo"]]
                    self.fumi.append(
                        [
                            n["x"] + n["d"] * fx_off * n["sc"],
                            n["y"] + fy_off * n["sc"],
                            -n["d"] * random.uniform(8, 16) + 6,
                            -random.uniform(12, 22),
                            3.0 * n["sc"],
                            110.0,
                        ]
                    )

        for fm in self.fumi:
            fm[0] += fm[2] * dt
            fm[1] += fm[3] * dt
            fm[4] += 5.5 * dt
            fm[5] -= 38.0 * dt
        self.fumi = [fm for fm in self.fumi if fm[5] > 4]

        self.navi = [
            n
            for n in self.navi
            if not (
                (n["d"] > 0 and n["x"] > W + n["semi"] * n["sc"] + 90)
                or (n["d"] < 0 and n["x"] < -n["semi"] * n["sc"] - 90)
            )
        ]
        self.t_nave -= dt
        if self.t_nave <= 0 and len(self.navi) < 4:
            self.nuova_nave()
            self.t_nave = random.uniform(12, 25)

        # Gabbiani
        for g in self.gabbiani:
            g["x"] += g["d"] * g["v"] * dt
        self.gabbiani = [
            g for g in self.gabbiani if not ((g["d"] > 0 and g["x"] > W + 150) or (g["d"] < 0 and g["x"] < -150))
        ]
        self.t_gab -= dt
        if self.t_gab <= 0:
            if buio < 0.5 and self.meteo != "pioggia":
                self.nuovo_stormo()
            self.t_gab = random.uniform(8, 16)

    def _ricostruisci(self):
        """Cielo e mare (cambiano lentamente): si colora una colonna di 1 pixel e la si allarga a tutto schermo.
        Stesso disegno di prima riga per riga (ogni riga ha un solo colore), ma piu' veloce (niente 720 linee)."""
        zen, hor, buio, calore = self.cielo
        if self.meteo != "sole":
            zen = mix(zen, (96, 108, 120), 0.55)
            hor = mix(hor, (132, 142, 154), 0.55)
        col = pygame.Surface((1, H))

        # Cielo con fascia calda vicino all'orizzonte all'alba/tramonto
        for y in range(HOR):
            k = (y / HOR) ** 1.25
            c = mix(zen, hor, k)
            if calore > 0.05 and self.meteo == "sole" and y > HOR * 0.55:
                hk = ((y - HOR * 0.55) / (HOR * 0.45)) ** 1.8
                c = mix(c, (255, 175, 115), hk * calore * 0.35)
            col.set_at((0, y), c)

        # Mare con gradiente di profondita' e ombra sotto la linea di costa
        top = mix(mix(hor, (52, 118, 136), 0.58), (12, 22, 46), buio * 0.62)
        bot = mix((30, 72, 88), (6, 14, 30), buio)
        shore_shadow = mix(top, (8, 16, 30), 0.38)
        for y in range(HOR, H):
            k = ((y - HOR) / (H - HOR)) ** 0.85
            c = mix(top, bot, k)
            if y - HOR < 22:
                sh_k = 1.0 - (y - HOR) / 22.0
                c = mix(c, shore_shadow, sh_k * 0.55)
            col.set_at((0, y), c)

        # Linea morbida di foschia sull'orizzonte
        haze = mix(hor, top, 0.45)
        for dy, a in ((-2, 0.25), (-1, 0.5), (0, 0.85), (1, 0.5), (2, 0.25)):
            col.set_at((0, HOR + dy), mix(top, haze, a))
        bg = pygame.transform.scale(col, (W, H))

        far = self.far.copy()
        far.fill(mix((255, 255, 255), (56, 66, 102), buio), special_flags=pygame.BLEND_RGB_MULT)
        self._bg, self._far_s, self._bg_t, self._mare = bg, far, self.t, top
        if self._dip:
            self._componi_dipinto()

    # --- vista dipinta in alta definizione (Pulizia del vetro) ---
    def _carica_dipinto(self):
        """assets/img/giochi/vetro_giorno.png, vetro_notte.png (stessa inquadratura), vetro_cielo.png (dove e' cielo:
        sole, luna e stelle si vedono solo li', dietro la costa) e vetro_mare/luccichio_*.png (riflessi che si muovono).
        Se manca qualcosa resta il porto disegnato dal codice. Solo grafica: nessun numero casuale in piu'."""
        d = os.path.join(ASSETS_DIR, "img", "giochi")
        if not all(os.path.exists(os.path.join(d, f)) for f in ("vetro_giorno.png", "vetro_notte.png", "vetro_cielo.png")):
            return False
        try:
            g = pygame.image.load(os.path.join(d, "vetro_giorno.png")).convert()
            n = pygame.image.load(os.path.join(d, "vetro_notte.png")).convert()
            cielo = pygame.image.load(os.path.join(d, "vetro_cielo.png")).convert_alpha()
            if g.get_size() != (W, H) or n.get_size() != (W, H):
                return False
            luc = []
            for f in range(24):
                p = os.path.join(d, "vetro_mare", f"luccichio_{f}.png")
                if not os.path.exists(p):
                    break
                luc.append(pygame.image.load(p).convert_alpha())
            dor = g.copy()
            dor.fill((255, 186, 132), special_flags=pygame.BLEND_RGB_MULT)       # ora d'oro (come la mappa)
            dor.fill((34, 12, 0), special_flags=pygame.BLEND_RGB_ADD)
            grigio = pygame.Surface((W, H))
            grigio.fill((96, 106, 120))
            return {"g": g, "n": n, "dor": dor, "grigio": grigio, "cielo": cielo, "luc": luc,
                    "c": pygame.Surface((W, H)).convert(), "ov": pygame.Surface(cielo.get_size(), pygame.SRCALPHA)}
        except Exception as ex:
            print("Vista dipinta del vetro non disponibile:", ex)
            return False

    def _componi_dipinto(self):
        zen, hor, buio, calore = self.cielo
        d = self._dip
        c = d["c"]
        c.blit(d["g"], (0, 0))
        a = min(1.0, calore * 1.05) * (1 - buio)
        if a > 0.01:
            d["dor"].set_alpha(int(255 * a))
            c.blit(d["dor"], (0, 0))
        if buio > 0.01:
            d["n"].set_alpha(int(255 * min(1.0, buio * 1.08)))
            c.blit(d["n"], (0, 0))
        if self.meteo != "sole":
            d["grigio"].set_alpha(int(120 * (1 - 0.5 * buio)))
            c.blit(d["grigio"], (0, 0))

    def _fondo_dipinto(self, s):
        zen, hor, buio, calore = self.cielo
        t, d = self.t, self._dip
        s.blit(d["c"], (0, 0))
        ov = d["ov"]                                    # sole, luna e stelle: solo dove e' cielo (dietro la costa)
        ov.fill((0, 0, 0, 0))
        if buio > 0.35 and self.meteo == "sole":
            for x, y, ph, big in self.stelle:
                tw = 0.6 + 0.4 * math.sin(t * 1.9 + ph)
                k = ((buio - 0.35) / 0.65) * tw
                a = int(235 * k)
                if big and k > 0.55:
                    pygame.draw.line(ov, (255, 250, 228, a), (x - 3, y), (x + 3, y), 1)
                    pygame.draw.line(ov, (255, 250, 228, a), (x, y - 3), (x, y + 3), 1)
                ov.fill((255, 250, 228, a), (x, y, 2 if big else 1, 2 if big else 1))
            if self.stella_cadente:
                sx, sy, vx, vy, rem = self.stella_cadente
                al = clamp(rem / 0.55, 0, 1)
                pygame.draw.line(ov, (255, 252, 235, int(255 * al)), (int(sx), int(sy)), (int(sx - vx * 0.14), int(sy - vy * 0.14)), 2)
        self._astri(ov)
        ov.blit(d["cielo"], (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        s.blit(ov, (0, 0))
        if d["luc"]:                                    # riflessi del mare che si muovono piano (3 al secondo)
            f = d["luc"][int(t * 3) % len(d["luc"])]
            f.set_alpha(int(255 * (1 - 0.65 * buio) * (0.6 if self.meteo != "sole" else 1.0)))
            s.blit(f, (0, H - f.get_height()))
        if self.astro and self.meteo == "sole":         # scia di luce del sole/luna sull'acqua
            ax, ay, ac, is_sole = self.astro
            vis = clamp((HOR + 12 - ay) / 42, 0, 1) * (0.55 if is_sole else 0.45)
            if vis > 0:
                for k in range(14):
                    pk = k / 13.0
                    ry = HOR + 12 + int((pk ** 1.15) * 215)
                    w = (70 - pk * 50) + math.sin(t * 2.6 + k * 1.7) * 10
                    rx = ax + math.sin(t * 1.7 + k * 0.9) * (6 + pk * 14)
                    if w > 4:
                        sc = pygame.Surface((int(w), 2 if pk < 0.5 else 3), pygame.SRCALPHA)
                        sc.fill((*ac, int(150 * vis * (1 - pk * 0.5))))
                        s.blit(sc, (int(rx - w / 2), ry))

    def _astri(self, s):
        f = self.fase
        sole = f < 0.62
        u = f / 0.62 if sole else (f - 0.62) / 0.38
        x = 110 + u * (W - 220)
        y = HOR + 10 - math.sin(math.pi * u) * (HOR - 150)
        if self.meteo != "sole":
            self.astro = None
            return
        self._glow.set_alpha(255 if sole else 120)
        s.blit(self._glow, (int(x - 240), int(y - 240)))
        if sole:
            col = mix((255, 244, 215), (255, 168, 106), self.cielo[3])
            pygame.draw.circle(s, mix(col, WHITE, 0.25), (int(x), int(y)), 43)
            pygame.draw.circle(s, col, (int(x), int(y)), 38)
            self.astro = (x, y, col, True)
        else:
            col = (234, 238, 252)
            pygame.draw.circle(s, (245, 248, 255), (int(x), int(y)), 30)
            pygame.draw.circle(s, col, (int(x), int(y)), 28)
            for dx, dy, r in ((-9, -6, 6), (8, 5, 8), (-3, 13, 4), (4, -11, 3)):
                pygame.draw.circle(s, (206, 214, 234), (int(x + dx), int(y + dy)), r)
            self.astro = (x, y, col, False)

    def disegna(self, s):
        if self.t - self._bg_t > 0.4:
            self._ricostruisci()
        zen, hor, buio, calore = self.cielo
        t = self.t
        if self._dip is None:
            self._dip = self._carica_dipinto()
            if self._dip:
                self._componi_dipinto()
        if self._dip:
            self._fondo_dipinto(s)                      # alta definizione: vista dipinta (giorno/notte) + riflessi
        else:
            self._fondo_codice(s)                       # riserva: cielo, nuvole e onde disegnati dal codice

        # Fumo volumetrico dei fumaioli dietro/sopra le navi
        for fm in self.fumi:
            al_f = clamp(fm[5] / 110.0, 0, 1)
            fcol = mix((215, 222, 230), (45, 55, 78), buio * 0.75)
            fsh = mix(fcol, (20, 28, 44), 0.35)
            rad_f = max(2, int(fm[4]))
            if self._dip:                               # sfondo dipinto: il fumo sfuma in TRASPARENZA (non verso il
                q = pygame.Surface((rad_f * 2 + 4, rad_f * 2 + 4 + int(rad_f * 0.3)), pygame.SRCALPHA)   # colore del
                a8 = int(225 * al_f)                    # vecchio orizzonte, che di notte era rosato)
                c0 = (rad_f + 2, rad_f + 2)
                pygame.draw.circle(q, (*map(int, fsh), a8), (c0[0], c0[1] + int(rad_f * 0.3)), rad_f)
                pygame.draw.circle(q, (*map(int, fcol), a8), c0, max(2, int(rad_f * 0.85)))
                s.blit(q, (int(fm[0]) - c0[0], int(fm[1]) - c0[1]))
                continue
            pygame.draw.circle(s, mix(hor, fsh, al_f), (int(fm[0]), int(fm[1] + rad_f * 0.3)), rad_f)
            pygame.draw.circle(s, mix(hor, fcol, al_f), (int(fm[0]), int(fm[1])), max(2, int(rad_f * 0.85)))

        # Navi ordinate per profondita'
        for n in sorted(self.navi, key=lambda n: n["y"]):
            self._nave(s, n, buio)

        # Gabbiani con ali articolate
        gcol = mix(WHITE, (18, 26, 48), 0.55 * buio)
        for g in self.gabbiani:
            gy = g["y"] + math.sin(t * 1.4 + g["ph"]) * 9
            flap = math.sin(t * 7.2 + g["ph"] * 2) * 6.5 * g["sz"]
            z = 13 * g["sz"]
            pts = [
                (g["x"] - z, gy - flap * 0.4),
                (g["x"] - z * 0.5, gy - flap),
                (g["x"], gy),
                (g["x"] + z * 0.5, gy - flap),
                (g["x"] + z, gy - flap * 0.4),
            ]
            pygame.draw.lines(s, gcol, False, pts, 2 if g["sz"] < 1.05 else 3)

        # Foschia orizzonte e particelle meteo
        if self.meteo != "sole":
            s.blit(self._nebbia, (0, HOR - 90))
        for p in self.particles:
            if self.meteo == "pioggia":
                pcol = mix((175, 195, 215), (60, 72, 95), buio)
                pygame.draw.line(s, pcol, (int(p[0]), int(p[1])), (int(p[0] - p[2] * 0.07), int(p[1] - p[3] * 0.07)), 2)
            else:
                scol = mix(WHITE, (165, 178, 200), buio)
                pygame.draw.circle(s, scol, (int(p[0]), int(p[1])), int(p[4]))

        # Niente bagliore dei lampi a tutto schermo (fotosensibilita'): il temporizzatore self.lampo resta in
        # aggiorna() solo perche' consuma numeri casuali da cui dipende il resto del mondo, ma non si disegna piu'.
        pixella(s)

    def _fondo_codice(self, s):
        zen, hor, buio, calore = self.cielo
        t = self.t
        s.blit(self._bg, (0, 0))

        # Stelle e stella cadente
        if buio > 0.35 and self.meteo == "sole":
            for x, y, ph, big in self.stelle:
                tw = 0.6 + 0.4 * math.sin(t * 1.9 + ph)
                k = ((buio - 0.35) / 0.65) * tw
                scol = mix(mix(zen, hor, y / HOR), (255, 250, 228), k)
                if big and k > 0.55:
                    pygame.draw.line(s, scol, (x - 3, y), (x + 3, y), 1)
                    pygame.draw.line(s, scol, (x, y - 3), (x, y + 3), 1)
                pygame.draw.rect(s, scol, (x, y, 2 if big else 1, 2 if big else 1))
            if self.stella_cadente:
                sx, sy, vx, vy, rem = self.stella_cadente
                al = clamp(rem / 0.55, 0, 1)
                c_scia = mix(zen, (255, 252, 235), al)
                pygame.draw.line(s, c_scia, (int(sx), int(sy)), (int(sx - vx * 0.14), int(sy - vy * 0.14)), 2)

        # Sole / Luna
        s.set_clip(pygame.Rect(0, 0, W, HOR + 2))
        self._astri(s)
        s.set_clip(None)

        # Nuvole pre-tintate
        nuvoloso = self.meteo != "sole"
        alpha_n = int(255 * (1.0 - 0.82 * buio)) if not nuvoloso else int(210 * (1.0 - 0.55 * buio))
        for i, (c_sole, c_meteo, wx, y) in enumerate(self.clouds):
            img_c = c_meteo if nuvoloso else c_sole
            img_c.set_alpha(alpha_n)
            s.blit(img_c, (int((wx + t * 7 * (1 + i * 0.2)) % (W + 600) - 300), y))

        # Profilo porto in lontananza + luci banchina + riflessi in acqua
        s.blit(self._far_s, (-160, HOR + 4 - self._far_s.get_height()))
        if buio > 0.38:
            for x, y, ph, lcol in self.luci:
                blink = 0.5 + 0.5 * math.sin(t * 2.1 + ph)
                if blink > 0.15:
                    pygame.draw.circle(s, lcol, (x, y), 2 if blink > 0.85 else 1)
                    ry = HOR + 6 + (HOR - y) // 3
                    rw = 3 + int(blink * 4)
                    rx = x + int(math.sin(t * 2.5 + ph) * 3)
                    pygame.draw.line(s, mix(self._mare, lcol, 0.35 * blink), (rx - rw, ry), (rx + rw, ry), 1)

        # Onde con prospettiva, ombra d'onda e creste di spuma in primo piano
        wc_base = mix(mix((92, 174, 192), WHITE, 0.26), (28, 42, 78), buio * 0.72)
        wc_shade = mix(self._mare, (8, 18, 34), 0.35)
        wc_foam = mix(WHITE, (90, 115, 155), buio * 0.75)
        for i in range(13):
            prog = i / 12.0
            y = HOR + 18 + int((prog ** 1.18) * (H - HOR - 35))
            amp = 1.6 + prog * 6.5
            freq = 0.024 - prog * 0.008
            spd = 1.1 + prog * 0.7
            pts = [(x, y + math.sin(x * freq + t * spd + i * 1.4) * amp) for x in range(0, W + 24, 24)]
            if prog > 0.35:
                pts_sh = [(px, py + 3) for px, py in pts]
                pygame.draw.lines(s, wc_shade, False, pts_sh, 2)
            pygame.draw.lines(s, wc_base, False, pts, 1 if prog < 0.4 else 2)
            if prog > 0.45:
                for idx in range(2, len(pts) - 2, 5):
                    if math.sin(t * 1.5 + idx + i) > 0.2:
                        pygame.draw.line(s, wc_foam, pts[idx], pts[idx + 1], 2)

        # Riflesso scintillante di sole/luna sull'acqua
        if self.astro and self.meteo == "sole":
            ax, ay, ac, is_sole = self.astro
            vis = clamp((HOR + 12 - ay) / 42, 0, 1)
            if vis > 0:
                for k in range(14):
                    pk = k / 13.0
                    ry = HOR + 12 + int((pk ** 1.15) * 215)
                    w = (76 - pk * 54) * (1.0 if is_sole else 0.65) + math.sin(t * 2.6 + k * 1.7) * 12
                    rx = ax + math.sin(t * 1.7 + k * 0.9) * (6 + pk * 14)
                    seg_col = mix(self._mare, ac, (0.62 - pk * 0.25) * vis)
                    if w > 4:
                        pygame.draw.line(s, seg_col, (int(rx - w / 2), ry), (int(rx + w / 2), ry), 2 if pk < 0.5 else 3)


    def _nave(self, s, n, buio):
        # Beccheggio morbido sulle onde
        bob = math.sin(self.t * 1.9 + n["seed"] * 1.3) * 2.0 * n["sc"]
        x, y, d, sc = n["x"], n["y"] + bob, n["d"], n["sc"]
        def P(u, v):
            return (x + d * u * sc, y + v * sc)

        def Rc(u0, v0, u1, v1):
            return [P(u0, v0), P(u1, v0), P(u1, v1), P(u0, v1)]

        def scuro(c):
            return mix(c, (14, 20, 40), 0.62 * buio)
        notte, luce = buio > 0.35, (255, 226, 150)

        # Ombra di contatto dello scafo sull'acqua e scia di spuma
        scia_len = n["semi"] * 1.65
        pygame.draw.line(s, mix(self._mare, (6, 14, 28), 0.55), P(-n["semi"] * 0.85, 2), P(n["semi"] * 0.88, 2), max(2, int(4 * sc)))
        pygame.draw.line(s, mix(self._mare, WHITE, 0.36), P(-scia_len, 4), P(n["semi"], 4), 2)
        pygame.draw.line(s, mix(self._mare, WHITE, 0.16), P(-scia_len * 1.2, 7), P(-n["semi"] * 0.6, 7), 1)

        def dr(col, pts):
            return pygame.draw.polygon(s, scuro(col), pts)
        oblo = []

        if n["tipo"] == "cargo":
            # Scafo con lato in ombra e bordo ponte illuminato
            dr((48, 60, 72), [P(-120, -28), P(132, -28), P(108, 0), P(-112, 0)])
            dr((32, 40, 50), [P(-116, -15), P(120, -15), P(108, 0), P(-112, 0)])
            dr((160, 50, 45), [P(-114, -6), P(112, -6), P(108, 0), P(-112, 0)])
            pygame.draw.line(s, scuro((110, 128, 145)), P(-120, -28), P(132, -28), max(1, int(2 * sc)))

            # Container con lato 3D in ombra e spigolo superiore luminoso
            for i in range(7):
                c1 = CONTAINERS[(i + n["seed"]) % 6]
                u0, u1 = -90 + i * 30, -62 + i * 30
                dr(c1, Rc(u0, -44, u1, -28))
                dr(mix(c1, (0, 0, 0), 0.28), Rc(u0, -44, u0 + 7, -28))
                pygame.draw.line(s, scuro(mix(c1, WHITE, 0.28)), P(u0, -44), P(u1, -44), 1)
                if 0 < i < 6:
                    c2 = CONTAINERS[(i + n["seed"] + 2) % 6]
                    dr(c2, Rc(u0, -60, u1, -44))
                    dr(mix(c2, (0, 0, 0), 0.28), Rc(u0, -60, u0 + 7, -44))
                    pygame.draw.line(s, scuro(mix(c2, WHITE, 0.28)), P(u0, -60), P(u1, -60), 1)

            # Castello di poppa con ombreggiatura laterale e tetto sporgente
            dr((232, 238, 244), Rc(-118, -62, -94, -28))
            dr((186, 195, 206), Rc(-118, -62, -110, -28))
            dr((245, 248, 252), Rc(-121, -65, -91, -61))
            pygame.draw.polygon(s, luce if notte else scuro((180, 200, 215)), Rc(-114, -54, -98, -48))
            dr((180, 70, 60), Rc(-110, -76, -100, -65))
            dr((135, 48, 42), Rc(-110, -76, -106, -65))
            fari = [P(-106, -51), P(124, -26)]
            oblo = [P(-112, -38), P(-102, -38)]

        elif n["tipo"] == "veliero":
            dr((198, 100, 80), [P(-42, -12), P(48, -12), P(32, 2), P(-34, 2)])
            dr((142, 66, 52), [P(-38, -5), P(40, -5), P(32, 2), P(-34, 2)])
            dr((235, 228, 215), [P(-40, -14), P(46, -14), P(44, -11), P(-38, -11)])
            pygame.draw.line(s, scuro((70, 60, 60)), P(0, -12), P(0, -98), 3)
            # Vela maestra e fiocco con piega d'ombra centrale
            dr(CREAM, [P(4, -94), P(4, -18), P(46, -18)])
            dr((218, 208, 188), [P(4, -94), P(4, -18), P(18, -18)])
            dr((232, 220, 198), [P(-4, -88), P(-4, -18), P(-34, -18)])
            dr((202, 190, 170), [P(-4, -88), P(-4, -18), P(-14, -18)])
            fari = [P(0, -98)]
            oblo = [P(-16, -6), P(0, -6), P(16, -6)]

        elif n["tipo"] == "crociera":
            dr((245, 250, 255), [P(-170, -20), P(180, -20), P(150, 10), P(-150, 10)])
            dr((195, 206, 220), [P(-162, -6), P(166, -6), P(150, 10), P(-150, 10)])
            dr((20, 120, 180), [P(-170, -18), P(175, -18), P(175, -13), P(-170, -13)])
            # Ponti sovrapposti con ombra sotto ogni sporgenza
            dr((240, 245, 250), [P(-140, -20), P(140, -20), P(130, -45), P(-130, -45)])
            dr((185, 194, 208), Rc(-138, -23, 138, -20))
            dr((235, 240, 245), [P(-120, -45), P(110, -45), P(100, -70), P(-110, -70)])
            dr((180, 190, 204), Rc(-118, -48, 108, -45))
            dr((230, 235, 240), [P(-90, -70), P(70, -70), P(60, -90), P(-80, -90)])
            dr((175, 185, 200), Rc(-88, -73, 68, -70))
            dr((220, 60, 50), [P(-40, -90), P(-10, -90), P(-15, -115), P(-35, -115)])
            dr((165, 42, 35), [P(-40, -90), P(-28, -90), P(-31, -115), P(-35, -115)])
            fari = [P(155, -10)]
            if buio > 0.2:
                for px, py, w in [(-130, -32, 260), (-110, -57, 220), (-80, -80, 150)]:
                    for dx in range(px + 10, px + w - 10, 18):
                        oblo.append(P(dx, py))

        else:
            dr((190, 84, 60), [P(-48, -18), P(54, -18), P(40, 2), P(-42, 2)])
            dr((136, 56, 40), [P(-45, -8), P(47, -8), P(40, 2), P(-42, 2)])
            dr((46, 50, 60), Rc(-20, -52, -10, -38))
            dr((214, 84, 70), Rc(-20, -48, -10, -44))
            dr((232, 238, 244), Rc(-30, -38, 6, -18))
            dr((185, 194, 206), Rc(-30, -38, -22, -18))
            dr((246, 250, 254), Rc(-33, -41, 9, -37))
            pygame.draw.polygon(s, luce if notte else scuro((180, 200, 215)), Rc(-24, -32, 0, -26))
            fari = [P(-12, -29), P(46, -15)]
            oblo = [P(-22, -22), P(-10, -22)]

        if notte:
            for ox, oy in oblo:
                pygame.draw.circle(s, mix(luce, WHITE, 0.35), (int(ox), int(oy)), max(2, int(2.6 * sc)))
            for fx, fy in fari:
                pygame.draw.circle(s, mix(self._mare, luce, 0.32), (int(fx), int(fy)), max(4, int(9 * sc)))
                pygame.draw.circle(s, luce, (int(fx), int(fy)), max(2, int(3 * sc)))
                ry = y + 8 * sc
                pygame.draw.line(s, mix(self._mare, luce, 0.28), (int(fx - 4 * sc), int(ry)), (int(fx + 4 * sc), int(ry)), 2)

    def velo(self, s):
        _, _, buio, calore = self.cielo
        for col, a in (((12, 18, 44), 92 * buio), ((255, 150, 90), 36 * calore)):
            if a >= 1:
                self._velo.fill(col)
                self._velo.set_alpha(int(a))
                s.blit(self._velo, (0, 0))


# ====================== MARE DI NOTTE (controllo) ======================
def pt_arc(deg, k=1.0):
    r = math.radians(deg)
    return PIV[0] + k * RAD * math.sin(r), PIV[1] - k * RAD * math.cos(r)


class Mondo:
    def __init__(self):
        r = random.Random(5)
        self.t = 0.0
        bg = pygame.Surface((W, H))
        for y in range(H):
            pygame.draw.line(bg, mix((6, 15, 36), (14, 34, 68), y / H), (0, y), (W, y))
        # Bagliore profondo dell'acqua intorno all'isola del faro
        glow_sea = pygame.Surface((760, 760), pygame.SRCALPHA)
        for rad in range(380, 40, -10):
            k = (380 - rad) / 340.0
            pygame.draw.circle(glow_sea, (28, 64, 112, int(k * 16)), (380, 380), rad)
        bg.blit(glow_sea, (PIV[0] - 380, PIV[1] - 380))
        self.bg = bg

        self.glint = [(r.randint(30, W - 30), r.randint(30, H - 30), r.uniform(0, 6.3)) for _ in range(130)]
        self.ov = pygame.Surface((W, H), pygame.SRCALPHA)

        # Isola rocciosa con sfaccettatura luce/ombra
        self.isola = [
            (PIV[0] + rad * math.cos(2 * math.pi * i / 16), PIV[1] + rad * math.sin(2 * math.pi * i / 16))
            for i, rad in enumerate(r.uniform(46, 64) for _ in range(16))
        ]
        self.isola_shadow = [(x + 7, y + 9) for x, y in self.isola]
        self.isola_inner = [
            (PIV[0] - 3 + (x - PIV[0]) * 0.72, PIV[1] - 3 + (y - PIV[1]) * 0.72) for x, y in self.isola
        ]
        self.isola_top = [
            (PIV[0] - 5 + (x - PIV[0]) * 0.48, PIV[1] - 5 + (y - PIV[1]) * 0.48) for x, y in self.isola
        ]
        self.nave_img = self._crea_nave()
        self._illustrazioni()

    def _illustrazioni(self):
        """Mare notturno con il faro visto dall'alto e nave illustrata (assets/img/giochi): se mancano, resta il disegno da codice.
        Solo grafica: geometria (PIV, RAD, rotta) e logica del gioco non cambiano."""
        self.foto, self.nave_illustrata = None, False
        try:
            f = os.path.join(ASSETS_DIR, "img", "giochi", "faro_alto.jpg")
            if os.path.exists(f):
                self.foto = pygame.transform.smoothscale(pygame.image.load(f).convert(), (W, H))
            f = os.path.join(ASSETS_DIR, "img", "giochi", "nave_alto.png")
            if os.path.exists(f):
                im = pygame.image.load(f).convert_alpha()
                k = 164 / im.get_width()
                im = pygame.transform.smoothscale(im, (164, max(1, round(im.get_height() * k))))
                tela = pygame.Surface((164, max(62, im.get_height())), pygame.SRCALPHA)
                tela.blit(im, (0, (tela.get_height() - im.get_height()) // 2))
                self.nave_img, self.nave_illustrata = tela, True
        except Exception as ex:
            print("Illustrazioni del faro non caricate:", ex)
            self.foto = None

    def aggiorna(self, dt):
        self.t += dt

    def _crea_nave(self):
        im = pygame.Surface((164, 62), pygame.SRCALPHA)
        cy = 31

        # Scafo principale con smusso 3D (murata illuminata in alto, ombra profonda in basso)
        scafo = [(10, cy - 22), (116, cy - 22), (154, cy), (116, cy + 22), (10, cy + 22)]
        pygame.draw.polygon(im, (42, 52, 66), scafo)
        # Fascia d'ombra sul fianco inferiore (dritta)
        pygame.draw.polygon(im, (24, 32, 44), [(12, cy + 12), (124, cy + 12), (152, cy), (116, cy + 22), (10, cy + 22)])
        # Fascia illuminata sul fianco superiore (sinistra)
        pygame.draw.polygon(im, (72, 86, 106), [(10, cy - 22), (116, cy - 22), (152, cy), (124, cy - 13), (12, cy - 13)])
        pygame.draw.polygon(im, (168, 54, 48), scafo, 3)

        # Ponte incassato con listelli longitudinali e ombra interna
        ponte = [(15, cy - 16), (112, cy - 16), (140, cy), (112, cy + 16), (15, cy + 16)]
        pygame.draw.polygon(im, (62, 74, 90), ponte)
        pygame.draw.polygon(im, (36, 44, 56), ponte, 2)
        for dy in (-9, -3, 3, 9):
            pygame.draw.line(im, (50, 62, 76), (18, cy + dy), (114, cy + dy), 1)

        # Castello di prua rialzato con ombreggiatura
        prua = [(114, cy - 14), (144, cy), (114, cy + 14)]
        pygame.draw.polygon(im, (84, 98, 116), prua)
        pygame.draw.polygon(im, (44, 54, 68), [(114, cy), (144, cy), (114, cy + 14)])
        pygame.draw.line(im, (112, 128, 148), (114, cy - 14), (144, cy), 1)

        # Container 3D con ombra proiettata sul ponte, nervature e bordo illuminato
        for i in range(3):
            for j, yy in enumerate((cy - 14, cy + 2)):
                col = CONTAINERS[(i * 2 + j) % len(CONTAINERS)]
                cx = 44 + i * 22
                # Ombra proiettata sul ponte (in basso a destra)
                pygame.draw.rect(im, (26, 33, 45), (cx + 2, yy + 2, 20, 12))
                # Corpo container
                pygame.draw.rect(im, col, (cx, yy, 20, 12))
                # Lato in ombra
                pygame.draw.rect(im, mix(col, (0, 0, 0), 0.35), (cx, yy + 9, 20, 3))
                pygame.draw.rect(im, mix(col, (0, 0, 0), 0.25), (cx + 17, yy, 3, 12))
                # Nervature verticali
                for rx in range(cx + 4, cx + 17, 4):
                    pygame.draw.line(im, mix(col, (0, 0, 0), 0.18), (rx, yy + 1), (rx, yy + 9), 1)
                # Bordo superiore illuminato
                pygame.draw.line(im, mix(col, WHITE, 0.35), (cx + 1, yy + 1), (cx + 18, yy + 1), 1)
                pygame.draw.rect(im, mix(col, (0, 0, 0), 0.4), (cx, yy, 20, 12), 1)

        # Castello di poppa multi-livello con ombra sul ponte e tetto 3D
        pygame.draw.rect(im, (24, 32, 44), (17, cy - 13, 25, 29), border_radius=3)
        pygame.draw.rect(im, (226, 232, 240), (14, cy - 15, 25, 29), border_radius=3)
        pygame.draw.rect(im, (172, 182, 196), (14, cy + 9, 25, 5), border_radius=2)
        pygame.draw.rect(im, (186, 72, 62), (18, cy - 11, 17, 21), border_radius=2)
        pygame.draw.rect(im, (242, 246, 252), (20, cy - 9, 13, 17), border_radius=2)
        # Fumaiolo con ombra cilindrica
        pygame.draw.circle(im, (32, 38, 48), (27, cy + 1), 5)
        pygame.draw.circle(im, (195, 65, 55), (26, cy), 4)
        pygame.draw.circle(im, (40, 44, 54), (26, cy), 2)
        return im

    def sfondo(self, s):
        t = self.t
        if self.foto is not None:
            s.blit(self.foto, (0, 0))
            for x, y, ph in self.glint:                   # riflessi della luna che brillano sull'illustrazione
                k = 0.5 + 0.5 * math.sin(t * 1.9 + ph)
                if k > 0.8:
                    pygame.draw.rect(s, mix((60, 90, 140), (220, 236, 255), (k - 0.8) / 0.2 * 0.7), (x, y, 2, 2))
            return
        s.blit(self.bg, (0, 0))
        for i in range(18):
            y0 = 20 + i * 40
            pts = [
                (x, y0 + math.sin(x * 0.012 + t * 0.8 + i * 1.3) * 7 + math.sin(x * 0.031 - t * 0.5 + i) * 3)
                for x in range(0, W + 30, 30)
            ]
            # Ombra d'onda + cresta illuminata per dare volume all'acqua
            pygame.draw.lines(s, (12, 28, 54), False, [(px, py + 3) for px, py in pts], 2)
            pygame.draw.lines(s, (22, 48, 86), False, pts, 2)
            for idx in range(3, len(pts) - 3, 7):
                pygame.draw.line(s, (38, 76, 126), pts[idx], pts[idx + 1], 2)

        for x, y, ph in self.glint:
            k = 0.5 + 0.5 * math.sin(t * 1.9 + ph)
            if k > 0.72:
                b = (k - 0.72) / 0.28 * 0.65
                col = mix((40, 70, 110), (210, 230, 255), b)
                pygame.draw.rect(s, col, (x, y, 2, 2))

    def rotta(self, s, arco):
        a0, a1 = arco
        n = max(10, int((a1 - a0) / 1.4))
        pts = [pt_arc(a0 + (a1 - a0) * i / n) for i in range(n + 1)]
        col = (130, 165, 210)
        for i in range(0, n, 2):
            pygame.draw.line(s, col, pts[i], pts[i + 1], 2)

        # Boe agli estremi della rotta (rossa a sinistra, verde a destra, come all'ingresso di un porto) con il lampo
        # della luce e l'anello di risacca; al centro una piccola boa azzurra. Solo grafica.
        pulse = 0.5 + 0.5 * math.sin(self.t * 3.2)
        for idx, a in enumerate((a0, (a0 + a1) * 0.5, a1)):
            bx, by = pt_arc(a)
            bi = (int(bx), int(by))
            if idx == 1:
                pygame.draw.circle(self.ov, (120, 210, 255, int(45 + pulse * 35)), bi, int(9 + pulse * 4))
                pygame.draw.circle(s, (16, 28, 48), (bi[0] + 2, bi[1] + 2), 4)
                pygame.draw.circle(s, (46, 68, 102), bi, 4)
                pygame.draw.circle(s, (140, 195, 240), (bi[0] - 1, bi[1] - 1), 2)
                continue
            col, chiaro = ((206, 58, 50), (255, 120, 100)) if idx == 0 else ((48, 168, 92), (120, 240, 150))
            lampo = max(0.0, 1.0 - ((self.t * 0.45 + idx * 0.21) % 1.0) * 3.2)        # un lampo ogni ~2 s, poi si spegne
            onda = (self.t * 0.7 + idx * 0.4) % 1.0
            pygame.draw.circle(self.ov, (190, 225, 250, int(70 * (1 - onda))), bi, int(9 + onda * 14), 2)
            pygame.draw.circle(self.ov, (*chiaro, int(30 + 150 * lampo)), bi, int(12 + 14 * lampo))
            pygame.draw.circle(s, (10, 20, 36), (bi[0] + 3, bi[1] + 3), 9)
            pygame.draw.circle(s, mix(col, (0, 0, 0), 0.35), bi, 9)
            pygame.draw.circle(s, col, (bi[0] - 1, bi[1] - 1), 7)
            pygame.draw.circle(s, mix(col, WHITE, 0.35), (bi[0] - 3, bi[1] - 3), 3)
            pygame.draw.circle(s, mix(chiaro, WHITE, lampo * 0.8), bi, 3)

    def faro(self, s):
        if self.foto is not None:                         # faro gia' nell'illustrazione: resta la lanterna che pulsa
            k = 0.5 + 0.5 * math.sin(self.t * 2.4)
            pygame.draw.circle(self.ov, (255, 236, 170, int(40 + 40 * k)), PIV, 26)
            pygame.draw.circle(self.ov, (255, 248, 215, int(120 + 60 * k)), PIV, 10)
            return
        # Risacca animata intorno agli scogli
        surf_k = (self.t * 0.55) % 1.0
        foam_pts = [
            (PIV[0] + (x - PIV[0]) * (1.03 + surf_k * 0.16), PIV[1] + (y - PIV[1]) * (1.03 + surf_k * 0.16))
            for x, y in self.isola
        ]
        pygame.draw.lines(self.ov, (160, 205, 235, int(85 * (1.0 - surf_k))), True, foam_pts, 3)

        # Ombra dell'isola sull'acqua + scogliera a 3 livelli di rilievo
        pygame.draw.polygon(self.ov, (4, 10, 24, 130), self.isola_shadow)
        pygame.draw.polygon(s, (34, 41, 56), self.isola)
        pygame.draw.lines(s, (78, 92, 114), True, self.isola, 2)
        pygame.draw.polygon(s, (50, 58, 76), self.isola_inner)
        pygame.draw.polygon(s, (66, 76, 96), self.isola_top)

        # Ombra proiettata dalla torre del faro sullo scoglio (in basso a destra)
        pygame.draw.polygon(
            self.ov,
            (10, 14, 24, 135),
            [(PIV[0] - 14, PIV[1] + 18), (PIV[0] + 22, PIV[1] - 12), (PIV[0] + 38, PIV[1] + 20), (PIV[0] + 12, PIV[1] + 36)],
        )

        # Torre del faro vista dall'alto con shading cilindrico (luce da alto-sinistra)
        for rad, col in ((31, (226, 222, 212)), (24, (212, 80, 66)), (17, (232, 228, 218))):
            pygame.draw.circle(s, mix(col, (25, 30, 44), 0.32), (PIV[0] + 2, PIV[1] + 2), rad)
            pygame.draw.circle(s, col, (PIV[0] - 1, PIV[1] - 1), rad)
        pygame.draw.circle(s, (34, 40, 54), PIV, 31, 3)
        # Ballatoio lanterna con rilievo
        pygame.draw.circle(s, (52, 60, 76), (PIV[0] + 1, PIV[1] + 1), 13, 2)
        pygame.draw.circle(s, (115, 128, 150), (PIV[0] - 1, PIV[1] - 1), 12, 2)

        lantern = mix((255, 226, 140), (255, 252, 215), 0.5 + 0.5 * math.sin(self.t * 2.4))
        pygame.draw.circle(s, lantern, PIV, 9)
        pygame.draw.circle(s, WHITE, (PIV[0] - 2, PIV[1] - 2), 4)

    def nave_xy(self, th, d):
        x, y = pt_arc(th)
        r = math.radians(th)
        return x, y, math.degrees(math.atan2(d * math.sin(r), d * math.cos(r)))

    def nave(self, s, nave, lit):
        x, y, ang = nave
        img = self.nave_img.copy()
        m = mix((135, 148, 185), (255, 255, 255), clamp(lit, 0.0, 1.0))
        img.fill(m, special_flags=pygame.BLEND_RGB_MULT)

        # Luci di navigazione (babordo rossa, tribordo verde, poppa bianca) e oblo' cabina
        cy = 31
        blink = int(self.t * 2.2) % 2 == 0
        pygame.draw.circle(img, (255, 85, 70) if blink else (130, 40, 40), (12, cy), 3)
        pygame.draw.circle(img, (255, 75, 75), (98, cy - 20), 2)
        pygame.draw.circle(img, (75, 245, 130), (98, cy + 20), 2)
        if not self.nave_illustrata:                      # l'illustrazione ha gia' le sue finestre accese
            for yy in (cy - 10, cy, cy + 10):
                pygame.draw.rect(img, (255, 228, 155), (16, yy, 3, 2))

        r = pygame.transform.rotate(img, -(ang + math.sin(self.t * 1.6) * 1.5))
        s.blit(r, r.get_rect(center=(int(x), int(y))))

    def scia(self, nave):
        x, y, ang = nave
        rad = math.radians(ang)
        hx, hy = math.cos(rad), math.sin(rad)
        px, py = -hy, hx

        # Ombra dello scafo sull'acqua sotto la nave
        hull_sh = [
            (x - hx * 66 - px * 20 + 4, y - hy * 66 - py * 20 + 6),
            (x + hx * 46 - px * 20 + 4, y + hy * 46 - py * 20 + 6),
            (x + hx * 78 + 4, y + hy * 78 + 6),
            (x + hx * 46 + px * 20 + 4, y + hy * 46 + py * 20 + 6),
            (x - hx * 66 + px * 20 + 4, y - hy * 66 + py * 20 + 6),
        ]
        pygame.draw.polygon(self.ov, (4, 10, 22, 115), hull_sh)

        # Scia a V di Kelvin + bolle di poppa
        for k in range(1, 11):
            d = 76 + k * 21
            spread = 10 + k * 4.2
            w = math.sin(self.t * 3.0 + k) * 2.5
            al = max(8, 78 - k * 7)
            r_b = max(2, 13 - k)
            bx, by = x - hx * d, y - hy * d
            pygame.draw.circle(self.ov, (205, 230, 250, al), (int(bx + px * w), int(by + py * w)), r_b)
            pygame.draw.circle(self.ov, (190, 220, 245, int(al * 0.65)), (int(bx + px * spread), int(by + py * spread)), max(2, r_b - 3))
            pygame.draw.circle(self.ov, (190, 220, 245, int(al * 0.65)), (int(bx - px * spread), int(by - py * spread)), max(2, r_b - 3))

    def luce(self, th, r_px):
        c = pt_arc(th)
        ci = (int(c[0]), int(c[1]))
        dx, dy = c[0] - PIV[0], c[1] - PIV[1]
        L = math.hypot(dx, dy) or 1.0
        ux, uy = dx / L, dy / L
        px, py = -uy, ux

        # Cono volumetrico multi-strato
        for kw, a in ((1.06, 22), (0.72, 30), (0.42, 42), (0.20, 52)):
            w = r_px * kw
            pygame.draw.polygon(
                self.ov,
                (255, 242, 195, a),
                [PIV, (c[0] + px * w, c[1] + py * w), (c[0] - px * w, c[1] - py * w)],
            )

        # Pulviscolo/foschia marina illuminata dentro il fascio
        for i in range(10):
            frac = 0.22 + ((i * 0.17 + self.t * 0.08) % 0.72)
            lat = math.sin(self.t * 1.4 + i * 2.1) * (r_px * frac * 0.55)
            mx = int(PIV[0] + dx * frac + px * lat)
            my = int(PIV[1] + dy * frac + py * lat)
            pygame.draw.circle(self.ov, (255, 248, 220, 90), (mx, my), 2)

        # Alone e cerchio di luce sull'acqua
        for k in range(8, 0, -1):
            pygame.draw.circle(self.ov, (255, 240, 190, 9 + (8 - k) * 4), ci, int(r_px * (1 + k * 0.12)))
        pygame.draw.circle(self.ov, (255, 244, 205, 68), ci, int(r_px))
        pygame.draw.circle(self.ov, (255, 250, 225, 215), ci, int(r_px), 3)

        # Bagliore direzionale sulla lanterna del faro
        lx, ly = int(PIV[0] + ux * 16), int(PIV[1] + uy * 16)
        pygame.draw.circle(self.ov, (255, 252, 225, 190), (lx, ly), 9)

    def disegna(self, s, arco=None, nave=None, lit=0.0, th_luce=None, r_luce=50):
        self.sfondo(s)
        self.ov.fill((0, 0, 0, 0))
        if arco:
            self.rotta(s, arco)
        self.faro(s)
        if nave:
            self.scia(nave)
            self.nave(s, nave, lit)
        if th_luce is not None:
            self.luce(th_luce, r_luce)
        s.blit(self.ov, (0, 0))
        pixella(s)