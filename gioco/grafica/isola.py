"""La MAPPA dell'isola (versione 8, pixel art): la base e le 40 FASI che compaiono con i progressi del paziente.

Le immagini sono preparate da strumenti/prepara_isola.py in assets/img/isola/ (gia' alla risoluzione dello schermo).
- Progressione IBRIDA come prima: il borgo (fasi B) cresce col punteggio totale; faro (F), cala (C) e porto dei
  container (K) anche col proprio esercizio (mappa.progresso_zone). In ogni zona compaiono le prime n fasi, con n
  proporzionale all'avanzamento della zona; una fase che si appoggia a una fase di un'altra zona (campo "dopo"
  in isola.json) la aspetta, cosi' l'isola non mostra mai un pezzo sospeso o con un buco.
- Luce e meteo, gabbiani, nuvole, fumo e pioggia sono quelli della mappa di prima (MappaPorto): qui cambia solo come
  si compone lo sfondo (base + fasi), la notte (stessa trasformazione di colore applicata anche al personaggio), le
  luci della sera (lampioni e porte, a pixel con retino) e il fascio del faro (fotogrammi in pixel art).
- Per l'animazione "si costruisce" ogni fase ha anche un'immagine d'ORDINE (prima il basso, a blocchetti):
  `Costruzione` mostra la fase pezzo per pezzo mentre la telecamera dell'hub fa zoom su di essa.
Solo pygame (niente numpy): gira uguale sul Raspberry Pi 5.
"""
import math
import pygame
import random
from gioco.nucleo.config import H, W
from gioco.nucleo.utils import clamp, mix
from gioco.grafica import risorse
from gioco.grafica import mappa_base as M
import functools

NOTTE_MUL, NOTTE_ADD = (74, 90, 146), (4, 6, 24)       # notte: blu profondo ma leggibile (mai nera)
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
NOMI_TAPPE = ["Approdo", "Primo molo", "Cala", "Borgo marinaro", "Porto di pietra", "Porto operoso", "Porto colorato", "Porto in festa"]


def meta():
    return risorse.dati_json("img", "isola", "isola.json")


_disp = None


def disponibile():
    """True se ci sono TUTTI i file dell'isola (altrimenti l'hub usa la mappa di prima)."""
    global _disp
    if _disp is None:
        m = meta()
        _disp = bool(m and m.get("fasi") and m.get("sentieri") and risorse.esiste("img", "isola", "base.png") and all(
            risorse.esiste("img", "isola", "fasi", f["file"]) for f in m["fasi"]))
    return _disp


def _per_zona():
    out = {}
    for f in meta()["fasi"]:
        out.setdefault(f["zona"], []).append(f)
    return out


def quante(prog, z):
    """Fasi della zona z sbloccate dall'avanzamento (0..7) e frazione verso la prossima."""
    n = len(_per_zona().get(z, []))
    v = clamp(prog.get(z, 0.0), 0.0, 7.0) / 7.0 * n + 1e-6
    return min(n, int(v)), v - int(v)


def fasi_visibili(prog):
    """Codici delle fasi che si vedono, nell'ordine dei 40 passi."""
    lim = {z: quante(prog, z)[0] for z in _per_zona()}
    fatte, vis, ferma = {z: 0 for z in lim}, [], set()
    for f in meta()["fasi"]:
        z = f["zona"]
        if z in ferma or fatte[z] >= lim[z]:
            continue
        if not all(d in vis for d in f.get("dopo", [])):
            ferma.add(z)                                # aspetta un'altra zona: anche le fasi dopo di questa zona
            continue
        vis.append(f["cod"])
        fatte[z] += 1
    return vis


def fase(cod):
    for f in meta()["fasi"]:
        if f["cod"] == cod:
            return f
    return None


def avanzamento_visivo(prog, z):
    """(frazione 0..1, completo) verso la prossima fase di z (per la barretta dei cartelli)."""
    n, fr = quante(prog, z)
    tot = len(_per_zona().get(z, []))
    return (1.0, True) if n >= tot else (clamp(fr, 0.0, 1.0), False)


