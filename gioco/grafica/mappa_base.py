"""La MAPPA dell'hub: il porto illustrato (stile diorama) che cresce con i progressi del paziente.

- Progressione IBRIDA: il borgo cresce con il punteggio totale; faro, cabina e porto container crescono anche con il
  proprio esercizio (navi salvate, giorni sbrinati, tonnellate). Il porto cambia "pezzo per pezzo" (vedi
  strumenti/prepara_mappa.py), quindi ogni seduta puo' aggiungere qualcosa.
- Giorno/notte e meteo seguono lo stesso orologio del gioco (app.porto: fase del giorno, sole/pioggia/neve).
- Vita: riflessi sul mare, ombre delle nuvole, gabbiani, fumo dai comignoli, fascio del faro di notte, pioggia e neve.

Prestazioni (Raspberry Pi 5): lo sfondo con luce e meteo e' ricomposto in cache al massimo 4 volte al secondo;
a ogni fotogramma si fa UN blit a schermo intero piu' pochi oggetti piccoli. Nessun numero casuale globale:
la grafica usa un generatore privato, cosi' non altera le meccaniche dei giochi.
"""
import json
import math
import os
import pygame
import random
from gioco.nucleo.config import DATI_DIR, H, W
from gioco.nucleo.utils import clamp, mix, smooth
from gioco.nucleo.dati import livello, SOGLIE
from gioco.grafica import risorse

ZONE = ("faro", "cabina", "container", "borgo")
GIOCO_ZONA = {"controllo": "faro", "relax": "cabina", "sereno": "container"}
NOMI_STADI = ["Approdo", "Primo molo", "Cala", "Borgo marinaro", "Porto di pietra", "Porto operoso", "Porto colorato", "Porto in festa"]
DORATO_MULT, DORATO_ADD = (255, 186, 132), (34, 12, 0)   # luce dell'ora d'oro (tramonto/alba)
FILE_VISTE = os.path.join(DATI_DIR, "mappa_viste.json")   # ultimo stato del porto visto da ogni utente (per l'animazione)


# ---------------------------------------------------------------- progressione
def _liv_continuo(score):
    i = max((k for k, v in enumerate(SOGLIE) if score >= v), default=0)
    f = 1.0 if i == len(SOGLIE) - 1 else (score - SOGLIE[i]) / (SOGLIE[i + 1] - SOGLIE[i])
    return i + clamp(f, 0.0, 1.0)


def progresso_zone(user):
    """Avanzamento continuo 0..7 di ogni zona. Borgo = livello globale; le altre zone = meta' globale, meta' proprio esercizio
    (il proprio esercizio conta come se il paziente facesse solo quello: stesso punteggio x3)."""
    lv, fr = livello(user)
    pg = min(7.0, lv + fr)
    pr = user["prog"]
    proprio = {"container": pr.get("tonnellate", 0) / 5, "faro": pr.get("navi", 0) * 6, "cabina": pr.get("giorni", 0) * 10}
    out = {"borgo": round(pg, 3)}
    for z, c in proprio.items():
        out[z] = round(min(7.0, 0.5 * pg + 0.5 * min(7.0, _liv_continuo(3 * c))), 3)
    return out


