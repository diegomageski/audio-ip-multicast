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

if args.gravar:
    # audiorate preenche com silencio toda falha acima de 1 ms (1000000 ns),
    # mantendo o WAV alinhado no tempo
    saida = ('audiorate tolerance=1000000 ! wavenc'
             ' ! filesink location="' + args.gravar + '"')
else:
    saida = "autoaudiosink"


# ---------- Rede e audio ----------

# Cada "!" liga um bloco ao seguinte, como o "|" do shell.
# caps descreve o que chega pela rede: audio Opus dentro de RTP.
Gst.init(None)
pipeline = Gst.parse_launch(
    "udpsrc buffer-size=262144"
    " address=" + args.grupo +
    " port=" + str(args.porta) +
    ' caps="application/x-rtp,media=audio,clock-rate=48000,encoding-name=OPUS,payload=96"'
    " ! rtpjitterbuffer name=jb do-lost=true latency=" + str(args.buffer) +
    " ! rtpopusdepay"
    " ! opusdec plc=" + protecao + " use-inband-fec=" + protecao +
    " ! audioconvert"
    " ! audioresample"
    " ! " + saida
)
jitterbuffer = pipeline.get_by_name("jb")
mensagens = pipeline.get_bus()
ERRO_OU_FIM = Gst.MessageType.ERROR | Gst.MessageType.EOS

# ---------- Estatisticas ----------

pipeline.set_state(Gst.State.PLAYING)
print("tempo_s,recebidos,perdidos,atrasados,jitter_ms", flush=True)
inicio = time.time()

try:
    while True:
        # Sem --duracao, repete ate o Ctrl+C
        if args.duracao is not None and time.time() - inicio >= args.duracao:
            break

        # Espera ate 1 segundo por um erro ou fim; se nada vier, retorna None
        mensagem = mensagens.timed_pop_filtered(Gst.SECOND, ERRO_OU_FIM)
        if mensagem:
            if mensagem.type == Gst.MessageType.ERROR:
                print("Erro:", mensagem.parse_error()[0].message)
            else:
                print("Erro: fim")
            break

        mostrar_estatisticas(time.time() - inicio)
except KeyboardInterrupt:                   # Ctrl+C: segue para o encerramento
    pass

# ---------- Execucao ----------

pipeline.set_state(Gst.State.PLAYING)
print("tempo_s,recebidos,perdidos,atrasados,jitter_ms", flush=True)
inicio = time.time()

try:
    while True:
        # Sem --duracao, repete ate o Ctrl+C
        if args.duracao is not None and time.time() - inicio >= args.duracao:
            break

        # Espera ate 1 segundo por um erro ou fim; se nada vier, retorna None
        mensagem = mensagens.timed_pop_filtered(Gst.SECOND, ERRO_OU_FIM)
        if mensagem:
            if mensagem.type == Gst.MessageType.ERROR:
                print("Erro:", mensagem.parse_error()[0].message)
            else:
                print("Erro: fim")
            break

        mostrar_estatisticas(time.time() - inicio)
except KeyboardInterrupt:                   # Ctrl+C: segue para o encerramento
    pass

# ---------- Encerramento ----------

pipeline.send_event(Gst.Event.new_eos())    # fecha o WAV corretamente
mensagens.timed_pop_filtered(2 * Gst.SECOND, ERRO_OU_FIM)
pipeline.set_state(Gst.State.NULL)

