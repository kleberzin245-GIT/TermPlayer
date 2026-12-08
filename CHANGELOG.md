# Changelog

Todas as mudanças relevantes do TermPlayer são registradas aqui.
O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/)
e o versionamento segue [SemVer](https://semver.org/lang/pt-BR/).

## [0.1.0] — 2026-12-08

- Primeira versão: TUI com painéis de capa/informações, lyrics e waveform.
- Reprodução local via mpv (`/local` com seletor de arquivos).
- Acompanhamento de players externos via MPRIS/D-Bus.
- Captura de áudio do sistema (PipeWire/PulseAudio) para a waveform.
- Identificação progressiva: capa → música → nome → autor → minutagem → lyrics.
- Lyrics sincronizadas via LRC local e LRCLIB, com cache.
