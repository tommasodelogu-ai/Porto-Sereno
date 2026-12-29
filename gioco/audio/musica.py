"""Musica di sottofondo con dissolvenze morbide (assets/audio/musica/*.ogg: brani originali in loop senza stacchi).

Suona solo nei menu e nell'hub: durante gli esercizi resta spenta, cosi' non copre i segnali sonori dei giochi e non
distrae il paziente. Niente musica durante l'intro (solo il mare): parte piano al primo menu e sale in ~7 secondi.
Brani (scelti da Tommy): "Bassa marea" nella schermata iniziale e nell'accesso, "Chitarra del pescatore" nei menu del
profilo e dell'avatar, sulla mappa di giorno "Kalimba sulle onde" e "Chitarra del pescatore" a giorni alterni, di sera e
di notte "Ninna nanna del faro". Il cambio di brano e' sempre in dissolvenza (mai stacchi secchi).
Rispetta il muto (F2) dei suoni. Se i file o l'audio mancano, non fa nulla (con il vecchio musica_porto.ogg come riserva).
"""
import os
import pygame
from gioco.nucleo.config import ASSETS_DIR
from gioco.nucleo.utils import clamp, smooth

VOLUME_MUSICA = 0.30
# scena -> volume relativo della musica (0 = spenta)
SCENE = {"Welcome": 1.0, "Login": 1.0, "NuovoNome": 1.0, "Avatar": 1.0, "Saved": 1.0, "Profilo": 1.0,
         "HubIsola": 0.9, "HubMappa": 0.9, "HubClassico": 0.9, "Grado": 0.35, "Intro": 0.0}
BRANI = {"marea": "03_bassa_marea.ogg", "chitarra": "02_chitarra_del_pescatore.ogg", "kalimba": "01_kalimba_sulle_onde.ogg",
         "faro": "06_ninna_nanna_del_faro.ogg"}
MENU_CALMI = ("Welcome", "Login", "NuovoNome")
SALITA_S, DISCESA_S = 7.0, 1.2                       # entra piano (non "a cannone"), esce in fretta
CAMBIO_MS = 1800                                     # dissolvenza in uscita al cambio di brano


class Musica:
    def __init__(self, suoni):
        self.suoni, self.ok, self.vol, self.in_pausa, self.attivo = suoni, False, 0.0, True, True
        self.cartella = os.path.join(ASSETS_DIR, "audio", "musica")
        self.brano, self.prossimo, self._cambio = None, None, False
        riserva = os.path.join(ASSETS_DIR, "audio", "musica_porto.ogg")
        self.brani = {k: os.path.join(self.cartella, f) for k, f in BRANI.items() if os.path.exists(os.path.join(self.cartella, f))}
        if not self.brani and os.path.exists(riserva):
            self.brani = {k: riserva for k in BRANI}
        if not (suoni.ok and self.brani):
            return
        try:
            self._suona(self._scegli("Welcome", None), 0)
            pygame.mixer.music.pause()
            self.ok = True
        except Exception as ex:
            print("Musica non disponibile:", ex)

    def _scegli(self, nome_scena, scena):
        if nome_scena in MENU_CALMI:
            k = "marea"
        elif nome_scena.startswith("Hub"):
            porto = getattr(getattr(scena, "app", None), "porto", None)
            buio = porto.cielo[2] if porto is not None else 0.0
            giorno = porto.giorno if porto is not None else 0
            k = "faro" if buio > 0.55 else ("kalimba" if giorno % 2 == 0 else "chitarra")
        else:
            k = "chitarra"
        return k if k in self.brani else next(iter(self.brani))

    def _suona(self, k, fade_ms):
        pygame.mixer.music.load(self.brani[k])
        pygame.mixer.music.play(loops=-1, fade_ms=fade_ms)
        self.brano = k

    def aggiorna(self, dt, scena):
        if not self.ok:
            return
        nome = type(scena).__name__
        muto = self.suoni.muto or not self.attivo or not self.suoni.ok
        obiettivo = 0.0 if muto else SCENE.get(nome, 0.0)
        if muto:
            self.vol = 0.0                                             # F2: silenzio subito, senza dissolvenza
        else:
            passo = dt / (SALITA_S if obiettivo > self.vol else DISCESA_S)
            self.vol += clamp(obiettivo - self.vol, -passo, passo)
        try:
            if obiettivo > 0:                                          # brano giusto per questa scena (e ora del giorno)
                voluto = self._scegli(nome, scena)
                if voluto != self.brano and not self._cambio:
                    if self.in_pausa or self.vol < 0.02:
                        self._suona(voluto, 0)
                        if self.in_pausa:
                            pygame.mixer.music.pause()
                    else:
                        pygame.mixer.music.fadeout(CAMBIO_MS)
                        self._cambio, self.prossimo = True, voluto
                if self._cambio and not pygame.mixer.music.get_busy():
                    self._suona(self.prossimo, 2500)
                    self._cambio = False
            if self.vol > 0.001 and self.in_pausa:
                pygame.mixer.music.unpause()
                self.in_pausa = False
            elif self.vol <= 0.001 and not self.in_pausa:
                pygame.mixer.music.pause()
                self.in_pausa = True
            v = round(VOLUME_MUSICA * smooth(self.vol), 3)
            if v != getattr(self, "_v_mixer", None):                   # si parla al mixer solo se il volume cambia
                pygame.mixer.music.set_volume(v)
                self._v_mixer = v
        except Exception:
            self.ok = False
