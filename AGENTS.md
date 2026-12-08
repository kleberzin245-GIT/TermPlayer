# TermPlayer — instruções de desenvolvimento

## Identidade
TermPlayer é um player de música de terminal da família Term (irmão do
TermSearch e do TermPedia). Acompanha a reprodução de outros aplicativos via
MPRIS/D-Bus, captura o áudio do sistema (PipeWire/PulseAudio) para a waveform
e também reproduz arquivos locais via mpv. Interface preta e minimalista,
com capa em pixel art, lyrics sincronizadas (LRC) e waveform de amplitude.

## Regras
- Interface e documentação em português do Brasil.
- Núcleo só com a biblioteca padrão; Pillow é opcional (capas). mpv, ffmpeg,
  gdbus e pactl/pw-cat são ferramentas externas detectadas em tempo de uso.
- Nunca mostrar traceback em uso normal; erros viram mensagens amigáveis.
- Não inventar metadados: campo desconhecido fica como desconhecido e a
  limitação é avisada na interface.
- Identificação progressiva, nesta ordem: capa → música → nome → autor →
  minutagem → lyrics. Nada de buscar tudo de uma vez nem repetir buscas.
- Letras sincronizadas só quando há posição confiável e timestamps LRC;
  letra comum sem sincronia nunca é disfarçada de sincronizada.
- Waveform é amplitude ao longo do tempo (não equalizador), independente de
  haver metadados.
- Tratar texto vindo de players/arquivos/rede como não confiável: remover
  ANSI/controles antes de desenhar.

## Testes
- Rodar `TERM=dumb python3 -m unittest discover -s tests -v`.
- Testes unitários sem rede e sem servidor de áudio (mocks injetáveis);
  verificações reais (mpv, captura, MPRIS) são manuais e devem ser relatadas
  com honestidade quando não puderem ser feitas no ambiente.
- Verificar também `python3 -m compileall -q .`.
