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


# Quem fica ligado em cada switch


# Programas usados nos ensaios, na mesma pasta deste arquivo


# ---------- Opcoes da linha de comando ----------


# ---------- Montagem da rede ----------


# ---------- Verificacao da rede ----------


# ---------- Partes de um ensaio ----------


# ---------- Um ensaio completo ----------


# ---------- Execucao ----------


