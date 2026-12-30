#!/usr/bin/env bash
# Instala tudo o que emissor.py, receptor.py e laboratorio.py precisa.
# Feito para Ubuntu 22.04 (N TESTADO EM REPO DE OUTRA DISTRO).   Uso: sudo bash instalar.sh
# Usar sudo, evitar executar como root
# feito por: 2-SG QTE-TL CI MAGESKI

set -euo pipefail

if [ "$EUID" -ne 0 ]; then
    echo "Rode com sudo:  sudo bash instalar.sh"
    exit 1
fi

. /etc/os-release
if [ "$VERSION_ID" != "22.04" ]; then
    echo "Aviso: feito para o Ubuntu 22.04; este sistema e $PRETTY_NAME."
fi

PACOTES=(
    # Nos de audio: Python, janela e GStreamer
    python3-gi python3-tk gir1.2-gstreamer-1.0
    gstreamer1.0-tools gstreamer1.0-plugins-base gstreamer1.0-plugins-good
    gstreamer1.0-pulseaudio alsa-utils
    # Laboratorio: rede emulada, carga e captura
    # SE N FOR EMULAR, N INSTALAR !
    mininet bridge-utils iproute2 ethtool iperf3 tcpdump wireshark
    # Calculo da inteligibilidade (STOI)
    python3-numpy python3-scipy python3-matplotlib python3-pip
)

export DEBIAN_FRONTEND=noninteractive     # sem perguntas durante a instalacao
echo ">> Instalando pacotes do Ubuntu..."
apt-get update
apt-get install -y "${PACOTES[@]}"

echo ">> Instalando pystoi..."
# Para todo o sistema, porque o laboratorio roda com sudo
PIP_BREAK_SYSTEM_PACKAGES=1 /usr/bin/python3 -m pip install "pystoi==0.4.1"

# ============ #

echo ">> Conferindo..."
falhas=0
conferir() {     # conferir "nome" comando...
    if "${@:2}" >/dev/null 2>&1; then
        echo "  ok     $1"
    else
        echo "  FALHA  $1"
        falhas=$((falhas + 1))
    fi
}
for el in autoaudiosrc autoaudiosink opusenc opusdec rtpopuspay rtpopusdepay \
          rtpjitterbuffer udpsrc udpsink valve audiorate wavparse wavenc; do
    conferir "GStreamer: $el" gst-inspect-1.0 "$el"
done
for mod in gi tkinter mininet.net scipy.signal matplotlib pystoi; do
    conferir "Python: $mod" /usr/bin/python3 -c "import $mod"
done
for prog in mn brctl tc ethtool iperf3 tcpdump wireshark; do
    conferir "Programa: $prog" which "$prog"
done

if [ "$falhas" -gt 0 ]; then
    echo "Terminou com $falhas falha(s). Veja as linhas FALHA acima."
    exit 1
fi
echo "Tudo pronto."


