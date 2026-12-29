"""Funzioni matematiche di base."""
import math
from gioco.nucleo.config import PITCH_MAX, ZONA_MORTA


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def smooth(x):
    x = clamp(x, 0.0, 1.0)
    return x * x * (3 - 2 * x)


def velocita(p, vmax):
    a = abs(p)
    if a < ZONA_MORTA:
        return 0.0
    return math.copysign((min((a - ZONA_MORTA) / (PITCH_MAX - ZONA_MORTA), 1.0) ** 1.5) * vmax, p)
