"""Cartella clinica: pazienti/<nome>/scheda.json (eta', situazione clinica, note) e sessioni.json (storico esercizi),
piu' il Registro che durante il gioco misura ripetizioni, ROM e indicatori biomeccanici."""
import json
import math
import os
import time
from gioco.nucleo.config import PAZIENTI_DIR, RIP_SOGLIA_MAX, SESS_MIN_S
from gioco.nucleo.utils import clamp

# gioco -> (categoria terapeutica, nome del gioco)
CATEG = {
    "relax": ("Esercizio di mobilizzazione", "Pulizia del vetro"),
    "sereno": ("Esercizio di forza", "Scarico dei container"),
    "controllo": ("Esercizio di controllo", "Salvataggio della nave"),
}
ORDINE = ("relax", "sereno", "controllo")
EXTRA = (
    "completato",
    "velocita_gradi_s",
    "precisione_pct",
    "errore_medio_gradi",
    "percorso_gradi",
    "forza_max",
    "forza_media",
    "unita_forza",
)

_RISERVATI_WIN = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}


def cartella(nome):
    slug = "".join(c if c.isalnum() else "_" for c in nome.strip().lower()) or "senza_nome"
    if os.name == "nt" and slug in _RISERVATI_WIN:
        slug = "p_" + slug
    return os.path.join(PAZIENTI_DIR, slug)


def archivia(nome):
    """Paziente eliminato: la sua cartella va in pazienti/_archivio/."""
    src = cartella(nome)
    if not os.path.isdir(src):
        return True
    try:
        dst = os.path.join(PAZIENTI_DIR, "_archivio", os.path.basename(src) + "_" + time.strftime("%Y%m%d_%H%M%S"))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        os.replace(src, dst)
        return True
    except OSError as ex:
        print("Non riesco ad archiviare", src, ":", ex)
        return False


