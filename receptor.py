#!/usr/bin/env python3
"""Alto-falante IP: UDP multicast -> jitter buffer -> Opus -> som.

  python3 receptor.py                    toca no alto-falante
  python3 receptor.py --gravar saida.wav --duracao 60   grava (ensaios)
"""

import argparse
import time
import gi
gi.require_version("Gst", "1.0")
from gi.repository import Gst

# ---------- Opcoes da linha de comando ----------

opcoes = argparse.ArgumentParser()
opcoes.add_argument("--grupo", default="239.10.10.10", help="grupo multicast")
opcoes.add_argument("--porta", type=int, default=5004)
opcoes.add_argument("--buffer", type=int, default=60, help="jitter buffer em ms")
opcoes.add_argument("--sem-protecao", action="store_true", help="desliga PLC e FEC")
opcoes.add_argument("--gravar", help="grava em WAV em vez de tocar")
opcoes.add_argument("--duracao", type=float, help="encerra apos N segundos")
args = opcoes.parse_args()

# ---------- Protecao contra perda de pacotes (PLC e FEC) ----------

if args.sem_protecao:
    protecao = "false"
else:
    protecao = "true"

# ---------- Saida do audio ----------




# ---------- Rede e audio ----------


# ---------- Estatisticas ----------


# ---------- Execucao ----------


# ---------- Encerramento ----------



