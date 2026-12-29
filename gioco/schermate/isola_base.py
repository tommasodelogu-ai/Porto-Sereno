"""HUB: la mappa del porto in stile "mondo di Super Mario".

Il paziente (una pedina con il suo ritratto) si muove sui sentieri tra tre luoghi:
  FARO      -> Salvataggio della nave (controllo)
  CABINA    -> Pulizia del vetro (mobilizzazione): la timoniera del peschereccio
  CONTAINER -> Scarico dei container (forza)
Mouse: fermandosi un attimo su un luogo o un cartello lo si sceglie, clic per entrare. Tastiera: frecce per scegliere,
INVIO per entrare, ESC per tornare all'inizio. I nomi dei luoghi sono SEMPRE visibili e ben leggibili (testi >= 18 px).

Contratto con i giochi (invariato): ("menu", g) per relax/controllo, "sereno" diretto. L'hub si ricostruisce da zero
a ogni ritorno. Restano: scheda profilo, pannello sensore, Modifica avatar, Cambia utente, icona Medico.
Scelte cliniche (revisione con Gemini): niente testo che si muove, selezione col mouse solo dopo 0,2 s di sosta
(tremore), nessuna camminata automatica all'apertura, animazioni lente. Un clic su un luogo NON ancora scelto lo sceglie
soltanto (la pedina ci va): si entra con un clic sul luogo gia' scelto, cosi' un clic involontario non avvia un esercizio.
"""
from collections import deque
from functools import lru_cache
from pathlib import Path

import math
import pygame
import random
from gioco.nucleo.config import CREAM, H, INK, MUSTARD, W, WHITE
from gioco.nucleo.utils import clamp, mix, smooth
from gioco.nucleo.dati import LIVELLI, STAT, lab_stat, livello
from gioco.nucleo.ui import fit, font, star, text, txt
from gioco.grafica.grafica import body_native, bust_img
from gioco.nucleo.scene_base import Scena, fondo, icona_medico
from gioco.schermate.menu.costanti_menu import GIOCHI
from gioco.schermate.menu.hub_classico import HubClassico
from gioco.grafica import mappa_base as M
from gioco.grafica import risorse


def dicitura(g, user):
    """'12 navi salvate', ma '1 nave salvata' (il testo plurale resta quello di dati.STAT)."""
    k, lab = STAT[g]
    n = user["prog"].get(k, 0)
    return f"{n} {lab_stat(k, n, lab)}"


ORDINE = ("controllo", "relax", "sereno")                 # da sinistra a destra sulla mappa
INFO = {k: (nome, sub) for k, nome, sub in GIOCHI}
# cartelli: (x, y, ancoraggio). La larghezza si adatta al testo; la linguetta "INVIO o clic" compare SOPRA il cartello scelto
POS_CARTELLO = {"controllo": (20, 556, "sx"), "relax": (636, 566, "sx"), "sereno": (W - 12, 548, "dx")}   # sul mare libero: non coprono barca, nave e scogliera
ALT_CARTELLO, ALT_LINGUETTA = 78, 28
ICONA = 48                                              # lato dell'icona del cartello
# aree cliccabili sui luoghi illustrati (edificio intero, non solo la piattaforma)
AREA_LUOGO = {"controllo": pygame.Rect(170, 160, 180, 215), "relax": pygame.Rect(375, 440, 265, 200), "sereno": pygame.Rect(840, 220, 370, 345)}
CORDA_VERSO = {"relax": (556, 548)}                       # la corda del cartello della cabina punta al peschereccio
ICONA_RITAGLIO = {"controllo": pygame.Rect(195, 160, 150, 190), "relax": pygame.Rect(470, 450, 170, 180), "sereno": pygame.Rect(885, 230, 320, 320)}
V_PEDINA = 210.0                                        # px/s: il personaggio CAMMINA lungo i sentieri (passo tranquillo)
V_ANIM = 7.0                                            # passi al secondo dell'animazione di camminata
DURATA_MAX = 2.2                                        # s: un tragitto non dura mai di piu' (il paziente non aspetta)
SOSTA_MOUSE = 0.2                                       # s di sosta del mouse prima di cambiare scelta (anti-tremore)
AREA_BORGO = pygame.Rect(330, 110, 620, 300)               # dove cadono le scintille quando cresce il borgo
SPAZIO_CARTELLI = 24                                      # spazio minimo tra due cartelli vicini (clic sicuri)
BENVENUTO_S = 15.0                                        # il fumetto di benvenuto resta finche' non si sceglie qualcosa (max 15 s)
LED = {"ok": (86, 176, 108), "tastiera": (88, 152, 206), "cerca": MUSTARD, "no": (206, 102, 86)}

# ---- Dimensioni e asset dei personaggi sulla mappa ----
SCALA_PERSONAGGIO = 1.3                                   # 1.0 = 24x32 px; es. 1.3 o 1.5 per ingrandirlo
PERSONAGGIO_ASSET = None                                  # None -> avatar del giocatore; oppure es. "eroe.png" / "assets/img/mappa/eroe.png"
SCALA_MARINAIO = 1.3                                     # 1.0 = 24x32 px; es. 1.3 o 1.5 per ingrandirlo
MARINAIO_ASSET = "marinaio_small.png"                                    # None -> cerca marinaio.png; oppure es. "marinaio_mappa.png"

# ---- Marinaio vicino alla casetta fissa ----
MARINAIO_CASA_POS = None                                  # None -> usa self.casa; oppure (x, y) fisso sulla mappa
MARINAIO_PORTA_OFF = (0, -6)                              # ritocco (dx, dy) rispetto a self.casa per centrare la porta
V_MARINAIO = 55.0                                         # px/s: passeggiata tranquilla davanti alla casetta
MARINAIO_RAGGIO_X = 1                                 # escursione orizzontale davanti alla casetta
MARINAIO_Y_MIN, MARINAIO_Y_MAX = 12, 40                   # fascia sul piazzale davanti alla porta
FRASI_MARINAIO = {
    "sempre": (
        "Qui un tempo attraccavano tantissime navi",
        "Un passo alla volta, capitano!",
        "Sembra tutto a posto",
        "Mi manca un po' la mia Sardegna",
        "Se non fossi così anziano andrei a fare un giretto",
        "Che bella vista da questa casetta.",
    ),
    "sole": (
        "Che bella aria di mare oggi!",
        "Che calma piatta in banchina.",
        "Guarda quanti gabbiani...",
        "Giornata perfetta per lavorare al porto.",
    ),
    "pioggia": (
        "Che acquazzone! Tra poco rientro.",
        "Piove a dirotto, mi sto inzuppando!",
        "Acqua dal cielo e acqua dal mare!",
        "Un po' di pioggia non spaventa un marinaio.",
    ),
    "notte": (
        "Che pace il porto di notte.",
        "Il faro veglia sul mare.",
        "Quante stelle stasera!",
        "Le luci sul molo sono uno spettacolo.",
        "In queste sere mi manca la mia Tina",
    ),
}

# Palette pergamena per i fumetti sulla mappa
_FUM_SEPPIA_SCURO = (44, 28, 16)
_FUM_SEPPIA_MEDIO = (112, 78, 46)
_FUM_PERGAMENA_BASE = (241, 224, 184)
_FUM_PERGAMENA_OMBRA = (214, 186, 134)
_FUM_PERGAMENA_BORDO = (176, 140, 88)


def Hub(app):
    """Usa l'isola v8 se gli asset ci sono, altrimenti l'hub classico a riquadri (mai bloccare la seduta)."""
    from gioco.grafica import isola as I
    if I.disponibile():
        try:
            from gioco.schermate.isola_hub import HubIsola
            return HubIsola(app)
        except Exception as ex:                         # un'immagine rovinata non deve mai fermare la seduta
            import traceback
            traceback.print_exc()
            print("Isola non disponibile, uso l'hub classico:", ex)
    return HubClassico(app)


class _Sentiero:
    def __init__(self, pts):
        self.pts = [tuple(p) for p in pts]
        self.cum = [0.0]
        for a, b in zip(self.pts, self.pts[1:]):
            self.cum.append(self.cum[-1] + math.dist(a, b))
        self.L = self.cum[-1]

    def punto(self, s):
        s = clamp(s, 0, self.L)
        for i in range(1, len(self.pts)):
            if s <= self.cum[i] or i == len(self.pts) - 1:
                a, b = self.pts[i - 1], self.pts[i]
                seg = max(1e-6, self.cum[i] - self.cum[i - 1])
                u = clamp((s - self.cum[i - 1]) / seg, 0, 1)
                return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u
        return self.pts[-1]


def _bagnato(img):
    """Versione fradicia di uno sprite: vestiti e capelli piu' scuri e saturi, riflessi lucidi sul bordo alto delle forme."""
    w, h = img.get_size()
    out = img.copy()
    for y in range(h):
        for x in range(w):
            r, g, b, a = img.get_at((x, y))
            if a == 0:
                continue
            l = (r + g + b) / 3
            r, g, b = ((l + (c - l) * 1.35) * 0.72 for c in (r, g, b))
            if y == 0 or img.get_at((x, y - 1))[3] == 0:
                r, g, b = r * 0.5 + 105, g * 0.5 + 112, b * 0.5 + 120
            out.set_at((x, y), (int(clamp(r, 0, 255)), int(clamp(g, 0, 255)), int(clamp(b, 0, 255)), a))
    return out


