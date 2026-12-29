"""HUB sull'ISOLA (mappa in pixel art con le 40 fasi) con una TELECAMERA.

Funziona come l'hub di prima (stessi comandi, stesso contratto con i giochi, vedi hub.py); in piu':
- la telecamera NON si muove quando il personaggio cammina (inquadratura sempre intera); si muove solo per l'isola che
  cresce. Movimenti lenti e morbidi (niente scatti: pazienti anziani, possibile capogiro);
- quando l'isola CRESCE (fasi nuove dall'ultima visita) la telecamera va su ogni fase nuova, la si vede costruirsi
  dal basso verso l'alto (con polvere e scintille), resta un attimo e poi passa alla successiva; alla fine torna
  all'isola intera. INVIO o clic saltano l'animazione (come prima).
Il mondo (mappa, sentiero, personaggio, scintille) si disegna su una superficie a parte; se la telecamera e' vicina
se ne prende il riquadro inquadrato e lo si ingrandisce. Cartelli, scheda e pulsanti restano fermi sopra.
"""
import json
import math
import random
import time
from collections import deque
from pathlib import Path

import pygame
from gioco.nucleo.config import CREAM, H, MUSTARD, USERS_FILE, W, WHITE
from gioco.nucleo.utils import clamp, mix, smooth
from gioco.nucleo.ui import fit, font, star, text, txt
from gioco.grafica.grafica import bust_img
from gioco.nucleo.dati import LIVELLI, STAT, lab_stat, livello, save_users
from gioco.nucleo.scene_base import Scena, etichetta, fondo, icona_medico
from gioco.grafica import mappa_base as M
from gioco.grafica import isola as I
from gioco.schermate.isola_base import HubMappa, _Sentiero, ORDINE, INFO, LED, _tavola
try:
    from gioco.grafica.mondi import fondo as _fondo_porto
except Exception:
    _fondo_porto = None

# Movimenti di camera dolci e brevi (pazienti anziani / post-ictus: niente cinetosi, sempre un riferimento dell'isola)
ZOOM_FASE = (1.3, 1.5)       # zoom sulle fasi nuove: si vede il dettaglio senza perdere il resto dell'isola
RAPIDITA = {"zoom_su": 1.6, "zoom_giu": 1.4, "centro": 2.6}     # 1/s: quanto in fretta la telecamera raggiunge la meta
DURATA = {"vola": 1.2, "costruisci": 1.6, "ammira": 1.6, "torna": 1.3}   # ammira: il tempo di riconoscere il pezzo nuovo
MAX_GRUPPI = 3               # al massimo 3 tappe: 2-3 fasi una per una, le altre insieme (vista larga) nell'ultima
SFALSA = 0.4                 # nel gruppo finale le fasi partono una dopo l'altra (da sinistra), non tutte insieme
GUARDIA_SALTA = 0.8          # s: un clic involontario appena rientrati non salta il premio
UI_FADE = 0.3                # s: le schede si nascondono/riappaiono durante la costruzione

# Palette legno scuro ad alto contrasto (locale a hub_isola.py: massima leggibilita' su mappa chiara/mare)
_LEGNO_SCURO      = (52, 31, 18)      # noce scuro per banner superiori, scheda avatar, pannello sensore
_LEGNO_NON_SEL    = (42, 32, 26)      # noce freddo e spento per le modalita' NON selezionate
_LEGNO_SEL        = (108, 56, 20)     # mogano caldo e luminoso per la modalita' SELEZIONATA
_LEGNO_CRESCE     = (114, 66, 20)     # legno ambrato scuro per "Il tuo porto cresce!"
_LEGNO_BTN        = (58, 35, 20)      # pulsanti standard
_LEGNO_BTN_HOV    = (92, 56, 30)      # pulsanti hover
_LEGNO_OK         = (28, 92, 48)      # sensore collegato
_LEGNO_OK_HOV     = (40, 114, 62)
_LEGNO_ATTESA     = (146, 82, 16)     # collega sensore / tastiera attiva
_LEGNO_ATTESA_HOV = (176, 102, 24)

_OMBRA_SCURA      = (18, 9, 4)        # contorno netto e ombra testi
_OTTONE_SPENTO    = (116, 94, 66)     # bordo discreto sui cartelli non selezionati
_OTTONE_HOV_DIM   = (168, 138, 92)    # bordo leggermente piu' chiaro su hover di un non selezionato
_OTTONE_SCURO     = (196, 152, 78)    # ottone caldo standard
_ORO_VIVO         = (255, 214, 82)    # oro brillante per lo stato attivo / selezionato
_ORO_SPENTO       = (204, 162, 54)    # bordo oro leggermente attenuato su cartello non selezionato

_TXT_CHIARO       = (255, 250, 236)   # bianco avorio ad alto contrasto
_TXT_ORO          = (255, 224, 126)   # oro leggibile per sottotitoli e grado
_TXT_DIM_TIT      = (216, 206, 190)   # titolo non selezionato (leggibile ma chiaramente spento)
_TXT_DIM_SUB      = (186, 174, 154)   # sottotitolo non selezionato

# Cache superfici legnose riutilizzate ogni fotogramma (leggero anche su Raspberry Pi)
_CACHE_LEGNO = {}
_SEEDS_CARTELLI = {"controllo": 411, "relax": 733, "sereno": 919}
_PAD_CARTELLO = 6                     # margine esterno per l'alone dorato e l'ombra del cartello selezionato



# ------------------------------------------------------------ persistenza modalita' (isola / menu) in dati/utenti.json
_MODO_ISOLA = "isola"
_MODO_MENU = "menu"


def _percorso_utenti():
    """Restituisce il percorso reale di utenti.json (USERS_FILE da config.py)."""
    uf = globals().get("USERS_FILE")
    if uf:
        return Path(uf)
    radici = [Path.cwd()] + list(Path(__file__).resolve().parents[:4])
    for r in radici:
        p = r / "dati" / "utenti.json"
        if p.is_file():
            return p
    return Path.cwd() / "dati" / "utenti.json"


def _leggi_hub_modo_utente(nome, user_dict=None):
    """Legge `hub_modo` dal profilo utente (in memoria e da USERS_FILE).
    - "menu"  -> Modalita' Menu'
    - "isola" o assente (utenti vecchi) -> Modalita' Isola
    """
    val = user_dict.get("hub_modo") if isinstance(user_dict, dict) else None
    if val not in (_MODO_ISOLA, _MODO_MENU):
        p = _percorso_utenti()
        if p.is_file():
            try:
                with open(p, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict) and item.get("name") == nome:
                            val = item.get("hub_modo")
                            break
            except Exception:
                val = None
    return _MODO_MENU if val == _MODO_MENU else _MODO_ISOLA


