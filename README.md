# Áudio sobre IP: microfone e alto-falante em rede

Transmissão de voz ao vivo pela rede local, no estilo *push-to-talk*, feita com Python e GStreamer. Código do TCC *Sistema distribuído de áudio sobre IP multicast para ambientes de rede corporativos não estruturados*.

| Arquivo       | Papel           | O que faz                                             |
| ------------- | --------------- | ----------------------------------------------------- |
| `emissor.py`  | Microfone IP    | Capta a voz e envia enquanto o botão está pressionado |
| `receptor.py` | Alto-falante IP | Recebe, corrige falhas da rede e toca                 |

| `laboratorio.py` | Experimento | Emula a rede e roda os ensaios com o emissor e o receptor |
| `analisar.py` | Análise | Calcula perda, jitter, banda e inteligibilidade, e gera tabela e gráficos |
| `instalar.sh` | Instalação | Instala as dependências no Ubuntu 22.04 |

Um emissor atende vários receptores ao mesmo tempo.

O repositório tem duas partes: os [nós de áudio](#início-rápido), para uso em uma rede real, e o [experimento](#experimento), que avalia o sistema em uma rede emulada.

## Início rápido

1. Instale as dependências em cada máquina (Ubuntu 22.04):

   ```bash
   sudo bash instalar.sh
   ```

2. Em cada máquina que vai **ouvir**:

   ```bash
   python3 receptor.py
   ```

3. Na máquina que vai **falar**:

   ```bash
   python3 emissor.py
   ```

4. Segure o botão **"Segure para falar"** e fale. Solte para parar.

Rode os dois programas **sem `sudo`**, para que tenham acesso ao áudio do seu usuário. Para testar tudo em uma só máquina, use fone, para evitar microfonia.

### Instalar só o necessário para os nós

O `instalar.sh` também instala as ferramentas do laboratório de testes. Para usar apenas o emissor e o receptor, basta:

```bash
sudo apt install python3-gi python3-tk gir1.2-gstreamer-1.0 \
  gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-pulseaudio
```

## Como funciona

```
EMISSOR    microfone -> Opus -> válvula (botão) -> RTP -> UDP
                                                           |
                                                      rede local
                                                           |
RECEPTOR   alto-falante <- Opus <- RTP <- jitter buffer <- UDP
```

- **Opus:** comprime a voz. Cada pacote leva 20 ms de áudio, ou seja, 50 pacotes por segundo.
- **Válvula:** é o que o botão abre e fecha. O microfone fica sempre ligado, para não cortar o começo da fala, mas nada vai para a rede com o botão solto.
- **RTP:** numera os pacotes e marca o tempo de cada um. É assim que o receptor percebe perdas e trocas de ordem.
- **Jitter buffer:** segura os pacotes por um instante (60 ms) para absorver atrasos e reordenar.
- **FEC:** o pacote seguinte pode trazer uma cópia reduzida do anterior, usada se ele se perder.
- **PLC:** sem essa cópia, o Opus estima o trecho que faltou.

## Emissor

```bash
python3 emissor.py [opções]
```

| Opção | Descrição | Padrão |
|---|---|---|
| `--grupo` | Endereço multicast de destino | `239.10.10.10` |
| `--ips` | Um ou mais IPs de destino, no lugar do grupo | não usado |
| `--porta` | Porta UDP de destino | `5004` |
| `--arquivo` | Transmite um WAV no lugar do microfone, sem abrir a janela | microfone |

Exemplos:

```bash
# Para todos os receptores do grupo padrão
python3 emissor.py

# Para outro grupo (outro "canal")
python3 emissor.py --grupo 239.10.10.20

# Somente para IPs escolhidos
python3 emissor.py --ips 192.168.0.11 192.168.0.12

# Transmitir uma gravação; encerra quando ela acaba
python3 emissor.py --arquivo audio_teste.wav
```

### Multicast ou IPs escolhidos?

| | Multicast (`--grupo`) | Unicast (`--ips`) |
|---|---|---|
| Cópias enviadas | Uma só | Uma para cada IP |
| Banda na saída do emissor | Cerca de 44 kbit/s, sempre | Cerca de 44 kbit/s por IP |
| Lista de destinos | Não precisa | Precisa ser mantida |
| Alcance | Rede local | Também outras sub-redes, se houver rota e o firewall permitir |

Em switches sem *IGMP snooping*, o que é comum nos não gerenciáveis, o multicast sai por todas as portas, como um broadcast.

## Receptor

```bash
python3 receptor.py [opções]
```

| Opção | Descrição | Padrão |
|---|---|---|
| `--grupo` | Grupo multicast a escutar | `239.10.10.10` |
| `--porta` | Porta UDP | `5004` |
| `--buffer` | Tempo do jitter buffer, em ms | `60` |
| `--sem-protecao` | Desliga FEC e PLC, para comparação | ligados |
| `--gravar` | Grava em um WAV em vez de tocar | toca |
| `--duracao` | Encerra após N segundos | sem limite |

Exemplos:

```bash
# Ouvir o grupo padrão; Ctrl+C encerra
python3 receptor.py

# Rede com muita variação de atraso
python3 receptor.py --buffer 120

# Gravar 60 segundos
python3 receptor.py --gravar saida.wav --duracao 60
```

O receptor também aceita o áudio enviado com `--ips`, sem mudar nada.

