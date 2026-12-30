#!/usr/bin/env python3
"""Emula a rede do trabalho no Mininet e roda os ensaios.

  SW1 ------- enlace A -------> SW2 ------- enlace B -------> SW3
  emissor                       rx1, rx2                      rx3, rx4
  servidor, gateway             est2 (estacoes)               est3 (estacoes)

  sudo python3 laboratorio_simples.py --fala fala.wav --repeticoes 15

Os arquivos de cada ensaio vao para resultados/. Depois rode analisar.py.
"""

import argparse
import json
import os
import shutil
import sys
import time
from mininet.clean import cleanup
from mininet.net import Mininet
from mininet.nodelib import LinuxBridge
from scipy.io import wavfile

# ---------- Configuracao ----------

DOWNLOADS = [0, 1, 2, 5, 10]         # downloads simultaneos em cada cenario
WEBEX = "2M"                         # 2% de 100 Mbit/s, por switch
STREAMING = "2M"                     # idem
FILA = 100                           # pacotes na fila de cada porta

# Quem fica ligado em cada switch

LIGACOES = {
    "s1": ["emissor", "servidor", "gateway"],
    "s2": ["rx1", "rx2", "est2"],
    "s3": ["rx3", "rx4", "est3"],
}

# Programas usados nos ensaios, na mesma pasta deste arquivo

PASTA = os.path.dirname(os.path.abspath(__file__))
EMISSOR = PASTA + "/emissor.py"
RECEPTOR = PASTA + "/receptor.py"
PYTHON = sys.executable              # o mesmo Python pra este programa

# ---------- Opcoes da linha de comando ----------


# ---------- Montagem da rede ----------


# ---------- Verificacao da rede ----------


# ---------- Partes de um ensaio ----------


# ---------- Um ensaio completo ----------


# ---------- Execucao ----------