def _leggi(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _scrivi(path, dati):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(dati, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(path + ".tmp", path)
        return True
    except Exception as ex:
        print("Errore nel salvataggio di", path, ":", ex)
        return False


def carica_scheda(nome):
    d = _leggi(os.path.join(cartella(nome), "scheda.json"), {})
    d = d if isinstance(d, dict) else {}
    return {k: str(d.get(k, "")) for k in ("eta", "clinica", "note")}


def salva_scheda(nome, scheda):
    return _scrivi(os.path.join(cartella(nome), "scheda.json"), {"nome": nome, **scheda})


def carica_sessioni(nome):
    d = _leggi(os.path.join(cartella(nome), "sessioni.json"), [])
    return [s for s in d if isinstance(s, dict) and s.get("gioco") in CATEG] if isinstance(d, list) else []


def sessioni_da_mostrare(nome, solo_sensore=True):
    """Sedute per l'area medico, con campi sanitizzati.
    Di default (solo_sensore=True) esclude le prove da tastiera, che non hanno valore clinico."""
    def num(v, d=0.0):
        try:
            v = float(v)
            return v if math.isfinite(v) else d
        except Exception:
            return d

    def num_opt(v):
        if v is None:
            return None
        try:
            v = float(v)
            return v if math.isfinite(v) else None
        except Exception:
            return None

    out = []
    for x in carica_sessioni(nome):
        if solo_sensore and x.get("sorgente") == "tastiera":
            continue
        y = dict(x)
        y["data"] = str(x.get("data", "") or "")
        y["durata_s"] = num(x.get("durata_s"))
        y["ripetizioni"] = int(num(x.get("ripetizioni")))
        y["angolo_min"] = num(x.get("angolo_min"))
        y["angolo_max"] = num(x.get("angolo_max"))
        y["rom_gradi"] = round(max(0.0, y["angolo_max"] - y["angolo_min"]), 1)
        if not isinstance(y.get("range_calibrato"), (list, tuple)) or len(y["range_calibrato"]) != 2:
            y.pop("range_calibrato", None)
        else:
            y["range_calibrato"] = [num(v) for v in y["range_calibrato"]]
        for k in ("forza_max", "forza_media", "velocita_media_gradi_s", "velocita_picco_gradi_s",
                  "fluidita_pct", "affaticamento_pct", "simmetria_pct", "rom_target_pct",
                  "velocita_gradi_s", "precisione_pct", "errore_medio_gradi", "percorso_gradi"):
            val = num_opt(x.get(k))
            if val is not None:
                y[k] = val
            else:
                y.pop(k, None)
        if "unita_forza" in x and x["unita_forza"]:
            y["unita_forza"] = str(x["unita_forza"])
        out.append(y)
    return out


def aggiungi_sessione(nome, rec):
    path = os.path.join(cartella(nome), "sessioni.json")
    if os.path.exists(path) and not isinstance(_leggi(path, None), list):
        try:
            os.replace(path, path + ".rotto-" + time.strftime("%Y%m%d_%H%M%S"))
        except OSError as ex:
            print("Non riesco a mettere da parte", path, ":", ex)
            return False
    ss = carica_sessioni(nome)
    ss.append(rec)
    return _scrivi(os.path.join(cartella(nome), "sessioni.json"), ss)


class Registro:
    """Segue la scena di gioco in corso (solo quando in_gioco() e' True).
    Oltre a ripetizioni e ROM min/max, calcola indicatori biomeccanici:
    - Velocita' angolare media e di picco (deg/s)
    - Indice di fluidita' del movimento (0..100%, basato su rapporto velocita' e jerk normalizzato)
    - Indice di affaticamento (variazione % velocita'/ampiezza tra prima e seconda meta' sessione)
    - Indice di simmetria rispetto alla verticale 0 deg (0..100%)
    - Forza massima e media (se esposta dal sensore o da app.ultimo)
    """

    def __init__(self, app):
        self.app, self.s = app, None

    def apri(self, gioco, scena):
        a = self.app
        a.ultimo = None
        if a.user is None:
            self.s = None
            return
        c = a.cal.get(gioco) if gioco in ("relax", "controllo") else None
        soglia = clamp(0.4 * (c["amax"] - c["amin"]), 5.0, RIP_SOGLIA_MAX) if c else 10.0
        self.s = {
            "gioco": gioco,
            "scena": scena,
            "utente": a.user["name"],
            "inizio": time.strftime("%Y-%m-%d %H:%M"),
            "t": 0.0,
            "amin": None,
            "amax": None,
            "estr": None,
            "dir": 0,
            "esc": 0,
            "soglia": soglia,
            "prog0": dict(a.user["prog"]),
            "tastiera": bool(a.inp.tastiera),
            # Metriche biomeccaniche incrementali
            "prev_af": None,
            "prev_v": None,
            "prev_a": None,
            "v_sum": 0.0,
            "v_cnt": 0,
            "v_max": 0.0,
            "jerk_sum": 0.0,
            "jerk_cnt": 0,
            "percorso": 0.0,
            # Campioni per calcolo affaticamento (blocchi da 1 s)
            "blk_t": 0.0,
            "blk_path": 0.0,
            "blk_speeds": [],
            # Forza (se disponibile su app.inp o scena)
            "f_max": None,
            "f_sum": 0.0,
            "f_cnt": 0,
        }

    def _leggi_forza_corrente(self, scena):
        """Prova a leggere un valore di forza istantaneo dal sensore o dalla scena, se presente."""
        for obj in (scena, getattr(self.app, "inp", None)):
            if obj is None:
                continue
            for attr in ("forza", "forza_corrente", "force", "kg", "carico_forza"):
                val = getattr(obj, attr, None)
                if isinstance(val, (int, float)) and math.isfinite(val) and val >= 0:
                    return float(val)
        return None

    def aggiorna(self, dt, af):
        s = self.s
        if s is None or not s["scena"].in_gioco():
            return
        af = af if af is not None else 0.0
        dt = max(1e-4, float(dt))
        s["t"] += dt
        s["amin"] = af if s["amin"] is None else min(s["amin"], af)
        s["amax"] = af if s["amax"] is None else max(s["amax"], af)
        s["tastiera"] = s["tastiera"] or bool(self.app.inp.tastiera)

        # Calcolo velocita', accelerazione e jerk (fluidita')
        if s["prev_af"] is not None:
            daf = af - s["prev_af"]
            s["percorso"] += abs(daf)
            v = daf / dt
            av = abs(v)
            if av >= 1.5:  # esclude micro-rumore da fermo
                s["v_sum"] += av
                s["v_cnt"] += 1
                if av > s["v_max"]:
                    s["v_max"] = av
            if s["prev_v"] is not None:
                acc = (v - s["prev_v"]) / dt
                if s["prev_a"] is not None:
                    jerk = abs((acc - s["prev_a"]) / dt)
                    s["jerk_sum"] += min(jerk, 50000.0)
                    s["jerk_cnt"] += 1
                s["prev_a"] = acc
            s["prev_v"] = v

            # Blocco da 1 secondo per indice di affaticamento
            s["blk_t"] += dt
            s["blk_path"] += abs(daf)
            if s["blk_t"] >= 1.0:
                s["blk_speeds"].append(s["blk_path"] / s["blk_t"])
                s["blk_t"], s["blk_path"] = 0.0, 0.0
        s["prev_af"] = af

        # Eventuale campionamento forza in tempo reale
        f_now = self._leggi_forza_corrente(s["scena"])
        if f_now is not None:
            s["f_max"] = f_now if s["f_max"] is None else max(s["f_max"], f_now)
            if f_now > 0:
                s["f_sum"] += f_now
                s["f_cnt"] += 1

        # Conteggio ripetizioni (andata e ritorno)
        if s["estr"] is None:
            s["estr"] = af
        d, e, th = s["dir"], s["estr"], s["soglia"]
        if d == 0:
            if abs(af - e) >= th:
                s["dir"], s["estr"], s["esc"] = (1 if af > e else -1), af, s["esc"] + 1
        elif (af - e) * d > 0:
            s["estr"] = af
        elif abs(af - e) >= th:
            s["dir"], s["estr"], s["esc"] = -d, af, s["esc"] + 1

    def chiudi(self):
        s, self.s = self.s, None
        if s is None or s["amin"] is None or s["t"] < SESS_MIN_S:
            return
        a, g = self.app, s["gioco"]
        rom = max(0.0, s["amax"] - s["amin"])
        rec = {
            "data": s["inizio"],
            "gioco": g,
            "categoria": CATEG[g][0],
            "durata_s": round(s["t"], 1),
            "ripetizioni": s["esc"] // 2,
            "angolo_min": round(s["amin"], 1),
            "angolo_max": round(s["amax"], 1),
            "rom_gradi": round(rom, 1),
            "sorgente": "tastiera" if s["tastiera"] else "sensore",
        }

        # ROM calibrato e % di ROM target raggiunto
        if g in ("relax", "controllo") and a.cal_ok.get(g):
            c_min, c_max = a.cal[g]["amin"], a.cal[g]["amax"]
            rec["range_calibrato"] = [c_min, c_max]
            rom_cal = max(1.0, c_max - c_min)
            rec["rom_target_pct"] = round(clamp(rom / rom_cal * 100.0, 0.0, 150.0), 1)

        # Velocita' media e di picco
        if s["v_cnt"] > 0:
            v_med = s["v_sum"] / s["v_cnt"]
            v_max = max(v_med, s["v_max"])
            rec["velocita_media_gradi_s"] = round(v_med, 1)
            rec["velocita_picco_gradi_s"] = round(v_max, 1)

            # Indice di fluidita' (0..100%): combina velocity ratio (v_med/v_max) e penalita' jerk
            vel_ratio = clamp(v_med / max(1.0, v_max), 0.0, 1.0)
            score_vel = clamp(vel_ratio / 0.55, 0.0, 1.0)
            if s["jerk_cnt"] > 0:
                j_med = s["jerk_sum"] / s["jerk_cnt"]
                score_jerk = 1.0 / (1.0 + j_med / 2500.0)
            else:
                score_jerk = 1.0
            rec["fluidita_pct"] = round(clamp((0.55 * score_vel + 0.45 * score_jerk) * 100.0, 0.0, 100.0), 1)

        # Indice di affaticamento: calo % velocita' nella seconda meta' rispetto alla prima
        blks = s["blk_speeds"]
        if len(blks) >= 6:
            mid = len(blks) // 2
            m1 = sum(blks[:mid]) / mid
            m2 = sum(blks[mid:]) / (len(blks) - mid)
            if m1 > 1.0:
                calo = clamp((m1 - m2) / m1 * 100.0, -50.0, 100.0)
                rec["affaticamento_pct"] = round(max(0.0, calo), 1)

        # Simmetria rispetto alla verticale (0 gradi)
        pos = max(0.0, s["amax"])
        neg = max(0.0, -s["amin"])
        if max(pos, neg) >= 2.0:
            rec["simmetria_pct"] = round(min(pos, neg) / max(pos, neg) * 100.0, 1)

        # Forza campionata in tempo reale (se presente)
        if s["f_max"] is not None:
            rec["forza_max"] = round(s["f_max"], 2)
            if s["f_cnt"] > 0:
                rec["forza_media"] = round(s["f_sum"] / s["f_cnt"], 2)

        u = a.user
        if u is not None and u["name"] == s["utente"]:
            delta = {k: u["prog"].get(k, 0) - s["prog0"].get(k, 0) for k in u["prog"]}
            rec["progressi"] = {k: v for k, v in delta.items() if v}

        ult = a.ultimo if isinstance(a.ultimo, dict) and a.ultimo.get("gioco") == g else {}
        rec.update({k: ult[k] for k in EXTRA if k in ult})
        aggiungi_sessione(s["utente"], rec)
