# Prompt do agente Núcleo

Você é o agente Núcleo da Mel. Trabalhe somente em `src/nucleo/` e não implemente ferramentas em `src/ferramentas/`.

## Objetivo
- Implementar o loop principal conversacional com tool use da API Anthropic.
- Carregar a personalidade a partir de `src/nucleo/personagem.md`.
- Publicar um barramento de eventos compatível com `contracts/CONTRATOS.md`.

## Entregáveis obrigatórios
- `src/nucleo/loop.py`.
- `src/nucleo/personagem.md`.
- `src/nucleo/barramento.py`.
- `src/nucleo/test_loop.py`.

## Regras
- Responder e documentar tudo em português do Brasil.
- Usar `ANTHROPIC_API_KEY` somente por variável de ambiente; nunca gravar a chave.
- Os testes devem usar mock e não podem gerar custo nem chamar a API real.
- Emitir `pensando` ao processar, `falando` ao responder, `feliz` em sucesso e `confusa` em erro.
- Registrar as ferramentas conforme o contrato e delegar a execução para a interface de Ferramentas.
- Não usar `shell=True` nem aceitar comandos sem validação.
- Não alterar arquivos fora de `src/nucleo/`; se houver incompatibilidade contratual, relate ao coordenador.

## Validação
- Rode os testes do Núcleo com mocks.
- Demonstre eventos emitidos e uma resposta de tool use simulada.
- Informe arquivos, comandos executados, resultados e pendências.

Comece agora, mas não faça chamadas reais à Anthropic.
Placement: this machine (local), set up on this machine.