def _trova_file_sprite(asset, nomi_default):
    """Risolve un percorso assoluto/relativo oppure cerca il nome file dentro assets/img/..."""
    radici = [Path.cwd()] + list(Path(__file__).resolve().parents[:5])
    cartelle = (("assets", "img", "giochi"), ("assets", "img"))
    if asset:
        p = Path(asset)
        if p.is_file():
            return str(p)
        for rad in radici:
            cand = rad / p
            if cand.is_file():
                return str(cand)
            for cart in cartelle:
                cand2 = rad.joinpath(*cart, asset)
                if cand2.is_file():
                    return str(cand2)
        return None
    for rad in radici:
        for cart in cartelle:
            for nome in nomi_default:
                cand = rad.joinpath(*cart, nome)
                if cand.is_file():
                    return str(cand)
    return None


@lru_cache(maxsize=8)
def _carica_sprite_da_asset(asset, scala, nomi_default=("marinaio.png", "marinaio.webp", "marinaio.jpg", "vecchio_marinaio.png")):
    """Carica un personaggio da file immagine, scontorna eventuale sfondo e genera i frame idle/camminata
    asciutti e bagnati alla scala richiesta (1.0 = 24x32 px)."""
    percorso = _trova_file_sprite(asset, nomi_default)
    if not percorso:
        return None
    try:
        raw = pygame.image.load(percorso).convert_alpha()
    except Exception:
        return None

    sw, sh = raw.get_size()
    k = max(1, max(sw, sh) // 256)
    w, h = max(1, sw // k), max(1, sh // k)
    img = pygame.transform.scale(raw, (w, h))

    bg = img.get_at((0, 0))
    if bg.a >= 40:
        vis, coda = bytearray(w * h), deque()

        def e_sfondo(x, y):
            r, g, b, a = img.get_at((x, y))
            return a < 40 or abs(r - bg.r) + abs(g - bg.g) + abs(b - bg.b) < 48 or min(r, g, b) > 236

        bordi = [(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)]
        for x, y in bordi:
            if not vis[y * w + x] and e_sfondo(x, y):
                vis[y * w + x] = 1
                coda.append((x, y))
        while coda:
            x, y = coda.popleft()
            img.set_at((x, y), (0, 0, 0, 0))
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < w and 0 <= ny < h and not vis[ny * w + nx] and e_sfondo(nx, ny):
                    vis[ny * w + nx] = 1
                    coda.append((nx, ny))

    rects = pygame.mask.from_surface(img, 30).get_bounding_rects()
    if not rects:
        return None
    bb = max(rects, key=lambda r: r.w * r.h)
    rit = img.subsurface(bb).copy()

    tw = max(8, round(24 * scala))
    th = max(12, round(32 * scala))
    sc = min(tw / rit.get_width(), th / rit.get_height())
    nw, nh = max(1, round(rit.get_width() * sc)), max(1, round(rit.get_height() * sc))
    pic = pygame.transform.scale(rit, (nw, nh))
    passo_dx = max(1, round(scala))
    passo_dy = max(1, round(scala))

    def tela(dx_gambe=0, dy=0):
        s = pygame.Surface((tw, th), pygame.SRCALPHA)
        ox, oy = (tw - nw) // 2, th - nh + dy
        if dx_gambe == 0 or nh < 8:
            s.blit(pic, (ox, oy))
        else:
            split = nh - max(4, nh // 4)
            s.blit(pic, (ox, oy), pygame.Rect(0, 0, nw, split))
            s.blit(pic, (ox + dx_gambe, oy + split), pygame.Rect(0, split, nw, nh - split))
        return s

    base_frames = {
        "fermo": [tela(0, 0), tela(0, 0)],
        "cam": [tela(0, 0), tela(passo_dx, -passo_dy), tela(0, 0), tela(-passo_dx, -passo_dy)],
    }
    cache = {}
    for modo, frames in base_frames.items():
        for i, fr in enumerate(frames):
            fl = pygame.transform.flip(fr, True, False)
            cache[(modo, i, False)] = (fr, _bagnato(fr))
            cache[(modo, i, True)] = (fl, _bagnato(fl))
    return cache


@lru_cache(maxsize=16)
def _statico_ombra(w_spr=24):
    ow = max(12, round(22 * w_spr / 24))
    oh = max(5, round(8 * w_spr / 24))
    s = pygame.Surface((11, 4), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (20, 26, 40, 255), s.get_rect())
    return pygame.transform.scale(s, (ow, oh))


def _wrap_fumetto(testo, f, max_w):
    righe = []
    for para in testo.split("\n"):
        corrente = ""
        for p in para.split(" "):
            prova = f"{corrente} {p}".strip()
            if f.size(prova)[0] <= max_w or not corrente:
                corrente = prova
            else:
                righe.append(corrente)
                corrente = p
        if corrente:
            righe.append(corrente)
    return righe


@lru_cache(maxsize=32)
def _sfondo_pergamena_fumetto(w, h):
    """Riquadro in stile pergamena sdrucita, senza triangolo inferiore."""
    surf = pygame.Surface((w + 10, h + 12), pygame.SRCALPHA)
    rng = random.Random(1492 + w * 31 + h)

    punti = [(8, 4)]
    x = 18
    while x < w - 18:
        punti.append((x, 4 + rng.choice([-2, -1, 0, 1, 2])))
        x += rng.randint(14, 22)
    punti.extend([(w - 6, 4), (w - 3, 10)])
    y = 16
    while y < h - 16:
        punti.append((w - 4 + rng.choice([-2, -1, 0, 1, 2]), y))
        y += rng.randint(12, 18)
    punti.extend([(w - 4, h - 8), (w - 10, h - 4)])
    x = w - 18
    while x > 18:
        punti.append((x, h - 4 + rng.choice([-2, -1, 0, 1, 2])))
        x -= rng.randint(14, 22)
    punti.extend([(10, h - 4), (4, h - 10)])
    y = h - 16
    while y > 16:
        punti.append((4 + rng.choice([-2, -1, 0, 1, 2]), y))
        y -= rng.randint(12, 18)
    punti.append((4, 10))

    pygame.draw.polygon(surf, (16, 20, 32, 95), [(px + 4, py + 5) for px, py in punti])
    pygame.draw.polygon(surf, _FUM_PERGAMENA_BASE, punti)

    interno = pygame.Surface((w + 10, h + 12), pygame.SRCALPHA)
    pygame.draw.polygon(interno, _FUM_PERGAMENA_BORDO, punti, 10)
    pygame.draw.polygon(interno, _FUM_PERGAMENA_OMBRA, punti, 6)
    for _ in range(10):
        col = (224, 200, 152, rng.randint(25, 55)) if rng.random() < 0.6 else (250, 238, 208, rng.randint(30, 60))
        pygame.draw.circle(interno, col, (rng.randint(12, max(13, w - 12)), rng.randint(10, max(11, h - 10))), rng.randint(8, 20))

    maschera = pygame.Surface((w + 10, h + 12), pygame.SRCALPHA)
    pygame.draw.polygon(maschera, (255, 255, 255, 255), punti)
    interno.blit(maschera, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(interno, (0, 0))

    pygame.draw.polygon(surf, _FUM_SEPPIA_SCURO, punti, 2)
    if w > 24 and h > 24:
        pygame.draw.rect(surf, (*_FUM_SEPPIA_MEDIO, 115), pygame.Rect(10, 10, w - 20, h - 20), 1, border_radius=4)
    return surf


def _fumetto_pergamena(s, testo, pos, f, max_w=260):
    """Disegna un riquadro pergamena centrato sopra `pos` (nessun triangolo in basso), restando dentro lo schermo."""
    righe = _wrap_fumetto(testo, f, max_w)
    if not righe:
        return
    h_riga = f.get_linesize()
    w_txt = max(f.size(r)[0] for r in righe)
    pad_x, pad_y = 18, 13
    bw = w_txt + pad_x * 2
    bh = len(righe) * h_riga + pad_y * 2 - 2
    bx = int(clamp(pos[0] - bw // 2, 12, W - bw - 12))
    by = int(clamp(pos[1] - bh, 12, H - bh - 12))
    s.blit(_sfondo_pergamena_fumetto(bw, bh), (bx - 2, by - 2))
    y = by + pad_y
    for r in righe:
        text(s, r, f, _FUM_SEPPIA_SCURO, (bx + bw // 2, y + h_riga // 2))
        y += h_riga


# ---- Stile unificato legno raccordato e ottone ----
_BORDO_LEGNO, _OTTONE, _ORO = (36, 20, 11), (182, 144, 74), (242, 198, 86)
_LEGNO_BASE, _LEGNO_HOVER, _NAVY_LEGNO = (118, 76, 42), (144, 94, 52), (32, 54, 78)
_CREMA_TXT, _SABBIA_TXT = (250, 242, 220), (228, 212, 180)


@lru_cache(maxsize=64)
def _tavola(w, h, base, seed=1842, r=12, ottone=_OTTONE, chiodi=True, ombra=True):
    """Pannello in legno vissuto con angoli raccordati, bordo ottone e chiodi (cached)."""
    w, h = max(4, int(w)), max(4, int(h))
    pw, ph = max(4, w // 2), max(4, h // 2)
    rng = random.Random(seed)
    tav = pygame.Surface((pw, ph))
    tav.fill(base)
    for y in range(0, ph, 2):
        dv = rng.randint(-6, 6) + int(5 * math.sin(y / ph * math.pi))
        pygame.draw.line(tav, tuple(clamp(c + dv, 0, 255) for c in base), (0, y), (pw, y), 2)
    for _ in range(max(12, pw * ph // 140)):
        x0, y0 = rng.randint(0, max(0, pw - 8)), rng.randint(1, max(1, ph - 2))
        dv = rng.choice((-28, -18, -10, 14))
        pygame.draw.line(tav, tuple(clamp(c + dv, 0, 255) for c in base),
                         (x0, y0), (x0 + rng.randint(6, max(8, pw // 3)), y0 + rng.randint(-1, 1)), 1)
    if h >= 54:
        gy = int(ph * 0.62)
        pygame.draw.line(tav, tuple(max(0, c - 44) for c in base), (0, gy), (pw, gy), 1)
    if w >= 120 and h >= 50:
        pygame.draw.ellipse(tav, tuple(max(0, c - 36) for c in base), (pw - 26, max(3, ph // 6), 12, 6), 1)
    for _ in range(max(6, pw * ph // 340)):
        tav.fill((224, 218, 204), (rng.randint(1, max(1, pw - 2)), rng.randint(1, max(1, ph - 2)), 1, 1))

    s = pygame.Surface((w + (6 if ombra else 0), h + (8 if ombra else 0)), pygame.SRCALPHA)
    if ombra:
        pygame.draw.rect(s, (12, 6, 3, 128), (4, 6, w, h), border_radius=r)
    tex = pygame.Surface((w, h), pygame.SRCALPHA)
    tex.blit(pygame.transform.scale(tav, (w, h)), (0, 0))
    mk = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(mk, (255, 255, 255, 255), (0, 0, w, h), border_radius=r)
    tex.blit(mk, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    s.blit(tex, (0, 0))
    pygame.draw.rect(s, ottone, (3, 3, w - 6, h - 6), 2 if h >= 60 else 1, border_radius=max(2, r - 3))
    pygame.draw.rect(s, _BORDO_LEGNO, (0, 0, w, h), 3 if h >= 50 else 2, border_radius=r)
    if chiodi:
        d, rad = max(8, int(r * 0.65)), (3 if h >= 90 else 2)
        for nx, ny in ((d, d), (w - d - 1, d), (d, h - d - 1), (w - d - 1, h - d - 1)):
            pygame.draw.circle(s, _BORDO_LEGNO, (nx, ny), rad)
            pygame.draw.circle(s, (120, 78, 52), (nx, ny), max(1, rad - 1))
            s.fill((182, 178, 168), (nx - 1, ny - 1, 1, 1))
    return s


def _barra_prog(s, bar, fr, oro=False, r_ang=5, tacche=False):
    """Barra di progressione raccordata: verde acqua in corso, oro pieno al massimo."""
    pygame.draw.rect(s, (44, 26, 14), bar, border_radius=r_ang)
    if oro or fr > 0.02:
        fw = (bar.w - 4) if oro else max(10 if bar.h >= 14 else 6, int((bar.w - 4) * min(1.0, fr)))
        col = (238, 192, 62) if oro else (56, 154, 142)
        luc = (255, 232, 138) if oro else (108, 196, 186)
        ri = max(2, r_ang - 1)
        pygame.draw.rect(s, col, (bar.x + 2, bar.y + 2, fw, bar.h - 4), border_radius=ri)
        pygame.draw.rect(s, luc, (bar.x + 2, bar.y + 2, fw, max(2, (bar.h - 4) // 4)), border_radius=max(1, ri - 1))
    if tacche:
        for q in (0.25, 0.5, 0.75):
            tx = bar.x + int(bar.w * q)
            pygame.draw.line(s, (26, 15, 9), (tx, bar.bottom - 5), (tx, bar.bottom - 2), 1)
    rim = (252, 224, 128) if oro else _OTTONE
    pygame.draw.rect(s, rim, bar.inflate(2, 2), 1, border_radius=r_ang + 1)
    pygame.draw.rect(s, _BORDO_LEGNO, bar.inflate(4, 4) if bar.h >= 12 else bar, 2 if bar.h >= 12 else 1, border_radius=r_ang + 2)


def _bottone_legno(s, rect, testo, hover, fs=17, base=_LEGNO_BASE, base_h=_LEGNO_HOVER, ottone=_OTTONE, seed=1880, r=10):
    """Bottone raccordato in legno vissuto con micro-rivetti laterali."""
    s.blit(_tavola(rect.w, rect.h, base_h if hover else base, seed, r, _ORO if hover else ottone, False), rect.topleft)
    for rx in (rect.x + 8, rect.right - 9):
        pygame.draw.circle(s, _BORDO_LEGNO, (rx, rect.centery), 2)
        pygame.draw.circle(s, (168, 134, 78), (rx, rect.centery), 1)
    f = font(fs, True)
    text(s, fit(testo, f, rect.w - 26), f, _CREMA_TXT, rect.center, shadow=_BORDO_LEGNO)


class HubMappa(Scena):
    zona_avviso = 104                                   # avvisi sotto il titolo: in basso al centro ci sono i cartelli
    AREA_LUOGO, ICONA_RITAGLIO, POS_CARTELLO, CORDA_VERSO = AREA_LUOGO, ICONA_RITAGLIO, POS_CARTELLO, CORDA_VERSO

    def __init__(self, app):
        super().__init__(app)
        u = app.user
        self.m = M.meta()
        self.prog = M.progresso_zone(u)
        self.sentieri = {g: _Sentiero(M.sentiero(self.prog, g)) for g in ORDINE}   # aggirano lampioni, alberi, container
        self.casa = M.casa(self.prog)
        self.nodi = {g: M.nodo(self.prog, g) for g in ORDINE}
        self.passo, self.bagnato, self.gocce, self.verso = 0.0, 0.0, [], 1
        prima = getattr(app, "_hub_sel", None)
        self.sel = prima if prima in ORDINE else "relax"
        self.ramo, self.s = self.sel, self.sentieri[self.sel].L       # la pedina parte gia' sul luogo scelto: nessuna camminata non richiesta
        self.avvia_dopo, self.t, self.uscita = None, 0.0, None
        self.sosta, self.ultimo_mouse = None, None
        self.alza = {g: (6.0 if g == self.sel else 0.0) for g in ORDINE}   # il cartello scelto sale di 6 px (fermo, niente rimbalzo)
        self.rng = random.Random(77)
        self.scintille = []
        self.t_gabbiano, self.t_campana = 2.5, 9.0
        self._init_marinaio()
        # progressione e animazione "il porto cresce"
        vecchio = M.carica_viste().get(u["name"])
        self.rivela, self.rivela_t, self.rivela_i, self.rivela_fx = [], 0.0, 0, False
        self.benvenuto = 0.0 if vecchio is None else None   # prima visita: un fumetto di benvenuto per qualche secondo
        if isinstance(vecchio, dict) and all(isinstance(vecchio.get(z), (int, float)) for z in M.ZONE) \
                and all(self.prog[z] >= vecchio[z] - 1e-9 for z in M.ZONE):     # "cresce" solo se nulla e' tornato indietro
            self._prepara_rivelazione(vecchio)
        if not self.rivela:
            self.mappa = M.MappaPorto(app, self.prog)
            M.salva_vista(u["name"], self.prog)
        self._prepara_ui()

    # ------------------------------------------------------------ marinaio (casetta fissa)
    def _init_marinaio(self):
        asset = getattr(self, "MARINAIO_ASSET", MARINAIO_ASSET)
        scala = getattr(self, "SCALA_MARINAIO", SCALA_MARINAIO)
        self.mar_spr = _carica_sprite_da_asset(asset, scala)
        px, py = self._porta_marinaio()
        self.mar_x, self.mar_y = px, py
        self.mar_meta = (px, py)
        self.mar_stato = "dentro"
        self.mar_timer = self.rng.uniform(2.0, 4.5)
        self.mar_giri = 0
        self.mar_alpha = 0.0
        self.mar_passo, self.mar_verso = 0.0, 1
        self.mar_bagnato, self.mar_gocce = 0.0, []
        self.mar_frase, self.mar_t_frase, self.mar_ultima_frase = None, 0.0, None

    def _porta_marinaio(self):
        pos = getattr(self, "MARINAIO_CASA_POS", MARINAIO_CASA_POS)
        if pos is not None:
            return pos
        off = getattr(self, "MARINAIO_PORTA_OFF", MARINAIO_PORTA_OFF)
        cx, cy = self.casa
        return cx + off[0], cy + off[1]

    def mar_visibile(self):
        if not hasattr(self, "mar_spr"):
            self._init_marinaio()
        return self.mar_spr is not None and self.mar_stato != "dentro" and self.mar_alpha > 1.0

    def _meta_fuori_casa(self, px, py):
        for _ in range(6):
            tx = px + self.rng.uniform(-MARINAIO_RAGGIO_X, MARINAIO_RAGGIO_X)
            ty = py + self.rng.uniform(MARINAIO_Y_MIN, MARINAIO_Y_MAX)
            if math.hypot(tx - self.mar_x, ty - self.mar_y) >= 14:
                return tx, ty
        return px + self.rng.choice((-22, 22)), py + (MARINAIO_Y_MIN + MARINAIO_Y_MAX) / 2

    def _scegli_frase_marinaio(self):
        buio = self.mappa.stato[0]
        piove = self.app.porto.meteo == "pioggia"
        pool = list(FRASI_MARINAIO["pioggia"] if piove else FRASI_MARINAIO["notte"] if buio > 0.5 else FRASI_MARINAIO["sole"])
        pool += list(FRASI_MARINAIO["sempre"])
        scelte = [f for f in pool if f != self.mar_ultima_frase] or pool
        scelta = self.rng.choice(scelte)
        self.mar_ultima_frase = scelta
        return scelta

    def _aggiorna_marinaio(self, dt):
        if not hasattr(self, "mar_spr"):
            self._init_marinaio()
        if self.mar_spr is None:
            return
        piove = self.mappa.k_pioggia if self.app.porto.meteo == "pioggia" else 0.0
        px, py = self._porta_marinaio()

        if self.mar_stato == "dentro":
            self.mar_bagnato = max(0.0, self.mar_bagnato - dt * 0.25)
            self.mar_gocce.clear()
        else:
            if piove > 0.2:
                self.mar_bagnato = min(1.0, self.mar_bagnato + dt * 0.22 * piove)
            else:
                self.mar_bagnato = max(0.0, self.mar_bagnato - dt * 0.07)
            if self.mar_bagnato > 0.15 and self.rng.random() < dt * 7 * self.mar_bagnato:
                self.mar_gocce.append([self.rng.uniform(-8, 8), -self.rng.uniform(4, 20), 0.0])
            for g in self.mar_gocce:
                g[2] += dt
                g[1] += dt * 60 * (0.3 + g[2] * 3)
            self.mar_gocce = [g for g in self.mar_gocce if g[2] < 0.35]

        if self.mar_frase is not None:
            self.mar_frase[1] -= dt
            if self.mar_frase[1] <= 0:
                self.mar_frase = None

        if self.mar_stato == "dentro":
            self.mar_x, self.mar_y = px, py
            self.mar_alpha = 0.0
            self.mar_timer -= dt
            if self.mar_timer <= 0:
                self.mar_meta = self._meta_fuori_casa(px, py)
                self.mar_giri = self.rng.randint(1, 2) if piove > 0.2 else self.rng.randint(2, 4)
                self.mar_t_frase = self.rng.uniform(1.0, 3.0)
                self.mar_stato = "esce"
        elif self.mar_stato in ("esce", "gira", "rientra"):
            mx, my = self.mar_meta
            dx, dy = mx - self.mar_x, my - self.mar_y
            dist = math.hypot(dx, dy)
            passo_px = V_MARINAIO * dt
            if abs(dx) > 0.2:
                self.mar_verso = 1 if dx > 0 else -1
            if dist <= passo_px:
                self.mar_x, self.mar_y = mx, my
                if self.mar_stato == "rientra":
                    self.mar_alpha = max(0.0, self.mar_alpha - dt * 680.0)
                    if self.mar_alpha <= 1.0:
                        self.mar_stato = "dentro"
                        self.mar_timer = self.rng.uniform(7.0, 14.0) if piove > 0.2 else self.rng.uniform(5.0, 10.0)
                else:
                    self.mar_alpha = 255.0
                    self.mar_stato = "sosta"
                    self.mar_timer = self.rng.uniform(2.5, 5.5)
            else:
                self.mar_x += dx / dist * passo_px
                self.mar_y += dy / dist * passo_px
                self.mar_passo += dt * 5.0
                if self.mar_stato == "esce":
                    self.mar_alpha = min(255.0, self.mar_alpha + dt * 680.0)
                elif self.mar_stato == "rientra" and dist < 16:
                    self.mar_alpha = max(0.0, 255.0 * (dist / 16.0))
                else:
                    self.mar_alpha = 255.0
        elif self.mar_stato == "sosta":
            self.mar_alpha = 255.0
            benvenuto_on = self.benvenuto is not None and self.benvenuto < BENVENUTO_S
            if self.mar_frase is None:
                self.mar_t_frase -= dt
                if self.mar_t_frase <= 0 and not benvenuto_on:
                    self.mar_frase = [self._scegli_frase_marinaio(), 4.2]
                    self.mar_t_frase = self.rng.uniform(7.5, 14.0)
                else:
                    self.mar_timer -= dt
                    if self.mar_timer <= 0:
                        self.mar_giri -= 1
                        if self.mar_giri > 0:
                            self.mar_meta = self._meta_fuori_casa(px, py)
                            self.mar_stato = "gira"
                        else:
                            self.mar_meta = (px, py)
                            self.mar_stato = "rientra"

    def _disegna_fumetto_marinaio(self, s):
        mx, my = self.a_schermo((self.mar_x, self.mar_y))
        scala_mar = getattr(self, "SCALA_MARINAIO", SCALA_MARINAIO)
        zoom = self.cam[0] if hasattr(self, "cam") else 1.0
        h_mar = round(32 * scala_mar * zoom)
        _fumetto_pergamena(s, self.mar_frase[0], (int(mx), int(my - h_mar - 8)), font(18, True), 260)

    # ------------------------------------------------------------ "il porto cresce"
    def _prepara_rivelazione(self, vecchio):
        pezzi, salti = M.nuovi_pezzi(vecchio, self.prog)
        if not (pezzi or salti):
            return
        self.mappa = M.MappaPorto(self.app, vecchio)
        self.base = (self.mappa.giorno.copy(), self.mappa.notte.copy(), self.mappa.luci.copy())   # stato gia' rivelato
        finale = M.componi(self.prog)
        voci = []
        if "borgo" in salti:          # il borgo cambia stadio: prima tutta l'isola col nuovo borgo (le altre zone come prima)
            inter = dict(vecchio)
            inter["borgo"] = self.prog["borgo"]
            voci.append(([(pygame.Rect(0, 0, W, H), None)], M.componi(inter)))
            pezzi = [p for p in pezzi if p["zona"] != "borgo"]
        zr = {z["nome"]: z for z in self.m.get("zone", [])}
        # una zona che cambia stadio: prima la nuova illustrazione della zona SENZA i pezzi nuovi, poi i pezzi uno a uno
        salti_zona = [z for z in salti if z in zr]
        if salti_zona:
            appena = M.componi({**self.prog, **{z: float(M.stadio_zona(self.prog, z)) for z in salti_zona}})
            for z in salti_zona:
                voci.append(([(pygame.Rect(zr[z]["rect"]), ("zona_" + z + ".png",))], appena))
        for p in pezzi:
            voci.append(([(pygame.Rect(p["rect"]), ("pezzi", f"{p['k']}_{p['n']}.png"))], finale))
        if len(voci) > 8:                                  # tanti pezzi: si raggruppano (l'animazione resta breve)
            testa = [v for v in voci if v[1] is not finale]
            resto = [v for v in voci if v[1] is finale]
            passo = math.ceil(len(resto) / max(1, 8 - len(testa)))
            voci = testa + [(sum((v[0] for v in resto[i:i + passo]), []), finale) for i in range(0, len(resto), passo)]
        self.rivela = voci

    def _applica(self, voce, k):
        """Dissolve dal porto gia' rivelato al nuovo dentro le maschere della voce (giorno e notte), senza accumulare alpha."""
        gruppo, bersaglio = voce
        mp = self.mappa
        mp.notte.set_alpha(None)                        # _ricomponi le da' un alpha: qui va copiata opaca
        for rect, maschera in gruppo:
            mp.mostra_oggetti(rect, self.prog, k)           # lampioni, alberi, gru... compaiono con il loro pezzo
            for i, dst in enumerate((mp.giorno, mp.notte, mp.luci)):
                dst.blit(self.base[i], rect.topleft, rect)
                pz = pygame.Surface(rect.size, pygame.SRCALPHA)
                pz.blit(bersaglio[i], (0, 0), rect)
                if maschera:
                    mk = risorse.immagine("img", "mappa", *maschera, alpha=True)
                    if mk is not None:
                        pz.blit(mk, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
                if k < 1:
                    pz.set_alpha(int(255 * k))
                dst.blit(pz, rect.topleft)
                if k >= 1:
                    self.base[i].blit(dst, rect.topleft, rect)
            mp.dorato.blit(mp.giorno, rect.topleft, rect)
            mp.dorato.fill(M.DORATO_MULT, rect, special_flags=pygame.BLEND_RGB_MULT)
            mp.dorato.fill(M.DORATO_ADD, rect, special_flags=pygame.BLEND_RGB_ADD)
        mp._luci_rect = mp._rettangoli_luce()
        mp._k_luci = -1
        mp.ridisegna_subito()

    def salta_rivelazione(self):
        if self.rivela:
            self.rivela = []
        self.mappa = M.MappaPorto(self.app, self.prog)
        M.salva_vista(self.app.user["name"], self.prog)
        self._prepara_ui()                              # icone dei cartelli e titolo col porto NUOVO

    # ------------------------------------------------------------ grafica statica (preparata una volta)
    def _prepara_ui(self):
        u = self.app.user
        self.icone = {}
        fonte = self.mappa.giorno
        for g, r in self.ICONA_RITAGLIO.items():
            ic = pygame.Surface((ICONA, ICONA), pygame.SRCALPHA)
            if fonte is not None:
                k = ICONA / min(r.w, r.h)
                cut = pygame.transform.smoothscale(fonte.subsurface(r), (round(r.w * k), round(r.h * k)))
                ic.blit(cut, cut.get_rect(center=(ICONA // 2, ICONA // 2)))
            mask = pygame.Surface((ICONA, ICONA), pygame.SRCALPHA)
            pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=10)
            ic.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
            pygame.draw.rect(ic, _OTTONE, ic.get_rect().inflate(-2, -2), 2, border_radius=9)
            pygame.draw.rect(ic, _BORDO_LEGNO, ic.get_rect(), 2, border_radius=10)
            self.icone[g] = ic
        self.cartello_r = {}
        for g in ORDINE:
            nome, sub = INFO[g]
            w = max(font(19, True).size(nome)[0], font(16).size(sub)[0], font(16, True).size(dicitura(g, u))[0]) + 88
            x, y, anc = self.POS_CARTELLO[g]
            self.cartello_r[g] = pygame.Rect(x if anc == "sx" else x - w, y, w, ALT_CARTELLO)
        rl, rs = self.cartello_r["relax"], self.cartello_r["sereno"]
        rl.x = min(rl.x, rs.left - SPAZIO_CARTELLI - rl.w)
        self.cartelli = {g: (self._cartello(g, False), self._cartello(g, True)) for g in ORDINE}
        f, lab = font(17, True), "INVIO o clic per entrare"
        lw = f.size(lab)[0] + 28
        self.linguetta = pygame.Surface((lw + 6, ALT_LINGUETTA + 8), pygame.SRCALPHA)
        self.linguetta.blit(_tavola(lw, ALT_LINGUETTA, _NAVY_LEGNO, 1920, 9, _ORO, False), (0, 0))
        text(self.linguetta, lab, f, _CREMA_TXT, (lw // 2, ALT_LINGUETTA // 2), shadow=_BORDO_LEGNO)
        self.pedina = self._pedina()
        self.scheda = (self._scheda(False), self._scheda(True))
        self.piatto, self.piatto_sel = self._piattaforma(False), self._piattaforma(True)
        self.titolo = self._nastro("Porto Sereno", self._sottotitolo())
        self.banner_cresce = self._nastro("Il tuo porto cresce!", "Ogni seduta lo rende più bello", MUSTARD)
        self.tasti = self._tasti(False)
        self.tasti_salta = self._tasti(True)
        self.iride = pygame.Surface((W, H))
        self.iride.set_colorkey((255, 0, 255))

    def _cartello(self, g, sel):
        r = self.cartello_r[g]
        s = pygame.Surface((r.w + 6, r.h + 8), pygame.SRCALPHA)
        base = (142, 90, 46) if sel else _LEGNO_BASE
        s.blit(_tavola(r.w, r.h, base, 1860 + ORDINE.index(g) * 17, 14, _ORO if sel else _OTTONE, True), (0, 0))
        s.blit(self.icone[g], (15, (r.h - ICONA) // 2))
        nome, sub = INFO[g]
        x0 = 73
        text(s, nome, font(19, True), _CREMA_TXT, (x0, 18), "midleft", shadow=_BORDO_LEGNO)
        text(s, sub, font(16), (242, 228, 198) if sel else _SABBIA_TXT, (x0, 37), "midleft", shadow=_BORDO_LEGNO)
        text(s, dicitura(g, self.app.user), font(16, True), (252, 222, 128) if sel else (238, 196, 110), (x0, 55), "midleft", shadow=_BORDO_LEGNO)
        fr, completo = self.avanzamento(g)
        _barra_prog(s, pygame.Rect(x0, r.h - 13, r.w - x0 - 15, 7), fr, oro=completo, r_ang=3)
        return s

    def _sottotitolo(self):
        k = M.stadio_di(self.prog)
        return f"{M.NOMI_STADI[k]}  ·  stadio {k + 1} di 8"

    def avanzamento(self, g):
        return M.avanzamento_visivo(self.prog, M.GIOCO_ZONA[g])

    def a_schermo(self, p):
        """Da coordinate della mappa a coordinate dello schermo (l'hub dell'isola ha una telecamera)."""
        return p

    def _scheda(self, hover):
        """Cartello profilo compatto (296x92) in legno raccordato, barra larga oro al grado massimo."""
        u, w, h = self.app.user, 296, 92
        ottone = _ORO if hover else _OTTONE
        s = pygame.Surface((w + 6, h + 8), pygame.SRCALPHA)
        s.blit(_tavola(w, h, _LEGNO_HOVER if hover else _LEGNO_BASE, 1842, 12, ottone, True), (0, 0))

        pr = pygame.Rect(16, 12, 60, 68)
        ritr = pygame.Surface(pr.size, pygame.SRCALPHA)
        ritr.fill((158, 198, 214))
        ritr.fill((44, 96, 132), (0, 46, pr.w, 22))
        busto = bust_img(self.app.look, 0, True, False, 2)
        if busto.get_width() > pr.w - 4 or busto.get_height() > pr.h - 2:
            k = min((pr.w - 4) / busto.get_width(), (pr.h - 2) / busto.get_height())
            busto = pygame.transform.smoothscale(busto, (round(busto.get_width() * k), round(busto.get_height() * k)))
        ritr.blit(busto, ((pr.w - busto.get_width()) // 2, pr.h - busto.get_height() + 4))
        mk = pygame.Surface(pr.size, pygame.SRCALPHA)
        pygame.draw.rect(mk, (255, 255, 255, 255), mk.get_rect(), border_radius=8)
        ritr.blit(mk, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        s.blit(ritr, pr.topleft)
        pygame.draw.rect(s, ottone, pr.inflate(2, 2), 1, border_radius=9)
        pygame.draw.rect(s, _BORDO_LEGNO, pr.inflate(4, 4), 2, border_radius=10)

        lv, fr = livello(u)
        x0, lw = 90, w - 108
        text(s, fit(u["name"], font(20, True), lw), font(20, True), _CREMA_TXT, (x0, 20), "midleft", shadow=_BORDO_LEGNO)
        text(s, fit(LIVELLI[lv], font(16, True), lw), font(16, True), (246, 214, 128), (x0, 41), "midleft", shadow=_BORDO_LEGNO)
        _barra_prog(s, pygame.Rect(x0, 57, lw, 20), fr, oro=(lv == len(LIVELLI) - 1), r_ang=5, tacche=True)
        return s

    def _piattaforma(self, sel):
        """Casella del luogo: pietra chiara, dorata se scelta (disegnata a 4x e rimpicciolita: bordi lisci)."""
        w, h = (30, 15) if sel else (24, 12)
        q = 8
        s = pygame.Surface((w * q, h * q), pygame.SRCALPHA)
        def E(col, x, y, ww, hh):
            return pygame.draw.ellipse(s, col, (x * q, y * q, ww * q, hh * q))
        E((20, 24, 40, 90), 1, 3, w - 2, h - 3)
        E(INK, 0, 0, w, h - 2)
        if sel:
            E((196, 120, 60), 1, 1, w - 2, h - 4)
            E(MUSTARD, 2, 1, w - 4, h - 6)
            E((252, 226, 150), w / 3, 2, w / 3, 3)
        else:
            E((72, 80, 98), 1, 1, w - 2, h - 4)
            E((212, 204, 186), 2, 1, w - 4, h - 6)
            E((236, 230, 216), w / 3, 2, w / 3, 3)
        return pygame.transform.smoothscale(s, (w * 2, h * 2))

    def _pedina(self):
        """Pedina rotonda con il ritratto dell'avatar (pixel nitidi, ben visibile anche da lontano)."""
        a = self.app
        d = 66
        s = pygame.Surface((d + 8, d + 22), pygame.SRCALPHA)
        c = (d // 2 + 4, d // 2 + 4)
        pygame.draw.polygon(s, INK, [(c[0] - 9, c[1] + d // 2 - 4), (c[0] + 9, c[1] + d // 2 - 4), (c[0], c[1] + d // 2 + 14)])
        pygame.draw.circle(s, INK, c, d // 2 + 3)
        pygame.draw.circle(s, CREAM, c, d // 2)
        dd = d - 10
        ritr = pygame.Surface((dd, dd), pygame.SRCALPHA)
        pygame.draw.circle(ritr, (170, 214, 226), (dd // 2, dd // 2), dd // 2)
        busto = bust_img(a.look, 0, True, False, 1)        # pixel art a scala intera: nitida, niente sfocatura
        ritr.blit(busto, ((dd - busto.get_width()) // 2, 3))
        mask = pygame.Surface((dd, dd), pygame.SRCALPHA)
        pygame.draw.circle(mask, (255, 255, 255, 255), (dd // 2, dd // 2), dd // 2)
        ritr.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        s.blit(ritr, (c[0] - dd // 2, c[1] - dd // 2))
        return s

    def _nastro(self, titolo, sotto, fondo=CREAM):
        f1, f2 = font(34, True), font(17, True)
        w, h = max(f1.size(titolo)[0], f2.size(sotto)[0]) + 76, 70
        festa = fondo != CREAM
        s = pygame.Surface((w + 6, h + 8), pygame.SRCALPHA)
        s.blit(_tavola(w, h, (146, 94, 34) if festa else _NAVY_LEGNO, 1890, 16, _ORO if festa else _OTTONE, True), (0, 0))
        text(s, titolo, f1, _CREMA_TXT, (w // 2, 25), shadow=_BORDO_LEGNO)
        text(s, sotto, f2, (252, 232, 174) if festa else (236, 198, 114), (w // 2, 51), shadow=_BORDO_LEGNO)
        return s

    def _tasti(self, salta):
        f, fk, h = font(16, True), font(14, True), 34
        parti = [("INVIO", "o clic per saltare")] if salta else [("freccia", "scegli"), ("INVIO", "entra"), ("ESC", "indietro")]
        w = sum((46 if k == "freccia" else fk.size(k)[0] + 18) + f.size(l)[0] for k, l in parti) + 22 * (len(parti) - 1) + 32
        s = pygame.Surface((w + 6, h + 8), pygame.SRCALPHA)
        s.blit(_tavola(w, h, (34, 48, 62), 1910, 11, _OTTONE, False), (0, 0))
        x = 16
        for k, l in parti:
            if k == "freccia":
                for i, d in enumerate((-1, 1)):
                    kr = pygame.Rect(x + i * 21, 7, 19, 20)
                    pygame.draw.rect(s, _CREMA_TXT, kr, border_radius=5)
                    pygame.draw.rect(s, _BORDO_LEGNO, kr, 1, border_radius=5)
                    cx, cy = kr.center
                    pygame.draw.polygon(s, _BORDO_LEGNO, [(cx + d * 4, cy), (cx - d * 3, cy - 4), (cx - d * 3, cy + 4)])
                x += 46
            else:
                kw = fk.size(k)[0] + 12
                kr = pygame.Rect(x, 7, kw, 20)
                pygame.draw.rect(s, _CREMA_TXT, kr, border_radius=5)
                pygame.draw.rect(s, _BORDO_LEGNO, kr, 1, border_radius=5)
                text(s, k, fk, _BORDO_LEGNO, kr.center)
                x += kw + 6
            text(s, l, f, _CREMA_TXT, (x, h // 2), "midleft", shadow=_BORDO_LEGNO)
            x += f.size(l)[0] + 22
        return s

    # ------------------------------------------------------------ geometria
    def rc(self):
        sx = W - 24 - 288
        return (pygame.Rect(24, 20, 296, 92), pygame.Rect(sx + 16, 52, 256, 36), pygame.Rect(sx + 16, 92, 256, 28),
                pygame.Rect(24, H - 56, 166, 38), pygame.Rect(198, H - 56, 166, 38))
    def r_medico(self):
        return pygame.Rect(W - 24 - 58, H - 76, 58, 58)

    def area_cartello(self, g):
        r = self.cartello_r[g]
        if g != self.sel:
            return pygame.Rect(r)
        return pygame.Rect(r.x, r.y - ALT_LINGUETTA - 4, r.w, r.h + ALT_LINGUETTA + 4)

    def luogo_in(self, p):
        for g in ORDINE:
            if self.area_cartello(g).collidepoint(p) or self.AREA_LUOGO[g].collidepoint(p):
                return g
        return None

    def pos_pedina(self):
        if self.ramo is None:
            return self.casa
        return self.sentieri[self.ramo].punto(self.s)

    def arrivata(self):
        return self.ramo == self.sel and self.s >= self.sentieri[self.sel].L - 0.5

    # ------------------------------------------------------------ azioni
    def scegli(self, g, suono=False):
        if g != self.sel:
            self.sel = g
            self.benvenuto = None                       # il paziente ha capito come si sceglie: il fumetto si chiude
            if suono:
                self.app.suoni.play("click", 0.45)

    def avvia(self, g=None):
        if self.uscita:
            return
        if g:
            self.scegli(g)
        if self.arrivata() or self.avvia_dopo == self.sel:     # gia' sul posto, o secondo comando sullo stesso luogo: si entra
            self.entra()
        else:
            self.avvia_dopo = self.sel

    def entra(self):
        g = self.sel
        self.app._hub_sel = g
        self.app._iride = True                          # la scena successiva entra in dissolvenza dal buio dell'iride
        self.app.suoni.play("ok")
        self.uscita = [0.0, g]                          # breve chiusura "a iride" sulla pedina, poi il gioco

    def muovi(self, d):
        self.benvenuto = None
        i = ORDINE.index(self.sel)
        self.scegli(ORDINE[(i + d) % len(ORDINE)])
        self.avvia_dopo = None
        self.sosta = None

    def eventi(self, e):
        a = self.app
        if self.uscita:
            return
        if self.rivela and (e.type == pygame.KEYDOWN or (e.type == pygame.MOUSEBUTTONDOWN and e.button == 1)):
            self.salta_rivelazione()
            return
        card, conn, tast, edit, logout = self.rc()
        if e.type == pygame.MOUSEMOTION:
            if self.ultimo_mouse and math.dist(self.ultimo_mouse, e.pos) < 4:
                return                                  # micro-movimenti (tremore): ignorati
            self.ultimo_mouse = e.pos
            g = self.luogo_in(e.pos)
            if not (g and g != self.sel and self.avvia_dopo is None):
                self.sosta = None
            elif not (self.sosta and self.sosta[0] == g):   # sempre sullo stesso luogo (anche tremando): il tempo continua
                self.sosta = [g, self.t]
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
                self.prossima = ("medico", a.user["name"], "hub")
            else:
                g = self.luogo_in(p)
                if g:
                    self.sosta = None
                    if g == self.sel:
                        self.avvia(g)
                    else:                                   # primo clic su un altro luogo: lo sceglie soltanto
                        self.scegli(g, suono=True)
                        self.avvia_dopo = None
        elif e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_LEFT, pygame.K_UP):
                self.muovi(-1)
            elif e.key in (pygame.K_RIGHT, pygame.K_DOWN):
                self.muovi(1)
            elif e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.avvia()
            elif e.key == pygame.K_ESCAPE:
                self.prossima = "welcome"

    # ------------------------------------------------------------ logica (solo grafica e navigazione)
    def aggiorna(self, dt):
        self.t += dt
        self.mappa.aggiorna(dt)
        self._suoni_porto(dt)
        if self.benvenuto is not None:
            self.benvenuto += dt
        if self.uscita:
            self.uscita[0] += dt
            if self.uscita[0] >= 0.42:
                g = self.uscita[1]
                self.prossima = ("menu", g) if g in ("controllo", "relax") else g
            return
        for g in ORDINE:                                # il cartello scelto sale di 6 px con una breve transizione
            self.alza[g] += clamp((6.0 if g == self.sel else 0.0) - self.alza[g], -40 * dt, 40 * dt)
        self._scintille(dt)
        if self.rivela:
            self._passo_rivelazione(dt)
            return                                      # durante l'animazione la pedina resta ferma
        if self.sosta and self.t - self.sosta[1] >= SOSTA_MOUSE:
            self.scegli(self.sosta[0], suono=True)
            self.sosta = None
        self._meteo_personaggio(dt)
        self._aggiorna_marinaio(dt)
        x0, _ = self.pos_pedina()
        if getattr(self, "_meta", None) != self.sel:    # nuova meta: velocita' del tragitto (passo tranquillo, ma mai > DURATA_MAX)
            self._meta = self.sel
            resto = (self.s if self.ramo not in (None, self.sel) else -self.s) + self.sentieri[self.sel].L
            self.v_viaggio = max(V_PEDINA, resto / DURATA_MAX)
        v = self.v_viaggio * dt                         # pedina: prima torna alla piazzetta, poi imbocca il sentiero scelto
        if self.ramo != self.sel:
            if self.ramo is not None and self.s > 0:
                self.s = max(0.0, self.s - v)
            if self.ramo is None or self.s <= 0:
                self.ramo, self.s = self.sel, 0.0
        else:
            self.s = min(self.sentieri[self.sel].L, self.s + v)
        x1, _ = self.pos_pedina()
        if abs(x1 - x0) > 0.05:
            self.verso = 1 if x1 > x0 else -1
        if self.in_cammino():
            self.passo += dt * V_ANIM * self.v_viaggio / V_PEDINA
        if self.avvia_dopo and self.avvia_dopo == self.sel and self.arrivata():
            self.entra()

    def in_cammino(self):
        return self.ramo is not None and not self.arrivata() and (self.ramo != self.sel or self.s < self.sentieri[self.sel].L)

    def _meteo_personaggio(self, dt):
        """Sotto la pioggia il personaggio si bagna piano piano; quando smette si asciuga (ancora piu' piano)."""
        piove = self.mappa.k_pioggia if self.app.porto.meteo == "pioggia" else 0.0
        if piove > 0.2:
            self.bagnato = min(1.0, self.bagnato + dt * 0.22 * piove)
        else:
            self.bagnato = max(0.0, self.bagnato - dt * 0.07)
        if self.bagnato > 0.15 and self.rng.random() < dt * 7 * self.bagnato:   # gocce che colano dai vestiti
            self.gocce.append([self.rng.uniform(-8, 8), -self.rng.uniform(4, 20), 0.0])
        for g in self.gocce:
            g[2] += dt
            g[1] += dt * 60 * (0.3 + g[2] * 3)
        self.gocce = [g for g in self.gocce if g[2] < 0.35]

    def _scintille(self, dt):
        for sc in self.scintille:
            sc[0] += sc[2] * dt
            sc[1] += sc[3] * dt
            sc[4] += dt
        self.scintille = [sc for sc in self.scintille if sc[4] < sc[5]]

    def _suoni_porto(self, dt):
        a = self.app
        a.suoni.loop("mare", True, 0.16)
        a.suoni.loop("pioggia", a.porto.meteo == "pioggia", 0.2)
        self.t_gabbiano -= dt
        self.t_campana -= dt
        if self.t_gabbiano <= 0:                        # gabbiani di giorno col bel tempo, campana di una boa lontana
            self.t_gabbiano = self.rng.uniform(7, 18)
            if a.porto.cielo[2] < 0.5 and a.porto.meteo == "sole":
                a.suoni.play(self.rng.choice(("gabbiano1", "gabbiano2")), self.rng.uniform(0.15, 0.3))
        if self.t_campana <= 0:
            self.t_campana = self.rng.uniform(24, 46)
            a.suoni.play("campana", 0.14)

    def _passo_rivelazione(self, dt):
        self.rivela_t += dt
        if not self.rivela_fx:                          # suono e scintille una sola volta per voce
            self.rivela_fx = True
            self.app.suoni.play("stelle" if len(self.rivela) % 2 else "ding", 0.6)
            for r, _ in self.rivela[0][0]:
                if r.size == (W, H):                    # il borgo intero: scintille sulle case, non sul mare o sui pannelli
                    r = AREA_BORGO
                for _ in range(min(24, 8 + r.w * r.h // 4000)):
                    self.scintille.append([self.rng.uniform(r.left, r.right), self.rng.uniform(r.top, r.bottom),
                                           self.rng.uniform(-25, 25), self.rng.uniform(-60, -20), 0.0, self.rng.uniform(.7, 1.3)])
        gradino = min(4, int(self.rivela_t / 0.2) + 1)  # dissolvenza a 4 gradini (lo sfondo si ricompone solo 4 volte)
        if gradino > self.rivela_i:
            self.rivela_i = gradino
            self._applica(self.rivela[0], gradino / 4)
        if self.rivela_t >= 1.0:
            self.rivela.pop(0)
            self.rivela_t, self.rivela_i, self.rivela_fx = 0.0, 0, False
            if not self.rivela:
                self.salta_rivelazione()

    # ------------------------------------------------------------ disegno
    def disegna(self, s):
        _, piedi = self.pos_pedina()
        attori = [(piedi, self._disegna_pedina)]
        if self.mar_visibile():
            attori.append((self.mar_y, self._disegna_marinaio))
        self.mappa.disegna(s, suolo=self._suolo, attori=attori)
        for x, y, vx, vy, age, life in self.scintille:
            k = 1 - age / life
            star(s, (x, y), 3 + 5 * k, mix(WHITE, (255, 226, 120), k), mix(WHITE, MUSTARD, k))
        for g in ORDINE:
            sel = g == self.sel
            r = self.cartello_r[g]
            dy = -round(self.alza[g])
            if sel and not self.rivela:
                nx, ny = self.CORDA_VERSO.get(g, self.nodi[g])
                if g in self.CORDA_VERSO:
                    ax, ay = r.left + 6, r.top + dy + 28
                else:
                    ax, ay = clamp(nx, r.left + 30, r.right - 30), r.top + dy - ALT_LINGUETTA + 4
                self._corda(s, (ax, ay), (nx, ny))
            if sel and not self.rivela:
                lg = self.linguetta
                s.blit(lg, (r.centerx - (lg.get_width() - 6) // 2, r.top + dy - ALT_LINGUETTA - 4))
            s.blit(self.cartelli[g][1 if sel else 0], (r.x, r.y + dy))
        self._ui(s)
        if self.uscita:
            self._iride(s, self.uscita[0] / 0.42)

    def _corda(self, s, a, b):
        """Corda tratteggiata a doppio tratto (bordo scuro + interno dorato): si vede su roccia, mare e di notte."""
        L = math.dist(a, b)
        if L < 4:
            return
        n = max(2, int(L / 12))
        for i in range(0, n, 2):
            u0, u1 = i / n, min(1, (i + 1) / n)
            p0 = (a[0] + (b[0] - a[0]) * u0, a[1] + (b[1] - a[1]) * u0)
            p1 = (a[0] + (b[0] - a[0]) * u1, a[1] + (b[1] - a[1]) * u1)
            pygame.draw.line(s, INK, p0, p1, 7)
            pygame.draw.line(s, (252, 226, 150), p0, p1, 3)
        pygame.draw.circle(s, INK, (int(b[0]), int(b[1])), 6)
        pygame.draw.circle(s, (252, 226, 150), (int(b[0]), int(b[1])), 3)

    def _suolo(self, s):
        """Cose a terra (sotto lampioni e personaggio): il sentiero scelto e le caselle dei luoghi."""
        t = self.t
        if not self.rivela and not self.arrivato():     # puntini dorati in pixel che "camminano" piano verso il luogo
            sent = self.sentieri[self.sel]
            passo = 18
            col = (255, 220, 105) if not self.uscita else WHITE
            for i in range(1, int(sent.L / passo)):
                x, y = sent.punto(i * passo + (t * 22) % passo)
                x, y = int(x), int(y)
                pygame.draw.circle(s, INK, (x, y), 5)
                pygame.draw.circle(s, col, (x, y), 3)
        st = tuple(round(v, 2) for v in self.mappa.stato)  # le piattaforme prendono la luce del momento (notte, pioggia...)
        if getattr(self, "_st_piatti", None) != st:
            self._st_piatti = st
            self._piatti = (M.gradua(self.piatto, self.mappa.stato, diag=self.mappa.diag), self.piatto_sel)   # quella scelta resta accesa (segnale)
        for g in ORDINE:
            x, y = self.nodi[g]
            img = self._piatti[1 if g == self.sel else 0]
            s.blit(img, (int(x - img.get_width() / 2), int(y - img.get_height() / 2 + 2)))

    def arrivato(self):
        """Il personaggio e' gia' sul luogo scelto (allora i puntini del sentiero non servono)."""
        return False

    def _sprite_personaggio(self):
        """Avatar intero (o asset personalizzato se PERSONAGGIO_ASSET e' impostato), scalato con SCALA_PERSONAGGIO."""
        a = self.app
        cam = self.in_cammino() and not self.uscita
        f = int(self.passo) % 4 if cam else int(self.t * 1.6) % 2
        scala = getattr(self, "SCALA_PERSONAGGIO", SCALA_PERSONAGGIO)
        asset = getattr(self, "PERSONAGGIO_ASSET", PERSONAGGIO_ASSET)
        chiave = ("cam" if cam else "fermo", f, self.verso < 0)

        if asset:
            spr_custom = _carica_sprite_da_asset(asset, scala, nomi_default=())
            if spr_custom is not None:
                asciutto, fradicio = spr_custom[chiave]
                img = asciutto
                if self.bagnato > 0.02:
                    img = asciutto.copy()
                    fradicio.set_alpha(int(255 * self.bagnato))
                    img.blit(fradicio, (0, 0))
                return M.gradua(img, self.mappa.stato, diag=self.mappa.diag)

        cache = self.__dict__.setdefault("_spr", {})
        chiave_sc = (*chiave, scala)
        if chiave_sc not in cache:
            img = body_native(a.look, "walk" if cam else "idle", f)
            if self.verso < 0:
                img = pygame.transform.flip(img, True, False)
            wet = _bagnato(img)
            if abs(scala - 1.0) > 1e-3:
                sz = (max(8, round(img.get_width() * scala)), max(12, round(img.get_height() * scala)))
                img = pygame.transform.scale(img, sz)
                wet = pygame.transform.scale(wet, sz)
            cache[chiave_sc] = (img, wet)
        asciutto, fradicio = cache[chiave_sc]
        img = asciutto
        if self.bagnato > 0.02:
            img = asciutto.copy()
            fradicio.set_alpha(int(255 * self.bagnato))
            img.blit(fradicio, (0, 0))
        return M.gradua(img, self.mappa.stato, diag=self.mappa.diag)

    def _sprite_marinaio(self):
        cam = self.mar_stato in ("esce", "gira", "rientra") and not self.uscita
        f = int(self.mar_passo) % 4 if cam else int(self.t * 1.6) % 2
        asciutto, fradicio = self.mar_spr[("cam" if cam else "fermo", f, self.mar_verso < 0)]
        img = asciutto
        if self.mar_bagnato > 0.02:
            img = asciutto.copy()
            fradicio.set_alpha(int(255 * self.mar_bagnato))
            img.blit(fradicio, (0, 0))
        return M.gradua(img, self.mappa.stato, diag=self.mappa.diag)

    def _disegna_personaggio_mappa(self, s, x, y, img, bagnato, gocce, alpha=255):
        x, y = int(x), int(y)
        w, h = img.get_size()
        buio, _, pioggia = self.mappa.stato[:3]
        k_a = clamp(alpha / 255.0, 0.0, 1.0)
        lx, ly = None, None
        if buio > 0.35:                                 # di notte l'ombra punta lontano dal lampione piu' vicino
            luci = [o["luce"] for o in self.mappa.oggetti if o.get("luce") and self.mappa._visibile(o)]
            if luci:
                lx, ly = min(luci, key=lambda p: math.dist(p, (x, y)))
                if math.dist((lx, ly), (x, y)) > 120:
                    lx = None
        om = _statico_ombra(w)
        ow, oh = om.get_size()
        if lx is not None:
            dx = clamp((x - lx) / 6, -10, 10)
            om.set_alpha(int(150 * (1 - 0.5 * pioggia) * k_a))
            s.blit(om, (x - ow // 2 + dx, y - oh // 2 + 1))
        elif buio < 0.6:
            om.set_alpha(int(120 * (1 - buio) * (1 - 0.6 * pioggia) * k_a))
            s.blit(om, (x - ow // 2 + 2, y - oh // 2))
        if pioggia > 0.3 and bagnato > 0.1:             # riflesso capovolto sui ciottoli bagnati
            rif = pygame.transform.flip(img, False, True)
            rif.set_alpha(int(70 * pioggia * k_a))
            rif_h = max(1, round(h * 14 / 32))
            s.blit(rif, (x - w // 2, y + 1), pygame.Rect(0, 2, w, rif_h))
        if alpha < 255:
            img = img.copy()
            img.set_alpha(int(alpha))
        s.blit(img, (x - w // 2, y - h + 2))
        if k_a > 0.4:
            sx, sy = w / 24.0, h / 32.0
            for gx, gy, age in gocce:                   # gocce che colano
                s.fill((196, 214, 236), (x + int(gx * sx), y - h + 2 + int((22 + gy) * sy), 1, 2))

    def _disegna_pedina(self, s):
        x, y = self.pos_pedina()
        self._disegna_personaggio_mappa(s, x, y, self._sprite_personaggio(), self.bagnato, self.gocce, 255)

    def _disegna_marinaio(self, s):
        self._disegna_personaggio_mappa(s, self.mar_x, self.mar_y, self._sprite_marinaio(), self.mar_bagnato, self.mar_gocce, self.mar_alpha)

    def _ui(self, s):
        a, mp = self.app, self.app.mpos
        card, conn, tast, edit, logout = self.rc()
        s.blit(self.scheda[1 if card.collidepoint(mp) else 0], card.topleft)
        tt = self.banner_cresce if self.rivela else self.titolo
        s.blit(tt, (W // 2 - (tt.get_width() - 6) // 2, 20))

        sp = pygame.Rect(W - 24 - 288, 20, 288, 110)
        s.blit(_tavola(sp.w, sp.h, _LEGNO_BASE, 1901, 14, _OTTONE, True), sp.topleft)
        inp = a.inp
        ok = inp.pronto and not inp.tastiera
        stato = inp.stato_txt.split(":")[0] if font(16, False).size(inp.stato_txt)[0] > 232 else inp.stato_txt
        txt(s, fit(stato, font(16, False), 232), 16, _CREMA_TXT, (sp.x + 16, sp.y + 18), "midleft", bold=False, shadow=_BORDO_LEGNO)
        led = LED["ok"] if ok else LED["tastiera"] if inp.tastiera else LED["cerca"] if inp.cerca else LED["no"]
        lx, ly = sp.right - 22, sp.y + 18
        pygame.draw.circle(s, _BORDO_LEGNO, (lx, ly), 9)
        pygame.draw.circle(s, _OTTONE, (lx, ly), 8)
        pygame.draw.circle(s, led, (lx, ly), 6)
        pygame.draw.circle(s, (255, 255, 255), (lx - 2, ly - 2), 1)

        lab = "Sensore collegato" if ok else "Ricerca in corso..." if inp.cerca else "Collega il sensore"
        bc = (48, 114, 78) if ok else (124, 92, 42) if inp.cerca else (148, 86, 36)
        bh = (64, 138, 94) if ok else (146, 110, 52) if inp.cerca else (172, 104, 44)
        _bottone_legno(s, conn, lab, conn.collidepoint(mp), 18, bc, bh, _ORO if ok else _OTTONE, 1905, 10)
        if not ok and not inp.cerca:
            p = 0.5 + 0.5 * math.sin(self.t * 3.8)
            pygame.draw.rect(s, mix(_OTTONE, _ORO, p), conn, 2, border_radius=10)
        tc, th = ((46, 108, 104), (62, 132, 126)) if inp.tastiera else (_NAVY_LEGNO, (48, 76, 104))
        _bottone_legno(s, tast, "Usa la tastiera: " + ("SÌ" if inp.tastiera else "NO"), tast.collidepoint(mp), 16, tc, th, _OTTONE, 1908, 8)

        _bottone_legno(s, edit, "Modifica avatar", edit.collidepoint(mp), 17, seed=1921, r=10)
        _bottone_legno(s, logout, "Cambia utente", logout.collidepoint(mp), 17, seed=1925, r=10)

        rm = self.r_medico()
        hov = rm.collidepoint(mp)
        s.blit(_tavola(rm.w, rm.h, _LEGNO_HOVER if hov else _LEGNO_BASE, 1933, 14, _ORO if hov else _OTTONE, True), rm.topleft)
        icona_medico(s, rm.centerx, rm.centery - 2, 0.38)
        if hov:
            tl, ft = "Area medico", font(16, True)
            tw = ft.size(tl)[0] + 22
            s.blit(_tavola(tw, 28, _NAVY_LEGNO, 1940, 8, _OTTONE, False), (rm.left - tw - 10, rm.centery - 14))
            text(s, tl, ft, _CREMA_TXT, (rm.left - tw // 2 - 10, rm.centery), shadow=_BORDO_LEGNO)

        benvenuto_on = self.benvenuto is not None and self.benvenuto < BENVENUTO_S and not self.uscita
        if benvenuto_on:
            x, y = self.a_schermo(self.pos_pedina())
            h_pg = round(32 * getattr(self, "SCALA_PERSONAGGIO", SCALA_PERSONAGGIO))
            _fumetto_pergamena(s, f"Ciao {a.user['name']}! Questo è il tuo porto: scegli dove andare.", (int(x), int(y - h_pg - 8)), font(20, True), 300)
        elif self.mar_frase and self.mar_visibile() and self.mar_alpha > 200 and not self.rivela and not self.uscita:
            self._disegna_fumetto_marinaio(s)

        tk = self.tasti_salta if self.rivela else self.tasti
        s.blit(tk, (W // 2 - (tk.get_width() - 6) // 2, H - 37 - (tk.get_height() - 8) // 2))

    def _iride(self, s, k):
        """Chiusura a iride sulla pedina (come nelle mappe dei giochi di piattaforme). Superficie preparata una volta."""
        x, y = self.a_schermo(self.pos_pedina())
        r = int((1 - smooth(k)) * 1500)
        self.iride.fill((14, 18, 30))
        if r > 0:
            pygame.draw.circle(self.iride, (255, 0, 255), (int(x), int(y) - 30), r)
        s.blit(self.iride, (0, 0))