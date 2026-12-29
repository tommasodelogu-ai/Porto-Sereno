#!/usr/bin/env python3
"""Porto Sereno - avvio.  Uso: python3 main.py [--tastiera] [--pi [IP]] [--senza-intro] [--schermo-intero]"""
import sys
from gioco.app import App

if __name__ == "__main__":
    App("--tastiera" in sys.argv).run()