def tappa(vis):
    """Nome della tappa dell'isola (8 tappe, come prima) e numero di fasi."""
    n = len(vis)
    return NOMI_TAPPE[min(7, n * 8 // 41)], n


def sentiero(g):
    return [tuple(p) for p in meta()["sentieri"][g]]


def nodo(g):
    return tuple(meta()["nodi"][g])


def casa():
    return tuple(meta()["casa"])


# ---------------------------------------------------------------- immagini
def strato(cod):
    f = fase(cod)
    return risorse.immagine("img", "isola", "fasi", f["file"], alpha=True), pygame.Rect(f["rect"])


def notte_di(img):
    """La stessa trasformazione della notte usata per lo sfondo (copia)."""
    out = img.copy()
    out.fill(NOTTE_MUL, special_flags=pygame.BLEND_RGB_MULT)
    out.fill(NOTTE_ADD, special_flags=pygame.BLEND_RGB_ADD)
    return out


@functools.lru_cache(maxsize=64)                       # stessi aloni a ogni ricomposizione: si disegnano una volta sola
def _alone(r, col=(255, 228, 154), bordo=(232, 168, 64), forza=0.8):
    """Alone in pixel art: 3 anelli netti a blocchi 2x2 della mappa (come le pozze di luce e l'alone del faro), nucleo
    chiaro, bordo del colore della luce; poi la stessa scalatura della mappa (2x nitido, 2/3 con media)."""
    rn = r * 3 / 4                                          # raggio in pixel della mappa (960x540)
    n = (int(rn * 2) + 2) // 2 * 2
    s = pygame.Surface((n, n))
    s.fill((0, 0, 0))
    c = n / 2
    for by in range(n // 2):
        for bx in range(n // 2):
            d = math.hypot(bx * 2 + 1 - c, by * 2 + 1 - c) / (n / 2)
            lv = int(clamp(1 - d, 0.0, 1.0) ** 1.2 * 3 + 0.4)     # 3 gradini netti, niente sfumatura
            if lv:
                k = (0.14, 0.42, 1.0)[min(3, lv) - 1] * forza       # anello esterno appena accennato
                tinta = mix(bordo, col, min(1.0, (1 - d) * 1.6))
                s.fill(tuple(int(ch * k) for ch in tinta), (bx * 2, by * 2, 2, 2))
    s = pygame.transform.scale(s, (n * 2, n * 2))
    return pygame.transform.smoothscale(s, (round(n * 4 / 3), round(n * 4 / 3)))


TONI = {"caldo": ((255, 214, 120), (250, 196, 100), (255, 226, 144)), "tenda": ((236, 166, 90),),
        "candela": ((255, 170, 78),), "freddo": ((190, 218, 255),), "lanterna": ((255, 240, 180),),
        "proiettore": ((224, 240, 255),)}


_cache = {}
_luce_mappa = {}                                        # quanta luce c'e' in ogni punto (per illuminare il personaggio)


def componi(vis):
    """(giorno, notte, luci) per l'insieme di fasi visibili (in cache: l'animazione le richiede piu' volte)."""
    chiave = tuple(vis)
    if chiave in _cache:
        return _cache[chiave]
    m = meta()
    base = risorse.immagine("img", "isola", "base.png")
    g0 = base.copy() if base.get_size() == (W, H) else pygame.transform.smoothscale(base, (W, H))
    in_cima = [c for c in vis if c in m.get("in_cima", [])]
    sopra = [c for c in vis if c in m.get("sopra_luce", [])]
    for c in [c for c in vis if c not in in_cima and c not in sopra] + in_cima:
        img, r = strato(c)
        if img is not None:
            g0.blit(img, r.topleft)
    giorno = g0.copy()
    lg = m.get("luce_giorno")
    if lg and lg.get("fase") in vis:
        img = risorse.immagine("img", "isola", "luce_giorno.png", alpha=True)
        if img is not None:
            giorno.blit(img, lg["rect"][:2])
    for c in sopra:
        img, r = strato(c)
        if img is not None:
            giorno.blit(img, r.topleft)
            g0.blit(img, r.topleft)
    luci = pygame.Surface((W, H))                       # bagliore: vetri accesi e lanterne (si accende gia' al tramonto)
    luci.fill((0, 0, 0))
    for L in m.get("luci", []):
        if not L["fase"] or L["fase"] in vis:
            a = _alone(L["r"], tuple(L.get("col", (255, 228, 154))), tuple(c * 2 // 3 for c in L.get("col", (232, 168, 64))))
            x, y = L["xy"]
            luci.blit(a, (int(x - a.get_width() / 2), int(y - a.get_height() / 2)), special_flags=pygame.BLEND_RGB_ADD)
    r = random.Random(11)                               # finestre accese (qualcuna resta spenta: case vive, non un albergo)
    accese, spente, tot = set(), {}, {}
    for F in m.get("finestre", []):
        tot[F["fase"]] = tot.get(F["fase"], 0) + 1
    for i, F in enumerate(m.get("finestre", [])):
        acceso = (r.random() < 0.82 or F.get("sempre") or F.get("px", 0) > 40) and not F.get("spenta")
        if not acceso and not F.get("spenta") and F["fase"] and spente.get(F["fase"], 0) + 1 > 0.4 * tot[F["fase"]]:
            acceso = True                               # mai piu' del 40% di finestre spente sulla stessa casa
        if not acceso:
            spente[F["fase"]] = spente.get(F["fase"], 0) + 1
        if (not F["fase"] or F["fase"] in vis) and acceso:
            accese.add(i)
            x, y, w, h = F["rect"]
            caldo = r.choice(TONI.get(F.get("tono", "caldo"), TONI["caldo"]))
            if F.get("dipinto"):                        # vetro dipinto: si colora dopo, sopra la notte finita
                continue
            v = risorse.immagine("img", "isola", "finestre", F["vetro"]) if F.get("vetro") else None
            if v is not None:                           # il vetro (grigio = quanto si accende), tinto col suo tono
                v = v.copy()
                v.fill(caldo, special_flags=pygame.BLEND_RGB_MULT)
                luci.blit(v, (x, y), special_flags=pygame.BLEND_RGB_ADD)
            else:
                luci.fill(caldo, (x, y, w, h), special_flags=pygame.BLEND_RGB_ADD)
    # pozze di luce: dove arriva la luce la notte riprende i colori veri (scaldati) di muri, strade e prato.
    # Si "cuociono" nell'immagine della notte: crescono col buio e valgono anche per chiesa e bancarelle.
    lm = pygame.Surface((W, H))
    lm.fill((0, 0, 0))
    for P in m.get("luce", []):
        if (P["fase"] and P["fase"] not in vis) or (P.get("finestra") is not None and P["finestra"] not in accese):
            continue
        img = risorse.immagine("img", "isola", "luce", P["file"])
        if img is not None:
            lm.blit(img, P["rect"][:2], special_flags=pygame.BLEND_RGB_MAX)
    caldo = g0.copy()
    caldo.fill((255, 236, 200), special_flags=pygame.BLEND_RGB_MULT)
    notte = notte_di(g0)
    caldo.blit(notte, (0, 0), special_flags=pygame.BLEND_RGB_SUB)   # quanto la luce "toglie" del buio, pixel per pixel
    caldo.blit(lm, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    notte.blit(caldo, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
    for P in m.get("luce_mult", []):                    # sotto i fanali rossi: meno blu, cosi' il rosso resta rosso
        if not P["fase"] or P["fase"] in vis:
            img = risorse.immagine("img", "isola", "luce", P["file"])
            if img is not None:
                notte.blit(img, P["rect"][:2], special_flags=pygame.BLEND_RGB_MULT)
    for i in sorted(accese):                            # vetri dipinti: di notte il vetro diventa il suo disegno acceso
        F = m["finestre"][i]                            # (luci = dipinto - notte, solo dentro il vetro: niente pannelli)
        if not F.get("dipinto"):
            continue
        d = risorse.immagine("img", "isola", "finestre", F["dipinto"])
        mk = risorse.immagine("img", "isola", "finestre", F["maschera"])
        if d is None or mk is None:
            continue
        x, y = F["rect"][:2]
        if F.get("montanti"):                           # montanti in controluce: legno scuro dipinto nella notte
            n_ = risorse.immagine("img", "isola", "finestre", F["montanti"], alpha=True)
            if n_ is not None:
                notte.blit(n_, (x, y))
        d = d.copy()
        d.blit(notte, (0, 0), pygame.Rect(x, y, d.get_width(), d.get_height()), special_flags=pygame.BLEND_RGB_SUB)
        d.blit(mk, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        luci.blit(d, (x, y), special_flags=pygame.BLEND_RGB_ADD)
        d.fill((46, 46, 46), special_flags=pygame.BLEND_RGB_MULT)   # +18%: a notte piena (luci x0,85) il vetro = la tavolozza
        luci.blit(d, (x, y), special_flags=pygame.BLEND_RGB_ADD)
    _luce_mappa[chiave] = lm
    if len(_cache) > 4:
        _cache.clear()
        for k in [k for k in _luce_mappa if k != chiave]:
            del _luce_mappa[k]
    _cache[chiave] = (giorno, notte, luci)
    return _cache[chiave]


class Costruzione:
    """Una fase che si costruisce: dal basso verso l'alto a blocchetti, con una riga di "luce fresca" sul fronte.
    k va da 0 (niente) a 1 (finita); la maschera si rifa' solo quando k avanza di un gradino (30 gradini)."""
    GRADINI = 30

    def __init__(self, cod):
        self.cod = cod
        self.img, self.rect = strato(cod)
        o = risorse.immagine("img", "isola", "ordine", fase(cod)["file"])
        self.ordine = o.convert() if o is not None else None
        self._g, self._img, self._pieni = -1, None, None

    def fotogramma(self, k):
        g = int(clamp(k, 0.0, 1.0) * self.GRADINI)
        if g != self._g:
            self._g = g
            if g >= self.GRADINI or self.ordine is None:
                self._img = self.img
            else:
                v = 1 + int(g / self.GRADINI * 251)
                fatto = pygame.mask.from_threshold(self.ordine, (0, 0, 0, 255), (v, v, v, 255))
                out = self.img.copy()
                out.blit(fatto.to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(0, 0, 0, 0)), (0, 0),
                         special_flags=pygame.BLEND_RGBA_MULT)
                if v > 14:                              # fronte della costruzione: pixel appena posati, un po' piu' chiari
                    prima = pygame.mask.from_threshold(self.ordine, (0, 0, 0, 255), (v - 14, v - 14, v - 14, 255))
                    fronte = fatto.copy()
                    fronte.erase(prima, (0, 0))
                    out.blit(fronte.to_surface(setcolor=(255, 244, 214, 120), unsetcolor=(0, 0, 0, 0)), (0, 0))
                self._img = out
        return self._img

    def punti_fronte(self, k, rng, n=3):
        """Qualche punto sul fronte della costruzione (per polvere e scintille): solo su pixel veri della fase,
        mai sul mare o sul vuoto del riquadro."""
        r = self.rect
        if self._pieni is None:
            m = pygame.mask.from_surface(self.img, 127) if self.img is not None else None
            def solido(x, y):                           # niente mare o schiuma (pixel azzurri) alla base dei moli
                c = self.img.get_at((x, y))
                return m.get_at((x, y)) and not (c.b > c.r + 15 and c.b >= c.g)
            self._pieni = [(x, y) for y in range(0, r.h, 3) for x in range(0, r.w, 3) if m is not None and solido(x, y)]
        y = (1 - clamp(k, 0, 1)) * r.h * 0.95
        vicini = [p for p in self._pieni if abs(p[1] - y) < 8] or self._pieni
        if not vicini:
            return [(r.centerx, r.centery)] * n
        return [(r.x + p[0] + rng.uniform(-1, 1), r.y + p[1] + rng.uniform(-2, 2)) for p in (rng.choice(vicini) for _ in range(n))]


class MappaIsola(M.MappaPorto):
    """Stessa vita della mappa di prima (luce, meteo, gabbiani, fumo, pioggia), sfondo = base + fasi visibili."""
    LUCI_DA, LUCI_SPAN, LUCI_MAX = 0.04, 0.30, 0.85         # al tramonto finestre e lampioni gia' accesi a meta' circa

    def __init__(self, app, prog, vis=None):
        self.app, self.prog = app, prog
        self.rng = random.Random(4242)
        self.m = meta()
        self.vis = list(fasi_visibili(prog) if vis is None else vis)
        self.diag = (NOTTE_MUL, NOTTE_ADD)
        self._componi()
        self.grigio = pygame.Surface((W, H))
        self.grigio.fill((62, 74, 92))
        self.nebbia = M._statico("nebbia", self._fai_nebbia)
        self.brina = pygame.Surface((W, H))
        self.brina.fill((214, 226, 244))
        self.cache, self.prossima_cache = pygame.Surface((W, H)), pygame.Surface((W, H))
        self._ultimo, self._banda, self._stato_banda, self._t_ricomp = None, None, None, -9.0
        self.t = 0.0
        self.k_pioggia = 1.0 if app.porto.meteo == "pioggia" else 0.0
        self.k_neve = 1.0 if app.porto.meteo == "neve" else 0.0
        self.stato = (0.0, 0.0, 0.0, 0.0, 0.0)
        self.oggetti, self.forzati = [], {}
        for d in self.m.get("davanti", []):              # chiesa e bancarelle davanti al personaggio che passa dietro
            img = risorse.immagine("img", "isola", "davanti", d["file"], alpha=True)
            if img is not None:
                x, y, w, h = d["rect"]
                self.oggetti.append({"file": d["nome"], "fase": d["fase"], "vis": d["fase"] in self.vis, "img": img,
                                     "img_n": notte_di(img), "att": img, "x": x, "y": y, "base_y": d["base_y"],
                                     "piede": [x, d["base_y"], x + w]})
        self._notte_oggetti()
        self.luci_k, self._k_luci = None, -1
        self.fr_mare = []
        self.nuvole = [[self.rng.uniform(-300, W), self.rng.uniform(60, H - 160), self.rng.uniform(8, 16),
                        M._statico(f"nuvola{i}", lambda i=i: self._ombra_nuvola(i)).copy(), -1] for i in range(3)]
        mare = self.m.get("mare") or [[60, 60], [W - 60, 60], [60, H - 60]]
        self.gabbiani = []
        for _ in range(4):
            cx, cy = mare[self.rng.randrange(len(mare))]
            self.gabbiani.append([cx, cy, self.rng.uniform(40, 80), self.rng.uniform(0, 6.28),
                                  self.rng.uniform(.25, .4) * self.rng.choice((-1, 1)), self.rng.uniform(0, 6.28)])
        self.sprite_gabbiano = [M._statico(f"gab{k}", lambda k=k: M._gabbiano_px(k)) for k in range(4)]
        self.ombra_gabbiano = M._sprite_morbido(20, 8, (10, 20, 30), 45)
        self.fumi, self.t_fumo, self._comignoli = [], 0.0, None
        self._bagliore = pygame.Surface((80, 80), pygame.SRCALPHA)
        self._sbuffo = [M._statico(f"sbuffo{r}", lambda r=r: M._sbuffo_px(r)) for r in (3, 4, 6, 7)]
        self.lucciole = []
        self._fasci = None
        self._riflessi, self._rifl_k = None, {}

    def _dopo_luci(self, s):
        """Riflessi delle luci sull'acqua: colonne di trattini che dondolano piano (4 fotogrammi, uno ogni 0,8 s: lento, niente sfarfallio),
        accese insieme alle finestre e alle lanterne. Sotto i trattini caldi e rossi l'acqua perde un po' di blu."""
        q = self._k_luci
        if self.luci_k is None or q <= 0:
            return
        if self._riflessi is None:
            def carica(f):
                return risorse.immagine("img", "isola", "riflessi", f)
            self._riflessi = [([carica(f) for f in R["file"]], [carica(f) for f in R["togli"]] if R.get("togli") else None,
                               R["rect"], R["fase"]) for R in self.m.get("riflessi", [])]
        for i, (fr, tg, rect, fase) in enumerate(self._riflessi):
            if fase and fase not in self.vis:
                continue
            j = int(self.t / 0.8 + i * 1.7) % len(fr)
            for tipo, lista, modo in ((1, tg, pygame.BLEND_RGB_SUB), (0, fr, pygame.BLEND_RGB_ADD)):
                if lista is None or lista[j] is None:
                    continue
                chiave = (i, j, q, tipo)
                img = self._rifl_k.get(chiave)
                if img is None:
                    if len(self._rifl_k) > 800:
                        self._rifl_k.clear()
                    img = lista[j].copy()
                    img.fill((int(255 * q / 32),) * 3, special_flags=pygame.BLEND_RGB_MULT)
                    self._rifl_k[chiave] = img
                s.blit(img, rect[:2], special_flags=modo)   # prima si toglie un po' di blu all'acqua, poi la luce

    def _componi(self):
        g, n, l = componi(self.vis)
        self.giorno, self.notte, self.luci = g.copy(), n.copy(), l.copy()
        self.dorato = self.giorno.copy()
        self.dorato.fill(M.DORATO_MULT, special_flags=pygame.BLEND_RGB_MULT)
        self.dorato.fill(M.DORATO_ADD, special_flags=pygame.BLEND_RGB_ADD)
        self._luci_rect = self._rettangoli_luce()
        self._k_luci = -1
        self._comignoli = None
        self.mappa_luce = _luce_mappa.get(tuple(self.vis))
        self._notte_oggetti()

    def _notte_oggetti(self):
        for o in getattr(self, "oggetti", []):          # chiesa e bancarelle: di notte con la stessa luce dello sfondo
            n = o["img"].copy()
            n.fill((0, 0, 0), special_flags=pygame.BLEND_RGB_MULT)
            n.blit(self.notte, (0, 0), pygame.Rect(o["x"], o["y"], *n.get_size()), special_flags=pygame.BLEND_RGB_ADD)
            o["img_n"] = n

    def luce_in(self, p):
        """0..1: quanta luce (lampioni, finestre) arriva nel punto p dello schermo."""
        lm = self.mappa_luce
        if lm is None:
            return 0.0
        x, y = int(p[0]), int(p[1])
        if not (0 <= x < W and 0 <= y < H):
            return 0.0
        c = lm.get_at((x, y))
        return max(c.r, c.g, c.b) / 255

    def con_fasi(self, vis):
        """Lo sfondo passa a un altro insieme di fasi (animazione "l'isola cresce")."""
        self.vis = list(vis)
        for o in self.oggetti:
            o["vis"] = o["fase"] in self.vis
        self._componi()
        if self._ultimo is not None:
            self._gradua_oggetti(self.stato)
        self.ridisegna_subito()

    def comignoli(self):
        if self._comignoli is None:
            self._comignoli = [c["xy"] for c in self.m.get("comignoli", []) if not c["fase"] or c["fase"] in self.vis]
        return self._comignoli

    def lanterna(self):
        x, y = self.m.get("lanterna", [240, 210])
        return x, y, "F03" not in self.vis              # prima del restauro della lanterna: solo un braciere

    def _fascio(self, s, k):
        """Fascio del faro di notte: fotogrammi in pixel art (uno ogni 15 gradi) che ruotano piano, con dissolvenza
        tra un fotogramma e il successivo (un giro ogni 12 s)."""
        lx, ly, fuoco = self.lanterna()
        fr = self.m.get("fascio") or []
        if fuoco or not fr:
            return super()._fascio(s, k)
        if self._fasci is None:
            self._fasci = [(risorse.immagine("img", "isola", "fascio", f["file"], alpha=True), f["rect"]) for f in fr]
        u = (self.t / 12.0) % 1.0 * len(fr)
        i, f = int(u) % len(fr), u - int(u)
        for j, a in ((i, math.cos(f * math.pi / 2)), ((i + 1) % len(fr), math.sin(f * math.pi / 2))):   # dissolvenza a potenza costante: a meta' passo il fascio non cala
            img, r = self._fasci[j]
            if img is not None and a * k > 0.02:
                img.set_alpha(int(255 * a * k))
                s.blit(img, r[:2])
