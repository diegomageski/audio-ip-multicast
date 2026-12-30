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

opcoes = argparse.ArgumentParser()
opcoes.add_argument("--fala", default="fala.wav")
opcoes.add_argument("--repeticoes", type=int, default=1)
args = opcoes.parse_args()

if not shutil.which("ethtool"):
    sys.exit("Falta o ethtool:  sudo apt install ethtool")



# ---------- Montagem da rede ----------

def configurar_porta(no, porta, eh_switch):
    """Limita a porta a 100 Mbit/s, com uma fila unica, sem prioridade."""
    no.cmd("ethtool -K " + porta + " tso off gso off gro off")

    limite = "tbf rate 100mbit burst 15k limit 1m"
    fila = "pfifo limit " + str(FILA)

    if eh_switch:
        # O atraso de 0,1 ms do switch desliga o pacote de quem o enviou. Sem isso,
        # o Linux faz o emissor esperar a fila do switch, o que nao existe na rede real.
        regras = [
            "root handle 1: netem delay 100us limit 1000",
            "parent 1:1 handle 2: " + limite,
            "parent 2:1 handle 3: " + fila,
        ]
    else:
        regras = [
            "root handle 1: " + limite,
            "parent 1:1 handle 2: " + fila,
        ]

    for regra in regras:
        erro = no.cmd("tc qdisc add dev " + porta + " " + regra).strip()
        if erro:
            sys.exit("Falha ao configurar " + porta + ": " + erro)


def configurar_portas(no, eh_switch):
    for interface in no.intfList():
        if interface.name != "lo":
            configurar_porta(no, interface.name, eh_switch)


def montar_rede():
    net = Mininet(switch=LinuxBridge, controller=None)

    # Cria cada switch e liga nele os seus hosts
    for nome_switch in LIGACOES:
        switch = net.addSwitch(nome_switch)
        for nome_host in LIGACOES[nome_switch]:
            host = net.addHost(nome_host)
            net.addLink(host, switch)

    # Liga os switches entre si; intf1 e a porta do lado de quem envia
    enlace_a = net.addLink("s1", "s2").intf1.name
    enlace_b = net.addLink("s2", "s3").intf1.name
    net.start()

    for switch in net.switches:
        # Switch nao gerenciavel: sem IGMP snooping
        switch.cmd("echo 0 > /sys/class/net/" + switch.name + "/bridge/multicast_snooping")

    for host in net.hosts:
        configurar_portas(host, False)
    for switch in net.switches:
        configurar_portas(switch, True)

    # Todo o multicast sai pela porta de rede do host
    for host in net.hosts:
        host.cmd("ip route add 224.0.0.0/4 dev " + host.defaultIntf().name)

    return net, enlace_a, enlace_b

# ---------- Verificacao da rede ----------

def iniciar_carga(net, origem, estacao):
    """Envia 75 Mbit/s em UDP. Devolve os processos do servidor e do cliente iperf3."""
    servidor = net.get(estacao).popen(["iperf3", "-s"])
    time.sleep(1)
    cliente = net.get(origem).popen([
        "iperf3", "-u", "-c", net.get(estacao).IP(),
        "-b", "75M", "-l", "1400", "-t", "8", "-J"])
    return servidor, cliente

def ler_perda(cliente):
    """Espera o iperf3 terminar e le o percentual de perda no relatorio JSON."""
    saida, erros = cliente.communicate()
    relatorio = json.loads(saida)
    return relatorio["end"]["sum"]["lost_percent"]


def verificar(net):
    """Envia 150 Mbit/s por um enlace de 100: um terco precisa ser descartado."""
    servidor1, cliente1 = iniciar_carga(net, "servidor", "est2")
    servidor2, cliente2 = iniciar_carga(net, "gateway", "est3")
    perda1 = ler_perda(cliente1)
    perda2 = ler_perda(cliente2)
    servidor1.terminate()
    servidor2.terminate()

    perda = (perda1 + perda2) / 2
    print("Verificacao: enviando 150 Mbit/s, descarte de " + format(perda, ".0f")
          + "% (esperado: perto de 33%)", flush=True)
    if perda <= 20 or perda >= 45:
        sys.exit("A emulacao nao esta descartando pacotes como uma rede real. Ensaio cancelado.")


# ---------- Partes de um ensaio ----------

def iniciar_receptor(net, nome, arquivo, tempo, sem_protecao):
    comando = [PYTHON, RECEPTOR, "--duracao", str(tempo), "--gravar", arquivo + ".wav"]
    if sem_protecao:
        comando.append("--sem-protecao")
    estatisticas = open(arquivo + ".csv", "w")
    return net.get(nome).popen(comando, stdout=estatisticas)


def iniciar_fluxo(net, origem, estacao, porta, opcoes_iperf):
    """Trafego concorrente. Devolve os processos do servidor e do cliente iperf3."""
    servidor = net.get(estacao).popen(["iperf3", "-s", "-p", porta])
    time.sleep(0.3)
    comando = ["iperf3", "-c", net.get(estacao).IP(), "-p", porta,
               "-t", str(int(segundos) + 10)]
    cliente = net.get(origem).popen(comando + opcoes_iperf)
    return servidor, cliente


