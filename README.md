<div align="center">

<img src="assets/banner.svg" alt="TermPlayer — a música do seu sistema, no seu terminal" width="900">

### A música do seu sistema, no seu terminal. :)

Reproduza arquivos locais ou acompanhe o que está tocando em outros
aplicativos — com capa em pixel art, lyrics sincronizadas e waveform
em tempo real, sem sair do terminal.

[![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![Versão](https://img.shields.io/badge/Vers%C3%A3o-0.1.0-0891B2?style=for-the-badge)](CHANGELOG.md)
[![Licença](https://img.shields.io/badge/Licen%C3%A7a-MIT-16A34A?style=for-the-badge)](LICENSE)
[![Testes](https://img.shields.io/badge/Testes-51%20passando-22C55E?style=for-the-badge)](#desenvolvimento-e-testes)
[![Dependências](https://img.shields.io/badge/Depend%C3%AAncias-0-334155?style=for-the-badge)](pyproject.toml)

[**Instalação**](#instalação) · [**Uso rápido**](#uso-rápido) · [**Comandos**](#comandos) · [**Como funciona**](#como-funciona) · [**FAQ**](#perguntas-frequentes)

</div>

---

## Índice

- **Começando:** [O que é](#o-que-é-o-termplayer) · [Destaques](#destaques) · [Prévia](#prévia) · [Instalação](#instalação)
- **No dia a dia:** [Uso rápido](#uso-rápido) · [Dois modos](#dois-modos-de-uso) · [Comandos](#comandos)
- **Avançado:** [Identificação progressiva](#identificação-progressiva) · [Letras sincronizadas](#letras-sincronizadas) · [Áudio e waveform](#áudio-e-waveform) · [Configuração](#configuração) · [Dados e privacidade](#dados-e-privacidade) · [Perguntas frequentes](#perguntas-frequentes) · [Estrutura](#estrutura-do-projeto) · [Desenvolvimento e testes](#desenvolvimento-e-testes) · [Limitações](#compatibilidade-e-limitações)
- **Créditos e licença:** [Créditos](#créditos) · [Licença](#licença)

---

## O que é o TermPlayer?

O TermPlayer é um **player de música para o terminal**, irmão do
[TermSearch](https://github.com/kleberzin245-GIT/TermSearch) e do
[TermPedia](https://github.com/kleberzin245-GIT/TermPedia). Ele não é um
player de um serviço específico: ele **acompanha o que o seu sistema está
tocando** — seja um arquivo local, seja o Spotify, um navegador, o VLC —
e mostra capa em pixel art, informações da faixa, letras sincronizadas e
uma waveform da amplitude real do áudio. E também reproduz seus próprios
arquivos locais, com play, pause e seletor de arquivos dentro do terminal.

```bash
termplayer
```

> **Sem conta. Sem serviço. Sem telemetria.**
> Só Python 3.9+ (biblioteca padrão) e ferramentas do sistema Linux
> (`mpv`, `ffmpeg`, `gdbus`, `pactl`) quando disponíveis.

---

## Destaques

| | Recurso | O que faz |
|:-:|:--|:--|
| 🎵 | **Dois modos** | Reproduz arquivos locais (mpv) e acompanha players externos via MPRIS/D-Bus — qualquer aplicativo, sem integração exclusiva. |
| 🌊 | **Waveform de amplitude** | Barras verticais do áudio real capturado do sistema (PipeWire/PulseAudio), mesmo sem nenhum metadado. Não é um equalizador. |
| 🖼️ | **Capa em pixel art** | Capa embutida no arquivo, `artUrl` do player ou imagem ao lado da música, desenhada em tons de cinza no terminal (Pillow quando disponível; `ffmpeg` como reserva). |
| 🎤 | **Lyrics sincronizadas** | LRC local ou LRCLIB, com a linha atual destacada seguindo a posição real da música. Sem posição confiável, nada é fingido. |
| 🔎 | **Identificação progressiva** | Capa → música → nome → autor → minutagem → lyrics, nessa ordem, sem buscas repetidas e sem inventar informação. |
| ⌨️ | **Comandos na barra inferior** | `/local`, `/pause`, `/lyrics`… e seletor de arquivos dentro do terminal. |
| 🪶 | **Leve** | Núcleo só com a biblioteca padrão; Pillow é opcional, só para desenhar a capa bem. |

---

## Prévia

![TermPlayer tocando um arquivo local, com lyrics sincronizadas e waveform](docs/screenshot.png)

Sem terminal interativo (pipe, testes, scripts), dá para ver um quadro da
interface com `--snapshot`:

```text
$ termplayer --snapshot --width 80 --height 14
┌─ TOCANDO AGORA ──────────────────┐ ┌─ LYRICS ───────────────────────────────┐
│ TermPlayer :3                    │ │ nenhuma faixa identificada ainda :/    │
│                                  │ │                                        │
...
```

> A imagem acima é uma captura real da TUI reproduzindo um arquivo local
> com `.lrc` ao lado: linha atual marcada com `▸`, progresso e waveform
> do áudio capturado do sistema.

---

## Instalação

### O que você precisa

- **Python 3.9+**
- **`mpv`** e **`ffmpeg`** — reprodução local e leitura de metadados/capas.
- **`gdbus`** (glib) — leitura MPRIS; geralmente já vem com o desktop.
- **`pactl`** ou **`pw-cat`** — captura do áudio do sistema para a waveform.
- **Pillow** (opcional) — melhora o desenho da capa; sem ele, a capa é
  reduzida pelo `ffmpeg` (em tons de cinza) e continua aparecendo.

### Arch Linux

```bash
sudo pacman -S mpv ffmpeg libdbus python-gobject
pipx install .
```

### Outras distribuições

```bash
# Debian/Ubuntu
sudo apt install mpv ffmpeg libglib2.0-bin pulseaudio-utils

# Fedora
sudo dnf install mpv ffmpeg glib2 pulseaudio-utils
```

### Instalação recomendada (pipx)

```bash
git clone https://github.com/kleberzin245-GIT/TermPlayer.git
cd TermPlayer
pipx install .
```

Confira se deu certo:

```bash
termplayer --version
# TermPlayer 0.1.0
```

### Alternativas

Em ambiente virtual ou com `uv`:

```bash
pip install .        # ou: uv tool install .
```

### Rodar sem instalar

```bash
python3 -m termplayer.main --snapshot
python3 -m termplayer.main            # TUI (precisa de terminal interativo)
```

> **Não tem `pipx`?** Instale pelo gerenciador de pacotes da sua distro ou
> siga a [documentação oficial do pipx](https://pipx.pypa.io/). Depois de
> instalar, o comando `termplayer` funciona de qualquer diretório.

---

## Uso rápido

Digite `termplayer` e pronto: a interface abre em tela cheia (fundo preto,
bordas finas, três painéis). Na barra inferior, os comandos começam com `/`:

| Quero… | Digite |
|:--|:--|
| Tocar um arquivo local (com seletor) | `/local` |
| Tocar um caminho direto | `/local ~/Music/faixa.flac` |
| Pausar / continuar / parar (só local) | `/pause` · `/resume` · `/stop` |
| Saltar 10s / volume (local) | `/seek +10` · `/volume 80` |
| Pausar com Espaço, saltar com ←/→ | (comando vazio) |
| Esconder as letras | `/lyrics` |
| Esconder a waveform | `/waveform` |
| Ver a fonte atual e a identificação | `/source` |
| Reidentificar a faixa | `/refresh` |
| Ver a configuração | `/config` |
| Ajuda / sair | `/help` · `/quit` |

No seletor de arquivos: `↑`/`↓` navegam, `Enter` abre pasta ou toca o
arquivo, `Esc` fecha.

---

## Dois modos de uso

### Modo local (reprodução própria)

O TermPlayer reproduz o arquivo com o **mpv** (processo separado, controlado
por IPC). Formatos aceitos: os que o mpv/ffmpeg leem — MP3, FLAC, WAV, OGG,
Opus, M4A/AAC e mais. Play/pause/stop, posição e duração vêm do mpv, e a
waveform vem da captura do áudio do sistema enquanto ele toca.

### Modo externo (acompanhamento universal)

Sem tocar em nada, o TermPlayer lê qualquer player que exponha **MPRIS**
(`org.mpris.MediaPlayer2.*`) no barramento de sessão D-Bus: Spotify, VLC,
mpv com plugin MPRIS, navegadores, Audacious, Strawberry, GNOME Music…
A leitura é feita com `gdbus` — nenhuma integração exclusiva com aplicativo
nenhum. Se o player não expõe posição, as lyrics mostram o aviso honesto em
vez de uma sincronia inventada.

Os comandos de reprodução (`/pause` etc.) controlam **só a reprodução
local**. Players externos são acompanhados, nunca controlados.

---

## Comandos

| Comando | Descrição |
|:--|:--|
| `/local [arquivo]` | Toca um arquivo local; sem caminho, abre o seletor |
| `/pause` | Pausa a reprodução local |
| `/resume` (também `/play`) | Continua a reprodução local |
| `/stop` | Para a reprodução local |
| `/seek <±segundos>` | Salta na reprodução local (`+10`, `-30`, `1:30`) |
| `/next` · `/prev` | Próxima/anterior da fila local (pasta do arquivo) |
| `/queue` | Mostra a fila de reprodução |
| `/offset <±segundos>` | Ajusta fino a sincronia das letras |
| `/volume <0-200>` | Volume da reprodução local |
| `/lyrics` | Mostra/esconde o painel de letras |
| `/waveform` | Mostra/esconde a waveform |
| `/source` | Fonte atual, captura e estágios da identificação |
| `/refresh` | Reidentifica a faixa atual do zero |
| `/config` | Mostra a configuração |
| `/help` | Ajuda desta lista |
| `/quit` (também `/sair`) | Sai |

### Opções de linha de comando

| Opção | Efeito |
|:--|:--|
| `-v`, `--version` | Mostra a versão |
| `--snapshot [--width N --height N]` | Desenha um quadro da interface em texto e sai |
| `--local <arquivo>` | Já abre a TUI tocando este arquivo |

---

## Identificação progressiva

Quando a faixa muda, o TermPlayer identifica **em etapas, nesta ordem** —
cada uma usa o que a anterior e a fonte já entregaram:

1. **Capa** — embutida no arquivo → `artUrl` do player (MPRIS) → imagem ao
   lado do arquivo (`cover.jpg`, `folder.png`…).
2. **Música** — a identidade da faixa na fonte atual.
3. **Nome** — título declarado pelo player/arquivo (na falta, para arquivo
   local, o nome do arquivo — informação real, não invenção).
4. **Autor** — artista declarado; sem fonte, fica “desconhecido”.
5. **Minutagem** — duração e posição reais da fonte (mpv ou MPRIS).
6. **Lyrics** — por último: `.lrc` ao lado do arquivo ou LRCLIB, com cache.

Se uma etapa falha, as seguintes continuam com o que houver, e a interface
mostra a limitação (ex.: `capa: não encontrada`). Nada é buscado em loop:
a mesma faixa não é reidentificada à toa (`/refresh` força).

---

## Letras sincronizadas

- Formato **LRC** (`[mm:ss.xx]linha`), inclusive com `[offset:]`.
- Prioridade: arquivo `.lrc` ao lado do áudio → cache local → **LRCLIB**
  (API pública, com letra sincronizada quando existe).
- A linha atual segue a **posição real** (mpv ou `Position` do MPRIS) e é
  marcada com `▸`; anteriores e seguintes ficam visíveis.
- Letra **sem** timestamps nunca finge sincronia: ela aparece com o aviso
  “letra sem sincronia — pode não acompanhar a música”.
- Sem posição confiável da fonte, a rolagem sincronizada é desativada e a
  interface avisa.

## Áudio e waveform

A waveform é a **amplitude do áudio ao longo do tempo** (barras verticais,
máximo por coluna), capturada do monitor do sink padrão do sistema:

- tenta `ffmpeg -f pulse` no `<sink>.monitor` (PipeWire via camada PulseAudio);
- depois `parec`;
- depois `pw-cat --record`.

A captura roda em thread separada e **não depende de metadados**: tocando
qualquer coisa no sistema, a onda se move. Sem nenhum desses comandos ou
sem servidor de áudio, o painel mostra que a captura está indisponível — a
interface continua funcionando.

---

## Configuração

As preferências ficam em `~/.termplayer/config.json` (criado só quando
você alterna painéis com `/lyrics` ou `/waveform`):

| Preferência | Padrão | Valores |
|:--|:-:|:--|
| `music_dirs` | `~/Music` | Pastas listadas pelo seletor de `/local` |
| `show_lyrics` | `true` | `true`/`false` |
| `show_waveform` | `true` | `true`/`false` |

| Variável | Efeito |
|:--|:--|
| `TERMPLAYER_DATA_DIR` | Outra pasta para dados e cache |
| `TERMPLAYER_OFFLINE` | Não acessa a rede (LRCLIB/capas remotas) |
| `TERMPLAYER_DEBUG` | Mostra traceback em erros inesperados |

---

## Dados e privacidade

- Tudo fica em **`~/.termplayer/`**: `config.json` e o `cache/`
  (capas extraídas/baixadas e letras do LRCLIB).
- A única rede usada é: **LRCLIB** (busca de letras) e a **URL de capa que
  o próprio player fornece** (`artUrl`, somente http/https, com limite de
  tamanho). Com `TERMPLAYER_OFFLINE=1`, nenhuma conexão é aberta.
- Texto vindo de players, arquivos e rede é sanitizado (sem ANSI/controles)
  antes de aparecer na tela.

---

## Perguntas frequentes

<details>
<summary><strong>A waveform fica parada. O que houve?</strong></summary>

A captura usa o monitor do sink padrão via `ffmpeg`/`parec`/`pw-cat`. Se o
servidor de áudio (PipeWire/PulseAudio) não estiver rodando, ou nenhum
destes comandos existir, o painel de waveform mostra o aviso em vez de
uma onda falsa. Confira com `pactl info` e instale `ffmpeg`.
</details>

<details>
<summary><strong>Está tocando no Spotify/navegador, mas nada aparece.</strong></summary>

Nem todo player expõe MPRIS, e alguns só expõem depois que a reprodução
começa. O TermPlayer descobre automaticamente qualquer
`org.mpris.MediaPlayer2.*` no barramento de sessão. Rode `playerctl -l`
para ver o que o seu sistema enxerga. Mesmo sem metadado nenhum, a
waveform continua funcionando pela captura do sistema.
</details>

<details>
<summary><strong>As letras estão dessincronizadas.</strong></summary>

A sincronia usa a posição real da fonte. Se o player externo não fornece
`Position` confiável, o TermPlayer não inventa sincronia. Confira também
se o `.lrc` local ou a versão do LRCLIB corresponde à gravação que está
tocando (versões diferentes têm tempos diferentes).
</details>

<details>
<summary><strong>Funciona no Windows/macOS?</strong></summary>

O projeto é focado em Linux (MPRIS, PipeWire/PulseAudio e TUI curses).
`--snapshot` e `--version` funcionam em qualquer sistema, mas a captura
universal e o acompanhamento MPRIS são recursos de Linux.
</details>

---

## Estrutura do projeto

```text
TermPlayer/
├── termplayer/
│   ├── main.py               # entry point, --snapshot/--version/--local
│   ├── config.py             # ~/.termplayer/config.json
│   ├── constants.py
│   ├── core/
│   │   ├── audio_capture.py  # monitor Pulse/PipeWire -> níveis
│   │   ├── audio_processing.py
│   │   ├── playback.py       # mpv via IPC
│   │   ├── waveform.py       # buffer circular de picos
│   │   ├── metadata.py       # ffprobe + capas
│   │   ├── mpris.py          # cliente MPRIS via gdbus
│   │   ├── identification.py # pipeline progressivo (6 etapas)
│   │   ├── lyrics.py         # LRC + LRCLIB + cache
│   │   └── models.py
│   ├── interface/
│   │   ├── app.py            # loop curses + orquestração
│   │   ├── layout.py         # tela em linhas de texto (puro/testável)
│   │   ├── music_info.py
│   │   ├── cover_view.py
│   │   ├── lyrics_view.py
│   │   ├── waveform_view.py
│   │   ├── browser.py        # seletor de arquivos
│   │   └── commands.py       # barra de comandos /
│   └── utils/text.py
├── tests/                    # unittest, sem rede/servidor de áudio
├── assets/banner.svg
├── docs/screenshot.png
├── pyproject.toml
├── CHANGELOG.md
├── LICENSE                   # MIT
├── .gitignore
├── AGENTS.md
└── README.md
```

---

## Desenvolvimento e testes

```bash
TERM=dumb python3 -m unittest discover -s tests -v
python3 -m compileall -q .
```

A suíte atual tem **51 testes**. Nenhum usa rede real nem servidor de
áudio: HTTP, D-Bus e processos são substituídos por fakes injetáveis nos
testes unitários. As verificações com mpv, captura do sistema, MPRIS e
LRCLIB reais foram feitas manualmente no Linux de desenvolvimento e são
descritas nas limitações abaixo.

Para testar a TUI de verdade, abra um terminal interativo e rode
`termplayer`; fora dele, `termplayer --snapshot` desenha um quadro.

---

## Compatibilidade e limitações

- **Linux** é o alvo: a TUI usa `curses` (padrão do CPython no Linux),
  o acompanhamento usa D-Bus/MPRIS e a captura usa PipeWire/PulseAudio.
- **Reprodução local** depende do `mpv` instalado; sem ele, `/local`
  avisa como instalar em vez de fingir que tocou.
- **Metadados externos** dependem do que o player expõe via MPRIS.
  Sem título/artista, as etapas seguintes mostram “desconhecido” e as
  letras não são buscadas às cegas.
- **Posição externa**: nem todo player fornece `Position` atualizável;
  sem ela, não há sincronia de lyrics (e a interface avisa).
- **Capas remotas** só vêm da `artUrl` que o próprio player fornece —
  nenhum serviço de capa de terceiros é consultado.
- A captura precisa do **monitor do sink padrão** acessível
  (`ffmpeg -f pulse`, `parec` ou `pw-cat`); em sessões sem servidor de
  áudio, a waveform fica no aviso de indisponibilidade.

---

## Créditos

- **TermSearch e TermPedia** (mesma família Term): estrutura, testes e
  cuidado com o terminal.
- **mpv**, **ffmpeg/ffprobe**, **glib (`gdbus`)**, **PipeWire/PulseAudio**
  e o ecossistema **MPRIS** — as peças de sistema que este programa junta.
- **LRCLIB** — fonte pública de letras sincronizadas, com cache local.

O TermPlayer não é afiliado a nenhum serviço de streaming.

---

## Licença

Código distribuído sob a licença **MIT**. Veja o arquivo [LICENSE](LICENSE).

As letras exibidas pertencem aos seus respectivos autores e editoras; o
cache local é apenas para uso pessoal durante a reprodução.

---

<div align="center">

**TermPlayer** · a sua música, do seu jeito, no seu terminal :)

<sub>Se o projeto for útil para você, deixe uma estrela no repositório.</sub>

</div>
