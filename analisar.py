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

def ler_receptor(arquivo_csv):
    """Perda (%) e atrasados, da ultima linha do receptor. None se ficou incompleto."""
    with open(arquivo_csv) as arquivo:
        linhas = list(csv.DictReader(arquivo))
    ultima = linhas[-1]                     # [-1] e a ultima linha
    recebidos = int(ultima["recebidos"])
    perdidos = int(ultima["perdidos"])
    total = recebidos + perdidos

    if total < 0.98 * esperados:            # nao ouviu a fala inteira
        return None
    return {"perda": 100 * perdidos / total, "atrasados": int(ultima["atrasados"])}


def ler_enlaces(arquivo_csv):
    """Ocupacao dos enlaces A e B, em Mbit/s."""
    with open(arquivo_csv) as arquivo:
        colunas = arquivo.read().split(",")
    return float(colunas[0]), float(colunas[1])


def ler_captura(arquivo_pcap):
    """Le o .pcap. Devolve a chegada e o carimbo RTP de cada pacote (ms) e o total de bytes."""
    with open(arquivo_pcap, "rb") as arquivo:
        dados = arquivo.read()

    chegadas = []
    carimbos = []
    total_bytes = 0
    posicao = 24                            # pula o cabecalho do arquivo

    # Cada pacote tem 16 bytes de cabecalho do pcap e, depois, o seu conteudo
    while posicao + 16 <= len(dados):
        # "<IIII": quatro inteiros de 32 bits, na ordem little-endian
        segundos, micros, capturado, tamanho = struct.unpack(
            "<IIII", dados[posicao:posicao + 16])
        chegadas.append(segundos * 1000 + micros / 1000)
        total_bytes = total_bytes + tamanho

        # O RTP vem depois dos cabecalhos Ethernet (14), IP (20) e UDP (8).
        # O carimbo de tempo ocupa os bytes 4 a 7 dele, em ordem de rede ("!").
        rtp = posicao + 16 + 14 + 20 + 8
        carimbo = struct.unpack("!I", dados[rtp + 4:rtp + 8])[0]
        carimbos.append(carimbo / 48)       # relogio de 48 kHz: 48 por ms

        posicao = posicao + 16 + capturado
    return chegadas, carimbos, total_bytes



# ---------- Medidas ----------

def jitter_e_banda(arquivo_pcap):
    """Jitter medio (ms, RFC 3550) e banda da voz (kbit/s)."""
    chegadas, carimbos, total_bytes = ler_captura(arquivo_pcap)

    jitter = 0.0
    valores = []
    for i in range(1, len(chegadas)):
        intervalo_chegada = chegadas[i] - chegadas[i - 1]
        intervalo_envio = carimbos[i] - carimbos[i - 1]
        diferenca = abs(intervalo_chegada - intervalo_envio)
        jitter = jitter + (diferenca - jitter) / 16         # media movel da RFC 3550
        valores.append(jitter)

    duracao = chegadas[-1] - chegadas[0]                    # em ms
    banda = total_bytes * 8 / duracao                       # bits por ms = kbit/s
    return np.mean(valores), banda


def ler_wav(arquivo_wav):
    """Le um WAV e devolve o som em um canal, a 16 kHz."""
    taxa, som = wavfile.read(arquivo_wav)
    som = som.astype(float)
    if som.ndim > 1:                        # estereo: usa a media dos canais
        som = som.mean(axis=1)
    return resample_poly(som, TAXA, taxa)


def inteligibilidade(arquivo_wav):
    """STOI (0 a 1), apos alinhar a gravacao com a fala original."""
    gravacao = ler_wav(arquivo_wav)

    # A correlacao e maxima no deslocamento em que os dois sons mais se parecem
    semelhanca = correlate(gravacao, referencia, method="fft")
    atraso = int(np.argmax(semelhanca)) - (len(referencia) - 1)

    if atraso >= 0:
        gravacao = gravacao[atraso:]                        # corta o que veio antes da fala
    else:
        gravacao = np.pad(gravacao, (-atraso, 0))           # completa o inicio com silencio

    # Deixa a gravacao com o mesmo tamanho da fala original
    falta = len(referencia) - len(gravacao)
    if falta > 0:
        gravacao = np.pad(gravacao, (0, falta))             # completa o fim com silencio
    gravacao = gravacao[:len(referencia)]

    return stoi(referencia, gravacao, TAXA)


# ---------- Estatistica ----------
def media_e_ic(valores):
    """Media e intervalo de confianca de 95% (t de Student)."""
    quantidade = len(valores)
    if quantidade > 1:
        ic = stats.sem(valores) * stats.t.ppf(0.975, quantidade - 1)
    else:
        ic = 0                              # com um valor so, nao ha intervalo
    return np.mean(valores), ic


def coletar(cenario, medida):
    """Junta os valores de uma medida em todas as repeticoes de um cenario."""
    valores = []
    for ensaio in ensaios:
        if ensaio["downloads"] == cenario:
            valores.append(ensaio[medida])
    return valores


def celula(cenario, medida, casas):
    """Texto da tabela, por exemplo: 1,25 ± 0,10"""
    media, ic = media_e_ic(coletar(cenario, medida))
    formato = "." + str(casas) + "f"        # por exemplo: ".2f"
    texto = format(media, formato) + " ± " + format(ic, formato)
    return texto.replace(".", ",")



# ---------- Analis ----------

def analisar_ensaio(base):
    """Devolve as medidas do ensaio, ou None se rx1 ficou incompleto."""
    nome = os.path.basename(base)           # por exemplo: 5d_r1
    perdas = []
    atrasados = 0

    for receptor in ["rx1_com", "rx1_sem", "rx2_com", "rx2_sem",
                     "rx3_com", "rx3_sem", "rx4_com", "rx4_sem"]:
        leitura = ler_receptor(base + "_" + receptor + ".csv")
        if receptor == "rx1_com":
            rx1_com = leitura
        if receptor == "rx1_sem":
            rx1_sem = leitura

        if leitura is None:
            incompletos.append(nome + "_" + receptor)
        else:
            perdas.append(leitura["perda"])
            atrasados = atrasados + leitura["atrasados"]

    # As medidas vem de rx1: sem ele, o ensaio nao conta
    if rx1_com is None or rx1_sem is None:
        return None

    enlace_a, enlace_b = ler_enlaces(base + "_enlaces.csv")
    jitter, banda = jitter_e_banda(base + "_rx1.pcap")
    downloads, repeticao = nome.split("d_r")            # "5d_r1" vira "5" e "1"

    return {
        "downloads": int(downloads),
        "repeticao": int(repeticao),
        "a": enlace_a,
        "b": enlace_b,
        "perda": rx1_com["perda"],
        "diferenca": max(perdas) - min(perdas),
        "atrasados": atrasados,
        "jitter": jitter,
        "banda": banda,
        "com": inteligibilidade(base + "_rx1_com.wav"),
        "sem": inteligibilidade(base + "_rx1_sem.wav"),
    }


# ---------- Tabelas ----------


# ---------- Graficos ----------


# ---------- Execucao ----------