def bytes_enviados(porta):
    with open("/sys/class/net/" + porta + "/statistics/tx_bytes") as arquivo:
        return int(arquivo.read())


def conferir_recepcao(arquivo_csv):
    """Confere se o receptor ouviu a fala inteira (50 pacotes por segundo)."""
    with open(arquivo_csv) as arquivo:
        linhas = arquivo.read().split()
    # Colunas: tempo_s,recebidos,perdidos,atrasados,jitter_ms
    colunas = linhas[-1].split(",")         # [-1] e a ultima linha
    recebidos = int(colunas[1])
    perdidos = int(colunas[2])

    print("  recebidos " + str(recebidos) + ", perdidos " + str(perdidos), flush=True)
    if recebidos + perdidos < 0.98 * segundos * 50:
        print("  AVISO: a gravacao terminou antes da fala; ensaio incompleto", flush=True)



# ---------- Um ensaio completo ----------

def ensaio(net, enlace_a, enlace_b, downloads, repeticao):
    # Comeco do nome dos arquivos, por exemplo: resultados/5d_r1
    base = "resultados/" + str(downloads) + "d_r" + str(repeticao)
    tempo = segundos + 20                   # folga para maquinas mais lentas
    esperar = []                            # processos que terminam sozinhos
    encerrar = []                           # processos que precisam ser encerrados

    # 1. Em cada ponto, um receptor com e outro sem protecao ouvem o mesmo fluxo
    for nome in ["rx1", "rx2", "rx3", "rx4"]:
        arquivo = base + "_" + nome
        esperar.append(iniciar_receptor(net, nome, arquivo + "_com", tempo, False))
        esperar.append(iniciar_receptor(net, nome, arquivo + "_sem", tempo, True))

    captura = net.get("rx1").popen([
        "tcpdump", "-i", "rx1-eth0", "-Z", "root",
        "-w", base + "_rx1.pcap", "udp port 5004"])
    time.sleep(2)

    # 2. Trafego concorrente, sempre do SW1 para as estacoes do SW2 e do SW3
    # Os downloads sao divididos entre as duas; se for impar, est2 fica com um a mais
    downloads_est3 = downloads // 2
    downloads_est2 = downloads - downloads_est3

    for estacao in ["est2", "est3"]:
        if estacao == "est2":
            quantidade = downloads_est2
        else:
            quantidade = downloads_est3

        servidor, cliente = iniciar_fluxo(net, "gateway", estacao, "5201",
                                          ["-u", "-b", WEBEX, "-l", "1100"])
        encerrar.append(servidor)
        esperar.append(cliente)

        servidor, cliente = iniciar_fluxo(net, "gateway", estacao, "5202",
                                          ["-C", "cubic", "-b", STREAMING])
        encerrar.append(servidor)
        esperar.append(cliente)

        if quantidade > 0:
            servidor, cliente = iniciar_fluxo(net, "servidor", estacao, "5203",
                                              ["-C", "cubic", "-P", str(quantidade)])
            encerrar.append(servidor)
            esperar.append(cliente)
    time.sleep(2)

    # 3. Transmite a fala e mede a ocupacao dos enlaces enquanto isso
    antes_a = bytes_enviados(enlace_a)
    antes_b = bytes_enviados(enlace_b)
    inicio = time.time()
    fala = os.path.abspath(args.fala)
    net.get("emissor").cmd(PYTHON + " " + EMISSOR + ' --arquivo "' + fala + '"')
    duracao = time.time() - inicio

    # De bytes para Mbit/s: x 8 bits, / segundos, / 1 milhao
    mbits_a = (bytes_enviados(enlace_a) - antes_a) * 8 / duracao / 1000000
    mbits_b = (bytes_enviados(enlace_b) - antes_b) * 8 / duracao / 1000000
    with open(base + "_enlaces.csv", "w") as arquivo:
        arquivo.write(format(mbits_a, ".1f") + "," + format(mbits_b, ".1f"))

    # 4. Espera quem termina sozinho e encerra o resto
    for processo in esperar:
        processo.wait()
    for processo in encerrar:
        processo.terminate()
    captura.terminate()

    conferir_recepcao(base + "_rx1_com.csv")



# ---------- Execucao ----------

taxa, amostras = wavfile.read(args.fala)
segundos = len(amostras) / taxa             # duracao da fala
os.makedirs("resultados", exist_ok=True)

cleanup()                                   # remove o que sobrou de um ensaio cancelado
os.system("pkill -f " + os.path.basename(RECEPTOR))
os.system("pkill iperf3")

net, enlace_a, enlace_b = montar_rede()
try:
    verificar(net)
    for repeticao in range(1, args.repeticoes + 1):
        for downloads in DOWNLOADS:
            print("Repeticao " + str(repeticao) + ": " + str(downloads) + " downloads", flush=True)
            ensaio(net, enlace_a, enlace_b, downloads, repeticao)
finally:
    net.stop()                              # desmonta a rede mesmo se der erro

