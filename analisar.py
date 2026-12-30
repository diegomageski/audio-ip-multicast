#!/usr/bin/env python3
"""Le a pasta resultados/ e gera, em analise/, a tabela e os graficos do trabalho.

  python3 analisar_simples.py --fala fala.wav ou audio-teste.wav

Valores: media e intervalo de confianca de 95% das repeticoes, medidos em rx1.
"""
import argparse
import csv
import glob
import os
import struct
import matplotlib
matplotlib.use("Agg")                       # desenha direto em arquivo, sem janela
import matplotlib.pyplot as plt
import numpy as np
from pystoi import stoi
from scipy import stats
from scipy.io import wavfile
from scipy.signal import correlate, resample_poly

# ---------- Configuracao ----------

TAXA = 16000                                # amostras por segundo usadas no STOI
AZUL = "#2a78d6"
LARANJA = "#eb6834"
CINZA = "#e1e0d9"

# ---------- Opcoes da linha de comando ----------

opcoes = argparse.ArgumentParser()
opcoes.add_argument("--fala", default="fala.wav")
args = opcoes.parse_args()

# ---------- Leitura dos arquivos de um ensaio ----------



# ---------- Medidas ----------


# ---------- Estatistica ----------


# ---------- Analis ----------



# ---------- Tabelas ----------


# ---------- Graficos ----------


# ---------- Execucao ----------

