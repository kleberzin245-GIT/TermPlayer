# Changelog

Todas as mudanças relevantes do TermPlayer são registradas aqui.
O formato segue [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/)
e o versionamento segue [SemVer](https://semver.org/lang/pt-BR/).

## [Não publicado]

### Adicionado
- Layout redesenhado no padrão de referência: header com badge de status,
  capa emoldurada, título/artista centrados, lyrics centradas, waveform
  simétrica com fonte/amostragem no rodapé e barra inferior com dicas e volume.
- `/seek` e `/volume` para a reprodução local, atalhos de teclado
  (Espaço pausa/continua, ←/→ saltam 10s).
- Posição extrapolada entre sondagens para lyrics mais suaves e restart
  automático da captura se o processo cair.
- Fila local por pasta com `/next`, `/prev`, `/queue` e avanço automático
  ao fim da faixa; `/offset` de lyrics; volume persistido na configuração.

## [0.1.0] — 2026-12-08

- Primeira versão: TUI com painéis de capa/informações, lyrics e waveform.
- Reprodução local via mpv (`/local` com seletor de arquivos).
- Acompanhamento de players externos via MPRIS/D-Bus.
- Captura de áudio do sistema (PipeWire/PulseAudio) para a waveform.
- Identificação progressiva: capa → música → nome → autor → minutagem → lyrics.
- Lyrics sincronizadas via LRC local e LRCLIB, com cache.
