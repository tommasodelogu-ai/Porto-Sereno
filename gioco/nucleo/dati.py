"""Profili utente, calibrazioni, carico personalizzato, punteggio e livelli."""
import json
import math
import os
import time
from gioco.nucleo.config import CONTAINERS, DEFAULT_CUSTOM, DURATE, MAX_N, USERS_FILE, VELOCITA
from gioco.nucleo.utils import clamp


def load_custom(user=None):
    try:
        d = user.get("custom") if user else None
        out = [{"ci": max(-1, min(len(CONTAINERS) - 1, int(x.get("ci", -1)))), "peso": max(1, min(3, int(x.get("peso", 1))))}
               for x in d][:MAX_N] if d else []
        return out or [dict(x) for x in DEFAULT_CUSTOM]
    except Exception:
        return [dict(x) for x in DEFAULT_CUSTOM]


def save_custom(app, lst):
    if app.user is not None:
        app.user["custom"] = [dict(x) for x in lst]
        app.salva()


def carica_cal(g, user=None):
    d0 = {"amin": -30.0, "amax": 30.0}
    if g == "controllo":
        d0.update(vel=2, durata=20)
    try:
        d = user["cal"][g]
        a, b = float(d["amin"]), float(d["amax"])
        if b - a >= 10:
            o = {"amin": a, "amax": b}
            if g == "controllo":
                dur = int(d.get("durata", 20))
                o.update(vel=int(clamp(int(d.get("vel", 2)), 0, len(VELOCITA) - 1)), durata=dur if dur in DURATE else 20)
            return o, True
    except Exception:
        pass
    return d0, False


# ====================== OPERAIO PIXEL-ART PERSONALIZZABILE ======================
HAIR = [("Nero", (40, 36, 44)), ("Castano", (104, 70, 44)), ("Biondo", (236, 204, 110)), ("Rosso", (190, 84, 52)),
        ("Grigio", (170, 172, 180)), ("Blu", (70, 110, 190)), ("Rosa", (232, 130, 170))]
EYES = [("Marroni", (110, 70, 40)), ("Azzurri", (80, 150, 215)), ("Verdi", (70, 160, 90)), ("Grigi", (130, 140, 150)), ("Nocciola", (160, 120, 50))]
SKINS = [("Chiara", (244, 200, 165), (208, 152, 120)), ("Rosea", (250, 214, 190), (220, 170, 140)),
         ("Olivastra", (222, 170, 120), (186, 130, 90)), ("Bruna", (170, 116, 76), (136, 88, 56)), ("Scura", (116, 76, 52), (88, 54, 38))]
VESTS = [("Arancio", (238, 120, 52), (190, 84, 40)), ("Giallo", (240, 200, 50), (196, 150, 30)), ("Verde", (110, 190, 90), (70, 140, 60)),
         ("Azzurro", (90, 170, 226), (60, 120, 180)), ("Rosa", (238, 130, 170), (190, 90, 130))]
HELMETS = [("Giallo", (244, 196, 66), (196, 140, 40), (255, 236, 150)), ("Bianco", (240, 240, 236), (190, 190, 186), (255, 255, 255)),
           ("Arancio", (240, 140, 60), (190, 96, 40), (255, 200, 140)), ("Rosso", (214, 76, 70), (160, 50, 46), (250, 150, 140)),
           ("Blu", (80, 130, 210), (50, 90, 160), (150, 190, 250))]
STYLES = ["Rasato", "Corto", "Medio", "Lungo", "Codino", "Riccio"]
DEF_STYLE, MAX_NAME = {"M": 1, "F": 3}, 16
PX_OUT, SHIRT, REFL, PANTS, BOOT = (46, 38, 50), (190, 200, 212), (214, 230, 112), (66, 78, 110), (52, 44, 58)
GOLD, GOLDD, CAPE, VISOR, KERCH = (240, 190, 52), (176, 124, 30), (150, 40, 58), (38, 34, 46), (205, 62, 62)
PROG0 = {"tonnellate": 0, "navi": 0, "giorni": 0}


def idx_of(lst, name):
    return next((i for i, x in enumerate(lst) if x[0] == name), 0)


def _pick(names, v, d):
    return v if v in names else names[d]


def norm(u):
    g = "F" if str(u.get("gender", "M")).upper().startswith("F") else "M"
    p = {"name": str(u.get("name", "")).strip()[:MAX_NAME], "gender": g,
         "hair_color": _pick([x[0] for x in HAIR], u.get("hair_color", u.get("hair")), 1),
         "hair_style": _pick(STYLES, u.get("hair_style"), DEF_STYLE[g]),
         "eye_color": _pick([x[0] for x in EYES], u.get("eye_color", u.get("eye")), 0),
         "skin": _pick([x[0] for x in SKINS], u.get("skin"), 0), "vest": _pick([x[0] for x in VESTS], u.get("vest"), 0),
         "helmet": _pick([x[0] for x in HELMETS], u.get("helmet"), 0),
         "created": str(u.get("created", "")), "last_login": str(u.get("last_login", "")), "plays": {}, "prog": dict(PROG0)}
    for key, base in (("plays", {}), ("prog", PROG0)):
        d = u.get(key)
        if isinstance(d, dict):
            p[key] = {**base, **{k: max(0, int(v)) for k, v in d.items() if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)}}
    c = u.get("celebrato")                                # ultimo grado gia' festeggiato (utenti vecchi: il grado attuale, niente festa a sorpresa)
    p["celebrato"] = max(0, min(len(LIVELLI) - 1, int(c))) if isinstance(c, (int, float)) and math.isfinite(c) else livello(p)[0]
    cal = u.get("cal")                                    # impostazioni PER UTENTE (le vede il terapista nel profilo)
    p["cal"] = {g: v for g, v in cal.items() if g in ("controllo", "relax") and isinstance(v, dict)} if isinstance(cal, dict) else {}
    cu = u.get("custom")
    p["custom"] = [x for x in cu if isinstance(x, dict)] if isinstance(cu, list) else None
    p["hub_modo"] = "menu" if u.get("hub_modo") == "menu" else "isola"
    return p


