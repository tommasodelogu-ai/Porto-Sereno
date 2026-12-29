#!/usr/bin/env python3
"""Avvia direttamente il DAC GP8600 ed esegue la scala 0.0% -> 5.0% a passi di 0.5%."""
import argparse
import signal
import sys
import time

DAC_0, DAC_100 = 13107, 65535     # 4 mA (0%), 20 mA (100%)


def raw_da_pct(pct: float) -> int:
    return int(round(DAC_0 + pct / 100.0 * (DAC_100 - DAC_0)))


def main():
    ap = argparse.ArgumentParser(description="Test diretto GP8600: scalini 0% -> 5% (passo 0.5%)")
    ap.add_argument("--sda", type=int, default=17, help="GPIO (BCM) SDA (default 17)")
    ap.add_argument("--scl", type=int, default=27, help="GPIO (BCM) SCL (default 27)")
    ap.add_argument("--addr", type=lambda x: int(x, 0), default=0x58, help="indirizzo I2C (default 0x58)")
    ap.add_argument("--raw-max", type=int, default=16000, help="tetto di sicurezza raw (default 16000)")
    ap.add_argument("--pausa", type=float, default=3.0, help="secondi per ogni scalino (default 3.0)")
    ap.add_argument("--manuale", action="store_true", help="avanza premendo INVIO a ogni scalino")
    a = ap.parse_args()

    try:
        from DFRobot_GP8XXX import DFRobot_GP8600_I2C
    except ImportError as e:
        sys.exit(f"Libreria DFRobot_GP8XXX.py non trovata ({e}). Metti questo script nella stessa cartella.")

    # Avvio e inizializzazione del DAC (come in pi_dac_server.py)
    dac = DFRobot_GP8600_I2C(i2c_sda=a.sda, i2c_scl=a.scl, i2c_addr=a.addr)
    r = dac.begin()
    if r != 0:
        sys.exit(f"GP8600 non risponde (codice {r}) su SDA=GPIO{a.sda}, SCL=GPIO{a.scl}, addr=0x{a.addr:02X}")

    dac.set_dac_outrange(DFRobot_GP8600_I2C.OUTPUT_RANGE_20MA)
    dac.set_dac_out_data(DAC_0)
    print(f"GP8600 avviato (SDA=GPIO{a.sda}, SCL=GPIO{a.scl}, 0x{a.addr:02X}) -> 4.00 mA")

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    scalini = [i * 0.5 for i in range(11)]  # 0.0, 0.5, 1.0, ..., 5.0

    try:
        for pct in scalini:
            raw = max(DAC_0, min(a.raw_max, raw_da_pct(pct)))
            ma = 4.0 + 16.0 * (raw - DAC_0) / (DAC_100 - DAC_0)
            dac.set_dac_out_data(raw)
            print(f"Scalino {pct:4.1f}%  |  raw={raw}  |  ~{ma:.2f} mA", flush=True)

            if a.manuale:
                input("  Premi INVIO per passare allo scalino successivo...")
            else:
                time.sleep(a.pausa)
        print("Test completato.")
    except KeyboardInterrupt:
        print("\nInterrotto dall'utente.")
    finally:
        dac.set_dac_out_data(DAC_0)
        print("Uscita riportata a 4.00 mA (0.0%).")


if __name__ == "__main__":
    main()