def _salva_hub_modo_utente(app, nome, modo):
    """Salva `hub_modo` sul profilo utente e su dati/utenti.json tramite app.salva() / save_users()."""
    modo_val = _MODO_MENU if modo == _MODO_MENU else _MODO_ISOLA
    if isinstance(getattr(app, "user", None), dict):
        app.user["hub_modo"] = modo_val
    users = getattr(app, "users", None)
    if isinstance(users, list):
        for item in users:
            if isinstance(item, dict) and item.get("name") == nome:
                item["hub_modo"] = modo_val

    salvato = False
    try:
        if hasattr(app, "salva") and callable(app.salva):
            res = app.salva()
            salvato = (res is not False)
        elif isinstance(users, list) and "save_users" in globals():
            salvato = bool(save_users(users))
    except Exception:
        salvato = False

    if not salvato:
        p = _percorso_utenti()
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            data = []
            if p.is_file():
                with open(p, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if isinstance(loaded, list):
                    data = loaded
            trovato = False
            for item in data:
                if isinstance(item, dict) and item.get("name") == nome:
                    item["hub_modo"] = modo_val
                    trovato = True
                    break
            if not trovato:
                data.append({"name": nome, "hub_modo": modo_val})
            with open(p, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


# ------------------------------------------------------------ grafica portuale per Modalita' Menu' (stile Profilo)
_PORT_BORDO = (32, 18, 10)
_PORT_SCURO = (62, 38, 22)
_PORT_OTTONE = (182, 144, 72)
_PORT_CARTA = (228, 212, 178)
_PORT_MARINA = (28, 52, 76)
_PORT_STILE_GIOCO = {
    "sereno":    ("tonnellate", (158, 66, 38), (244, 224, 204)),
    "controllo": ("navi",       (38, 76, 112), (216, 230, 240)),
    "relax":     ("giorni",     (34, 98, 90),  (212, 234, 226)),
}


def _p_c(base, dv):
    return tuple(clamp(int(v + dv), 0, 255) for v in base)


def _p_mask(sz, pts):
    m = pygame.Surface(sz, pygame.SRCALPHA)
    pygame.draw.polygon(m, (255, 255, 255, 255), pts)
    return m


def _p_strappo(x, y, w, h, rng, amp=2, passo=24):
    pts = [(x + i, y + rng.randint(-amp, amp)) for i in range(0, w, passo)]
    pts += [(x + w + rng.randint(-amp, amp), y + j) for j in range(0, h, passo)]
    pts += [(x + w - i, y + h + rng.randint(-amp, amp)) for i in range(0, w, passo)]
    return pts + [(x + rng.randint(-amp, amp), y + h - j) for j in range(0, h, passo)]


def _p_chiodo(s, x, y, r=5, goccia=0):
    x, y = int(x), int(y)
    if goccia:
        d = pygame.Surface((r * 2 + 6, goccia + r + 4), pygame.SRCALPHA)
        pygame.draw.polygon(d, (94, 42, 22, 125), [(r + 1, r), (r + 5, r), (r + 4, goccia), (r + 2, goccia + 2)])
        s.blit(d, (x - r - 3, y))
    pygame.draw.circle(s, (20, 10, 4), (x + 2, y + 2), r + 1)
    pygame.draw.circle(s, _PORT_BORDO, (x, y), r + 1)
    pygame.draw.circle(s, (86, 82, 80), (x, y), r)
    pygame.draw.circle(s, (132, 68, 36), (x + 1, y + 1), max(1, r - 2))
    pygame.draw.circle(s, (168, 166, 162), (x - 1, y - 1), max(1, r // 2))


def _p_patina_sale(sz, pts, rng, intensita=1.0):
    lay = pygame.Surface(sz, pygame.SRCALPHA)
    for sp, al in ((20, 26), (10, 42), (4, 68)):
        pygame.draw.polygon(lay, (42, 26, 14, int(al * intensita)), pts, sp)
    for _ in range(int(9 * intensita)):
        cx, cy = rng.randint(0, sz[0]), rng.randint(0, sz[1])
        rx, ry = rng.randint(14, 46), rng.randint(10, 28)
        col = (228, 224, 210, rng.randint(18, 42)) if rng.random() < 0.58 else (58, 38, 22, rng.randint(14, 30))
        pygame.draw.ellipse(lay, col, (cx - rx, cy - ry, rx * 2, ry * 2))
    for _ in range(int(34 * intensita)):
        lay.fill((236, 232, 220, rng.randint(40, 95)),
                 (rng.randint(2, max(3, sz[0] - 3)), rng.randint(2, max(3, sz[1] - 3)),
                  rng.randint(1, 3), rng.randint(1, 2)))
    lay.blit(_p_mask(sz, pts), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    return lay


def _p_legno(w, h, base, rng, vert=False, giunti=False):
    pw, ph = (max(6, h // 2), max(6, w // 2)) if vert else (max(6, w // 2), max(6, h // 2))
    s = pygame.Surface((pw, ph))
    s.fill(base)
    for y in range(0, ph, 2):
        dv = int(10 * math.sin(y / ph * math.pi) - 5) + rng.randint(-6, 6)
        pygame.draw.line(s, _p_c(base, dv), (0, y), (pw, y), 2)
    for _ in range(max(18, ph * 2)):
        y, x0 = rng.randint(1, ph - 2), rng.randint(0, max(1, pw - 10))
        pygame.draw.line(s, _p_c(base, rng.choice((-32, -22, -14, 10, 18))),
                         (x0, y), (x0 + rng.randint(14, max(16, pw // 2)), y + rng.randint(-1, 1)), 1)
    sale = pygame.Surface((pw, ph), pygame.SRCALPHA)
    for _ in range(max(6, pw // 36)):
        sx, sy = rng.randint(0, max(1, pw - 20)), rng.randint(1, ph - 2)
        pygame.draw.line(sale, (218, 214, 200, rng.randint(18, 42)),
                         (sx, sy), (sx + rng.randint(12, 46), sy), rng.randint(1, 2))
    s.blit(sale, (0, 0))
    for _ in range(1 if pw < 220 else 2):
        nx, ny = rng.randint(pw // 7, pw - pw // 7), rng.randint(max(4, ph // 4), max(5, ph - ph // 4))
        rx, ry = rng.randint(6, 13), rng.randint(3, max(4, ph // 5))
        pygame.draw.ellipse(s, _p_c(base, -36), (nx - rx, ny - ry, rx * 2, ry * 2), 2)
        pygame.draw.ellipse(s, _p_c(base, -58), (nx - rx // 2, ny - ry // 2, rx, ry))
    if giunti and pw > 240 and rng.random() < 0.78:
        jx = rng.randint(pw // 5, pw - pw // 5)
        pygame.draw.line(s, _p_c(base, -74), (jx, 0), (jx, ph), 2)
        for ox in (-5, 6):
            for oy in (ph // 4, ph * 3 // 4):
                s.fill((30, 16, 8), (jx + ox, oy, 2, 2))
    s = pygame.transform.scale(s, (h, w) if vert else (w, h))
    return pygame.transform.rotate(s, 90) if vert else s


def _p_placca(w, h, fill, bordo, rng, metallo=False, chiodi=(12, 12), pad=10):
    sz = (w + pad * 2, h + pad * 2)
    surf = pygame.Surface(sz, pygame.SRCALPHA)
    pts = _p_strappo(pad, pad, w, h, rng)
    pygame.draw.polygon(surf, (18, 9, 4, 150), [(x + 5, y + 6) for x, y in pts])
    pygame.draw.polygon(surf, fill, pts)
    if metallo:
        cor = pygame.Surface(sz, pygame.SRCALPHA)
        for _ in range(14):
            rx = rng.choice((pad + rng.randint(0, 26), pad + w - rng.randint(0, 26), pad + rng.randint(0, w)))
            col = (118, 56, 32, rng.randint(36, 82)) if rng.random() < 0.65 else (82, 118, 108, rng.randint(30, 62))
            pygame.draw.circle(cor, col, (rx, rng.randint(pad, pad + h)), rng.randint(4, 14))
        cor.blit(_p_mask(sz, pts), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        surf.blit(cor, (0, 0))
        pygame.draw.polygon(surf, bordo, _p_strappo(pad + 5, pad + 5, w - 10, h - 10, rng, 1, 26), 2)
    else:
        surf.blit(_p_patina_sale(sz, pts, rng, 0.9), (0, 0))
    pygame.draw.polygon(surf, _PORT_BORDO, pts, 3)
    cx, cy = chiodi
    dg = 12 if h >= 50 else 0
    _p_chiodo(surf, pad + cx, pad + cy, 4, dg)
    _p_chiodo(surf, pad + w - cx, pad + cy, 4, dg)
    if h >= 90:
        _p_chiodo(surf, pad + cx, pad + h - cy, 4)
        _p_chiodo(surf, pad + w - cx, pad + h - cy, 4)
    return surf


def _p_ill_modalita(g, rng, out_size=(150, 96)):
    """Riusa esattamente le stesse 3 illustrazioni del Profilo (container, faro/nave, vetro/vela)."""
    k = _PORT_STILE_GIOCO.get(g, ("giorni",))[0]
    iw, ih = 256, 164
    s = pygame.Surface((iw, ih))
    if k == "tonnellate":
        for y in range(106):
            pygame.draw.line(s, mix((72, 112, 146), (226, 178, 132), y / 105), (0, y), (iw, y))
        pygame.draw.rect(s, (48, 88, 120), (0, 98, iw, 34))
        pygame.draw.rect(s, (136, 124, 108), (0, 128, iw, 36))
        pygame.draw.line(s, (58, 48, 40), (0, 128), (iw, 128), 3)
        for rx, ry, rw, rh, c in ((12, 90, 98, 38, (46, 102, 134)), (116, 90, 98, 38, (168, 70, 46)),
                                  (20, 52, 94, 38, (198, 148, 54)), (128, 32, 90, 36, (50, 124, 98))):
            pygame.draw.rect(s, c, (rx, ry, rw, rh), border_radius=2)
            for gx in range(rx + 12, rx + rw - 8, 12):
                pygame.draw.line(s, _p_c(c, -42), (gx, ry + 5), (gx, ry + rh - 5), 3)
            pygame.draw.rect(s, (38, 26, 20), (rx, ry, rw, rh), 3, border_radius=2)
        for cx in (146, 200):
            pygame.draw.line(s, (40, 42, 48), (cx, 0), (cx, 22), 3)
        pygame.draw.rect(s, (214, 166, 48), (134, 18, 78, 12), border_radius=2)
        pygame.draw.rect(s, (38, 28, 22), (134, 18, 78, 12), 2, border_radius=2)
    elif k == "navi":
        for y in range(104):
            pygame.draw.line(s, mix((18, 36, 62), (48, 84, 118), y / 103), (0, y), (iw, y))
        for y in range(102, ih):
            pygame.draw.line(s, mix((24, 58, 90), (14, 36, 62), (y - 102) / max(1, ih - 103)), (0, y), (iw, y))
        pygame.draw.polygon(s, (62, 52, 46), [(0, 122), (20, 99), (64, 103), (84, 128), (0, 130)])
        pygame.draw.polygon(s, (226, 220, 206), [(28, 103), (52, 103), (46, 42), (34, 42)])
        pygame.draw.polygon(s, (176, 56, 46), [(30, 88), (50, 88), (48, 70), (32, 70)])
        pygame.draw.rect(s, (246, 220, 138), (34, 26, 12, 14))
        pygame.draw.polygon(s, (176, 56, 46), [(30, 26), (50, 26), (40, 16)])
        fas = pygame.Surface((iw, ih), pygame.SRCALPHA)
        pygame.draw.polygon(fas, (248, 224, 138, 52), [(42, 32), (iw, 64), (iw, 134)])
        s.blit(fas, (0, 0))
        pygame.draw.rect(s, (166, 56, 44), (156, 60, 14, 22))
        pygame.draw.rect(s, (224, 220, 208), (136, 74, 44, 22), border_radius=2)
        for wx in (143, 155, 167):
            pygame.draw.rect(s, (248, 212, 108), (wx, 80, 7, 8))
        scafo = [(110, 94), (240, 94), (226, 124), (122, 124)]
        pygame.draw.polygon(s, (40, 50, 64), scafo)
        pygame.draw.polygon(s, (164, 54, 46), [(116, 111), (232, 111), (226, 124), (122, 124)])
        pygame.draw.polygon(s, (22, 26, 34), scafo, 3)
        for wy, col in ((124, (24, 66, 100)), (142, (16, 46, 76))):
            pts = [(x, wy + int(math.sin(x * 0.07 + wy) * 5)) for x in range(-4, iw + 10, 10)]
            pygame.draw.polygon(s, col, pts + [(iw + 8, ih), (-4, ih)])
            pygame.draw.lines(s, (148, 190, 210), False, pts, 2)
    else:
        for y in range(98):
            pygame.draw.line(s, mix((66, 142, 186), (192, 220, 226), y / 97), (0, y), (iw, y))
        pygame.draw.circle(s, (244, 210, 96), (198, 48), 21)
        for y in range(96, ih):
            pygame.draw.line(s, mix((32, 128, 152), (18, 78, 110), (y - 96) / max(1, ih - 97)), (0, y), (iw, y))
        pygame.draw.polygon(s, (238, 232, 218), [(140, 92), (140, 60), (160, 90)])
        pygame.draw.polygon(s, (192, 72, 52), [(137, 92), (137, 68), (123, 90)])
        pygame.draw.polygon(s, (82, 50, 30), [(118, 94), (164, 94), (156, 104), (126, 104)])
        brina = pygame.Surface((iw, ih), pygame.SRCALPHA)
        brina.fill((218, 230, 234, 188))
        piv = (128, ih + 10)
        fan = [piv] + [(piv[0] + 160 * math.cos(math.radians(a)), piv[1] - 160 * math.sin(math.radians(a))) for a in range(28, 134, 6)]
        pygame.draw.polygon(brina, (0, 0, 0, 0), fan)
        s.blit(brina, (0, 0))
        ang = math.radians(132)
        pygame.draw.line(s, (34, 36, 42), (piv[0] + 20 * math.cos(ang), piv[1] - 20 * math.sin(ang)),
                         (piv[0] + 148 * math.cos(ang), piv[1] - 148 * math.sin(ang)), 8)
        pygame.draw.rect(s, (58, 38, 24), (0, 0, iw, ih), 8)
    ow, oh = out_size
    out = pygame.transform.smoothscale(s, (ow, oh))
    out.blit(_p_patina_sale((ow, oh), [(0, 0), (ow, 0), (ow, oh), (0, oh)], rng, 0.7), (0, 0))
    return out


def _rgb(col):
    return tuple(int(c) for c in col[:3])


def _tavola_cached(w, h, col, seed, r_ang, ottone, chiodi):
    chiave = (w, h, _rgb(col), seed, r_ang, _rgb(ottone), chiodi)
    surf = _CACHE_LEGNO.get(chiave)
    if surf is None:
        if len(_CACHE_LEGNO) > 64:
            _CACHE_LEGNO.clear()
        surf = _tavola(w, h, chiave[2], seed, r_ang, chiave[5], chiodi)
        _CACHE_LEGNO[chiave] = surf
    return surf


def _barra_comp(s, rect, fr, completo=False, oro=False, attivo=True, r_ang=5, tacche=True):
    """Barra di avanzamento scura ad alto contrasto:
    - riempimento azzurro mare/turchese mentre si riempie gradualmente
    - riempimento oro SOLO quando oro=True (nessun ulteriore miglioramento sull'isola / grado massimo)
    - contorno sempre in oro/ottone.
    """
    fr = clamp(fr, 0.0, 1.0)
    trough = (40, 22, 10) if attivo else (26, 20, 16)
    bordo = (_ORO_VIVO if attivo else _ORO_SPENTO) if oro else (_OTTONE_SCURO if attivo else _OTTONE_SPENTO)

    pygame.draw.rect(s, _OMBRA_SCURA, rect.inflate(4, 4), border_radius=r_ang + 2)
    pygame.draw.rect(s, trough, rect, border_radius=r_ang)
    if fr > 0.0:
        fw = min(rect.w, max(3, int(round(rect.w * fr))))
        if oro:
            fill, top_hi = ((250, 198, 52), (255, 236, 146)) if attivo else ((214, 168, 48), (240, 208, 112))
        elif completo:
            fill, top_hi = ((72, 198, 98), (146, 238, 164)) if attivo else ((68, 134, 82), (104, 170, 118))
        else:
            fill, top_hi = ((44, 176, 212), (132, 226, 246)) if attivo else ((42, 116, 142), (88, 156, 180))
        fr_rect = pygame.Rect(rect.x, rect.y, fw, rect.h)
        pygame.draw.rect(s, fill, fr_rect, border_radius=r_ang)
        hi_h = max(2, rect.h // 3)
        if fw > 4:
            pygame.draw.rect(s, top_hi, (rect.x + 2, rect.y + 1, fw - 4, hi_h), border_radius=max(1, r_ang - 1))
    if tacche and rect.w >= 48:
        # Colore RGB opaco (niente alpha su superfici SRCALPHA, che aprirebbe fessure trasparenti)
        col_tacca = (32, 18, 8) if attivo else (20, 14, 10)
        for f in (0.25, 0.5, 0.75):
            tx = rect.x + int(rect.w * f)
            pygame.draw.line(s, col_tacca, (tx, rect.y + 2), (tx, rect.bottom - 3), 1)
    pygame.draw.rect(s, bordo, rect.inflate(2, 2), 2 if (attivo or oro) else 1, border_radius=r_ang + 1)


def _stella_punti(cx, cy, r_ext, r_int):
    """Vertici di una stella a 5 punte centrata in (cx, cy)."""
    pts = []
    for i in range(10):
        ang = math.radians(-90 + i * 36)
        rr = r_ext if i % 2 == 0 else r_int
        pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
    return pts


def _disegna_stelle_menu(s, x, cy, valore, n=5, r=15, gap=37, attivo=True):
    """Disegna n stelle progressive (valore in [0, n]) con riempimento continuo da sinistra a destra."""
    valore = clamp(float(valore), 0.0, float(n))
    vuota_col = (88, 66, 46) if attivo else (112, 94, 74)
    oro_pieno = (248, 194, 42) if attivo else (216, 170, 52)
    oro_hi = (255, 236, 146) if attivo else (238, 212, 126)
    bordo_pieno = (128, 76, 16) if attivo else (98, 68, 30)
    bordo_vuoto = (62, 42, 26)

    for i in range(n):
        cx = int(x + r + i * gap)
        fill_i = clamp(valore - i, 0.0, 1.0)
        pts = _stella_punti(cx, cy, r, r * 0.45)

        # Bagliore caldo dietro la stella completata quando la scheda e' attiva
        if attivo and fill_i >= 0.99:
            gl = pygame.Surface((r * 3, r * 3), pygame.SRCALPHA)
            pygame.draw.circle(gl, (*_ORO_VIVO, 72), (r * 3 // 2, r * 3 // 2), int(r * 1.25))
            s.blit(gl, (cx - r * 3 // 2, cy - r * 3 // 2))

        # Ombra + nicchia vuota
        pygame.draw.polygon(s, (34, 20, 10), [(px + 1, py + 2) for px, py in pts])
        pygame.draw.polygon(s, vuota_col, pts)

        # Riempimento dorato progressivo
        if fill_i > 0.01:
            sz = r * 2 + 6
            st = pygame.Surface((sz, sz), pygame.SRCALPHA)
            c0 = sz // 2
            lpts = _stella_punti(c0, c0, r, r * 0.45)
            pygame.draw.polygon(st, oro_pieno, lpts)
            # Riflesso luminoso sulla parte alta della stella
            hi_pts = _stella_punti(c0, c0 - 1, r * 0.68, r * 0.30)
            pygame.draw.polygon(st, oro_hi, hi_pts)
            if fill_i < 0.99:
                x_left = int(c0 - r)
                w_keep = max(1, int(round((r * 2) * fill_i)))
                clip_r = pygame.Rect(0, 0, x_left + w_keep, sz)
                s.blit(st, (cx - c0, cy - c0), clip_r)
            else:
                s.blit(st, (cx - c0, cy - c0))

        # Contorno nitido
        pygame.draw.polygon(s, bordo_pieno if fill_i >= 0.5 else bordo_vuoto, pts, 2)
    return int(x + (n - 1) * gap + r * 2)


def _bottone_legno(s, r, label, hover, fs=17, evidenzia=False, sel=False, seed=31, r_ang=9, freccia=None):
    """Pulsante compatto in legno scuro con cornice nitida, testo ad alto contrasto ed eventuale freccia vettoriale."""
    if sel:
        base = _LEGNO_OK_HOV if hover else _LEGNO_OK
        ottone = _ORO_VIVO if hover else (130, 224, 148)
    elif evidenzia:
        base = _LEGNO_ATTESA_HOV if hover else _LEGNO_ATTESA
        ottone = _ORO_VIVO
    else:
        base = _LEGNO_BTN_HOV if hover else _LEGNO_BTN
        ottone = _ORO_VIVO if hover else _OTTONE_SCURO
    s.blit(_tavola_cached(r.w, r.h, base, seed, r_ang, ottone, False), r.topleft)
    pygame.draw.rect(s, _OMBRA_SCURA, r, 1, border_radius=r_ang)
    pygame.draw.rect(s, ottone, r.inflate(-2, -2), 2 if hover else 1, border_radius=max(4, r_ang - 1))
    f = font(fs, True)
    pad_f = 22 if freccia else 0
    txt = fit(label, f, r.w - 16 - pad_f)
    tw = f.size(txt)[0]
    cx, cy = r.center
    if freccia == "sx":
        tx = cx + 8
        text(s, txt, f, _TXT_CHIARO, (tx, cy), "center", shadow=_OMBRA_SCURA)
        fx = tx - tw // 2 - 14
        tri = [(fx - 6, cy), (fx + 4, cy - 6), (fx + 4, cy + 6)]
        pygame.draw.polygon(s, _OMBRA_SCURA, [(px + 1, py + 1) for px, py in tri])
        pygame.draw.polygon(s, _ORO_VIVO if hover else _TXT_CHIARO, tri)
    elif freccia == "dx":
        tx = cx - 8
        text(s, txt, f, _TXT_CHIARO, (tx, cy), "center", shadow=_OMBRA_SCURA)
        fx = tx + tw // 2 + 14
        tri = [(fx + 6, cy), (fx - 4, cy - 6), (fx - 4, cy + 6)]
        pygame.draw.polygon(s, _OMBRA_SCURA, [(px + 1, py + 1) for px, py in tri])
        pygame.draw.polygon(s, _ORO_VIVO if hover else _TXT_CHIARO, tri)
    else:
        text(s, txt, f, _TXT_CHIARO, (cx, cy), "center", shadow=_OMBRA_SCURA)


def _bottone_home(s, r, hover, seed=203, r_ang=9):
    """Pulsante quadrato in legno scuro con sola icona casetta (Home)."""
    base = _LEGNO_BTN_HOV if hover else _LEGNO_BTN
    ottone = _ORO_VIVO if hover else _OTTONE_SCURO
    s.blit(_tavola_cached(r.w, r.h, base, seed, r_ang, ottone, False), r.topleft)
    pygame.draw.rect(s, _OMBRA_SCURA, r, 1, border_radius=r_ang)
    pygame.draw.rect(s, ottone, r.inflate(-2, -2), 2 if hover else 1, border_radius=max(4, r_ang - 1))

    cx, cy = r.centerx, r.centery
    col_ic = _ORO_VIVO if hover else _TXT_CHIARO
    tetto = [(cx, cy - 10), (cx - 12, cy), (cx + 12, cy)]
    corpo = pygame.Rect(cx - 8, cy - 1, 16, 11)
    camino = pygame.Rect(cx + 4, cy - 9, 3, 6)
    porta = pygame.Rect(cx - 3, cy + 3, 6, 7)

    # Ombra netta
    pygame.draw.rect(s, _OMBRA_SCURA, camino.move(1, 1))
    pygame.draw.polygon(s, _OMBRA_SCURA, [(x + 1, y + 1) for x, y in tetto])
    pygame.draw.rect(s, _OMBRA_SCURA, corpo.move(1, 1), border_radius=1)

    # Sagoma della casetta e porta ritagliata nel colore di sfondo
    pygame.draw.rect(s, col_ic, camino)
    pygame.draw.polygon(s, col_ic, tetto)
    pygame.draw.rect(s, col_ic, corpo, border_radius=1)
    pygame.draw.rect(s, base, porta, border_top_left_radius=2, border_top_right_radius=2)


class HubIsola(HubMappa):
    # aree cliccabili dei luoghi e ritagli delle icone (coordinate della mappa = schermo con la telecamera ferma)
    AREA_LUOGO = {"controllo": pygame.Rect(200, 147, 175, 240), "relax": pygame.Rect(573, 440, 147, 150),
                  "sereno": pygame.Rect(987, 480, 230, 175)}
    ICONA_RITAGLIO = {"controllo": pygame.Rect(205, 150, 120, 200), "relax": pygame.Rect(355, 545, 150, 150),
                      "sereno": pygame.Rect(1000, 480, 190, 170)}
    # cartelli compatti sul mare e sulle rocce (la mappa e' piena: niente case, barche o banchine coperte)
    POS_CARTELLO = {"controllo": (12, 384, "sx"), "relax": (W // 2, 566, "c"), "sereno": (W - 12, 404, "dx")}
    CORDA_VERSO = {}
    SCALA_CARTELLI = 0.88                               # cartelli piu' compatti (altezza 65 invece di 74)
    ALPHA_NON_SEL = 242                                 # legno scuro quasi pieno: il mare sotto non sporca la leggibilita'
    MOSTRA_SENTIERO = False                             # i pallini gialli del sentiero
    ALT = round(74 * SCALA_CARTELLI)                    # altezza dei cartelli compatti
    VELOCITA_CAMMINO = 0.6                              # 1.0 = come prima; 0.6 = il personaggio va al 60% della velocita'
    TASTI_ANCORA = ("bottomleft", (14, H - 14))         # dove sta il suggerimento dei tasti/frecce (punto di ancoraggio, posizione)
    TITOLO_S = 6.0                                      # il titolo resta 6 s, poi sfuma (copre il mulino e la vigna)
    MARINAIO_CASA_POS = (520, 300)                      # None -> usa I.casa(); oppure (x, y) fisso sulla mappa
    MARINAIO_PORTA_OFF = (0, -6)                        # ritocco (dx, dy) sulla soglia della casetta

    def __init__(self, app):
        Scena.__init__(self, app)
        u = app.user
        self.prog = M.progresso_zone(u)
        self.vis = I.fasi_visibili(self.prog)
        self.sentieri = {g: _Sentiero(I.sentiero(g)) for g in ORDINE}
        self.casa = I.casa()
        self.nodi = {g: I.nodo(g) for g in ORDINE}
        self.passo, self.bagnato, self.gocce, self.verso = 0.0, 0.0, [], 1
        prima = getattr(app, "_hub_sel", None)
        self.sel = prima if prima in ORDINE else "relax"
        self.ramo, self.s = self.sel, self.sentieri[self.sel].L
        self.avvia_dopo, self.t, self.uscita = None, 0.0, None
        self.sosta, self.ultimo_mouse = None, None
        self.alza = {g: (6.0 if g == self.sel else 0.0) for g in ORDINE}
        self.rng = random.Random(77)
        self.scintille, self.polvere = [], []
        self.t_gabbiano, self.t_campana = 2.5, 9.0
        self._init_marinaio()
        self.cam = [1.0, W / 2, H / 2]                          # zoom, centro (coordinate della mappa)
        self.mondo = pygame.Surface((W, H))
        self.zoom_morbido, self._t_zoom = True, 0.0              # zoom sfumato; se la macchina e' lenta passa a pixel netti

        # Modalita' scelta dall'utente letta da dati/utenti.json ("isola" -> isola, "menu" -> menu')
        modo_salvato = _leggi_hub_modo_utente(u["name"], u)
        u["hub_modo"] = modo_salvato
        app._hub_modo = modo_salvato

        # Primo ingresso di un nuovo utente -> prima la schermata di scelta (Isola / Menu')
        vecchio = M.carica_viste().get(u["name"])
        self.rivela, self.riv_stato, self.riv_t, self.costr = [], None, 0.0, []
        self.riv_tot, self.ui_a, self.n_gruppi, self.t_titolo = 0.0, 1.0, 0, 0.0
        self.benvenuto = None
        self.intro = None
        if vecchio is None:
            self.modo_menu = False
            self.scelta_modo = SceltaModalita(app)
        else:
            self.modo_menu = (modo_salvato != _MODO_ISOLA)
            self.scelta_modo = None

        if not self.modo_menu and self.scelta_modo is None and isinstance(vecchio, dict) \
                and all(isinstance(vecchio.get(z), (int, float)) for z in M.ZONE) \
                and all(self.prog[z] >= vecchio[z] - 1e-9 for z in M.ZONE):
            prima_vis = I.fasi_visibili(vecchio)
            nuove = [c for c in self.vis if c not in prima_vis]
            if nuove and set(prima_vis) <= set(self.vis):
                self.mappa = I.MappaIsola(app, self.prog, prima_vis)
                if len(nuove) <= MAX_GRUPPI:
                    gruppi = [[c] for c in nuove]
                else:
                    gruppi = [[c] for c in nuove[:MAX_GRUPPI - 1]] + [nuove[MAX_GRUPPI - 1:]]
                self.rivela, self.riv_stato = gruppi, "vola"
                self.n_gruppi = len(gruppi)
                self._dur = 1.0 if len(gruppi) <= 2 else 0.85   # resta breve (~12 s al massimo, saltabile)
        if not self.rivela:
            self.mappa = I.MappaIsola(app, self.prog)
            if vecchio is not None:
                M.salva_vista(u["name"], self.prog)
        self._prepara_ui()

    # ------------------------------------------------------------ interfaccia compatta in legno scuro
    def rc(self):
        """Scheda compatta, collega sensore, slot tastiera disabilitato (solo shortcut Ctrl+T), slot avatar, tasto home."""
        return (
            pygame.Rect(24, 4, 296, 92),          # scheda avatar rimpicciolita (296x92)
            pygame.Rect(W - 226, 21, 178, 36),    # collega sensore Bluetooth
            pygame.Rect(-1000, -1000, 0, 0),      # bottone tastiera rimosso (si attiva solo con Ctrl+T)
            pygame.Rect(-1000, -1000, 0, 0),      # modifica avatar rimosso (mantiene la tupla a 5 per HubMappa)
            pygame.Rect(24, 104, 42, 42),         # tasto home (sopra la cupola del faro)
        )

    def _scheda(self, hover):
        """Cartello profilo compatto (296x92) in legno scuro ad alto contrasto."""
        u, w, h = self.app.user, 296, 92
        ottone = _ORO_VIVO if hover else _OTTONE_SCURO
        s = pygame.Surface((w + 6, h + 8), pygame.SRCALPHA)
        s.blit(_tavola(w, h, _LEGNO_BTN_HOV if hover else _LEGNO_SCURO, 1842, 12, ottone, True), (0, 0))
        pygame.draw.rect(s, _OMBRA_SCURA, (0, 0, w, h), 2, border_radius=12)
        pygame.draw.rect(s, ottone, (2, 2, w - 4, h - 4), 2, border_radius=10)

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
        pygame.draw.rect(s, _OMBRA_SCURA, pr.inflate(6, 6), 2, border_radius=11)
        pygame.draw.rect(s, ottone, pr.inflate(2, 2), 2, border_radius=9)

        lv, fr = livello(u)
        x0, lw = 90, w - 108
        text(s, fit(u["name"], font(20, True), lw), font(20, True), _TXT_CHIARO, (x0, 21), "midleft", shadow=_OMBRA_SCURA)
        text(s, fit(LIVELLI[lv], font(16, True), lw), font(16, True), _TXT_ORO, (x0, 42), "midleft", shadow=_OMBRA_SCURA)
        _barra_comp(s, pygame.Rect(x0, 61, lw, 13), fr, oro=(lv == len(LIVELLI) - 1), attivo=True, r_ang=4, tacche=True)
        return s

    def area_cartello(self, g):
        return pygame.Rect(self.cartello_r[g])

    def _prepara_ui(self):
        super()._prepara_ui()
        self.scheda = (self._scheda(False), self._scheda(True))
        self.cartello_r = {}
        k = self.SCALA_CARTELLI
        def S(v):
            return int(round(v * k))
        for g in ORDINE:
            nome, sub = INFO[g]
            f1, f2 = font(S(18), True), font(S(15), True)
            w = max(f1.size(nome)[0], f2.size(sub)[0]) + S(82)
            x, y, anc = self.POS_CARTELLO[g]
            self.cartello_r[g] = pygame.Rect(x if anc == "sx" else x - w if anc == "dx" else x - w // 2, y, w, self.ALT)   # sx / dx / c (centrato)
        self.cartelli = {g: (self._cartello(g, False), self._cartello(g, True)) for g in ORDINE}
        self._prepara_menu()
        self.titolo = self._banner("Porto Sereno", self._sottotitolo(), CREAM)
        self._banner_riv = None
        self.banner_cresce = self._banner("Il tuo porto cresce!", "Ogni seduta lo rende più bello", MUSTARD)

    # ------------------------------------------------------------ Modalita' Menu' (bacheca portuale stile Profilo)
    def _crea_bacheca_marinaresca(self):
        """Bacheca portuale in assi di legno salmastro con cornice, linea di marea, chiodi arrugginiti e targa marina."""
        rng = random.Random(1842)
        surf = pygame.Surface((W, H), pygame.SRCALPHA)
        b = 22
        fr = pygame.Rect(92, 62, W - 184, H - 86)
        inn = fr.inflate(-b * 2, -b * 2)

        # Ombra portata sul porto animato dietro la bacheca
        pygame.draw.rect(surf, (10, 6, 4, 145), fr.move(9, 11), border_radius=6)

        # Cornice perimetrale in assi di legno scuro
        surf.blit(_p_legno(fr.w, b, (88, 56, 32), rng), (fr.x, fr.y))
        surf.blit(_p_legno(fr.w, b, (74, 48, 28), rng), (fr.x, fr.bottom - b))
        surf.blit(_p_legno(b, inn.h, (82, 52, 30), rng, vert=True), (fr.x, inn.y))
        surf.blit(_p_legno(b, inn.h, (72, 46, 26), rng, vert=True), (inn.right, inn.y))
        for p1, p2 in ((fr.topleft, inn.topleft), (fr.topright, inn.topright),
                       (fr.bottomleft, inn.bottomleft), (fr.bottomright, inn.bottomright)):
            pygame.draw.line(surf, _PORT_BORDO, p1, p2, 3)
        pygame.draw.rect(surf, _PORT_BORDO, fr, 4)

        # Doghe orizzontali interne con venature, nodi e giunti
        hd = inn.h // 7
        toni = ((146, 98, 60), (132, 88, 54), (154, 104, 64), (138, 92, 56))
        for i in range(7):
            y0 = inn.y + i * hd
            dh = inn.bottom - y0 if i == 6 else hd
            surf.blit(_p_legno(inn.w, dh, toni[i % 4], rng, giunti=True), (inn.x, y0))
            if i:
                pygame.draw.line(surf, (42, 22, 12), (inn.x, y0), (inn.right, y0), 4)
                pygame.draw.line(surf, (176, 132, 88), (inn.x, y0 + 3), (inn.right, y0 + 3), 1)

        # Segno dell'alta marea, salsedine e vignettatura interna
        marea = pygame.Surface(inn.size, pygame.SRCALPHA)
        onde = [(x, inn.h - 118 + int(math.sin(x * 0.011) * 10 + math.sin(x * 0.037) * 4)) for x in range(0, inn.w + 20, 16)]
        pygame.draw.polygon(marea, (24, 30, 26, 54), onde + [(inn.w, inn.h), (0, inn.h)])
        pygame.draw.lines(marea, (226, 222, 206, 92), False, onde, 4)
        pygame.draw.lines(marea, (244, 240, 228, 64), False, [(ox, oy - 3) for ox, oy in onde], 2)
        for sp, al in ((24, 30), (12, 48), (4, 86)):
            pygame.draw.rect(marea, (20, 10, 4, al), marea.get_rect(), sp)
        surf.blit(marea, inn.topleft)
        pygame.draw.rect(surf, _PORT_BORDO, inn, 3)

        # Chiodi arrugginiti agli angoli della cornice con colatura di ruggine
        for bx, by in ((fr.x + 11, fr.y + 11), (fr.right - 11, fr.y + 11),
                       (fr.x + 11, fr.bottom - 11), (fr.right - 11, fr.bottom - 11)):
            _p_chiodo(surf, bx, by, 6, 18 if by < 120 else 0)

        # Targa superiore metallica blu marina con bordo in ottone ("Bacheca di Porto Sereno")
        tw, th, pad = 470, 68, 10
        tg = _p_placca(tw, th, _PORT_MARINA, _PORT_OTTONE, rng, metallo=True, chiodi=(16, 16), pad=pad)
        tx, ty = W // 2 - tw // 2, 26
        surf.blit(tg, (tx - pad, ty - pad))
        text(surf, "Bacheca di Porto Sereno", font(30, True), (246, 236, 210), (W // 2, ty + 25), shadow=_PORT_BORDO)
        text(surf, "Scegli un'attività dal porto", font(16, True), (238, 202, 118), (W // 2, ty + 51), shadow=_PORT_BORDO)
        return surf

    def _prepara_menu(self):
        """Prepara la bacheca portuale, le 3 illustrazioni del Profilo e gli avvisi affissi in colonna."""
        self.menu_bg = self._crea_bacheca_marinaresca()
        rng_ill = random.Random(1842)
        self.menu_ill = {g: _p_ill_modalita(g, rng_ill, (150, 94)) for g in ORDINE}
        n = len(ORDINE)
        card_w = min(780, W - 260)
        gap = 20
        card_h = 152
        tot_h = n * card_h + (n - 1) * gap
        x0 = (W - card_w) // 2
        y0 = max(124, 108 + (H - 140 - tot_h) // 2)
        self.menu_r = {g: pygame.Rect(x0, y0 + i * (card_h + gap), card_w, card_h) for i, g in enumerate(ORDINE)}
        self.menu_cards = {g: (self._card_menu(g, False), self._card_menu(g, True)) for g in ORDINE}

    def _card_menu(self, g, sel):
        """Avviso portuale affisso in bacheca (carta strappata, banda verniciata, chiodi e illustrazione del Profilo)."""
        r = self.menu_r[g]
        pad = 12
        w, h = r.w, r.h
        sz = (w + pad * 2, h + pad * 2)
        rng = random.Random(_SEEDS_CARTELLI.get(g, 500) + 99)
        _, acc, tint = _PORT_STILE_GIOCO.get(g, ("giorni", (34, 98, 90), (212, 234, 226)))

        surf = pygame.Surface(sz, pygame.SRCALPHA)
        pts = _p_strappo(pad, pad, w, h, rng, 3, 24)

        # Alone dorato e ombra piu' profonda quando la scheda e' selezionata
        if sel:
            gl = pygame.Surface(sz, pygame.SRCALPHA)
            pygame.draw.polygon(gl, (*_ORO_VIVO, 95), _p_strappo(pad - 6, pad - 6, w + 12, h + 12, rng, 2, 28))
            pygame.draw.polygon(gl, (*_ORO_VIVO, 165), _p_strappo(pad - 3, pad - 3, w + 6, h + 6, rng, 2, 28))
            surf.blit(gl, (0, 0))
            pygame.draw.polygon(surf, (12, 6, 2, 195), [(x + 6, y + 8) for x, y in pts])
        else:
            pygame.draw.polygon(surf, (18, 9, 4, 150), [(x + 5, y + 6) for x, y in pts])

        # Foglio di carta anticata con patina salmastra
        carta_col = (240, 226, 194) if sel else (206, 190, 158)
        pygame.draw.polygon(surf, carta_col, pts)
        surf.blit(_p_patina_sale(sz, pts, rng, 0.85 if sel else 1.15), (0, 0))

        # Banda superiore verniciata nel colore portuale della modalita'
        top = pygame.Surface(sz, pygame.SRCALPHA)
        bordo_giu = [(x, pad + 40 + rng.randint(-2, 2)) for x in range(pad - 6, pad + w + 24, 18)]
        banda_col = _p_c(acc, 6 if sel else -26)
        pygame.draw.polygon(top, banda_col, [(pad - 6, pad - 6), (pad + w + 6, pad - 6)] + list(reversed(bordo_giu)))
        for _ in range(14):
            sx = rng.randint(pad + 340, pad + w - 24) if rng.random() < 0.78 else rng.randint(pad + 10, pad + w - 24)
            sy = rng.randint(pad + 2, pad + 34) if sx >= pad + 340 else rng.randint(pad + 30, pad + 38)
            pygame.draw.line(top, _p_c(banda_col, rng.choice((-22, -12, 10))),
                             (sx, sy), (sx + rng.randint(10, 38), sy), rng.randint(2, 3))
        top.blit(_p_mask(sz, pts), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        surf.blit(top, (0, 0))
        pygame.draw.lines(surf, _PORT_BORDO, False, [(clamp(x, pad, pad + w), y) for x, y in bordo_giu], 2)

        # Riquadro interno pulito per sottotitolo e barra di avanzamento
        px_in, py_in = pad + 188, pad + 52
        pw_in, ph_in = w - 206, h - 64
        placca_pts = _p_strappo(px_in, py_in, pw_in, ph_in, rng, 2, 26)
        pygame.draw.polygon(surf, (248, 240, 220) if sel else (228, 216, 192), placca_pts)
        pygame.draw.polygon(surf, _ORO_VIVO if sel else (164, 136, 98), placca_pts, 3 if sel else 2)
        pygame.draw.polygon(surf, (104, 76, 48), placca_pts, 1)

        # Illustrazione della modalita' (identica al Profilo) incorniciata in legno con 4 chiodini
        ix, iy = pad + 18, pad + 49
        iw, ih = 150, 94
        pygame.draw.rect(surf, (24, 12, 6, 125), (ix + 2, iy + 3, iw + 4, ih + 4))
        pygame.draw.rect(surf, _PORT_SCURO, (ix - 3, iy - 3, iw + 6, ih + 6))
        ill = self.menu_ill[g].copy()
        if not sel:
            ill.fill((204, 198, 190), special_flags=pygame.BLEND_RGB_MULT)
        surf.blit(ill, (ix, iy))
        pygame.draw.rect(surf, _ORO_VIVO if sel else _PORT_BORDO, (ix - 3, iy - 3, iw + 6, ih + 6), 3)
        for dx, dy in ((3, 3), (iw - 3, 3), (3, ih - 3), (iw - 3, ih - 3)):
            _p_chiodo(surf, ix + dx, iy + dy, 2)

        # Bordo esterno della scheda e chiodi arrugginiti in alto
        pygame.draw.polygon(surf, _ORO_VIVO if sel else _PORT_BORDO, pts, 4 if sel else 3)
        if sel:
            pygame.draw.polygon(surf, _PORT_BORDO, pts, 1)
        _p_chiodo(surf, pad + 18, pad + 19, 5, 18)
        _p_chiodo(surf, pad + w - 18, pad + 19, 5, 14)

        # Titolo sulla banda verniciata superiore + sottotitolo e barra nel riquadro interno
        nome, sub = INFO[g]
        f_nome = font(25, True)
        f_sub = font(22, True if sel else False)
        text(surf, fit(nome, f_nome, w - 180), f_nome, (255, 250, 236) if sel else (232, 224, 210),
             (pad + 42, pad + 20), "midleft", shadow=_PORT_BORDO)
        if sel:
            f_go = font(19, True)
            gw = f_go.size("GIOCA")[0]
            gx_r = pad + w - 40
            text(surf, "GIOCA", f_go, _ORO_VIVO, (gx_r, pad + 20), "midright", shadow=_PORT_BORDO)
            px_tri = gx_r - gw - 14
            py_tri = pad + 20
            tri = [(px_tri - 4, py_tri - 6), (px_tri - 4, py_tri + 6), (px_tri + 6, py_tri)]
            pygame.draw.polygon(surf, _PORT_BORDO, [(tx + 1, ty + 1) for tx, ty in tri])
            pygame.draw.polygon(surf, _ORO_VIVO, tri)

        x_txt = px_in + 18
        lw = pw_in - 36
        text(surf, fit(sub, f_sub, lw), f_sub, (38, 22, 12) if sel else (78, 56, 40),
             (x_txt, py_in + 24), "midleft")

        # Stelle progressive (5 stelle): avanzano sia col progresso del gioco sia con le ripetizioni fatte
        u = self.app.user
        fr, completo = self.avanzamento(g)
        fr = clamp(fr, 0.0, 1.0)
        plays = int(u.get("plays", {}).get(g, 0)) if isinstance(u.get("plays"), dict) else 0
        maxato = bool(completo) and fr >= 1.0 - 1e-6
        stelle = 5.0 if maxato else clamp(max(fr * 5.0, min(5.0, plays / 3.0)), 0.0, 5.0)
        cy_st = py_in + ph_in - 24
        x_dopo = _disegna_stelle_menu(surf, x_txt, cy_st, stelle, n=5, r=14, gap=34, attivo=sel)

        k_stat, lab_base = STAT.get(g, ("giorni", "ripetizioni"))
        val_stat = int(u.get("prog", {}).get(k_stat, 0)) if isinstance(u.get("prog"), dict) else 0
        piene = int(stelle + 1e-6)
        if maxato or piene >= 5:
            nota = "5/5 stelle - Completo!"
        elif val_stat > 0:
            nota = f"{piene}/5 stelle  ({val_stat} {lab_stat(k_stat, val_stat, lab_base)})"
        elif plays > 0:
            nota = f"{piene}/5 stelle  ({plays} {'ripetizione' if plays == 1 else 'ripetizioni'})"
        else:
            nota = "Gioca per accendere le stelle"
        f_nota = font(17, True if sel else False)
        col_nota = (118, 72, 18) if (maxato or piene >= 5) else ((68, 44, 24) if sel else (106, 82, 58))
        text(surf, fit(nota, f_nota, px_in + pw_in - x_dopo - 26), f_nota, col_nota, (x_dopo + 14, cy_st), "midleft")
        return surf

    def _disegna_profilo_home_medico(self, s):
        """Disegna scheda profilo, tasto Home e pulsante Area medico (condivisi tra Isola e Menu')."""
        mp = self.app.mpos
        card, _, _, _, logout = self.rc()
        s.blit(self.scheda[1 if card.collidepoint(mp) else 0], card.topleft)

        home_hover = logout.collidepoint(mp)
        _bottone_home(s, logout, home_hover, seed=203, r_ang=9)
        if home_hover:
            f_tip = font(17, True)
            tw, th = f_tip.size("Home")[0] + 24, 32
            tip = pygame.Rect(logout.right + 10, logout.centery - th // 2, tw, th)
            s.blit(_tavola_cached(tip.w, tip.h, _LEGNO_SCURO, 205, 8, _ORO_VIVO, False), tip.topleft)
            pygame.draw.rect(s, _OMBRA_SCURA, tip, 2, border_radius=8)
            pygame.draw.rect(s, _ORO_VIVO, tip.inflate(-2, -2), 1, border_radius=7)
            text(s, "Home", f_tip, _TXT_CHIARO, tip.center, shadow=_OMBRA_SCURA)

        rm = self.r_medico()
        rm_hover = rm.collidepoint(mp)
        s.blit(_tavola_cached(rm.w, rm.h, _LEGNO_BTN_HOV if rm_hover else _LEGNO_SCURO, 309, 12,
                              _ORO_VIVO if rm_hover else _OTTONE_SCURO, False), rm.topleft)
        pygame.draw.rect(s, _OMBRA_SCURA, rm, 2, border_radius=12)
        pygame.draw.rect(s, _ORO_VIVO if rm_hover else _OTTONE_SCURO, rm.inflate(-4, -4), 2 if rm_hover else 1, border_radius=10)
        med = rm.inflate(-14, -14)
        pygame.draw.rect(s, (248, 238, 214), med, border_radius=9)
        pygame.draw.rect(s, _ORO_VIVO if rm_hover else _OTTONE_SCURO, med, 1, border_radius=9)
        icona_medico(s, rm.centerx, rm.centery - 2, 0.42)
        if rm_hover:
            f_tip = font(17, True)
            tw, th = f_tip.size("Area medico")[0] + 24, 32
            tip = pygame.Rect(rm.left - tw - 10, rm.centery - th // 2, tw, th)
            s.blit(_tavola_cached(tip.w, tip.h, _LEGNO_SCURO, 311, 8, _ORO_VIVO, False), tip.topleft)
            pygame.draw.rect(s, _OMBRA_SCURA, tip, 2, border_radius=8)
            pygame.draw.rect(s, _ORO_VIVO, tip.inflate(-2, -2), 1, border_radius=7)
            text(s, "Area medico", f_tip, _TXT_CHIARO, tip.center, shadow=_OMBRA_SCURA)

        self._disegna_sensore(s)
        self._disegna_toast_tastiera(s)

    def _disegna_sensore(self, s):
        """Pannello compatto del sensore Bluetooth (condiviso tra Modalita' Isola e Modalita' Menu')."""
        mp = self.app.mpos
        _, conn, _, _, _ = self.rc()
        sp = pygame.Rect(W - 238, 12, 226, 54)
        s.blit(_tavola_cached(sp.w, sp.h, _LEGNO_SCURO, 1207, 12, _OTTONE_SCURO, False), sp.topleft)
        pygame.draw.rect(s, _OMBRA_SCURA, sp, 2, border_radius=12)
        pygame.draw.rect(s, _OTTONE_SCURO, sp.inflate(-4, -4), 1, border_radius=10)

        inp = self.app.inp
        ok = inp.pronto and not inp.tastiera
        led = LED["ok"] if ok else LED["tastiera"] if inp.tastiera else LED["cerca"] if inp.cerca else LED["no"]
        lab = "Sensore collegato" if ok else "Ricerca in corso..." if inp.cerca else "Collega il sensore"
        _bottone_legno(s, conn, lab, conn.collidepoint(mp), 16,
                       evidenzia=(not ok and not inp.cerca), sel=ok, seed=202, r_ang=8)
        cx_led, cy_led = sp.right - 22, conn.centery
        pygame.draw.circle(s, _OMBRA_SCURA, (cx_led, cy_led), 11)
        pygame.draw.circle(s, _OTTONE_SCURO, (cx_led, cy_led), 9)
        pygame.draw.circle(s, led, (cx_led, cy_led), 7)
        pygame.draw.circle(s, (255, 255, 255), (cx_led - 2, cy_led - 2), 2)

    def _toggle_tastiera_shortcut(self):
        """Attiva/disattiva il gioco da tastiera tramite shortcut Ctrl+T."""
        inp = self.app.inp
        inp.tastiera = not bool(inp.tastiera)
        self.app.suoni.play("ding", 0.35)
        stato = "Modalità tastiera ATTIVA (Ctrl+T)" if inp.tastiera else "Modalità tastiera DISATTIVATA"
        self._toast_tast = [stato, 2.6]

    def _disegna_toast_tastiera(self, s):
        """Piccolo avviso temporaneo quando si attiva/disattiva la tastiera via Ctrl+T."""
        toast = getattr(self, "_toast_tast", None)
        if not toast or toast[1] <= 0:
            return
        lab, rem = toast
        al = int(255 * clamp(rem / 0.45, 0.0, 1.0))
        f = font(17, True)
        tw, th = f.size(lab)[0] + 30, 36
        box = pygame.Surface((tw, th), pygame.SRCALPHA)
        box.blit(_tavola_cached(tw, th, _LEGNO_ATTESA if self.app.inp.tastiera else _LEGNO_SCURO, 1219, 10, _ORO_VIVO, False), (0, 0))
        pygame.draw.rect(box, _OMBRA_SCURA, (0, 0, tw, th), 2, border_radius=10)
        pygame.draw.rect(box, _ORO_VIVO, (2, 2, tw - 4, th - 4), 1, border_radius=9)
        text(box, lab, f, _TXT_CHIARO, (tw // 2, th // 2), shadow=_OMBRA_SCURA)
        box.set_alpha(al)
        s.blit(box, (W - tw - 12, 72))

    def _disegna_menu(self, s):
        """Schermata Modalita' Menu': porto animato sullo sfondo, bacheca portuale con 3 avvisi + profilo, Home e Area medico."""
        if _fondo_porto is not None:
            _fondo_porto(self.app, s)
        else:
            s.fill((24, 42, 62))
        s.blit(self.menu_bg, (0, 0))
        mp = self.app.mpos
        pad = 12
        for g in ORDINE:
            r = self.menu_r[g]
            sel = (g == self.sel)
            hov = r.collidepoint(mp)
            img = self.menu_cards[g][1 if sel else 0]
            s.blit(img, (r.x - pad, r.y - pad - (4 if sel else 0)))
            if not sel and hov:
                pygame.draw.rect(s, _OTTONE_HOV_DIM, r.inflate(-2, -2), 3, border_radius=6)
        self._disegna_profilo_home_medico(s)

    def _avvia_da_menu(self, g):
        """Seleziona il gioco g e lo avvia subito usando la transizione nativa di HubMappa."""
        self.sel = g
        self.ramo = g
        self.s = self.sentieri[g].L
        self.app._hub_sel = g
        super().eventi(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN))

    def _torna_home(self):
        """Torna al menu' principale simulando il clic sul tasto Home di HubMappa."""
        _, _, _, _, logout = self.rc()
        old_mpos = self.app.mpos
        self.app.mpos = logout.center
        try:
            super().eventi(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=logout.center))
        finally:
            self.app.mpos = old_mpos

    def _banner(self, tit, sotto, fondo):
        f1, f2 = font(25, True), font(16, True)
        w = max(f1.size(tit)[0], f2.size(sotto)[0]) + 56
        h = 58
        cresce = (fondo != CREAM)
        col = _LEGNO_CRESCE if cresce else _LEGNO_SCURO
        ottone = _ORO_VIVO if cresce else _OTTONE_SCURO
        seed = 1609 if cresce else 1601
        n = pygame.Surface((w + 6, h + 8), pygame.SRCALPHA)
        n.blit(_tavola(w, h, col, seed, 13, ottone, True), (0, 0))
        pygame.draw.rect(n, _OMBRA_SCURA, (0, 0, w, h), 2, border_radius=13)
        pygame.draw.rect(n, ottone, (2, 2, w - 4, h - 4), 2, border_radius=11)
        text(n, tit, f1, _TXT_CHIARO, (w // 2, 19), shadow=_OMBRA_SCURA)
        text(n, sotto, f2, _TXT_ORO, (w // 2, 41), shadow=_OMBRA_SCURA)
        return n

    def _banner_rivelazione(self):
        """Banner durante la costruzione: dice a che punto si e' ("Pezzo nuovo 1 di 3")."""
        n = self.n_gruppi - len([g for g in self.rivela if g]) + 1
        gr = self.rivela[0] if self.rivela and self.rivela[0] else None
        if gr is None:
            sotto = "Ogni seduta lo rende più bello"
        elif len(gr) > 1:
            sotto = f"Ultimi {len(gr)} pezzi nuovi, tutti insieme"
        else:
            sotto = f"Pezzo nuovo {n} di {self.n_gruppi}"
        if self._banner_riv is None or self._banner_riv[0] != sotto:
            self._banner_riv = (sotto, self._banner("Il tuo porto cresce!", sotto, MUSTARD))
        return self._banner_riv[1]

    def _cartello(self, g, sel):
        k = self.SCALA_CARTELLI
        def S(v):
            return int(round(v * k))
        r = self.cartello_r[g]
        pad = _PAD_CARTELLO
        rad = S(11)
        w, h = r.w, r.h
        s = pygame.Surface((w + pad * 2, h + pad * 2 + 2), pygame.SRCALPHA)
        ox, oy = pad, pad

        if sel:
            # Alone dorato esterno e ombra profonda su superfici dedicate: blend pulito senza aloni netti
            sh = pygame.Surface(s.get_size(), pygame.SRCALPHA)
            pygame.draw.rect(sh, (10, 6, 2, 175), (ox + 2, oy + 5, w, h), border_radius=rad + 1)
            s.blit(sh, (0, 0))
            gl = pygame.Surface(s.get_size(), pygame.SRCALPHA)
            pygame.draw.rect(gl, (*_ORO_VIVO, 50), (ox - 5, oy - 5, w + 10, h + 10), border_radius=rad + 5)
            pygame.draw.rect(gl, (*_ORO_VIVO, 115), (ox - 2, oy - 2, w + 4, h + 4), border_radius=rad + 2)
            s.blit(gl, (0, 0))

            tav = _tavola(w, h, _LEGNO_SEL, _SEEDS_CARTELLI.get(g, 500), rad, _ORO_VIVO, False)
            s.blit(tav, (ox, oy))
            # Leggera lucentezza calda sulla meta' superiore del mogano
            hi = pygame.Surface((w - 8, h // 2), pygame.SRCALPHA)
            pygame.draw.rect(hi, (255, 210, 120, 28), hi.get_rect(), border_radius=max(4, rad - 3))
            s.blit(hi, (ox + 4, oy + 3))
            # Doppia cornice ad alto contrasto + barra verticale dorata a sinistra
            pygame.draw.rect(s, _OMBRA_SCURA, (ox - 1, oy - 1, w + 2, h + 2), 2, border_radius=rad + 1)
            pygame.draw.rect(s, _ORO_VIVO, (ox + 1, oy + 1, w - 2, h - 2), 3, border_radius=rad - 1)
            pygame.draw.rect(s, (255, 240, 180), (ox + 4, oy + 4, w - 8, h - 8), 1, border_radius=max(4, rad - 3))
            pygame.draw.rect(s, _ORO_VIVO, (ox + 4, oy + S(12), 4, h - S(24)), border_radius=2)
            bordo_ic = _ORO_VIVO
        else:
            # Modalita' non selezionata: legno noce scuro, quasi opaco e visivamente spento
            sh = pygame.Surface(s.get_size(), pygame.SRCALPHA)
            pygame.draw.rect(sh, (10, 6, 2, 105), (ox + 2, oy + 3, w, h), border_radius=rad)
            s.blit(sh, (0, 0))
            tav = _tavola(w, h, _LEGNO_NON_SEL, _SEEDS_CARTELLI.get(g, 500), rad, _OTTONE_SPENTO, False)
            tav.set_alpha(self.ALPHA_NON_SEL)
            s.blit(tav, (ox, oy))
            pygame.draw.rect(s, _OMBRA_SCURA, (ox, oy, w, h), 2, border_radius=rad)
            pygame.draw.rect(s, _OTTONE_SPENTO, (ox + 2, oy + 2, w - 4, h - 4), 1, border_radius=max(4, rad - 2))
            bordo_ic = _OTTONE_SPENTO

        ic_px = S(40)
        ir = pygame.Rect(ox + S(13), oy + (h - ic_px) // 2, ic_px, ic_px)
        ic = pygame.transform.smoothscale(self.icone[g], (ic_px, ic_px)).convert_alpha()
        if not sel:
            ic.fill((174, 168, 160), special_flags=pygame.BLEND_RGB_MULT)   # attenua leggermente l'icona non attiva
        mk = pygame.Surface(ir.size, pygame.SRCALPHA)
        pygame.draw.rect(mk, (255, 255, 255, 255), mk.get_rect(), border_radius=S(7))
        ic.blit(mk, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        s.blit(ic, ir.topleft)
        pygame.draw.rect(s, _OMBRA_SCURA, ir.inflate(4, 4), 2, border_radius=S(9))
        pygame.draw.rect(s, bordo_ic, ir.inflate(2, 2), 2 if sel else 1, border_radius=S(8))

        nome, sub = INFO[g]
        x0 = ir.right + S(10)
        lw = w - (x0 - ox) - S(14)
        f_nome = font(S(18), True)
        f_sub = font(S(15), True if sel else False)
        col_nome = _TXT_CHIARO if sel else _TXT_DIM_TIT
        col_sub = _TXT_ORO if sel else _TXT_DIM_SUB
        text(s, fit(nome, f_nome, lw), f_nome, col_nome, (x0, oy + S(18)), "midleft", shadow=_OMBRA_SCURA)
        text(s, fit(sub, f_sub, lw), f_sub, col_sub, (x0, oy + S(37)), "midleft", shadow=_OMBRA_SCURA)

        fr, completo = self.avanzamento(g)
        fr = clamp(fr, 0.0, 1.0)
        maxato = bool(completo) and fr >= 1.0 - 1e-6
        fr_bar = 1.0 if maxato else fr
        bh = max(7, S(9))
        bar = pygame.Rect(x0, oy + h - bh - S(10), lw, bh)
        _barra_comp(s, bar, fr_bar, completo=False, oro=maxato, attivo=sel, r_ang=max(2, bh // 2 - 1), tacche=True)
        return s

    def _ui(self, s):
        """Interfaccia: durante la costruzione le schede si nascondono (con dissolvenza) e restano solo il banner
        e "salta"; cosi' non coprono il pezzo che nasce e non ci sono pulsanti finti."""
        a = self.ui_a
        if a >= 0.99:
            self._ui_pannelli(s)
        elif a > 0.01:
            if getattr(self, "_strato_ui", None) is None:
                self._strato_ui = pygame.Surface((W, H), pygame.SRCALPHA)
            st = self._strato_ui
            st.fill((0, 0, 0, 0))
            self._ui_pannelli(st)
            st.set_alpha(int(255 * a))   # (superficie SRCALPHA: l'alpha globale moltiplica quella dei pixel)
            s.blit(st, (0, 0))
        if (self.ui_a >= 0.99 and not self.rivela and not self.uscita and not self.intro
                and self.mar_frase and self.mar_visibile() and self.mar_alpha > 200):
            self._disegna_fumetto_marinaio(s)
        if self.rivela:
            tt = self._banner_rivelazione()
            tt.set_alpha(255)
            s.blit(tt, (W // 2 - tt.get_width() // 2 + 3, 6))
        else:
            al = int(255 * clamp(self.TITOLO_S + 1 - (self.t - self.t_titolo), 0, 1)) if self.ui_a >= 0.99 else 0
            if al > 0:
                self.titolo.set_alpha(al)
                s.blit(self.titolo, (W // 2 - self.titolo.get_width() // 2 + 3, 6))
        tk = self.tasti_salta if self.rivela else self.tasti
        if self.rivela:                                     # "salta" compare solo finita la guardia (niente invito falso)
            tk.set_alpha(int(255 * clamp((self.riv_tot - GUARDIA_SALTA + 0.3) / 0.3, 0, 1)))
        else:
            tk.set_alpha(255)
        anc, pos = self.TASTI_ANCORA
        s.blit(tk, tk.get_rect(**{anc: pos}))

    def _tasti(self, salta):
        if not salta:
            return super()._tasti(salta)
        f = font(18, True)
        lab = "Premi un tasto o fai clic per saltare"
        w, h = f.size(lab)[0] + 40, 38
        s = pygame.Surface((w + 6, h + 8), pygame.SRCALPHA)
        tav = _tavola(w, h, _LEGNO_SCURO, 808, 12, _ORO_VIVO, False)
        tav.set_alpha(246)
        s.blit(tav, (0, 0))
        pygame.draw.rect(s, _OMBRA_SCURA, (0, 0, w, h), 2, border_radius=12)
        pygame.draw.rect(s, _ORO_VIVO, (2, 2, w - 4, h - 4), 1, border_radius=10)
        text(s, lab, f, _TXT_CHIARO, (w // 2, h // 2), shadow=_OMBRA_SCURA)
        return s

    def _ui_pannelli(self, s):
        a = self.app
        mp = a.mpos
        pad = _PAD_CARTELLO
        # Disegna prima i cartelli NON selezionati e infine quello SELEZIONATO (sempre in primo piano)
        for g in sorted(ORDINE, key=lambda x: x == self.sel):
            sel = g == self.sel
            r = self.cartello_r[g]
            dy = -round(self.alza[g])
            img = self.cartelli[g][1 if sel else 0]
            s.blit(img, (r.x - pad, r.y - pad + dy))
            if not sel and r.collidepoint(mp):
                pygame.draw.rect(s, _OTTONE_HOV_DIM, r.move(0, dy).inflate(-2, -2), 2, border_radius=round(11 * self.SCALA_CARTELLI))

        card, _, _, _, logout = self.rc()
        s.blit(self.scheda[1 if card.collidepoint(mp) else 0], card.topleft)
        self._disegna_sensore(s)
        self._disegna_toast_tastiera(s)

        home_hover = logout.collidepoint(mp)
        _bottone_home(s, logout, home_hover, seed=203, r_ang=9)
        if home_hover:
            f_tip = font(17, True)
            tw, th = f_tip.size("Home")[0] + 24, 32
            tip = pygame.Rect(logout.right + 10, logout.centery - th // 2, tw, th)
            s.blit(_tavola_cached(tip.w, tip.h, _LEGNO_SCURO, 205, 8, _ORO_VIVO, False), tip.topleft)
            pygame.draw.rect(s, _OMBRA_SCURA, tip, 2, border_radius=8)
            pygame.draw.rect(s, _ORO_VIVO, tip.inflate(-2, -2), 1, border_radius=7)
            text(s, "Home", f_tip, _TXT_CHIARO, tip.center, shadow=_OMBRA_SCURA)

        rm = self.r_medico()
        rm_hover = rm.collidepoint(mp)
        s.blit(_tavola_cached(rm.w, rm.h, _LEGNO_BTN_HOV if rm_hover else _LEGNO_SCURO, 309, 12,
                              _ORO_VIVO if rm_hover else _OTTONE_SCURO, False), rm.topleft)
        pygame.draw.rect(s, _OMBRA_SCURA, rm, 2, border_radius=12)
        pygame.draw.rect(s, _ORO_VIVO if rm_hover else _OTTONE_SCURO, rm.inflate(-4, -4), 2 if rm_hover else 1, border_radius=10)
        med = rm.inflate(-14, -14)
        pygame.draw.rect(s, (248, 238, 214), med, border_radius=9)
        pygame.draw.rect(s, _ORO_VIVO if rm_hover else _OTTONE_SCURO, med, 1, border_radius=9)
        icona_medico(s, rm.centerx, rm.centery - 2, 0.42)
        if rm_hover:
            f_tip = font(17, True)
            tw, th = f_tip.size("Area medico")[0] + 24, 32
            tip = pygame.Rect(rm.left - tw - 10, rm.centery - th // 2, tw, th)
            s.blit(_tavola_cached(tip.w, tip.h, _LEGNO_SCURO, 311, 8, _ORO_VIVO, False), tip.topleft)
            pygame.draw.rect(s, _OMBRA_SCURA, tip, 2, border_radius=8)
            pygame.draw.rect(s, _ORO_VIVO, tip.inflate(-2, -2), 1, border_radius=7)
            text(s, "Area medico", f_tip, _TXT_CHIARO, tip.center, shadow=_OMBRA_SCURA)

    # ------------------------------------------------------------ testi e barrette
    def _sottotitolo(self):
        nome, n = I.tappa(self.mappa.vis if self.rivela else self.vis)
        return f"{nome}  ·  {n} di 40"

    def avanzamento(self, g):
        return I.avanzamento_visivo(self.prog, M.GIOCO_ZONA[g])

    # ------------------------------------------------------------ telecamera
    def vista(self, cam=None):
        z, cx, cy = cam or self.cam
        w, h = W / z, H / z
        x = clamp(cx - w / 2, 0, W - w)
        y = clamp(cy - h / 2, 0, H - h)
        return x, y, w, h

    def a_schermo(self, p):
        x, y, w, h = self.vista()
        z = self.cam[0]
        return (p[0] - x) * z, (p[1] - y) * z

    def a_mappa(self, p):
        x, y, w, h = self.vista()
        z = self.cam[0]
        return p[0] / z + x, p[1] / z + y

    def _meta_camera(self):
        if self.rivela and self.riv_stato != "torna":
            gruppo = self.rivela[0]
            r = pygame.Rect(I.fase(gruppo[0])["rect"]).unionall([pygame.Rect(I.fase(c)["rect"]) for c in gruppo[1:]])
            z = clamp(min(W / (r.w * 2.2), H / (r.h * 2.2)), 1.0 if len(gruppo) > 1 else ZOOM_FASE[0], ZOOM_FASE[1])
            return z, r.centerx, r.centery
        return 1.0, W / 2, H / 2

    def _camera(self, dt):
        zt, xt, yt = self._meta_camera()
        z, cx, cy = self.cam
        k = RAPIDITA["zoom_su" if zt > z else "zoom_giu"]
        z += (zt - z) * (1 - math.exp(-k * dt))
        a = 1 - math.exp(-RAPIDITA["centro"] * dt)
        cx += (xt - cx) * a
        cy += (yt - cy) * a
        if abs(z - 1) < 0.002 and zt == 1.0:
            z = 1.0
        x, y, w, h = self.vista((z, cx, cy))                  # il centro resta dentro la mappa (niente bordi vuoti)
        self.cam = [z, x + w / 2, y + h / 2]

    # ------------------------------------------------------------ mouse
    def luogo_in(self, p):
        pm = self.a_mappa(p)
        for g in ORDINE:
            if self.area_cartello(g).collidepoint(p) or self.AREA_LUOGO[g].collidepoint(pm):
                return g
        return None

    # ------------------------------------------------------------ "l'isola cresce"
    def salta_rivelazione(self):
        self.t_titolo = self.t                              # il titolo "X di 40" si rivede per 6 s col porto nuovo
        self.rivela, self.costr, self.riv_stato = [], [], None
        self.polvere = []
        self.mappa = I.MappaIsola(self.app, self.prog)
        M.salva_vista(self.app.user["name"], self.prog)
        self._prepara_ui()

    def _tempo_costruzione(self):
        """(durata di ogni fase, ritardo tra una e l'altra): nel gruppo finale partono a cascata da sinistra."""
        d = DURATA["costruisci"] * self._dur
        n = len(self.costr)
        if n <= 1:
            return d, 0.0
        return d, SFALSA

    def _k_costruzione(self, i):
        d, sf = self._tempo_costruzione()
        return smooth(clamp((self.riv_t - i * sf) / d, 0, 1))

    def _passo_rivelazione(self, dt):
        self.riv_t += dt
        self.riv_tot += dt
        st, d = self.riv_stato, self._dur
        if st == "vola" and self.riv_t >= DURATA["vola"] * d:
            self.riv_stato, self.riv_t = "costruisci", 0.0
            self.costr = sorted((I.Costruzione(c) for c in self.rivela[0]), key=lambda c: c.rect.centerx)
            self.app.suoni.play("stelle", 0.55)
        elif st == "costruisci":
            dd, sf = self._tempo_costruzione()
            fine = dd + sf * (len(self.costr) - 1)
            if self.rng.random() < dt * 9:                    # polvere e scintille sul fronte della costruzione
                attive = [(i, c) for i, c in enumerate(self.costr) if 0 < self._k_costruzione(i) < 1] or list(enumerate(self.costr))
                i, cs = self.rng.choice(attive)
                k = self._k_costruzione(i)
                for x, y in cs.punti_fronte(k, self.rng, 2):
                    self.polvere.append([x, y, self.rng.uniform(-14, 14), -self.rng.uniform(6, 16), 0.0, self.rng.uniform(.6, 1.0)])
                x, y = cs.punti_fronte(k, self.rng, 1)[0]
                self.scintille.append([x, y, self.rng.uniform(-20, 20), self.rng.uniform(-50, -20), 0.0, self.rng.uniform(.6, 1.1)])
            if self.riv_t >= fine:
                nuove = self.mappa.vis + self.rivela[0]
                self.mappa.con_fasi([c for c in I.meta()["passi"] if c in nuove])
                self.costr = []
                self.riv_stato, self.riv_t = "ammira", 0.0
                self.app.suoni.play("ding", 0.5)
        elif st == "ammira" and self.riv_t >= DURATA["ammira"] * d:
            self.rivela.pop(0)
            self.riv_stato, self.riv_t = ("vola" if self.rivela else "torna"), 0.0
            if not self.rivela:
                self.rivela = [None]                        # segnaposto: la telecamera torna, poi si chiude
                self._prepara_ui()                          # icone dei cartelli gia' col porto nuovo
        elif st == "torna" and self.riv_t >= DURATA["torna"]:
            self.salta_rivelazione()
        for p in self.polvere:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[4] += dt
        self.polvere = [p for p in self.polvere if p[4] < p[5]]

    # ------------------------------------------------------------ logica
    def aggiorna(self, dt):
        toast = getattr(self, "_toast_tast", None)
        if toast and toast[1] > 0:
            toast[1] = max(0.0, toast[1] - dt)
        if self.scelta_modo:
            self.scelta_modo.aggiorna(dt)
            return
        if self.intro:
            self.intro.aggiorna(dt)
            return
        if self.modo_menu:
            super().aggiorna(dt)
            return
        ramo0, s0, passo0 = self.ramo, self.s, self.passo
        super().aggiorna(dt)
        if self.ramo == ramo0 and self.VELOCITA_CAMMINO != 1.0:   # rallenta solo il tratto percorso in questo fotogramma
            self.s = s0 + (self.s - s0) * self.VELOCITA_CAMMINO
            self.passo = passo0 + (self.passo - passo0) * self.VELOCITA_CAMMINO   # e anche il passo (le gambe seguono)
        self._camera(dt)
        nascosta = bool(self.rivela) and self.riv_stato != "torna"
        self.ui_a = clamp(self.ui_a + (-dt if nascosta else dt) / UI_FADE, 0.0, 1.0)

    def eventi(self, e):
        if self.scelta_modo:
            if self.scelta_modo.eventi(e):
                scelta = _MODO_ISOLA if (self.scelta_modo.scelta or _MODO_ISOLA) == _MODO_ISOLA else _MODO_MENU
                self.app._hub_modo = scelta
                _salva_hub_modo_utente(self.app, self.app.user["name"], scelta)
                self.scelta_modo = None
                if scelta == _MODO_MENU:
                    self.modo_menu = True
                    self.intro = None
                    self.rivela, self.costr, self.riv_stato = [], [], None
                    M.salva_vista(self.app.user["name"], self.prog)
                else:
                    self.modo_menu = False
                    self.intro = IntroMarinaio(self.app)
                self.t_titolo = self.t
            return
        if self.intro:
            if self.intro.eventi(e):
                M.salva_vista(self.app.user["name"], self.prog)
                self.intro = None
                self.t_titolo = self.t
            return
        # Shortcut globale Ctrl+T per attivare/disattivare il gioco da tastiera (sia in Isola sia in Menu')
        if e.type == pygame.KEYDOWN and e.key == pygame.K_t and (e.mod & pygame.KMOD_CTRL):
            self._toggle_tastiera_shortcut()
            return
        if self.modo_menu:
            if self.uscita:
                return
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    self._torna_home()
                elif e.key in (pygame.K_UP, pygame.K_LEFT):
                    idx = (ORDINE.index(self.sel) - 1) % len(ORDINE)
                    self.sel = ORDINE[idx]
                    self.ramo, self.s = self.sel, self.sentieri[self.sel].L
                    self.app.suoni.play("ding", 0.25)
                elif e.key in (pygame.K_DOWN, pygame.K_RIGHT):
                    idx = (ORDINE.index(self.sel) + 1) % len(ORDINE)
                    self.sel = ORDINE[idx]
                    self.ramo, self.s = self.sel, self.sentieri[self.sel].L
                    self.app.suoni.play("ding", 0.25)
                elif e.key in (pygame.K_RETURN, pygame.K_SPACE):
                    self._avvia_da_menu(self.sel)
            elif e.type == pygame.MOUSEMOTION:
                for g, r in self.menu_r.items():
                    if r.collidepoint(self.app.mpos):
                        self.sel = g
                        self.ramo, self.s = g, self.sentieri[g].L
                        break
            elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
                mp = self.app.mpos
                card, conn, _, _, logout = self.rc()
                if card.collidepoint(mp) or conn.collidepoint(mp) or logout.collidepoint(mp) or self.r_medico().collidepoint(mp):
                    super().eventi(e)
                    return
                for g, r in self.menu_r.items():
                    if r.collidepoint(mp):
                        self._avvia_da_menu(g)
                        break
            return
        if self.rivela and self.riv_tot < GUARDIA_SALTA and (e.type == pygame.KEYDOWN or e.type == pygame.MOUSEBUTTONDOWN):
            return                                          # appena rientrati: un tocco involontario non salta il premio
        super().eventi(e)

    def arrivato(self):
        if getattr(self, "_senza_pallini", False):
            return True
        return not self.in_cammino() and self.ramo == self.sel and self.s >= self.sentieri[self.sel].L - 1

    def _applica_luce_notte(self, pos, sprite_fn):
        """Di notte i personaggi prendono solo meta' del buio e il calore dei lampioni vicini."""
        st = self.mappa.stato
        if st[0] <= 0.05:
            return sprite_fn()
        luce = self.mappa.luce_in(pos) if hasattr(self.mappa, "luce_in") else 0.0
        self.mappa.stato = (st[0] * 0.5 * (1 - 0.85 * luce),) + tuple(st[1:])
        try:
            img = sprite_fn()
        finally:
            self.mappa.stato = st
        if luce > 0.05:
            img = img.copy()
            k = luce * min(1.0, st[0] * 1.08)
            img.fill((255, int(255 - 30 * k), int(255 - 80 * k)), special_flags=pygame.BLEND_RGB_MULT)
        return img

    def _sprite_personaggio(self):
        return self._applica_luce_notte(self.pos_pedina(), super()._sprite_personaggio)

    def _sprite_marinaio(self):
        return self._applica_luce_notte((self.mar_x, self.mar_y), super()._sprite_marinaio)

    # ------------------------------------------------------------ disegno
    def _suolo(self, s):
        if self.costr:                                      # le fasi che si stanno costruendo (con la luce del momento)
            for i, cs in enumerate(self.costr):
                k = self._k_costruzione(i)
                if k > 0:
                    s.blit(M.gradua(cs.fotogramma(k), self.mappa.stato, diag=self.mappa.diag), cs.rect.topleft)
        self._senza_pallini = not self.MOSTRA_SENTIERO       # il sentiero a pallini si disegna solo se !arrivato(): lo si inganna
        try:                                                  # (le piattaforme sotto i luoghi si disegnano comunque)
            super()._suolo(s)
        finally:
            self._senza_pallini = False

    def disegna(self, s):
        if self.scelta_modo:
            self.scelta_modo.disegna(s)
            return
        if self.modo_menu:
            self._disegna_menu(s)
            if self.uscita:
                self._iride(s, self.uscita[0] / 0.42)
            return

        z = self.cam[0]
        mondo = s if z == 1.0 else self.mondo
        _, piedi = self.pos_pedina()
        attori = [(piedi, self._disegna_pedina)]
        if self.mar_visibile():
            attori.append((self.mar_y, self._disegna_marinaio))
        self.mappa.disegna(mondo, suolo=self._suolo, attori=attori)
        for x, y, vx, vy, age, life in self.polvere:         # polvere del cantiere: sbuffi chiari che salgono e svaniscono
            u = age / life
            r = 2 + 4 * u
            col = (236, 226, 204)
            pygame.draw.circle(mondo, mix(col, (180, 170, 150), u), (int(x), int(y)), int(r))
        for x, y, vx, vy, age, life in self.scintille:
            k = 1 - age / life
            star(mondo, (x, y), 3 + 4 * k, mix(WHITE, (255, 226, 120), k), mix(WHITE, MUSTARD, k))
        if z != 1.0:
            x, y, w, h = self.vista()
            r = pygame.Rect(int(x), int(y), max(1, int(round(w))), max(1, int(round(h)))).clip(mondo.get_rect())
            t0 = time.perf_counter()
            sub = mondo.subsurface(r)
            if self.zoom_morbido:                           # "sharp bilinear": prima 2x a pixel netti, poi la media solo
                if getattr(self, "_doppio", None) is None:  # sul bordo dei pixel; un solo buffer, preso una volta
                    self._doppio = pygame.Surface((W * 2, H * 2))
                dop = self._doppio.subsurface((0, 0, r.w * 2, r.h * 2))
                pygame.transform.scale(sub, (r.w * 2, r.h * 2), dop)
                pygame.transform.smoothscale(dop, (W, H), s)
            else:
                pygame.transform.scale(sub, (W, H), s)
            dt_z = time.perf_counter() - t0
            self._t_zoom = dt_z if self._t_zoom == 0.0 else 0.8 * self._t_zoom + 0.2 * dt_z   # si accorge subito se e' lento
            if self.zoom_morbido and self._t_zoom > 0.008:  # macchina lenta (es. Raspberry): zoom a pixel netti, piu' leggero
                self.zoom_morbido = False
        self._ui(s)
        if self.intro:
            self.intro.disegna(s)
        if self.uscita:
            self._iride(s, self.uscita[0] / 0.42)


# ------------------------------------------------------------ intro nuovo utente (pergamena + marinaio in trasparenza)
_SEPPIA_SCURO = (44, 28, 16)
_SEPPIA_MEDIO = (112, 78, 46)
_PERGAMENA_BASE = (241, 224, 184)
_PERGAMENA_OMBRA = (214, 186, 134)
_PERGAMENA_BORDO = (176, 140, 88)

# Posizione e dimensione della bocca animata (in frazione del busto ritagliato)
BOCCA_POS = (0.55, 0.565)
BOCCA_DIM = (0.09, 0.025)
BARBA_SHIFT_MAX = 3  # spostamento massimo in pixel della sola barba


def _trova_asset_marinaio():
    """Cerca l'immagine del marinaio in assets/img/giochi/."""
    radici = [Path.cwd()] + list(Path(__file__).resolve().parents[:4])
    for r in radici:
        cartella = r / "assets" / "img" / "giochi"
        if cartella.is_dir():
            for nome in ("marinaio.png", "marinaio.webp", "marinaio.jpg", "vecchio_marinaio.png"):
                p = cartella / nome
                if p.is_file():
                    return str(p)
    return None


def _carica_busto_marinaio(max_w, max_h):
    """Carica marinaio.png in trasparenza (scontorna eventuale sfondo chiaro dal bordo
    senza intaccare la barba bianca) e ritaglia dal busto in su."""
    percorso = _trova_asset_marinaio()
    if not percorso:
        return None
    try:
        raw = pygame.image.load(percorso).convert_alpha()
    except Exception:
        return None

    sw, sh = raw.get_size()
    fattore = max(1, max(sw, sh) // 256)
    w, h = max(1, sw // fattore), max(1, sh // fattore)
    img = pygame.transform.scale(raw, (w, h))

    # Se lo sfondo non e' gia' trasparente, lo scontorna a partire dai bordi esterni
    bg = img.get_at((0, 0))
    if bg.a >= 40:
        visitati = bytearray(w * h)
        coda = deque()

        def e_sfondo(x, y):
            r, g, b, a = img.get_at((x, y))
            if a < 40:
                return True
            diff = abs(r - bg.r) + abs(g - bg.g) + abs(b - bg.b)
            return diff < 48 or (r > 236 and g > 236 and b > 236)

        for x in range(w):
            for y in (0, h - 1):
                idx = y * w + x
                if not visitati[idx] and e_sfondo(x, y):
                    visitati[idx] = 1
                    coda.append((x, y))
        for y in range(h):
            for x in (0, w - 1):
                idx = y * w + x
                if not visitati[idx] and e_sfondo(x, y):
                    visitati[idx] = 1
                    coda.append((x, y))

        while coda:
            x, y = coda.popleft()
            img.set_at((x, y), (0, 0, 0, 0))
            for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                if 0 <= nx < w and 0 <= ny < h:
                    idx = ny * w + nx
                    if not visitati[idx] and e_sfondo(nx, ny):
                        visitati[idx] = 1
                        coda.append((nx, ny))

    # Isola la sagoma principale (ignora eventuali filigrane staccate agli angoli) e ritaglia dal busto in su
    rects = pygame.mask.from_surface(img, 30).get_bounding_rects()
    if not rects:
        return None
    bb = max(rects, key=lambda r: r.w * r.h)
    crop = pygame.Rect(bb.x, bb.y, bb.w, max(1, int(bb.h * 0.60))).clip(img.get_rect())
    ritaglio = img.subsurface(crop).copy()

    scala = min(max_w / ritaglio.get_width(), max_h / ritaglio.get_height())
    nw = max(1, int(round(ritaglio.get_width() * scala)))
    nh = max(1, int(round(ritaglio.get_height() * scala)))
    return pygame.transform.scale(ritaglio, (nw, nh))


def _e_pixel_barba(col):
    """Riconosce i pixel chiari/grigi della barba, escludendo golf scuro, mantella gialla e pelle."""
    r, g, b, a = col
    return a >= 128 and min(r, g, b) >= 130 and (r - b) < 35 and (max(r, g, b) - min(r, g, b)) < 55


def _crea_frame_parla(sprite):
    """Genera il fotogramma parlato muovendo leggermente solo la barba, senza toccare il golf sotto."""
    parla = sprite.copy()
    w, h = parla.get_size()
    mw = max(6, int(w * BOCCA_DIM[0]))
    mh = max(3, int(h * BOCCA_DIM[1]))
    mx = int(w * BOCCA_POS[0]) - mw // 2
    my = int(h * BOCCA_POS[1]) - mh // 2

    x_min = max(0, int(w * 0.36))
    x_max = min(w - 1, int(w * 0.64))
    y_start = max(0, my)
    y_limit = min(h - 1, my + int(h * 0.25))
    cx = (x_min + x_max) / 2.0
    raggio_x = max(1.0, (x_max - x_min) / 2.0)

    for x in range(x_min, x_max + 1):
        # Movimento morbido: massimo al centro del mento, nullo ai lati
        dist = abs(x - cx) / raggio_x
        shift = int(round(BARBA_SHIFT_MAX * math.cos(dist * math.pi / 2)))
        if shift <= 0:
            continue

        # Scende dalla bocca e si ferma appena finisce la barba (prima del golf)
        y_barba = []
        vuoti = 0
        for y in range(y_start, y_limit + 1):
            if _e_pixel_barba(sprite.get_at((x, y))):
                y_barba.append(y)
                vuoti = 0
            elif y_barba:
                vuoti += 1
                if vuoti >= 3:
                    break
            elif y > y_start + int(h * 0.08):
                break

        for y in reversed(y_barba):
            ny = y + shift
            if ny < h:
                parla.set_at((x, ny), sprite.get_at((x, y)))

    # Apertura della bocca discreta
    pygame.draw.rect(parla, (46, 22, 22), (mx, my, mw, mh))
    if mh >= 4:
        pygame.draw.rect(parla, (116, 48, 44), (mx + 2, my + mh - 2, max(1, mw - 4), 2))
    return parla


def _crea_pergamena(w, h):
    """Genera una pergamena antica con bordi sdruciti, strappi, ombreggiature e grana della carta."""
    surf = pygame.Surface((w + 16, h + 18), pygame.SRCALPHA)
    rng = random.Random(1492)

    punti = []
    x = 24
    while x < w - 24:
        punti.append((x, 12 + rng.choice([-3, -1, 0, 1, 2, 4])))
        if rng.random() < 0.16 and x < w - 60:
            punti.extend([(x + 6, 22 + rng.randint(0, 5)), (x + 12, 12 + rng.randint(-2, 2))])
            x += 14
        x += rng.randint(18, 30)
    punti.extend([(w - 10, 14), (w - 4, 24)])
    y = 34
    while y < h - 34:
        punti.append((w - 6 + rng.choice([-4, -2, 0, 1, 3]), y))
        if rng.random() < 0.16 and y < h - 70:
            punti.extend([(w - 17 - rng.randint(0, 5), y + 7), (w - 6 + rng.randint(-2, 2), y + 14)])
            y += 16
        y += rng.randint(20, 32)
    punti.extend([(w - 6, h - 14), (w - 18, h - 6)])
    x = w - 28
    while x > 28:
        punti.append((x, h - 6 + rng.choice([-4, -2, 0, 1, 3])))
        if rng.random() < 0.18 and x > 65:
            punti.extend([(x - 7, h - 18 - rng.randint(0, 6)), (x - 14, h - 6 + rng.randint(-2, 2))])
            x -= 16
        x -= rng.randint(18, 30)
    punti.extend([(14, h - 8), (6, h - 20)])
    y = h - 32
    while y > 32:
        punti.append((8 + rng.choice([-3, -1, 0, 2, 4]), y))
        if rng.random() < 0.16 and y > 70:
            punti.extend([(19 + rng.randint(0, 5), y - 7), (8 + rng.randint(-2, 2), y - 14)])
            y -= 16
        y -= rng.randint(20, 32)
    punti.extend([(10, 18), (18, 12)])

    pygame.draw.polygon(surf, (12, 16, 28, 125), [(px + 7, py + 9) for px, py in punti])
    pygame.draw.polygon(surf, _PERGAMENA_BASE, punti)

    interno = pygame.Surface((w + 16, h + 18), pygame.SRCALPHA)
    pygame.draw.polygon(interno, _PERGAMENA_BORDO, punti, 18)
    pygame.draw.polygon(interno, _PERGAMENA_OMBRA, punti, 10)
    for _ in range(38):
        col = (224, 200, 152, rng.randint(28, 65)) if rng.random() < 0.6 else (250, 238, 208, rng.randint(35, 70))
        pygame.draw.circle(interno, col, (rng.randint(30, w - 30), rng.randint(30, h - 30)), rng.randint(14, 48))
    for _ in range(95):
        fx, fy = rng.randint(24, w - 24), rng.randint(24, h - 24)
        pygame.draw.line(interno, (198, 168, 120, 55), (fx, fy), (fx + rng.randint(-12, 12), fy + rng.randint(-4, 4)), 1)

    maschera = pygame.Surface((w + 16, h + 18), pygame.SRCALPHA)
    pygame.draw.polygon(maschera, (255, 255, 255, 255), punti)
    interno.blit(maschera, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    surf.blit(interno, (0, 0))

    pygame.draw.polygon(surf, _SEPPIA_SCURO, punti, 3)
    pygame.draw.rect(surf, (*_SEPPIA_MEDIO, 110), pygame.Rect(24, 24, w - 44, h - 44), 2, border_radius=8)
    return surf


def _wrap_testo(testo, f, max_w):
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


def _disegna_tasto(s, rect, etichetta, freccia=None):
    """Disegna un tasto fisico tridimensionale ad alto contrasto (solo grafica vettoriale, niente simboli Unicode)."""
    base = rect.move(0, 5)
    pygame.draw.rect(s, (128, 114, 92), base, border_radius=10)
    pygame.draw.rect(s, _SEPPIA_SCURO, base, 3, border_radius=10)
    pygame.draw.rect(s, (254, 249, 236), rect, border_radius=10)
    pygame.draw.rect(s, (236, 226, 202), rect.inflate(-8, -8), border_radius=7)
    pygame.draw.rect(s, _SEPPIA_SCURO, rect, 3, border_radius=10)

    if freccia == "invio":
        f = font(21, True)
        tw = f.size(etichetta)[0]
        tx = rect.centerx - 12
        cy = rect.centery
        text(s, etichetta, f, _SEPPIA_SCURO, (tx, cy))
        # Piccola icona vettoriale "Invio" (freccia a gomito)
        ix = tx + tw // 2 + 22
        pygame.draw.lines(s, _SEPPIA_SCURO, False, [(ix, cy - 8), (ix, cy + 4), (ix - 14, cy + 4)], 3)
        pygame.draw.polygon(s, _SEPPIA_SCURO, [(ix - 18, cy + 4), (ix - 10, cy - 2), (ix - 10, cy + 10)])
    elif freccia:
        cx, cy, d = rect.centerx, rect.centery, 10
        frecce = {
            "su": [(cx, cy - d), (cx - d, cy + d - 2), (cx + d, cy + d - 2)],
            "giu": [(cx, cy + d), (cx - d, cy - d + 2), (cx + d, cy - d + 2)],
            "sx": [(cx - d, cy), (cx + d - 2, cy - d), (cx + d - 2, cy + d)],
            "dx": [(cx + d, cy), (cx - d + 2, cy - d), (cx - d + 2, cy + d)],
        }
        pygame.draw.polygon(s, _SEPPIA_SCURO, frecce[freccia])
    else:
        text(s, etichetta, font(21, True), _SEPPIA_SCURO, rect.center)


def _disegna_mouse(s, rect):
    """Disegna un mouse stilizzato con il tasto sinistro evidenziato."""
    pygame.draw.rect(s, (128, 114, 92), rect.move(3, 5), border_radius=22)
    pygame.draw.rect(s, (254, 249, 236), rect, border_radius=22)
    h_btn = int(rect.h * 0.45)
    pygame.draw.rect(s, MUSTARD, (rect.x + 3, rect.y + 3, rect.w // 2 - 3, h_btn - 2), border_top_left_radius=19)
    pygame.draw.line(s, _SEPPIA_SCURO, (rect.centerx, rect.y + 3), (rect.centerx, rect.y + h_btn), 3)
    pygame.draw.line(s, _SEPPIA_SCURO, (rect.x + 3, rect.y + h_btn), (rect.right - 3, rect.y + h_btn), 3)
    pygame.draw.rect(s, _SEPPIA_SCURO, (rect.centerx - 3, rect.y + 11, 6, 14), border_radius=3)
    pygame.draw.rect(s, _SEPPIA_SCURO, rect, 3, border_radius=22)


def _anteprima_modalita_isola(w, h):
    """Illustrazione portuale di anteprima per la Modalita' Isola."""
    s = pygame.Surface((w, h))
    # Cielo caldo e mare turchese
    h_cielo = int(h * 0.46)
    for y in range(h_cielo):
        pygame.draw.line(s, mix((94, 166, 210), (222, 234, 224), y / max(1, h_cielo - 1)), (0, y), (w, y))
    for y in range(h_cielo, h):
        pygame.draw.line(s, mix((42, 134, 168), (24, 82, 120), (y - h_cielo) / max(1, h - h_cielo - 1)), (0, y), (w, y))
    # Sole e nuvolette
    pygame.draw.circle(s, (252, 222, 116), (int(w * 0.82), int(h * 0.22)), 20)
    for nx, ny, nr in ((w * 0.22, h * 0.20, 14), (w * 0.28, h * 0.18, 17), (w * 0.34, h * 0.21, 13)):
        pygame.draw.circle(s, (248, 246, 238), (int(nx), int(ny)), nr)
    # Isola verde con spiaggia dorata
    pygame.draw.ellipse(s, (232, 206, 148), (int(w * 0.14), int(h * 0.50), int(w * 0.72), int(h * 0.34)))
    pygame.draw.ellipse(s, (88, 152, 76), (int(w * 0.18), int(h * 0.40), int(w * 0.64), int(h * 0.36)))
    pygame.draw.ellipse(s, (112, 176, 88), (int(w * 0.26), int(h * 0.36), int(w * 0.44), int(h * 0.26)))
    # Faro sulla sinistra dell'isola
    fx, fy = int(w * 0.29), int(h * 0.48)
    pygame.draw.polygon(s, (238, 232, 218), [(fx - 9, fy), (fx + 9, fy), (fx + 6, fy - 42), (fx - 6, fy - 42)])
    pygame.draw.polygon(s, (192, 62, 50), [(fx - 8, fy - 12), (fx + 8, fy - 12), (fx + 7, fy - 24), (fx - 7, fy - 24)])
    pygame.draw.rect(s, (252, 226, 132), (fx - 5, fy - 50, 10, 8))
    pygame.draw.polygon(s, (192, 62, 50), [(fx - 8, fy - 50), (fx + 8, fy - 50), (fx, fy - 58)])
    # Casette colorate e alberelli al centro
    for cx, cy, col in ((int(w * 0.48), int(h * 0.50), (236, 204, 142)), (int(w * 0.58), int(h * 0.54), (218, 156, 128))):
        pygame.draw.rect(s, col, (cx - 12, cy - 12, 24, 18))
        pygame.draw.polygon(s, (172, 68, 46), [(cx - 15, cy - 12), (cx + 15, cy - 12), (cx, cy - 24)])
        pygame.draw.rect(s, (62, 40, 26), (cx - 3, cy - 3, 6, 9))
    for ax, ay in ((int(w * 0.39), int(h * 0.50)), (int(w * 0.68), int(h * 0.52)), (int(w * 0.63), int(h * 0.45))):
        pygame.draw.rect(s, (96, 62, 34), (ax - 2, ay, 4, 8))
        pygame.draw.circle(s, (54, 118, 52), (ax, ay - 4), 10)
    # Piccola barca a vela davanti all'isola
    bx, by = int(w * 0.78), int(h * 0.78)
    pygame.draw.polygon(s, (124, 72, 38), [(bx - 18, by), (bx + 18, by), (bx + 12, by + 8), (bx - 12, by + 8)])
    pygame.draw.polygon(s, (248, 244, 232), [(bx, by - 2), (bx, by - 24), (bx + 14, by - 2)])
    pygame.draw.polygon(s, (206, 82, 56), [(bx - 2, by - 2), (bx - 2, by - 18), (bx - 12, by - 2)])
    # Onde bianche leggere
    for ox, oy in ((int(w * 0.14), int(h * 0.82)), (int(w * 0.44), int(h * 0.88)), (int(w * 0.66), int(h * 0.90))):
        pygame.draw.arc(s, (196, 232, 242), (ox, oy, 28, 8), 0, math.pi, 2)
    pygame.draw.rect(s, _PORT_BORDO, (0, 0, w, h), 4)
    return s


def _anteprima_modalita_menu(w, h):
    """Illustrazione portuale di anteprima per la Modalita' Menu' (3 schede grandi con stelline)."""
    s = pygame.Surface((w, h))
    # Fondo assi di legno caldo
    rng = random.Random(303)
    s.blit(_p_legno(w, h, (132, 88, 54), rng), (0, 0))
    for y in range(28, h, 28):
        pygame.draw.line(s, (62, 36, 18), (0, y), (w, y), 2)
    # 3 mini-schede impilate con banda colorata, anteprima e stelline d'oro
    colori = ((38, 76, 112), (34, 98, 90), (158, 66, 38))
    stelle_n = (3, 5, 2)
    mw, mh, gap = int(w * 0.78), int((h - 36) // 3), 8
    mx = (w - mw) // 2
    my0 = (h - (3 * mh + 2 * gap)) // 2
    for i in range(3):
        ry = my0 + i * (mh + gap)
        card = pygame.Rect(mx, ry, mw, mh)
        pygame.draw.rect(s, (24, 12, 6), card.move(2, 3), border_radius=5)
        pygame.draw.rect(s, (242, 230, 200), card, border_radius=5)
        pygame.draw.rect(s, colori[i], (card.x, card.y, card.w, max(10, mh // 3)),
                         border_top_left_radius=5, border_top_right_radius=5)
        # Mini riquadro illustrazione a sinistra
        pygame.draw.rect(s, _p_c(colori[i], 38), (card.x + 8, card.y + mh // 3 + 4, 34, mh - mh // 3 - 8), border_radius=3)
        # Lineetta titolo + 5 stelline
        sx0 = card.x + 52
        sy_st = card.bottom - 12
        for k in range(5):
            scx = sx0 + k * 17
            pts = _stella_punti(scx, sy_st, 6, 2.8)
            col_st = (248, 196, 44) if k < stelle_n[i] else (160, 140, 112)
            pygame.draw.polygon(s, col_st, pts)
            pygame.draw.polygon(s, (72, 46, 22), pts, 1)
        pygame.draw.rect(s, _ORO_VIVO if i == 1 else _PORT_BORDO, card, 2, border_radius=5)
    pygame.draw.rect(s, _PORT_BORDO, (0, 0, w, h), 4)
    return s


class SceltaModalita:
    """Prima schermata per i nuovi utenti: scelta chiara e accogliente tra Modalita' Isola e Modalita' Menu'."""

    def __init__(self, app):
        self.app = app
        self.t = 0.0
        self.fade = 0.0
        self.scelta = None
        self.focus = _MODO_ISOLA
        self.bg = self._crea_sfondo()
        self.ill_isola = _anteprima_modalita_isola(356, 176)
        self.ill_menu = _anteprima_modalita_menu(356, 176)
        self.r_isola, self.r_menu = self._rettangoli_schede()
        self.card_isola = (self._crea_scheda(_MODO_ISOLA, False), self._crea_scheda(_MODO_ISOLA, True))
        self.card_menu = (self._crea_scheda(_MODO_MENU, False), self._crea_scheda(_MODO_MENU, True))

    def _rettangoli_schede(self):
        cw, ch, gap = 420, 440, 48
        tot_w = cw * 2 + gap
        x0 = (W - tot_w) // 2
        y0 = 166
        return pygame.Rect(x0, y0, cw, ch), pygame.Rect(x0 + cw + gap, y0, cw, ch)

    def _crea_sfondo(self):
        """Cornice portuale calda con targa di benvenuto per la scelta iniziale."""
        rng = random.Random(2026)
        surf = pygame.Surface((W, H), pygame.SRCALPHA)
        b = 20
        fr = pygame.Rect(84, 54, W - 168, H - 96)
        inn = fr.inflate(-b * 2, -b * 2)

        pygame.draw.rect(surf, (10, 6, 4, 155), fr.move(9, 11), border_radius=8)
        surf.blit(_p_legno(fr.w, b, (88, 56, 32), rng), (fr.x, fr.y))
        surf.blit(_p_legno(fr.w, b, (74, 48, 28), rng), (fr.x, fr.bottom - b))
        surf.blit(_p_legno(b, inn.h, (82, 52, 30), rng, vert=True), (fr.x, inn.y))
        surf.blit(_p_legno(b, inn.h, (72, 46, 26), rng, vert=True), (inn.right, inn.y))
        pygame.draw.rect(surf, _PORT_BORDO, fr, 4)

        hd = inn.h // 6
        toni = ((144, 96, 58), (132, 88, 54), (150, 102, 62), (136, 90, 56))
        for i in range(6):
            y0 = inn.y + i * hd
            dh = inn.bottom - y0 if i == 5 else hd
            surf.blit(_p_legno(inn.w, dh, toni[i % 4], rng, giunti=True), (inn.x, y0))
            if i:
                pygame.draw.line(surf, (44, 24, 12), (inn.x, y0), (inn.right, y0), 3)
        pygame.draw.rect(surf, _PORT_BORDO, inn, 3)

        for bx, by in ((fr.x + 10, fr.y + 10), (fr.right - 10, fr.y + 10),
                       (fr.x + 10, fr.bottom - 10), (fr.right - 10, fr.bottom - 10)):
            _p_chiodo(surf, bx, by, 6, 16 if by < 120 else 0)

        # Targa di benvenuto in alto
        nome = str(self.app.user.get("name", "")).strip()
        titolo = f"Benvenuto {nome}!" if nome else "Benvenuto a Porto Sereno!"
        tw, th, pad = 560, 78, 10
        tg = _p_placca(tw, th, _PORT_MARINA, _PORT_OTTONE, rng, metallo=True, chiodi=(16, 16), pad=pad)
        tx, ty = W // 2 - tw // 2, 22
        surf.blit(tg, (tx - pad, ty - pad))
        text(surf, fit(titolo, font(30, True), tw - 56), font(30, True), (250, 242, 218), (W // 2, ty + 27), shadow=_PORT_BORDO)
        text(surf, "Scegli come preferisci giocare", font(18, True), _TXT_ORO, (W // 2, ty + 56), shadow=_PORT_BORDO)
        return surf

    def _crea_scheda(self, modo, attivo):
        r = self.r_isola if modo == _MODO_ISOLA else self.r_menu
        pad = 14
        w, h = r.w, r.h
        sz = (w + pad * 2, h + pad * 2)
        rng = random.Random(611 if modo == _MODO_ISOLA else 719)
        acc = (34, 102, 104) if modo == _MODO_ISOLA else (154, 72, 38)

        surf = pygame.Surface(sz, pygame.SRCALPHA)
        pts = _p_strappo(pad, pad, w, h, rng, 2, 26)

        if attivo:
            gl = pygame.Surface(sz, pygame.SRCALPHA)
            pygame.draw.polygon(gl, (*_ORO_VIVO, 95), _p_strappo(pad - 7, pad - 7, w + 14, h + 14, rng, 2, 28))
            pygame.draw.polygon(gl, (*_ORO_VIVO, 175), _p_strappo(pad - 3, pad - 3, w + 6, h + 6, rng, 2, 28))
            surf.blit(gl, (0, 0))
            pygame.draw.polygon(surf, (12, 6, 2, 195), [(x + 6, y + 8) for x, y in pts])
        else:
            pygame.draw.polygon(surf, (18, 9, 4, 150), [(x + 5, y + 6) for x, y in pts])

        pygame.draw.polygon(surf, (244, 232, 202) if attivo else (216, 202, 172), pts)
        surf.blit(_p_patina_sale(sz, pts, rng, 0.75 if attivo else 1.05), (0, 0))

        # Banda colorata in alto
        top = pygame.Surface(sz, pygame.SRCALPHA)
        banda_h = 54
        bordo_giu = [(x, pad + banda_h + rng.randint(-2, 2)) for x in range(pad - 6, pad + w + 24, 18)]
        banda_col = _p_c(acc, 8 if attivo else -20)
        pygame.draw.polygon(top, banda_col, [(pad - 6, pad - 6), (pad + w + 6, pad - 6)] + list(reversed(bordo_giu)))
        top.blit(_p_mask(sz, pts), (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        surf.blit(top, (0, 0))
        pygame.draw.lines(surf, _PORT_BORDO, False, [(clamp(x, pad, pad + w), y) for x, y in bordo_giu], 2)

        titolo = "Modalità Isola" if modo == _MODO_ISOLA else "Modalità Menù"
        text(surf, titolo, font(27, True), (255, 250, 236), (pad + w // 2, pad + 28), shadow=_PORT_BORDO)

        # Anteprima illustrata incorniciata in legno
        ill = self.ill_isola if modo == _MODO_ISOLA else self.ill_menu
        ix = pad + (w - ill.get_width()) // 2
        iy = pad + 72
        pygame.draw.rect(surf, _PORT_SCURO, (ix - 4, iy - 4, ill.get_width() + 8, ill.get_height() + 8))
        surf.blit(ill, (ix, iy))
        pygame.draw.rect(surf, _ORO_VIVO if attivo else _PORT_BORDO,
                         (ix - 4, iy - 4, ill.get_width() + 8, ill.get_height() + 8), 3)

        # Descrizione chiara e leggibile
        if modo == _MODO_ISOLA:
            desc = "Esplora la mappa di Porto Sereno, ascolta il vecchio marinaio e guarda l'isola crescere dopo ogni seduta."
            cta = "Scegli Modalità Isola"
        else:
            desc = "Vai subito ai 3 giochi grandi in una schermata semplice, con le stelle che si accendono a ogni progresso."
            cta = "Scegli Modalità Menù"

        f_desc = font(19, True if attivo else False)
        y = iy + ill.get_height() + 18
        for riga in _wrap_testo(desc, f_desc, w - 56):
            text(surf, riga, f_desc, (40, 24, 14) if attivo else (76, 56, 40), (pad + w // 2, y))
            y += 26

        # Pulsante CTA in fondo alla scheda
        r_cta = pygame.Rect(pad + 44, pad + h - 64, w - 88, 46)
        _bottone_legno(surf, r_cta, cta, attivo, fs=19, evidenzia=attivo, seed=811 if modo == _MODO_ISOLA else 812, r_ang=10)

        pygame.draw.polygon(surf, _ORO_VIVO if attivo else _PORT_BORDO, pts, 4 if attivo else 3)
        if attivo:
            pygame.draw.polygon(surf, _PORT_BORDO, pts, 1)
        _p_chiodo(surf, pad + 18, pad + 18, 5, 14)
        _p_chiodo(surf, pad + w - 18, pad + 18, 5, 14)
        return surf

    def aggiorna(self, dt):
        self.t += dt
        self.fade = clamp(self.fade + dt / 0.30, 0.0, 1.0)

    def _conferma(self, modo):
        self.scelta = modo
        self.app.suoni.play("ding", 0.5)
        return True

    def eventi(self, e):
        if self.fade < 0.45:
            return False
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_LEFT, pygame.K_RIGHT):
                self.focus = _MODO_MENU if self.focus == _MODO_ISOLA else _MODO_ISOLA
                self.app.suoni.play("ding", 0.25)
                return False
            if e.key in (pygame.K_RETURN, pygame.K_SPACE):
                return self._conferma(self.focus)
        elif e.type == pygame.MOUSEMOTION:
            mp = self.app.mpos
            if self.r_isola.collidepoint(mp):
                self.focus = _MODO_ISOLA
            elif self.r_menu.collidepoint(mp):
                self.focus = _MODO_MENU
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            mp = self.app.mpos
            if self.r_isola.collidepoint(mp):
                return self._conferma(_MODO_ISOLA)
            if self.r_menu.collidepoint(mp):
                return self._conferma(_MODO_MENU)
        return False

    def disegna(self, s):
        if _fondo_porto is not None:
            _fondo_porto(self.app, s)
        else:
            s.fill((24, 42, 62))
        velo = pygame.Surface((W, H), pygame.SRCALPHA)
        velo.fill((12, 22, 38, int(115 * self.fade)))
        s.blit(velo, (0, 0))
        s.blit(self.bg, (0, 0))

        mp = self.app.mpos
        hov_isola = self.r_isola.collidepoint(mp)
        hov_menu = self.r_menu.collidepoint(mp)
        att_isola = (self.focus == _MODO_ISOLA) or hov_isola
        att_menu = (self.focus == _MODO_MENU) or hov_menu
        if hov_isola:
            att_menu = False
        elif hov_menu:
            att_isola = False

        pad = 14
        dy_i = -5 if att_isola else 0
        dy_m = -5 if att_menu else 0
        s.blit(self.card_isola[1 if att_isola else 0], (self.r_isola.x - pad, self.r_isola.y - pad + dy_i))
        s.blit(self.card_menu[1 if att_menu else 0], (self.r_menu.x - pad, self.r_menu.y - pad + dy_m))

        text(s, "Clicca su una modalità oppure usa le frecce e INVIO", font(18, True),
             (246, 236, 210), (W // 2, H - 64), shadow=_PORT_BORDO)


class IntroMarinaio:
    """Pannello a tutto schermo su pergamena sdrucita con il vecchio marinaio in trasparenza (solo per Modalita' Isola)."""

    def __init__(self, app):
        self.app = app
        self.t = 0.0
        self.t_pag = 0.0
        self.pag = 0
        self.fade = 0.0

        box, ritratto, _, _, _ = self._rettangoli()
        self.pergamena = _crea_pergamena(box.w, box.h)

        self.sprite_fermo = _carica_busto_marinaio(ritratto.w, ritratto.h)
        self.sprite_parla = _crea_frame_parla(self.sprite_fermo) if self.sprite_fermo else None

        nome = app.user.get("name", "viaggiatore")
        luoghi = ", ".join(INFO[g][0] for g in ORDINE)
        self.pagine = [
            {
                "titolo": f"Benvenuto a Porto Sereno, {nome}!",
                "paragrafi": [
                    "Ehilà! Ce l'abbiamo fatta ad attraccare con la mia vecchia barca. Sono il vecchio lupo di mare che ti ha accompagnato su quest'isola per la tua prima volta.",
                    "Un tempo Porto Sereno era un'isola meravigliosa e rigogliosa: il porto brulicava di barche variopinte, le colline erano piene di alberi in fiore, vigneti, mulini e casette affacciate sul mare.",
                    "Era un luogo pieno di vita, colori e serenità, dove ogni angolo raccontava una storia felice.",
                ],
                "mostra_tasti": False,
            },
            {
                "titolo": "La grande tempesta e la rinascita",
                "paragrafi": [
                    "Purtroppo, anni fa, una tempesta spaventosa si è abbattuta sull'oceano. Il vento e le onde hanno spazzato via quasi tutto, lasciando l'isola spoglia e silenziosa.",
                    "Noi marinai non ci siamo persi d'animo: abbiamo ripulito i sentieri, sistemato i moli e ricostruito le basi dell'isola, preparando il terreno per un nuovo inizio.",
                    "Mancava solo qualcuno con pazienza e determinazione, capace di riportare Porto Sereno al suo vecchio splendore... e quel qualcuno sei proprio tu!",
                ],
                "mostra_tasti": False,
            },
            {
                "titolo": "Come esplorare l'isola",
                "paragrafi": [
                    f"Sull'isola troverai tre luoghi speciali: {luoghi}. Ogni luogo ti porterà in un'attività diversa pensata per te.",
                    "Puoi scegliere dove andare con la tastiera oppure facendo clic direttamente sui cartelli o sui luoghi della mappa:",
                ],
                "mostra_tasti": True,
            },
            {
                "titolo": "Ogni seduta fa rifiorire il porto",
                "paragrafi": [
                    "Ogni volta che completi una seduta, l'isola cresce davvero sotto i tuoi occhi: vedrai spuntare nuove case, alberi, barche e dettagli, pezzo dopo pezzo.",
                    "In tutto ci sono 40 tappe da svelare per far tornare Porto Sereno più bello che mai. Non c'è alcuna fretta: procedi con calma, al tuo ritmo.",
                    "Io resterò qui a vegliare sul porto. Quando sei pronto, clicca qui sotto e iniziamo l'avventura!",
                ],
                "mostra_tasti": False,
            },
        ]

    def _rettangoli(self):
        box = pygame.Rect(34, 24, W - 68, H - 48)
        ritratto = pygame.Rect(box.x + 36, box.y + 66, 296, 336)
        salta = pygame.Rect(box.right - 168, box.y + 30, 132, 42)
        indietro = pygame.Rect(ritratto.right + 36, box.bottom - 82, 185, 52)
        avanti = pygame.Rect(box.right - 295, box.bottom - 82, 255, 52)
        return box, ritratto, salta, indietro, avanti

    def _cambia_pagina(self, delta):
        nuova = self.pag + delta
        if nuova >= len(self.pagine):
            self.app.suoni.play("ding", 0.5)
            return True
        if nuova >= 0:
            self.pag = nuova
            self.t_pag = 0.0
            self.app.suoni.play("ding", 0.35)
        return False

    def aggiorna(self, dt):
        self.t += dt
        self.t_pag += dt
        self.fade = clamp(self.fade + dt / 0.35, 0.0, 1.0)

    def eventi(self, e):
        if self.fade < 0.5:
            return False
        if e.type == pygame.KEYDOWN:
            if e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_RIGHT):
                return self._cambia_pagina(1)
            if e.key == pygame.K_LEFT and self.pag > 0:
                return self._cambia_pagina(-1)
            if e.key == pygame.K_ESCAPE:
                self.app.suoni.play("ding", 0.35)
                return True
        elif e.type == pygame.MOUSEBUTTONDOWN and e.button == 1:
            _, _, salta, indietro, avanti = self._rettangoli()
            mp = self.app.mpos
            if salta.collidepoint(mp):
                self.app.suoni.play("ding", 0.35)
                return True
            if avanti.collidepoint(mp):
                return self._cambia_pagina(1)
            if self.pag > 0 and indietro.collidepoint(mp):
                return self._cambia_pagina(-1)
        return False

    def _disegna_box_tasti(self, s, area):
        """Riquadro con i tasti fisici della tastiera e il mouse per le istruzioni."""
        pygame.draw.rect(s, (232, 212, 168), area, border_radius=16)
        pygame.draw.rect(s, _SEPPIA_MEDIO, area, 2, border_radius=16)

        cx1, ky, ks, gap = area.x + int(area.w * 0.24), area.y + 52, 46, 6
        _disegna_tasto(s, pygame.Rect(cx1 - ks // 2, ky - ks - gap, ks, ks), "", "su")
        _disegna_tasto(s, pygame.Rect(cx1 - ks - gap - ks // 2, ky, ks, ks), "", "sx")
        _disegna_tasto(s, pygame.Rect(cx1 - ks // 2, ky, ks, ks), "", "giu")
        _disegna_tasto(s, pygame.Rect(cx1 + gap + ks // 2, ky, ks, ks), "", "dx")
        text(s, "1. Scegli il luogo", font(19, True), _SEPPIA_SCURO, (cx1, area.bottom - 22))

        x_sep1 = area.x + int(area.w * 0.48)
        pygame.draw.line(s, (*_SEPPIA_MEDIO, 130), (x_sep1, area.y + 16), (x_sep1, area.bottom - 16), 2)

        cx2 = area.x + int(area.w * 0.64)
        _disegna_tasto(s, pygame.Rect(cx2 - 68, ky - 14, 136, 56), "INVIO", "invio")
        text(s, "2. Entra nel gioco", font(19, True), _SEPPIA_SCURO, (cx2, area.bottom - 22))

        x_sep2 = area.x + int(area.w * 0.80)
        pygame.draw.line(s, (*_SEPPIA_MEDIO, 130), (x_sep2, area.y + 16), (x_sep2, area.bottom - 16), 2)

        cx3 = area.x + int(area.w * 0.90)
        _disegna_mouse(s, pygame.Rect(cx3 - 26, area.y + 20, 52, 78))
        text(s, "Oppure clicca", font(19, True), _SEPPIA_SCURO, (cx3, area.bottom - 22))

    def disegna(self, s):
        velo = pygame.Surface((W, H), pygame.SRCALPHA)
        velo.fill((14, 24, 42, int(215 * self.fade)))
        s.blit(velo, (0, 0))

        box, ritratto, salta, indietro, avanti = self._rettangoli()
        self.pergamena.set_alpha(int(255 * self.fade))
        s.blit(self.pergamena, (box.x - 6, box.y - 8))

        # Marinaio fermo in trasparenza sulla pergamena: si muove solo leggermente la barba/bocca
        if self.sprite_fermo:
            sta_parlando = self.t_pag < 4.0 and (int(self.t_pag * 5.5) % 4) in (0, 2)
            img = self.sprite_parla if sta_parlando else self.sprite_fermo
            s.blit(img, img.get_rect(midbottom=(ritratto.centerx, ritratto.bottom)))

        # Targhetta in legno scuro/oro e avanzamento pagine sotto al marinaio
        targa = pygame.Rect(ritratto.x + 14, ritratto.bottom + 12, ritratto.w - 28, 44)
        s.blit(_tavola_cached(targa.w, targa.h, _LEGNO_SCURO, 504, 10, _ORO_VIVO, False), targa.topleft)
        pygame.draw.rect(s, _OMBRA_SCURA, targa, 2, border_radius=10)
        pygame.draw.rect(s, _ORO_VIVO, targa.inflate(-2, -2), 1, border_radius=9)
        text(s, "Il vecchio marinaio", font(20, True), _TXT_CHIARO, targa.center, shadow=_OMBRA_SCURA)

        n = len(self.pagine)
        text(s, f"Pagina {self.pag + 1} di {n}", font(19, True), _SEPPIA_MEDIO, (ritratto.centerx, targa.bottom + 26))
        cx0, cy = ritratto.centerx - (n - 1) * 18, targa.bottom + 54
        for i in range(n):
            col = _SEPPIA_SCURO if i == self.pag else (194, 170, 126)
            r_dot = 9 if i == self.pag else 7
            pygame.draw.circle(s, col, (cx0 + i * 36, cy), r_dot)
            pygame.draw.circle(s, _SEPPIA_SCURO, (cx0 + i * 36, cy), r_dot, 2)

        # Colonna destra: titolo, fregio e testo
        pagina = self.pagine[self.pag]
        x_txt = ritratto.right + 36
        max_w = box.right - x_txt - 44
        text(s, pagina["titolo"], font(32, True), _SEPPIA_SCURO, (x_txt, box.y + 52), "midleft")

        y_div, x_mid = box.y + 84, x_txt + max_w // 2
        pygame.draw.line(s, _SEPPIA_MEDIO, (x_txt, y_div), (x_mid - 14, y_div), 2)
        pygame.draw.line(s, _SEPPIA_MEDIO, (x_mid + 14, y_div), (x_txt + max_w, y_div), 2)
        pygame.draw.polygon(s, _SEPPIA_MEDIO, [(x_mid, y_div - 6), (x_mid + 7, y_div), (x_mid, y_div + 6), (x_mid - 7, y_div)])

        f_corpo = font(24)
        y = box.y + 106
        for para in pagina["paragrafi"]:
            for riga in _wrap_testo(para, f_corpo, max_w):
                text(s, riga, f_corpo, _SEPPIA_SCURO, (x_txt, y), "topleft")
                y += 37
            y += 18

        if pagina["mostra_tasti"]:
            box_tasti = pygame.Rect(x_txt, max(y + 4, box.bottom - 252), max_w, 152)
            self._disegna_box_tasti(s, box_tasti)

        mp = self.app.mpos
        _bottone_legno(s, salta, "Salta intro", salta.collidepoint(mp), 17, seed=501, r_ang=9)
        if self.pag > 0:
            _bottone_legno(s, indietro, "Indietro", indietro.collidepoint(mp), 20, seed=502, r_ang=10, freccia="sx")
        ultima = (self.pag == n - 1)
        if ultima:
            _bottone_legno(s, avanti, "Inizia l'avventura!", avanti.collidepoint(mp), 20, evidenzia=True, seed=503, r_ang=10)
        else:
            _bottone_legno(s, avanti, "Avanti", avanti.collidepoint(mp), 20, evidenzia=True, seed=503, r_ang=10, freccia="dx")
