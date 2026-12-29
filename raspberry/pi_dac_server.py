#!/usr/bin/env python3
"""RASPBERRY - server della camera pneumatica (GP8600 -> regolatore SMC ITV, 4-20 mA).

Riceve dal gioco (main.py) via UDP il valore raw del DAC e lo scrive sul GP8600 in I2C. Il gioco non tocca mai l'I2C.
Protocollo: un datagramma UDP = un intero ASCII 13107..65535 (13107 = 4 mA = 0 %, 65535 = 20 mA = 100 %).
Il server risponde "ok" a ogni pacchetto (cosi' il gioco sa che e' vivo).

I PIN I2C SI SCELGONO QUI, da riga di comando (numerazione BCM = numero GPIO, NON il numero del piedino fisico):
    python3 pi_dac_server.py                          # SDA=GPIO17, SCL=GPIO27, indirizzo 0x58 (default)
    python3 pi_dac_server.py --sda 5 --scl 6          # altri pin
    python3 pi_dac_server.py --addr 0x59              # altro indirizzo I2C
    python3 pi_dac_server.py --test                   # prova senza gioco: 4.00 / 4.16 / 4.28 / 4.56 / 4.80 mA, poi 4.00
Servono, nella stessa cartella: DFRobot_GP8XXX.py (libreria ufficiale DFRobot, python/raspberryPi) e RPi.GPIO
(su Raspberry Pi 5: rpi-lgpio al posto di RPi.GPIO). La libreria fa I2C "software" sui pin scelti: qualsiasi GPIO libero va bene,
ma SDA e SCL devono avere pull-up (sul modulo o esterne: verificalo) e GND in comune con il modulo.

Sicurezza: tetto --raw-max, watchdog (nessun pacchetto per 0.5 s -> 4 mA), uscita a 4 mA anche con Ctrl+C / kill.
Per default ascolta solo su 127.0.0.1 (gioco e server sullo stesso Raspberry); per un PC remoto: --ascolta 0.0.0.0
(attenzione: chiunque sulla rete potrebbe comandare la camera).
"""
import argparse
import signal
import socket
import sys
import time

DAC_0, DAC_100 = 13107, 65535     # 4 mA, 20 mA
WATCHDOG = 0.5                    # s senza pacchetti -> sgonfia


def raw_da_pct(pct):
    return int(round(DAC_0 + pct / 100 * (DAC_100 - DAC_0)))


def main():
    ap = argparse.ArgumentParser(description="Server UDP per la camera pneumatica (GP8600)")
    ap.add_argument("--sda", type=int, default=17, help="GPIO (BCM) usato come SDA (default 17)")
    ap.add_argument("--scl", type=int, default=27, help="GPIO (BCM) usato come SCL (default 27)")
    ap.add_argument("--addr", type=lambda x: int(x, 0), default=0x58, help="indirizzo I2C del GP8600 (default 0x58)")
    ap.add_argument("--port", type=int, default=5005, help="porta UDP (default 5005, la stessa del gioco)")
    ap.add_argument("--ascolta", default="127.0.0.1", help="indirizzo su cui ascoltare (default 127.0.0.1)")
    ap.add_argument("--raw-max", type=int, default=16000, help="tetto del raw (default 16000 = ~4,88 mA; il 5 %% del gioco e' 15728)")
    ap.add_argument("--test", action="store_true", help="prova i livelli senza gioco e poi esce")
    a = ap.parse_args()

    for nome, pin in (("--sda", a.sda), ("--scl", a.scl)):
        if not 0 <= pin <= 27:
            sys.exit(f"{nome} {pin}: i GPIO del connettore vanno da 0 a 27 (numerazione BCM)")
    if a.sda == a.scl:
        sys.exit("SDA e SCL devono essere due pin diversi")
    if not DAC_0 <= a.raw_max <= DAC_100:
        sys.exit(f"--raw-max deve stare tra {DAC_0} e {DAC_100}")

    try:
        from DFRobot_GP8XXX import DFRobot_GP8600_I2C
    except ImportError as e:
        sys.exit(f"Impossibile importare la libreria DFRobot ({e}). Copia DFRobot_GP8XXX.py in questa cartella e controlla RPi.GPIO.")

    dac = DFRobot_GP8600_I2C(i2c_sda=a.sda, i2c_scl=a.scl, i2c_addr=a.addr)
    r = dac.begin()
    if r != 0:
        sys.exit(f"GP8600 non risponde (codice {r}) con SDA=GPIO{a.sda}, SCL=GPIO{a.scl}, indirizzo 0x{a.addr:02X}: "
                 "controlla cavi, alimentazione, GND, pull-up e DIP switch")
    dac.set_dac_outrange(DFRobot_GP8600_I2C.OUTPUT_RANGE_20MA)
    dac.set_dac_out_data(DAC_0)
    print(f"GP8600 ok: SDA=GPIO{a.sda}, SCL=GPIO{a.scl}, indirizzo 0x{a.addr:02X}, uscita 4-20 mA, partenza a 4.00 mA")

    def scrivi(raw):
        dac.set_dac_out_data(raw)
        print(f"raw={raw}  ~{4 + 16 * (raw - DAC_0) / (DAC_100 - DAC_0):.2f} mA", flush=True)

    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))        # kill / systemd stop: passa dal finally e sgonfia
    try:
        if a.test:
            for pct in (0, 1.0, 1.75, 3.5, 5.0, 0):
                print(f"livello {pct} %: misura ora ai morsetti (3 s)")
                scrivi(min(raw_da_pct(pct), a.raw_max))
                time.sleep(3)
            return

        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind((a.ascolta, a.port))
        except OSError as e:
            sys.exit(f"Impossibile ascoltare su {a.ascolta}:{a.port} ({e}). Un altro server e' gia' avviato?")
        sock.settimeout(0.1)
        print(f"In ascolto su UDP {a.ascolta}:{a.port}. Ctrl+C per uscire.")
        scritto, t_rx, target = DAC_0, time.monotonic(), DAC_0
        while True:
            try:
                dati, mittente = sock.recvfrom(32)
                target = max(DAC_0, min(a.raw_max, int(dati)))
                t_rx = time.monotonic()
                sock.sendto(b"ok", mittente)
            except (socket.timeout, ValueError):
                pass
            except OSError:
                pass
            if time.monotonic() - t_rx > WATCHDOG:
                target = DAC_0
            if target != scritto:                # scrive sul bus solo se il valore cambia
                scrivi(target)
                scritto = target
    except KeyboardInterrupt:
        pass
    finally:
        dac.set_dac_out_data(DAC_0)              # in ogni caso: 4 mA
        print("Uscita riportata a 4.00 mA.")


if __name__ == "__main__":
    main()
