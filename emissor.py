#!/usr/bin/env python3
"""Microfone IP:

  python3 emissor.py                     abre a janela com o botao Push-to-Talk
  python3 emissor.py --arquivo audio_teste.wav  transmite um WAV, sem janela (ensaios)
  python3 emissor.py --ips 192.168.0.11 192.168.0.12   envia so para esses IPs
"""

import argparse
import gi
gi.require_version("Gst", "1.0")
from gi.repository import Gst

# ---------- Opcoes da linha de comando ----------

p = argparse.ArgumentParser()
p.add_argument("--grupo", default="239.10.10.10")
p.add_argument("--ips", nargs="+", help="envia a estes IPs (unicast) em vez do grupo")
p.add_argument("--porta", type=int, default=5004)
p.add_argument("--arquivo", help="WAV a transmitir no lugar do microfone")
a = p.parse_args()

# ---------- Destinos ----------
# O GStreamer espera um texto assim: "ip:porta,ip:porta,ip:porta"

if args.ips:
    destinos = ""
    for ip in args.ips:
        destinos = destinos + ip + ":" + args.porta + ","
    destinos = destinos.rstrip(",")         # tira a virgula que sobra no fim
else:
    destinos = args.grupo + ":" + args.porta



