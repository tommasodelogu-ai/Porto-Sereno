"""Caricamento delle immagini e dei suoni dalla cartella assets/, con cache.

Se un file manca il gioco NON si blocca: chi chiama riceve None (o un segnaposto) e ripiega sul disegno da codice.
"""
import json
import os
import pygame
from gioco.nucleo.config import ASSETS_DIR

_img, _json = {}, {}


def percorso(*parti):
    return os.path.join(ASSETS_DIR, *parti)


def esiste(*parti):
    return os.path.exists(percorso(*parti))


def immagine(*parti, alpha=False, scala=None):
    """Surface convertita per il blit veloce (convert / convert_alpha), in cache. None se il file non c'e'."""
    chiave = (parti, alpha, scala)
    if chiave not in _img:
        f = percorso(*parti)
        sf = None
        if os.path.exists(f):
            try:
                sf = pygame.image.load(f)
                if scala and sf.get_size() != tuple(scala):
                    sf = pygame.transform.smoothscale(sf.convert_alpha() if alpha else sf.convert(), scala)
                sf = sf.convert_alpha() if alpha else sf.convert()
            except Exception as ex:                     # file rovinato o finestra non ancora aperta: niente cache,
                print("Immagine non caricata:", f, ex)  # cosi' al prossimo tentativo si riprova
                return None
        _img[chiave] = sf
    return _img[chiave]


def dati_json(*parti):
    if parti not in _json:
        try:
            with open(percorso(*parti), encoding="utf-8") as f:
                _json[parti] = json.load(f)
        except Exception:
            _json[parti] = None
    return _json[parti]
