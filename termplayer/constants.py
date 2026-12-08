"""Constantes públicas do TermPlayer."""

from __future__ import annotations

APP_NAME = "TermPlayer"
VERSION = "0.1.0"
TAGLINE = "A música do seu sistema, no seu terminal. :)"
DESCRIPTION = TAGLINE
PROJECT_URL = "https://github.com/kleberzin245-GIT/TermPlayer"
USER_AGENT = f"{APP_NAME}/{VERSION} ({PROJECT_URL})"

DATA_DIR_ENV = "TERMPLAYER_DATA_DIR"
OFFLINE_ENV = "TERMPLAYER_OFFLINE"
DEBUG_ENV = "TERMPLAYER_DEBUG"

DATA_DIR_NAME = ".termplayer"
CONFIG_FILE_NAME = "config.json"
CACHE_DIR_NAME = "cache"

AUDIO_EXTENSIONS = frozenset(
    {".mp3", ".flac", ".wav", ".ogg", ".opus", ".m4a", ".aac", ".wma", ".aiff", ".aif", ".webm", ".mkv"}
)

# Largura máxima da interface: em terminais largos o conteúdo é centralizado
# em vez de esticar até as bordas.
FRAME_MAX_WIDTH = 120

# Tempo (s) entre atualizações de tela/posições.
UI_TICK_SECONDS = 0.1
MPRIS_POLL_SECONDS = 0.5
LOCAL_POLL_SECONDS = 0.25

# Limites defensivos (nunca travar a interface com entrada hostil).
MAX_COVER_BYTES = 3 * 1024 * 1024
MAX_LYRICS_BYTES = 512 * 1024
HTTP_TIMEOUT = 8
