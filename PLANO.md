# Plano do projeto Mel

## Estado atual

- Fases 1–2: **aprovado**
- Fase 3: **parcial** (UI sem CI)
- Fase 4: **aprovado com ressalvas**
- Fase 5: **aprovado (mock E2E)**
- Fase 6: relatório intermediário atualizado

## Fases

| Fase | Escopo | Status |
|---|---|---|
| 1 | Estrutura, contratos, plano e assets-base | aprovado |
| 2 | Núcleo e Ferramentas | aprovado |
| 3 | Voz, Avatar/UI e Painel | parcial (UI sem CI) |
| 4 | Validação das entregas | aprovado (ressalvas) |
| 5 | Integração e testes ponta a ponta | aprovado (mock) |
| 6 | Relatório final | intermediário |

## Agentes

| Agente | Status |
|---|---|
| Núcleo | aprovado |
| Ferramentas | aprovado |
| Voz | aprovado |
| Avatar/UI | parcial |
| Painel | aprovado (warnings) |
| Relatórios | em andamento |
| Validador | aprovado com ressalvas |
| Integrador | aprovado (mock) |

## Como rodar

```powershell
python -m pytest src/nucleo src/ferramentas src/voz src/painel src/test_integracao.py -v
python -m src.main --demo todos
```
