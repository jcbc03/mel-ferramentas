# Plano do projeto Mel

## Estado atual

- Fases 1–2: **aprovado**
- Fase 3: **parcial** (UI sem CI; Avatar 360° planejado)
- Fase 4: **aprovado com ressalvas**
- Fase 5: **aprovado (mock E2E)**
- Fase 6: relatório intermediário atualizado

## Fases

| Fase | Escopo | Status |
|---|---|---|
| 1 | Estrutura, contratos, plano e assets-base | aprovado |
| 2 | Núcleo e Ferramentas | aprovado |
| 3 | Voz, Avatar/UI e Painel | parcial (UI sem CI; Avatar 360° planejado) |
| 3.1 | Avatar 360° — Mesh 3D + Mouse Drag | planejado (ver `relatorios/plano_avatar_360.md`) |
| 4 | Validação das entregas | aprovado (ressalvas) |
| 5 | Integração e testes ponta a ponta | aprovado (mock) |
| 6 | Relatório final | intermediário |

## Agentes

| Agente | Status |
|---|---|
| Núcleo | aprovado |
| Ferramentas | aprovado |
| Voz | aprovado |
| Avatar/UI | parcial (+ 360° planejado) |
| Painel | aprovado (warnings) |
| Relatórios | em andamento |
| Validador | aprovado com ressalvas |
| Integrador | aprovado (mock) |
| Mel Computador | pronto (Orca Computer Use) |

## Avatar 360° — Resumo do Plano

- **Arquitetura:** Mesh 3D simulado no Tkinter (Opção A) — mantém stack atual
- **Novo módulo:** `src/avatar/malha3d.py` (esfera UV → rotação yaw/pitch → projeção MESH)
- **Refatoração:** `src/avatar/janela.py` (mouse drag, interpolação suave, integração animações)
- **Asset crítico:** `assets/avatar/boca-fechada.jpg` → **equirectangular 2:1** (360°×180°)
- **Tempo estimado:** 15-23h (2-4 dias)
- **Documento completo:** `relatorios/plano_avatar_360.md`

## Decisões Pendentes (Owner)
1. Asset 360°: Blender / Stable Diffusion / asset store / foto 360°?
2. Zoom (scroll): incluir?
3. Auto-rotação no `--demo`: sim/não?
4. Reset duplo-clique: voltar para frente?

## Como rodar

```powershell
python -m pytest src/nucleo src/ferramentas src/voz src/painel src/test_integracao.py -v
python -m src.main --demo todos
python -m src.avatar.janela --demo   # avatar atual
# Após implementação 360°:
python -m src.avatar.janela --demo   # avatar com mouse drag 360°
```