def carica_viste():
    try:
        with open(FILE_VISTE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def dimentica_vista(nome):
    """Utente eliminato: via anche il suo ultimo porto visto (un nuovo utente con lo stesso nome riparte da capo)."""
    d = carica_viste()
    if d.pop(nome, None) is None:
        return
    try:
        with open(FILE_VISTE + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1, ensure_ascii=False)
        os.replace(FILE_VISTE + ".tmp", FILE_VISTE)
    except Exception as ex:
        print("Errore nel salvataggio di", FILE_VISTE, ":", ex)


def salva_vista(nome, prog):
    d = carica_viste()
    d[nome] = prog
    try:
        os.makedirs(os.path.dirname(FILE_VISTE), exist_ok=True)
        with open(FILE_VISTE + ".tmp", "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1, ensure_ascii=False)
        os.replace(FILE_VISTE + ".tmp", FILE_VISTE)
    except Exception as ex:
        print("Non riesco a salvare", FILE_VISTE, ex)


# ---------------------------------------------------------------- composizione del porto
def meta():
    return risorse.dati_json("img", "mappa", "mappa.json")


_disp = None


def disponibile():
    """True se ci sono TUTTI i file della mappa (altrimenti l'hub usa la versione classica: la seduta non si blocca mai)."""
    global _disp
    if _disp is None:
        m = meta()
        _disp = bool(m and m.get("stile") == "G" and m.get("sentieri") and all(
            risorse.esiste("img", "mappa", f"{gn}_S{k}.png") for k in range(8) for gn in ("giorno", "notte", "luci")))
    return _disp


def stadio_zona(prog, z):
    return int(min(7, max(0.0, prog.get(z, 0.0))))


def visibile(p, prog):
    """Un pezzo (transizione k -> k+1) si vede quando la sua zona e' allo stadio k e ha superato la soglia del pezzo."""
    pz = prog.get(p["zona"], 0.0)
    return stadio_zona(prog, p["zona"]) == p["k"] and pz - p["k"] + 1e-9 >= p["soglia"]


_ROTTE = set()                                          # illustrazioni illeggibili (file rovinati): non si riprovano


STRATI = ("giorno", "notte", "luci")                    # sfondo di giorno, di notte, e luci da sommare (finestre, lanterne)


def _stadio_img(notte, k):
    """Illustrazione dello stadio k (notte: False/True, oppure il nome dello strato). Se il file e' rovinato si usa lo
    stadio leggibile piu' vicino (e, in mancanza di tutto, un fondo blu o nero): un'immagine guasta non chiude il gioco."""
    strato = notte if isinstance(notte, str) else ("notte" if notte else "giorno")
    for fase in ((strato, "giorno") if strato == "notte" else (strato,)):
        for j in sorted(range(8), key=lambda q: (abs(q - k), q)):
            nome = f"{fase}_S{j}.png"
            if nome in _ROTTE:
                continue
            im = risorse.immagine("img", "mappa", nome)
            if im is not None:
                return im
            _ROTTE.add(nome)
    vuoto = pygame.Surface((W, H))
    vuoto.fill((0, 0, 0) if strato == "luci" else (28, 62, 92))
    return vuoto


def _ritaglia(stadio, rect, file_maschera, notte):
    x, y, w, h = rect
    src = _stadio_img(notte, stadio)
    maschera = risorse.immagine("img", "mappa", *file_maschera, alpha=True)
    pz = pygame.Surface((w, h), pygame.SRCALPHA)
    pz.blit(src, (0, 0), pygame.Rect(x, y, w, h))
    if maschera is not None:
        pz.blit(maschera, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return pz


def ritaglio(p, notte=False):
    """Il pezzo p ritagliato dallo stadio k+1 con i bordi sfumati (Surface con alpha)."""
    return _ritaglia(p["k"] + 1, p["rect"], ("pezzi", f"{p['k']}_{p['n']}.png"), notte)


_cache_comp = {}


def componi(prog, escludi=()):
    """Sfondo giorno, notte e luci del porto per un dato avanzamento delle zone (in cache).
    Base = stadio del borgo; ogni altra zona prende la propria illustrazione (maschera sfumata); poi i pezzi gia' sbloccati
    della transizione in corso di ogni zona. Agli stadi interi il porto coincide esattamente con l'illustrazione."""
    chiave = (tuple(sorted(prog.items())), tuple(escludi))
    if chiave in _cache_comp:
        return _cache_comp[chiave]
    m = meta()
    kb = stadio_zona(prog, "borgo")
    out = []
    for notte in STRATI:
        base = _stadio_img(notte, kb).copy()
        for z in m.get("zone", []):
            kz = stadio_zona(prog, z["nome"])
            if kz != kb:
                base.blit(_ritaglia(kz, z["rect"], (f"zona_{z['nome']}.png",), notte), z["rect"][:2])
        for p in sorted(m["pezzi"], key=lambda q: (q["k"], q["soglia"])):
            if visibile(p, prog) and (p["k"], p["n"]) not in escludi:
                base.blit(ritaglio(p, notte), p["rect"][:2])
        out.append(base)
    if len(_cache_comp) > 6:
        _cache_comp.clear()
    _cache_comp[chiave] = tuple(out)
    return _cache_comp[chiave]


def nuovi_pezzi(vecchio, nuovo):
    """Pezzi comparsi passando da `vecchio` a `nuovo` nella stessa transizione (per l'animazione "il porto cresce").
    Se una zona ha cambiato stadio, restituisce anche il cambio di stadio (zona intera)."""
    pezzi = [p for p in sorted(meta()["pezzi"], key=lambda q: (q["k"], q["soglia"])) if visibile(p, nuovo) and not visibile(p, vecchio)]
    salti = [z for z in ZONE if stadio_zona(nuovo, z) > stadio_zona(vecchio, z)]
    return pezzi, salti


def stadio_di(prog):
    return int(min(7, prog["borgo"]))


_transizioni = {}


def avanzamento_visivo(prog, z):
    """(frazione 0..1, completo) verso il prossimo cambiamento VISIBILE della zona z.
    Se tra due stadi una zona non cambia (nessun pezzo), la barretta non lo promette: misura fino al cambiamento dopo.
    completo = True quando nella zona non cambiera' piu' nulla."""
    if z not in _transizioni:
        _transizioni[z] = sorted({p["k"] for p in meta()["pezzi"] if p["zona"] == z})
    pz = prog.get(z, 0.0) + 1e-9
    prossime = [k for k in _transizioni[z] if k + 1 > pz]
    if not prossime:
        return 1.0, True
    b = prossime[0] + 1
    a = max([k + 1 for k in _transizioni[z] if k + 1 <= pz], default=0)
    return clamp((pz - a) / (b - a), 0.0, 1.0), False


# ---------------------------------------------------------------- il mondo vivo
def _sprite_morbido(w, h, col, a_max):
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    for k in range(6):
        rr = pygame.Rect(0, 0, w * (1 - k * .15), h * (1 - k * .15))
        rr.center = (w / 2, h / 2)
        pygame.draw.ellipse(s, (*col, int(a_max * (k + 1) / 6)), rr)
    return s


_STATICI = {}                                           # sprite che non cambiano mai: preparati una volta sola


def _alone_lucciola_px():
    """Alone della lucciola fatto di pixel 2x2: croce tenue + diagonali piu' tenui (niente sfumature morbide)."""
    a = pygame.Surface((10, 10), pygame.SRCALPHA)
    for (dx, dy), al in (((0, -2), 110), ((0, 2), 110), ((-2, 0), 110), ((2, 0), 110),
                         ((-2, -2), 45), ((2, -2), 45), ((-2, 2), 45), ((2, 2), 45),
                         ((0, -4), 40), ((0, 4), 40), ((-4, 0), 40), ((4, 0), 40)):
        a.fill((190, 255, 110, al), (4 + dx, 4 + dy, 2, 2))
    return a


def _statico(nome, fabbrica):
    if nome not in _STATICI:
        _STATICI[nome] = fabbrica()
    return _STATICI[nome]


# ---------------------------------------------------------------- oggetti verticali, sentieri e luoghi (stile G)
def oggetto_visibile(o, prog):
    """Un oggetto (lampione, albero, gru...) c'e' dallo stadio `da` allo stadio `a` della sua zona; nella transizione
    precedente compare alla sua soglia, in quella dopo sparisce quando arriva chi lo sostituisce (`via`)."""
    pz = prog.get(o["zona"], 0.0)
    k = stadio_zona(prog, o["zona"])
    fr = pz - k + 1e-9
    if o["da"] <= k <= o["a"]:
        return not (k == o["a"] and k < 7 and fr >= o.get("via", 1.0))
    return k == o["da"] - 1 and fr >= o.get("soglia", 1.0)


def casa(prog):
    return tuple(meta()["casa"][str(stadio_zona(prog, "borgo"))][:2])


def nodo(prog, g):
    return tuple(meta()["nodi"][g][str(stadio_zona(prog, GIOCO_ZONA[g]))][:2])


def sentiero(prog, g):
    """Il sentiero dalla piazza al luogo del gioco g, gia' calcolato per gli stadi attuali di borgo e zona (aggira
    lampioni, alberi e container: il personaggio non ci passa sopra)."""
    s = meta()["sentieri"][g]
    return s.get(f"{stadio_zona(prog, 'borgo')},{stadio_zona(prog, GIOCO_ZONA[g])}") or [list(casa(prog)), list(nodo(prog, g))]


def _lerp_fill(sf, a, col):
    """sf -> sf * (1 - a) + col * a, solo sui colori (l'alpha resta): due fill, niente numpy."""
    if a <= 0.004:
        return
    k = int(255 * (1 - a))
    sf.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
    sf.fill(tuple(int(c * a) for c in col), special_flags=pygame.BLEND_RGB_ADD)


def gradua(img, st, notte_img=None, diag=None):
    """Applica a uno sprite la STESSA luce dello sfondo (ora d'oro, notte, pioggia, neve, foschia).
    notte_img: lo sprite gia' "di notte" (oggetti); altrimenti si usa la notte per canale `diag` (personaggio)."""
    buio, calore, pioggia, nebbia, neve = st
    out = img.copy()
    a = min(1.0, calore * 1.05) * (1 - buio)
    if a > 0.01:
        out.fill(tuple(int((1 - a) * 255 + a * m) for m in DORATO_MULT), special_flags=pygame.BLEND_RGB_MULT)
        out.fill(tuple(int(a * c) for c in DORATO_ADD), special_flags=pygame.BLEND_RGB_ADD)
    a = min(1.0, buio * 1.08)
    if a > 0.01:
        k = int(255 * (1 - a))
        if notte_img is not None:
            n = notte_img.copy()
            n.fill((int(255 * a),) * 3, special_flags=pygame.BLEND_RGB_MULT)
            out.fill((k, k, k), special_flags=pygame.BLEND_RGB_MULT)
            out.blit(n, (0, 0), special_flags=pygame.BLEND_RGB_ADD)
        else:
            mul, add = diag or ((75, 98, 141), (1, 1, 10))
            out.fill(tuple(int(k + a * m) for m in mul), special_flags=pygame.BLEND_RGB_MULT)
            out.fill(tuple(int(a * c) for c in add), special_flags=pygame.BLEND_RGB_ADD)
    _lerp_fill(out, 125 * pioggia * (1 - 0.5 * buio) / 255, (62, 74, 92))
    _lerp_fill(out, 80 * neve * (1 - 0.6 * buio) / 255, (214, 226, 244))
    _lerp_fill(out, 0.22 * nebbia, (236, 240, 246))
    return out


def _px_sprite(w, h, disegna):
    """Sprite piccolo disegnato a doppia risoluzione e rimpicciolito con media: bordi morbidi (alta definizione)."""
    s = pygame.Surface((w * 4, h * 4), pygame.SRCALPHA)
    disegna(s)
    return pygame.transform.smoothscale(s, (w * 2, h * 2))


def _gabbiano_px(fase):
    al = (-2, 0, 2, 0)[fase]

    def d(s):
        for col, dy, sp in (((70, 80, 92), 3, 6), ((250, 250, 252), 0, 5)):
            pts = [(4 + u * 4, (v + dy / 4) * 4) for u, v in ((0, 4 - al), (3, 3 - al / 2), (6, 4), (9, 3 - al / 2), (12, 4 - al))]
            pygame.draw.lines(s, col, False, pts, sp)
        pygame.draw.circle(s, (250, 250, 252), (28, 17), 4)
    return _px_sprite(15, 8, d)


def _sbuffo_px(r):
    def d(s):
        pygame.draw.circle(s, (226, 228, 234, 200), (4 * r + 4, 4 * r + 4), 4 * r)
        pygame.draw.circle(s, (246, 246, 250, 230), (4 * r, 4 * r), max(4, 4 * r - 8))
    return _px_sprite(2 * r + 3, 2 * r + 3, d)


LUCCIOLE = False                                         # valutazione: lucciole al crepuscolo (vedi LEGGIMI). Spente.
FPS_MARE = 2                                             # il mare si anima a scatti lenti (sotto i 3 Hz): calmo, non stanca
INTENSITA_MARE = 0.55                                    # luccichii e schiuma tenui: si notano ma non stancano l'occhio


class MappaPorto:
    LUCI_DA, LUCI_SPAN, LUCI_MAX = 0.12, 0.55, 0.8         # luci della sera: da che buio si accendono, in quanto, fino a quanto
    BANDE = 4                                           # la ricomposizione e' spalmata su 4 fotogrammi (niente scatti)
    PAUSA_MIN = 0.25                                    # e non piu' di 4 volte al secondo

    def __init__(self, app, prog, escludi=()):
        self.app, self.prog = app, prog
        self.rng = random.Random(4242)
        self.m = meta()
        g, n, l = componi(prog, escludi)
        self.giorno, self.notte, self.luci = g.copy(), n.copy(), l.copy()   # copie: la cache condivisa non si tocca
        self.dorato = self.giorno.copy()
        self.dorato.fill(DORATO_MULT, special_flags=pygame.BLEND_RGB_MULT)
        self.dorato.fill(DORATO_ADD, special_flags=pygame.BLEND_RGB_ADD)
        self.grigio = pygame.Surface((W, H))
        self.grigio.fill((62, 74, 92))
        self.nebbia = _statico("nebbia", self._fai_nebbia)       # condivisa: l'alpha si imposta subito prima di ogni uso
        self.brina = pygame.Surface((W, H))                      # velo freddo quando nevica (l'isola non resta "estiva")
        self.brina.fill((214, 226, 244))
        self.cache, self.prossima_cache = pygame.Surface((W, H)), pygame.Surface((W, H))
        self._ultimo, self._banda, self._stato_banda, self._t_ricomp = None, None, None, -9.0
        self.t = 0.0
        self.k_pioggia = 1.0 if app.porto.meteo == "pioggia" else 0.0
        self.k_neve = 1.0 if app.porto.meteo == "neve" else 0.0
        self.diag = self.m.get("notte_diagonale")
        self.stato = (0.0, 0.0, 0.0, 0.0, 0.0)
        # oggetti verticali (ordinati in profondita' insieme al personaggio)
        self.oggetti = []
        for o in self.m.get("oggetti", []):
            img = risorse.immagine("img", "mappa", "oggetti", o["file"], alpha=True)
            if img is None:
                continue
            nt = risorse.immagine("img", "mappa", "oggetti", o["file"].replace(".png", "_n.png"), alpha=True)
            self.oggetti.append(dict(o, img=img, img_n=nt, vis=oggetto_visibile(o, prog), att=img))
        self.forzati = {}                                         # animazione "il porto cresce": oggetti mostrati/nascosti
        self._luci_rect = self._rettangoli_luce()
        self.luci_k, self._k_luci = None, -1
        # mare animato (luccichii + schiuma sulla costa), preparato un fotogramma alla volta
        self.fr_mare = [None] * int(self.m.get("fotogrammi_mare", 0))
        self._acqua = None
        self._a_mare = -1
        self.nuvole = [[self.rng.uniform(-300, W), self.rng.uniform(60, H - 160), self.rng.uniform(8, 16),
                        _statico(f"nuvola{i}", lambda i=i: self._ombra_nuvola(i)).copy(), -1] for i in range(3)]
        mare = self.m["mare"]
        lontani = [p for p in mare if p[1] < 150 or p[1] > 610] or mare      # i gabbiani volano sul mare aperto
        self.gabbiani = []
        for _ in range(4):
            cx, cy = lontani[self.rng.randrange(len(lontani))]
            self.gabbiani.append([cx, cy, self.rng.uniform(40, 80), self.rng.uniform(0, 6.28),
                                  self.rng.uniform(.25, .4) * self.rng.choice((-1, 1)), self.rng.uniform(0, 6.28)])
        self.sprite_gabbiano = [_statico(f"gab{k}", lambda k=k: _gabbiano_px(k)) for k in range(4)]
        self.ombra_gabbiano = _sprite_morbido(20, 8, (10, 20, 30), 45)
        self.fumi = []
        self.t_fumo = 0.0
        self._comignoli = None
        self.fascio = pygame.Surface((900, 520), pygame.SRCALPHA)
        self._bagliore = pygame.Surface((80, 80), pygame.SRCALPHA)
        self._sbuffo = [_statico(f"sbuffo{r}", lambda r=r: _sbuffo_px(r)) for r in (3, 4, 6, 7)]
        self.lucciole = []
        if LUCCIOLE:
            pts = self.m.get("lucciole", {}).get(str(stadio_zona(prog, "borgo")), [])
            for _ in range(min(26, len(pts))):
                x, y = pts[self.rng.randrange(len(pts))]
                self.lucciole.append([x, y, x, y, self.rng.uniform(0, 6.28), self.rng.uniform(2.5, 5.0)])

    # --- preparazione ---
    def _fai_nebbia(self):
        """Foschia del mattino in pixel art: banchi bassi e lunghi (piu' fitti in basso, sul mare e nelle valli),
        densita' accumulata su una griglia di blocchi 4x4 e resa a 4 gradini con retino (niente sfumature morbide)."""
        B, gw, gh = 4, W // 4, H // 4
        r = random.Random(9)
        den = [[0.0] * gw for _ in range(gh)]
        for _ in range(22):
            cx, cy = r.uniform(-60, gw + 60), r.uniform(gh * 0.25, gh * 1.05)
            rx, ry = r.uniform(60, 130), r.uniform(9, 18)
            for y in range(max(0, int(cy - ry)), min(gh, int(cy + ry) + 1)):
                dy = ((y - cy) / ry) ** 2
                for x in range(max(0, int(cx - rx)), min(gw, int(cx + rx) + 1)):
                    d = dy + ((x - cx) / rx) ** 2
                    if d < 1:
                        den[y][x] += (1 - d) * 0.7
        bayer = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))
        s = pygame.Surface((gw, gh), pygame.SRCALPHA)
        s.fill((0, 0, 0, 0))
        for y in range(gh):
            sale = 0.35 + 0.65 * y / gh                          # in alto (colline) piu' rada, in basso piu' fitta
            for x in range(gw):
                v = min(1.0, den[y][x] * sale) * 4 + (bayer[y % 4][x % 4] + 0.5) / 16 - 0.5
                lv = max(0, min(4, int(v + 0.5)))
                if lv:
                    s.set_at((x, y), (218, 228, 238, (0, 46, 84, 118, 150)[lv]))
        return pygame.transform.scale(s, (gw * B, gh * B))

    def _ombra_nuvola(self, i):
        w, h = 460 + 80 * i, 220 + 30 * i
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        r = random.Random(30 + i)
        for _ in range(9):
            cx, cy, rad = r.uniform(.25, .75) * w, r.uniform(.35, .65) * h, r.uniform(.18, .3) * w
            for k in range(5):
                rr = pygame.Rect(0, 0, rad * 2 * (1 - k * .16), rad * (1 - k * .16))
                rr.center = (cx, cy)
                pygame.draw.ellipse(s, (20, 30, 45, 7), rr)
        return s

    def _rettangoli_luce(self):
        """Dove lo strato delle luci non e' nero: si somma solo li' (pochi riquadri, non tutto lo schermo)."""
        try:
            m = pygame.mask.from_threshold(self.luci, (0, 0, 0), (10, 10, 10, 255))
            m.invert()
            rr = [r.inflate(6, 6).clip(pygame.Rect(0, 0, W, H)) for r in m.get_bounding_rects()]
            unito = True                                 # riquadri che si toccano: uniti (sommare due volte = luce bruciata)
            while unito:
                unito = False
                for i in range(len(rr)):
                    for j in range(i + 1, len(rr)):
                        if rr[i].colliderect(rr[j]):
                            rr[i] = rr[i].union(rr.pop(j))
                            unito = True
                            break
                    if unito:
                        break
            return rr
        except Exception:
            return [pygame.Rect(0, 0, W, H)]

    def _acqua_composta(self):
        """Maschera dell'acqua per gli stadi attuali (borgo + zone), a piena risoluzione."""
        kb = stadio_zona(self.prog, "borgo")
        base = risorse.immagine("img", "mappa", "mare", f"acqua_S{kb}.png", alpha=True)
        if base is None:
            return None
        base = base.copy()
        for z in self.m.get("zone", []):
            kz = stadio_zona(self.prog, z["nome"])
            fuori = risorse.immagine("img", "mappa", "mare", f"fuori_{z['nome']}.png", alpha=True)
            dentro = risorse.immagine("img", "mappa", "mare", f"zona_{z['nome']}.png", alpha=True)
            altra = risorse.immagine("img", "mappa", "mare", f"acqua_S{kz}.png", alpha=True)
            if kz != kb and fuori and dentro and altra:
                base.blit(fuori, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                a = altra.copy()
                a.blit(dentro, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                base.blit(a, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
        return base

    def _fotogramma_mare(self, f):
        if self._acqua is None:
            self._acqua = self._acqua_composta() or False
        luc = risorse.immagine("img", "mappa", "mare", f"luccichio_{f}.png", alpha=True)
        if not self._acqua or luc is None:
            return False
        fr = luc.copy()
        fr.blit(self._acqua, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        kb = stadio_zona(self.prog, "borgo")
        sch = risorse.immagine("img", "mappa", "mare", f"schiuma_S{kb}_{f}.png", alpha=True)
        if sch is not None:
            sch = sch.copy()
            for z in self.m.get("zone", []):
                kz = stadio_zona(self.prog, z["nome"])
                altra = risorse.immagine("img", "mappa", "mare", f"schiuma_S{kz}_{f}.png", alpha=True)
                if kz != kb and altra is not None:
                    sch.blit(risorse.immagine("img", "mappa", "mare", f"fuori_{z['nome']}.png", alpha=True), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                    a = altra.copy()
                    a.blit(risorse.immagine("img", "mappa", "mare", f"zona_{z['nome']}.png", alpha=True), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                    sch.blit(a, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
            fr.blit(sch, (0, 0))
        return fr if fr.get_size() == (W, H) else pygame.transform.smoothscale(fr, (W, H))

    # --- luce e meteo (in cache) ---
    def stato_luce(self):
        p = self.app.porto
        zen, hor, buio, calore = p.cielo
        nebbia = smooth(1 - abs(p.fase - 0.05) / 0.09) * 0.8 if p.fase < 0.14 else 0.0   # foschia del primo mattino
        calore *= 1 - 0.65 * nebbia                       # alba nella foschia: luce pallida e fresca, non un tramonto dorato
        return buio, calore, self.k_pioggia, nebbia, self.k_neve

    def ridisegna_subito(self):
        self._ultimo = None

    def _ricomponi(self, buio, calore, pioggia, nebbia, neve, banda=None):
        """Ricompone lo sfondo con luce e meteo. banda=None: tutto subito; banda=i: solo la striscia i di BANDE."""
        c = self.prossima_cache
        if banda is None:
            area = pygame.Rect(0, 0, W, H)
        else:
            h = H // self.BANDE
            area = pygame.Rect(0, banda * h, W, H - banda * h if banda == self.BANDE - 1 else h)
        c.blit(self.giorno, area.topleft, area)
        if calore * (1 - buio) > 0.01:
            self.dorato.set_alpha(int(255 * min(1, calore * 1.05) * (1 - buio)))
            c.blit(self.dorato, area.topleft, area)
        if buio > 0.01:
            self.notte.set_alpha(int(255 * min(1.0, buio * 1.08)))
            c.blit(self.notte, area.topleft, area)
        if pioggia > 0.01:
            self.grigio.set_alpha(int(92 * pioggia * (1 - 0.5 * buio)))
            c.blit(self.grigio, area.topleft, area)
        if neve > 0.01:
            self.brina.set_alpha(int(56 * neve * (1 - 0.85 * buio)))
            c.blit(self.brina, area.topleft, area)
        if nebbia > 0.01:
            self.nebbia.set_alpha(int(255 * nebbia))
            c.blit(self.nebbia, area.topleft, area)
        c.blit(self.app.vig, area.topleft, area)

    def _gradua_oggetti(self, st):
        """Gli oggetti prendono la stessa luce dello sfondo (si rifa' solo quando la luce cambia)."""
        self.stato = st
        for o in self.oggetti:
            if self._visibile(o):
                o["att"] = gradua(o["img"], st, o["img_n"])
        k = clamp((st[0] - self.LUCI_DA) / self.LUCI_SPAN, 0.0, 1.0) * self.LUCI_MAX * (1 - 0.6 * st[3])   # col mattino si spengono
        q = int(k * 32)
        if q != self._k_luci:
            self._k_luci = q
            if q:
                self.luci_k = self.luci.copy()
                self.luci_k.fill((int(255 * q / 32),) * 3, special_flags=pygame.BLEND_RGB_MULT)
            else:
                self.luci_k = None

    def _dopo_luci(self, s):
        """Dopo le luci della notte (le mappe che hanno riflessi sull'acqua li disegnano qui)."""

    def _visibile(self, o):
        return self.forzati.get(o["file"], o["vis"])

    def mostra_oggetti(self, rect, prog_finale, k=1.0):
        """Animazione "il porto cresce": dentro rect gli oggetti passano allo stato del porto finale."""
        for o in self.oggetti:
            cx, cy = (o["piede"][0] + o["piede"][2]) / 2, o["base_y"]
            if rect.collidepoint(cx, cy):
                nuovo = oggetto_visibile(o, prog_finale)
                if nuovo != o["vis"] and k >= 1:
                    self.forzati[o["file"]] = nuovo
                    if nuovo:
                        o["att"] = gradua(o["img"], self.stato, o["img_n"])

    def aggiorna(self, dt):
        self.t += dt
        p = self.app.porto
        self.k_pioggia += clamp((1.0 if p.meteo == "pioggia" else 0.0) - self.k_pioggia, -dt / 4, dt / 4)
        self.k_neve += clamp((1.0 if p.meteo == "neve" else 0.0) - self.k_neve, -dt / 4, dt / 4)
        for n in self.nuvole:
            n[0] += n[2] * dt
            if n[0] > W + 60:
                n[0], n[1] = -n[3].get_width() - 40, self.rng.uniform(40, H - 200)
        for g in self.gabbiani:
            g[3] += g[4] * dt
            g[5] += dt * 6
        self.t_fumo -= dt                               # fumo dai comignoli
        if self.t_fumo <= 0:
            self.t_fumo = 0.35
            for cx, cy in self.comignoli():
                self.fumi.append([cx + self.rng.uniform(-2, 2), cy, self.rng.uniform(6, 12), -self.rng.uniform(10, 16), 0.0, self.rng.uniform(2.6, 3.6)])
        for f in self.fumi:
            f[0] += f[2] * dt
            f[1] += f[3] * dt
            f[4] += dt
        self.fumi = [f for f in self.fumi if f[4] < f[5]]
        for l in self.lucciole:                          # volo lento attorno al punto di partenza
            l[4] += dt
            l[0] = l[2] + 14 * math.sin(l[4] * 0.6 + l[5]) + 6 * math.sin(l[4] * 1.7)
            l[1] = l[3] + 9 * math.sin(l[4] * 0.45 + 2 * l[5]) - 6

    def comignoli(self):
        c = self.m.get("comignoli", [])
        if not isinstance(c, dict):
            return c
        if self._comignoli is None:
            self._comignoli = [xy[:2] for z, per_stadio in c.items() for xy in per_stadio.get(str(stadio_zona(self.prog, z)), [])]
        return self._comignoli

    def lanterna(self):
        """(x, y, fuoco): fuoco = True se allo stadio attuale c'e' solo un braciere (niente fascio rotante)."""
        lt = self.m.get("lanterna", [243, 197])
        if isinstance(lt, dict):
            lt = lt.get(str(stadio_zona(self.prog, "faro")), [243, 197])
        return lt[0], lt[1], len(lt) > 2 and lt[2] == "fuoco"

    # --- disegno ---
    def disegna(self, s, suolo=None, attori=()):
        """Sfondo, mare animato, `suolo` (cose a terra dell'hub), poi oggetti e `attori` [(base_y, disegna(s))] ordinati
        in profondita' (chi ha la base piu' in alto sta dietro), luci della notte, fumo, gabbiani, faro, pioggia."""
        st = self.stato_luce()
        buio, calore, pioggia, nebbia, neve = st
        q = tuple(round(v * 64) for v in st)
        if self._ultimo is None:                                  # primo disegno: subito, tutto intero
            self._ultimo, self._stato_banda, self._banda, self._t_ricomp = q, st, None, self.t
            self._ricomponi(*st)
            self.cache, self.prossima_cache = self.prossima_cache, self.cache
            self._gradua_oggetti(st)
        elif self._banda is None and q != self._ultimo and self.t - self._t_ricomp >= self.PAUSA_MIN:
            self._ultimo, self._stato_banda, self._banda, self._t_ricomp = q, st, 0, self.t   # luce cambiata: si ricompone a bande
        if self._banda is not None:
            self._ricomponi(*self._stato_banda, banda=self._banda)
            self._banda += 1
            if self._banda >= self.BANDE:
                self.cache, self.prossima_cache, self._banda = self.prossima_cache, self.cache, None
                self._gradua_oggetti(self._stato_banda)
        s.blit(self.cache, (0, 0))
        if self.fr_mare:                                          # mare: luccichii e schiuma che arriva a riva
            i = int(self.t * FPS_MARE) % len(self.fr_mare)
            if self.fr_mare[i] is None:
                self.fr_mare[i] = self._fotogramma_mare(i)
            fr = self.fr_mare[i]
            if fr:
                a = int(255 * INTENSITA_MARE * (1 - 0.7 * buio) * (1 - 0.35 * pioggia))   # di notte schiuma tenue (non bianca)
                if a != self._a_mare:
                    for f_ in self.fr_mare:
                        if f_:
                            f_.set_alpha(a)
                    self._a_mare = a
                s.blit(fr, (0, 0))
        if suolo:
            suolo(s)
        el = [(o["base_y"], 0, i) for i, o in enumerate(self.oggetti) if self._visibile(o)]
        el += [(by, 1, i) for i, (by, _) in enumerate(attori)]
        for by, tipo, i in sorted(el):
            if tipo == 0:
                o = self.oggetti[i]
                s.blit(o["att"], (o["x"], o["y"]))
            else:
                attori[i][1](s)
        if self.luci_k is not None:                               # luci della notte: finestre, lanterne (anche sul personaggio)
            for r in self._luci_rect:
                s.blit(self.luci_k, r.topleft, r, special_flags=pygame.BLEND_RGB_ADD)
            self._dopo_luci(s)
        k_omb = (1 - buio) * (1 - pioggia)                       # ombre delle nuvole (solo col sole, di giorno)
        if k_omb > 0.15:
            a = int(255 * k_omb) // 16 * 16
            for n in self.nuvole:
                if n[4] != a:
                    n[3].set_alpha(a)
                    n[4] = a
                s.blit(n[3], (int(n[0]), int(n[1])))
        q_f = int(buio * 12 + 0.5), int(calore * (1 - buio) * 6 + 0.5)   # fumo: stessa luce del cielo (di sera non resta bianco)
        for x, y, vx, vy, age, life in self.fumi:                # fumo
            u = age / life
            img = self._sbuffo_luce(min(3, int(u * 4)), q_f)
            img.set_alpha(int(150 * (1 - u) * (1 - 0.35 * buio)))
            s.blit(img, (int(x - img.get_width() / 2), int(y - img.get_height() / 2)))
        if buio < 0.55 and pioggia < 0.15:                       # gabbiani sul mare aperto, con un'ombra lieve sull'acqua
            for cx, cy, r, ang, v, fl in self.gabbiani:
                x, y = cx + math.cos(ang) * r, cy + math.sin(ang) * r * .5
                s.blit(self.ombra_gabbiano, (x + 8, y + 26))
                s.blit(self.sprite_gabbiano[int(fl) % 4], (int(x - 15), int(y - 8)))
        if self.lucciole and 0.25 < buio and pioggia < 0.2 and neve < 0.2:
            self._lucciole(s, min(1.0, (buio - 0.25) / 0.3))
        if buio > 0.3:                                           # fascio del faro: lento (1 giro ogni 10 s) e morbido
            self._fascio(s, (buio - 0.3) / 0.7)
        p = self.app.porto
        if pioggia > 0.05 and p.meteo == "pioggia":              # pioggia: trattini pixel art (2 px, senza sfumature)
            col = mix((178, 198, 218), (120, 146, 184), buio)
            for i in range(0, len(p.particles), 3):
                x, y, vx, vy, _ = p.particles[i]
                x, y = int(x) // 2 * 2, int(y) // 2 * 2
                pygame.draw.line(s, col, (x, y), (int(x + vx * .022) // 2 * 2, int(y + vy * .022) // 2 * 2), 2)
        if self.k_neve > 0.05 and p.meteo == "neve":             # neve: fiocchi quadrati, piu' tenui di notte
            col = mix((250, 252, 255), (186, 202, 230), min(1.0, buio * 0.9))
            for x, y, vx, vy, r in p.particles:
                n = 2 if r < 2.5 else 3
                s.fill(col, (int(x) // 2 * 2, int(y) // 2 * 2, n, n))

    def _sbuffo_luce(self, i, q):
        """Sbuffo di fumo colorato dalla luce del momento: bianco di giorno, dorato al tramonto, grigio-blu di notte."""
        c = self.__dict__.setdefault("_sbuffi_luce", {})
        if (i, q) not in c:
            b, d = q[0] / 12, q[1] / 6
            col = mix(mix((255, 255, 255), (255, 214, 170), d), (92, 104, 132), min(1.0, b * 1.05))
            img = self._sbuffo[i].copy()
            img.fill(col, special_flags=pygame.BLEND_RGB_MULT)
            c[(i, q)] = img
        return c[(i, q)]

    def _lucciole(self, s, k):
        """Lucciole: un pixel caldo che si accende e si spegne piano (mai lampeggi rapidi)."""
        for x, y, x0, y0, t, ph in self.lucciole:
            a = 0.5 + 0.5 * math.sin(t * 1.3 + ph * 3)
            if a < 0.25:
                continue
            a *= k
            xi, yi = int(x), int(y)
            alone = _statico("alone_lucciola", _alone_lucciola_px)        # alone a croce in pixel 2x2 (stile G)
            alone.set_alpha(int(255 * a))
            s.blit(alone, (xi - 4, yi - 4))
            s.fill((int(200 + 55 * a), 255, int(120 + 60 * a)), (xi, yi, 2, 2))

    def _fascio(self, s, k):
        """Un solo cono di luce sfumato (strati sovrapposti); si copia a schermo solo il riquadro che lo contiene."""
        lx, ly, fuoco = self.lanterna()
        if fuoco:                                       # braciere: bagliore caldo che respira piano (niente lampi)
            r = 1 + 0.06 * math.sin(self.t * 2.1) + 0.04 * math.sin(self.t * 3.7)
            for rad, col, a in ((34, (255, 170, 80), 34), (20, (255, 190, 110), 60), (9, (255, 226, 160), 120)):
                pygame.draw.circle(self._bagliore, (*col, int(a * k)), (40, 40), int(rad * r))
            s.blit(self._bagliore, (lx - 40, ly - 40))
            self._bagliore.fill((0, 0, 0, 0))
            return
        f = self.fascio
        ox, oy = f.get_width() // 2, f.get_height() // 2
        a0 = self.t * 2 * math.pi / 10
        strati = []
        for lung, amp, a in ((420, .15, 16), (380, .115, 22), (330, .08, 32), (260, .05, 44), (180, .03, 58)):
            pts = [(ox, oy)] + [(ox + lung * math.cos(a0 + d), oy + lung * .5 * math.sin(a0 + d)) for d in (-amp, amp)]
            strati.append((pts, int(a * k)))
        xs = [p[0] for pts, _ in strati for p in pts]
        ys = [p[1] for pts, _ in strati for p in pts]
        box = pygame.Rect(int(min(xs)) - 22, int(min(ys)) - 22, int(max(xs) - min(xs)) + 44, int(max(ys) - min(ys)) + 44).clip(f.get_rect())
        f.fill((0, 0, 0, 0), box)
        for pts, a in strati:
            pygame.draw.polygon(f, (255, 236, 180, a), pts)
        pygame.draw.circle(f, (255, 228, 150, int(70 * k)), (ox, oy), 20)
        pygame.draw.circle(f, (255, 244, 210, int(130 * k)), (ox, oy), 9)
        s.blit(f, (lx - ox + box.x, ly - oy + box.y), box)


# ---------------------------------------------------------------- sfondo dei menu
_PIENO = {z: 7.0 for z in ZONE}


def sfondo_menu(app, s):
    """Sfondo vivo dei menu: il porto del paziente (o quello completo, se nessuno ha ancora fatto l'accesso),
    con un velo leggero per far risaltare i pannelli."""
    u = app.user
    prog = progresso_zone(u) if u is not None else _PIENO
    chiave = tuple(sorted(prog.items()))
    mp = getattr(app, "_mappa_menu", None)
    if mp is None or mp._chiave != chiave:
        from gioco.grafica import isola
        mp = isola.MappaIsola(app, prog) if isola.disponibile() else MappaPorto(app, prog)
        mp._chiave, mp._t_app = chiave, app.t
        mp.velo = pygame.Surface((W, H))
        mp.velo.fill((18, 26, 42))
        mp.velo.set_alpha(96)
        app._mappa_menu = mp
    dt = clamp(app.t - mp._t_app, 0.0, 0.1)
    mp._t_app = app.t
    mp.aggiorna(dt)
    mp.disegna(s)
    s.blit(mp.velo, (0, 0))
