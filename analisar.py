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

def montar_tabela():
    linhas = [["Downloads", "Enlace A (Mbit/s)", "Enlace B (Mbit/s)", "Perda (%)",
               "Jitter (ms)", "Banda da voz (kbit/s)", "STOI com proteção",
               "STOI sem proteção"]]
    for cenario in cenarios:
        linhas.append([
            cenario,
            celula(cenario, "a", 1),
            celula(cenario, "b", 1),
            celula(cenario, "perda", 1),
            celula(cenario, "jitter", 2),
            celula(cenario, "banda", 1),
            celula(cenario, "com", 3),
            celula(cenario, "sem", 3),
        ])
    return linhas


def salvar_tabelas(tabela):
    # utf-8-sig e ";" fazem a planilha abrir os acentos e as colunas corretamente
    with open("analise/tabela.csv", "w", newline="", encoding="utf-8-sig") as arquivo:
        csv.writer(arquivo, delimiter=";").writerows(tabela)

    with open("analise/ensaios.csv", "w", newline="") as arquivo:   # um ensaio por linha
        escritor = csv.DictWriter(arquivo, ensaios[0].keys())
        escritor.writeheader()
        escritor.writerows(ensaios)


def mostrar_resumo(tabela):
    for linha in tabela:
        print(*linha, sep=" | ")            # o * entrega cada item da lista separado

    repeticoes = {}
    diferencas = []
    atrasados = 0
    for cenario in cenarios:
        repeticoes[cenario] = len(coletar(cenario, "perda"))
        diferencas.append(max(coletar(cenario, "diferenca")))
        atrasados = atrasados + sum(coletar(cenario, "atrasados"))

    print("Repeticoes por cenario:", repeticoes)
    print("Maior diferenca de perda entre receptores (pontos %):", max(diferencas))
    print("Pacotes atrasados:", atrasados)



# ---------- Graficos ----------

def com_virgula(valor, posicao):
    """Numero do eixo Y com virgula."""
    return format(valor, "g").replace(".", ",")

def desenhar_linha(eixos, medida, nome, cor, marca, traco):
    """Uma linha do grafico, com a barra do intervalo de confianca em cada ponto."""
    medias = []
    intervalos = []
    for cenario in cenarios:
        media, ic = media_e_ic(coletar(cenario, medida))
        medias.append(media)
        intervalos.append(ic)
    eixos.errorbar(range(len(cenarios)), medias, yerr=intervalos, label=nome, color=cor,
                   marker=marca, markersize=7, linewidth=2, linestyle=traco, capsize=4)


def acabamento(eixos, titulo_y, teto):
    eixos.set_xticks(range(len(cenarios)), cenarios)
    eixos.set_xlabel("Downloads simultâneos")
    eixos.set_ylabel(titulo_y)
    eixos.set_ylim(0, teto)                 # teto None: o matplotlib escolhe
    eixos.yaxis.set_major_formatter(com_virgula)
    eixos.grid(axis="y", color=CINZA)
    eixos.set_axisbelow(True)               # grade atras das linhas
    eixos.spines["top"].set_visible(False)
    eixos.spines["right"].set_visible(False)


def grafico_perda():
    figura, eixos = plt.subplots(figsize=(6.3, 3.4))
    desenhar_linha(eixos, "perda", "", AZUL, "o", "-")
    acabamento(eixos, "Perda de pacotes de voz (%)", None)
    figura.tight_layout()
    figura.savefig("analise/grafico_perda.png", dpi=300)


def grafico_stoi():
    figura, eixos = plt.subplots(figsize=(6.3, 3.4))
    desenhar_linha(eixos, "com", "Com PLC e FEC", AZUL, "o", "-")
    desenhar_linha(eixos, "sem", "Sem PLC e FEC", LARANJA, "s", "--")
    acabamento(eixos, "Inteligibilidade (STOI)", 1.05)
    eixos.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1), ncol=2)
    figura.tight_layout()
    figura.savefig("analise/grafico_stoi.png", dpi=300)


# ---------- Execucao ----------

referencia = ler_wav(args.fala)
esperados = len(referencia) / TAXA * 50     # 50 pacotes por segundo de fala

# 1. Le e mede todos os ensaios
ensaios = []                                # um dicionario de medidas por ensaio
incompletos = []                            # receptores que nao ouviram a fala inteira
for arquivo_enlaces in sorted(glob.glob("resultados/*_enlaces.csv")):
    base = arquivo_enlaces.replace("_enlaces.csv", "")      # resultados/5d_r1
    ensaio = analisar_ensaio(base)
    if ensaio is not None:
        ensaios.append(ensaio)

# 2. Lista os cenarios encontrados, sem repetir e em ordem
cenarios = []
for ensaio in ensaios:
    if ensaio["downloads"] not in cenarios:
        cenarios.append(ensaio["downloads"])
cenarios.sort()

# 3. Gera as tabelas e os graficos
os.makedirs("analise", exist_ok=True)
tabela = montar_tabela()
salvar_tabelas(tabela)
mostrar_resumo(tabela)
grafico_perda()
grafico_stoi()

if incompletos:
    print("Receptores incompletos, fora da analise:", ", ".join(incompletos))
else:
    print("Receptores incompletos, fora da analise: nenhum")