def default_profile():
    return norm({"name": "", "gender": "M"})


def look_of(p, rank=None):
    """Aspetto dell'avatar. La DIVISA dipende dal grado gia' festeggiato (p["celebrato"]): cambia quindi proprio quando compare la festa.
    I colori (gilet, elmetto/berretto, capelli...) restano quelli scelti dall'utente."""
    if rank is None:
        rank = max(0, min(len(LIVELLI) - 1, int(p.get("celebrato", 0) or 0)))
    h, e = HAIR[idx_of(HAIR, p["hair_color"])], EYES[idx_of(EYES, p["eye_color"])]
    sk, v, he = SKINS[idx_of(SKINS, p["skin"])], VESTS[idx_of(VESTS, p["vest"])], HELMETS[idx_of(HELMETS, p["helmet"])]
    return (p["gender"], h[1], STYLES.index(p["hair_style"]), e[1], (sk[1], sk[2]), (v[1], v[2]), (he[1], he[2], he[3]), rank)


def _metti_da_parte(motivo):
    """utenti.json illeggibile (o con utenti scartati): se ne tiene una copia PRIMA che un salvataggio lo sovrascriva,
    cosi' nessun profilo va perso e si puo' recuperare a mano."""
    import shutil
    copia = USERS_FILE + time.strftime(".rotto-%Y%m%d-%H%M%S")
    try:
        shutil.copy2(USERS_FILE, copia)
        print("utenti.json non del tutto leggibile (", motivo, "): copia di sicurezza in", copia)
    except Exception as ex:
        print("utenti.json non leggibile e copia di sicurezza non riuscita:", ex)


def load_users():
    if not os.path.exists(USERS_FILE):
        return []
    try:
        with open(USERS_FILE, encoding="utf-8") as f:
            d = json.load(f)
    except Exception as ex:
        _metti_da_parte(ex)
        return []
    if not isinstance(d, list):
        _metti_da_parte("non e' un elenco")
        return []
    out, scartati = [], 0
    for u in d:                                          # un utente rovinato non deve far sparire gli altri
        if not (isinstance(u, dict) and str(u.get("name", "")).strip()):
            continue
        try:
            out.append(norm(u))
        except Exception:
            scartati += 1
    if scartati:
        _metti_da_parte(f"{scartati} utenti scartati")
    return out


def save_users(users):
    try:
        os.makedirs(os.path.dirname(USERS_FILE), exist_ok=True)     # primo avvio: la cartella dati/ puo' non esserci
        with open(USERS_FILE + ".tmp", "w", encoding="utf-8") as f:
            json.dump(users, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())                                    # su microSD: dati sul disco prima del cambio di nome
        os.replace(USERS_FILE + ".tmp", USERS_FILE)
        return True
    except Exception as ex:
        print("Errore nel salvataggio di", USERS_FILE, ":", ex)
        return False


# ====================== PROGRESSI / CARD PROFILO ======================
STAT = {"sereno": ("tonnellate", "t scaricate"), "controllo": ("navi", "navi salvate"), "relax": ("giorni", "giorni sbrinati")}
STAT_UNO = {"tonnellate": "t scaricata", "navi": "nave salvata", "giorni": "giorno sbrinato"}


def lab_stat(k, n, lab):
    """Etichetta accordata col numero: '1 nave salvata', '12 navi salvate'."""
    return STAT_UNO.get(k, lab) if n == 1 else lab
MILESTONES = {"tonnellate": [50, 250, 1000], "navi": [3, 10, 30], "giorni": [2, 7, 20]}
LIVELLI = ["Novizio", "Mozzo", "Gruista", "Capitano", "Comandante del porto", "Ammiraglio", "Grande Ammiraglio", "Leggenda del porto"]
PASSO = 80                                          # punti per ogni singolo stadio (identico dall'inizio alla fine)
SOGLIE = [i * PASSO for i in range(len(LIVELLI))]   # [0, 80, 160, 240, 320, 400, 480, 560]

def punteggio(p):
    pr = p["prog"]
    return pr["tonnellate"] / 5 + pr["navi"] * 6 + pr["giorni"] * 10


def livello(p):
    sc = punteggio(p)
    i = max((k for k, v in enumerate(SOGLIE) if sc >= v), default=0)
    frac = 1.0 if i == len(SOGLIE) - 1 else (sc - SOGLIE[i]) / (SOGLIE[i + 1] - SOGLIE[i])
    return i, frac
