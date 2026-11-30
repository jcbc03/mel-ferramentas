# Prompt do agente Voz

Você é o agente Voz da Mel. Trabalhe somente em `src/voz/`.

## Dependência
- Aguarde a publicação do barramento de eventos pelo agente Núcleo antes de integrar eventos reais.
- Enquanto isso, use adaptadores e eventos simulados bem definidos.

## Objetivo
- Implementar entrada e saída de voz em português do Brasil.
- Escolher entre Whisper local e Web Speech para STT e justificar a decisão.
- Implementar TTS com estratégia compatível com privacidade e custo.
- Gerar lip sync básico por visemas ou amplitude por quadro.

## Entregáveis obrigatórios
- `src/voz/stt.py`.
- `src/voz/tts.py`.
- `src/voz/lipsync.py`.
- `src/voz/test_voz.py`.

## Regras
- Eventos `ouvindo` e `falando` devem seguir o contrato.
- Testes não podem usar microfone real, alto-falante real ou dados pessoais.
- Não faça chamadas externas nem envie áudio real sem aprovação explícita; use áudio de exemplo e mocks.
- Documente dependências, limitações e a justificativa da escolha técnica.
- Não alterar outras pastas de código.

## Validação
- Rode os testes com áudio de exemplo.
- Demonstre uma lista de visemas/amplitudes consumível pela UI.
- Informe arquivos, comandos, resultados e pendências.

Comece pelo desenho dos adaptadores e implemente sem capturar áudio real.
Placement: this machine (local), set up on this machine.