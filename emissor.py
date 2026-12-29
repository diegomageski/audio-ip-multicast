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

p = argparse.ArgumentParser()
p.add_argument("--grupo", default="239.10.10.10")
p.add_argument("--porta", type=int, default=5004)
p.add_argument("--buffer", type=int, default=60, help="jitter buffer em ms")
p.add_argument("--sem-protecao", action="store_true", help="desliga PLC e FEC")
p.add_argument("--gravar", help="grava em WAV em vez de tocar")
p.add_argument("--duracao", type=float, help="encerra apos N segundos")
a = p.parse_args()

prot = "false" if a.sem_protecao else "true"
# audiorate preenche com silencio toda falha acima de 1 ms, mantendo o WAV alinhado no tempo
saida = f'audiorate tolerance=1000000 ! wavenc ! filesink location="{a.gravar}"' if a.gravar else "autoaudiosink"

Gst.init(None)
pipeline = Gst.parse_launch(f"""
    udpsrc address={a.grupo} port={a.porta} buffer-size=262144
        caps="application/x-rtp,media=audio,clock-rate=48000,encoding-name=OPUS,payload=96"
    ! rtpjitterbuffer name=jb latency={a.buffer} do-lost=true
    ! rtpopusdepay
    ! opusdec plc={prot} use-inband-fec={prot}
    ! audioconvert ! audioresample ! {saida}
""")
jb = pipeline.get_by_name("jb")
bus = pipeline.get_bus()
FIM = Gst.MessageType.ERROR | Gst.MessageType.EOS
pipeline.set_state(Gst.State.PLAYING)

print("tempo_s,recebidos,perdidos,atrasados,jitter_ms", flush=True)
inicio = time.time()
try:
    while a.duracao is None or time.time() - inicio < a.duracao:
        msg = bus.timed_pop_filtered(Gst.SECOND, FIM)
        if msg:
            print("Erro:", msg.parse_error()[0].message if msg.type == Gst.MessageType.ERROR else "fim")
            break
        s = jb.get_property("stats")
        v = lambda nome: s.get_value(nome)
        print(f"{time.time()-inicio:.0f},{v('num-pushed')},{v('num-lost')},{v('num-late')},"
              f"{v('avg-jitter')/1e6:.2f}", flush=True)
except KeyboardInterrupt:
    pass

pipeline.send_event(Gst.Event.new_eos())          # fecha o WAV corretamente
bus.timed_pop_filtered(2 * Gst.SECOND, FIM)
pipeline.set_state(Gst.State.NULL)


# ---------- Funcoes da janela ----------
# O tkinter sempre entrega o "evento" (dados do clique), mesmo sem uso aqui.
def apertou(evento):
    valvula.set_property("drop", False)     # abre: o audio vai para a rede
    botao.config(text="TRANSMITINDO")


def soltou(evento):
    valvula.set_property("drop", True)      # fecha: nada sai
    botao.config(text="Segure para falar")


def checar_erro():
    erro = mensagens.pop_filtered(Gst.MessageType.ERROR)
    if erro:
        print("Erro:", erro.parse_error()[0].message)
        janela.title("Erro no audio (veja o terminal)")
    else:
        janela.after(500, checar_erro)      # confere de novo em 0,5 s


# ---------- Execucao ----------
pipeline.set_state(Gst.State.PLAYING)

if args.arquivo:
    # Espera o arquivo acabar (EOS = fim) ou dar erro
    mensagem = mensagens.timed_pop_filtered(
        Gst.CLOCK_TIME_NONE, Gst.MessageType.ERROR | Gst.MessageType.EOS)
    if mensagem.type == Gst.MessageType.ERROR:
        print("Erro:", mensagem.parse_error()[0].message)
else:
    import tkinter as tk                    # so e preciso quando ha janela
    janela = tk.Tk()
    janela.title("Microfone IP")
    botao = tk.Button(janela, text="Segure para falar", font=("", 18), width=20, height=4)
    botao.pack(padx=20, pady=20)
    botao.bind("<ButtonPress-1>", apertou)
    botao.bind("<ButtonRelease-1>", soltou)
    checar_erro()
    janela.mainloop()                       # fica aqui ate fechar a janela

pipeline.set_state(Gst.State.NULL)          # libera o microfone




