"""Effetti e ambiente sonoro generati da codice."""
import array
import math
import os
import pygame
import random
import threading
import time
from gioco.nucleo.config import ASSETS_DIR, VOLUME_SUONI
from gioco.nucleo.utils import clamp


# ====================== SUONI ======================
class Suoni:
    """Effetti e ambiente sonoro GENERATI DA CODICE (nessun file necessario).
    Se nella cartella suoni/ accanto all'hub c'e' <nome>.wav o <nome>.ogg, viene usato quel file al posto del suono generato.
    Nomi: click ok ding aggancio impatto stelle vittoria conto via trovata persa sbrinato corno | loop: mare pioggia motore"""
    CARTELLA = os.path.join(ASSETS_DIR, "audio")
    NOMI = ["click", "ok", "ding", "aggancio", "impatto", "stelle", "vittoria", "conto", "via", "trovata", "persa",
            "sbrinato", "corno", "mare", "pioggia", "motore"]

    def __init__(self):
        self.ok, self.muto, self.cache, self.loops, self.ultimo = False, False, {}, {}, {}
        self.lock = threading.Lock()
        try:
            fr, fmt, ch = pygame.mixer.get_init()
            if fmt != -16:
                raise RuntimeError("formato audio non supportato")
            self.fr, self.ch, self.ok = fr, ch, True
            # threading.Thread(target=lambda: [self._suono(n) for n in self.NOMI], daemon=True).start()   # precarica
        except Exception as ex:
            print("Audio non disponibile, vado senza suoni:", ex)

    # ---- sintesi ----
    def _snd(self, x):
        a = array.array("h")
        for v in x:
            v = int(clamp(v, -1.0, 1.0) * 30000)
            a.append(v)
            if self.ch == 2:
                a.append(v)
        return pygame.mixer.Sound(buffer=a.tobytes())

    def _tono(self, f, dur, vol=.5, dec=4.0, att=.005, glide=0.0, sq=0.0):
        n, ph, out = int(self.fr * dur), 0.0, []
        na = max(1, int(att * self.fr))
        for i in range(n):
            t = i / n
            ph += 2 * math.pi * f * (1 + glide * t) / self.fr
            x = math.sin(ph)
            if sq:
                x = (1 - sq) * x + sq * (.6 if x >= 0 else -.6)
            out.append(x * vol * min(1.0, i / na) * math.exp(-dec * t))
        return out

    def _rumore(self, dur, lp=.1, vol=.5, dec=0.0):
        n, y, out = int(self.fr * dur), 0.0, []
        for i in range(n):
            y += lp * (random.uniform(-1, 1) - y)
            out.append(y * vol * math.exp(-dec * i / n))
        return out

    def _seq(self, ev):
        n = max(int(t * self.fr) + len(x) for t, x in ev)
        out = [0.0] * n
        for t, x in ev:
            o = int(t * self.fr)
            for i, v in enumerate(x):
                out[o + i] += v
        return out

    def _loopfix(self, x, k=2000):
        n = len(x)
        k = min(k, n // 4)
        y = x[:n - k]
        for i in range(k):
            w = i / k
            y[i] = x[i] * w + x[n - k + i] * (1 - w)
        return y

    def _costruisci(self, nome):
        t = self._tono
        if nome == "click":
            return t(1400, .03, .3, dec=5)
        if nome == "ok":
            return self._seq([(0, t(660, .12, .4)), (.1, t(880, .22, .4))])
        if nome == "ding":
            return self._seq([(0, t(880, .5, .4, dec=5)), (0, t(1760, .5, .12, dec=7))])
        if nome == "aggancio":
            return self._seq([(0, self._rumore(.06, .5, .5, 6)), (0, t(180, .15, .6, 6, glide=-.3)), (.03, t(1100, .12, .2, 8))])
        if nome == "impatto":
            return self._seq([(0, self._rumore(.25, .08, .9, 5)), (0, t(70, .3, .9, 4, glide=-.4))])
        if nome == "stelle":
            return self._seq([(i * .11, t(f, .35, .35, 3)) for i, f in enumerate((523, 659, 784, 1047))])
        if nome == "vittoria":
            nt = ((0, 523), (.12, 659), (.24, 784), (.36, 1047), (.6, 784), (.72, 1047), (.84, 1319))
            return self._seq([(a, t(f, .6 if a > .8 else .3, .35, 3)) for a, f in nt])
        if nome == "conto":
            return t(660, .15, .45, 3)
        if nome == "via":
            return t(990, .45, .5, 2.5)
        if nome == "trovata":
            return self._seq([(0, t(700, .08, .35)), (.07, t(1050, .14, .35))])
        if nome == "persa":
            return self._seq([(0, t(520, .12, .3, 3)), (.1, t(340, .22, .3, 3))])
        if nome == "sbrinato":
            return self._seq([(i * .15, t(f, .5, .3, 4)) for i, f in enumerate((988, 1319, 1568))])
        if nome == "corno":
            return self._seq([(0, t(f, 1.4, v, 1.5, att=.12)) for f, v in ((110, .5), (165, .35), (220, .2))])
        if nome == "mare":
            n = self.fr * 5
            r = self._rumore(5.0, .02, 3.0)
            return self._loopfix([r[i] * (.55 + .45 * math.sin(2 * math.pi * i / n)) for i in range(n)])
        if nome == "pioggia":
            return self._loopfix(self._rumore(3.0, .35, .5))
        if nome == "motore":
            n, nz = self.fr, self._rumore(1.0, .2, .08)
            return [.25 * math.sin(2 * math.pi * 60 * i / n) + .12 * math.sin(2 * math.pi * 120 * i / n) + nz[i] for i in range(n)]
        return None

    def _suono(self, nome):
        with self.lock:
            if nome not in self.cache:
                snd = None
                try:
                    for ext in (".wav", ".ogg"):
                        f = os.path.join(self.CARTELLA, nome + ext)
                        if os.path.exists(f):
                            snd = pygame.mixer.Sound(f)
                            break
                    if snd is None:
                        x = self._costruisci(nome)
                        snd = self._snd(x) if x else None
                except Exception as ex:
                    print("Suono", nome, "non disponibile:", ex)
                self.cache[nome] = snd
            return self.cache[nome]

    # ---- uso ----
    def play(self, nome, vol=1.0, gap=0.08):
        if not self.ok or self.muto:
            return
        now = time.time()
        if now - self.ultimo.get(nome, 0.0) < gap:
            return
        self.ultimo[nome] = now
        snd = self._suono(nome)
        if snd:
            snd.set_volume(clamp(vol * VOLUME_SUONI, 0.0, 1.0))
            snd.play()

    def loop(self, nome, attivo, vol=1.0):
        """Da chiamare a ogni frame: avvia/ferma un suono continuo (con dissolvenza)."""
        if not self.ok:
            return
        ch = self.loops.get(nome)
        if attivo and not self.muto:
            if ch is None or not ch.get_busy():
                snd = self._suono(nome)
                if snd:
                    snd.set_volume(clamp(vol * VOLUME_SUONI, 0.0, 1.0))
                    self.loops[nome] = snd.play(loops=-1, fade_ms=600)
        elif ch is not None:
            ch.fadeout(400)
            self.loops.pop(nome, None)

    def ferma_loop(self):
        for ch in self.loops.values():
            if ch is not None:
                ch.fadeout(300)
        self.loops.clear()

    def muta(self):
        self.muto = not self.muto
        if self.muto:
            self.ferma_loop()
        return self.muto
