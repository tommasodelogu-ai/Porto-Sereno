"""Classe base delle scene e helper comuni."""
import pygame
from gioco.nucleo.config import CREAM, ERR, INK, W, WHITE
from gioco.nucleo.ui import font, panel, text, txt


# ====================== SCENE ======================
class Scena:
    def __init__(self, app):
        self.app, self.prossima = app, None

    def eventi(self, e): pass
    def aggiorna(self, dt): pass
    def disegna(self, s): pass

    def in_gioco(self):
        """True solo mentre il paziente esegue davvero l'esercizio (non nei menu / conto alla rovescia): conta per il registro del medico."""
        return False

    def tasto_click(self, e):
        """True = questo tasto (frecce/invio/spazio) fa anche il suono 'click', come il mouse. Le scene di gioco lo restringono."""
        return True


def fondo(app, s):
    """Sfondo dei menu: l'isola v8 del porto (se gli asset ci sono), altrimenti il porto disegnato da codice."""
    from gioco.grafica import mappa_base as mappa, isola
    if isola.disponibile():
        try:
            mappa.sfondo_menu(app, s)
            return
        except Exception as ex:                          # isola guasta: da qui in poi si usa il porto disegnato
            print("Sfondo dei menu senza isola:", ex)
            isola._disp = False
    app.porto.disegna(s)
    app.finitura(s)


_ETICHETTE = {}


def etichetta(s, msg, centro, size=18):
    """Scritta di servizio su una pillola scura con testo bianco: si legge su qualsiasi sfondo (cielo, banchina, mare).
    Ogni testo si prepara una volta sola (leggero sul Raspberry)."""
    k = (msg, size)
    if k not in _ETICHETTE:
        f = font(size, True)
        w, h = f.size(msg)[0] + 28, f.get_height() + 8
        img = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(img, (*INK, 200), img.get_rect(), border_radius=h // 2)
        text(img, msg, f, WHITE, (w // 2, h // 2))
        if len(_ETICHETTE) > 40:
            _ETICHETTE.clear()
        _ETICHETTE[k] = img
    img = _ETICHETTE[k]
    r = img.get_rect(center=centro)
    s.blit(img, r)
    return r


def stato_sensore(s, a, y, col=CREAM, sempre=True):
    st = a.inp.stato_txt
    if st and (sempre or not a.inp.pronto):
        etichetta(s, st, (W // 2, y))


def avviso_sensore(s, a, y=150):
    """Durante un esercizio, se il sensore non risponde lo si dice chiaramente (riquadro grande, fermo, niente lampeggi):
    altrimenti il paziente muove il polso e il gioco resta fermo senza spiegazioni. In modalita' tastiera non compare."""
    if a.inp.pronto:
        return
    titolo = (a.inp.stato_txt or "Sensore non collegato").split(":")[0].strip()   # "Sensore disconnesso", ...
    sotto = "Il polso non viene letto: controlla il sensore, oppure premi ESC"
    w = max(font(26, True).size(titolo)[0], font(19).size(sotto)[0]) + 60
    r = pygame.Rect(0, 0, w, 84)
    r.midtop = (W // 2, y)
    panel(s, r, (255, 240, 214), 245, 18, ERR)
    txt(s, titolo, 26, ERR, (r.centerx, r.y + 28))
    txt(s, sotto, 19, INK, (r.centerx, r.y + 60), bold=False)


def icona_medico(s, x, y, k=1.0):
    """Medico: camice bianco con croce e specchietto frontale. (x, y) = centro della testa-spalle, k = scala."""
    def r(v):
        return max(1, int(v * k))
    rad = r(44)
    body = pygame.Rect(x - r(46), y + r(6), r(92), r(62))
    pygame.draw.rect(s, WHITE, body, border_top_left_radius=rad, border_top_right_radius=rad)
    pygame.draw.rect(s, INK, body, max(2, r(5)), border_top_left_radius=rad, border_top_right_radius=rad)
    pygame.draw.circle(s, (244, 200, 165), (x, y - r(30)), r(28))
    pygame.draw.circle(s, INK, (x, y - r(30)), r(28), max(2, r(5)))
    pygame.draw.rect(s, (214, 222, 230), (x - r(28), y - r(50), r(56), r(9)))          # fascia
    pygame.draw.circle(s, (236, 240, 244), (x, y - r(46)), r(9))                        # specchietto
    pygame.draw.circle(s, INK, (x, y - r(46)), r(9), max(1, r(3)))
    cx, cy, c = x, y + r(40), (74, 142, 146)                                            # croce sul camice
    pygame.draw.rect(s, c, (cx - r(5), cy - r(14), r(10), r(28)))
    pygame.draw.rect(s, c, (cx - r(14), cy - r(5), r(28), r(10)))
