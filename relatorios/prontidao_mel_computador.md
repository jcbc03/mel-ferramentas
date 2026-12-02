# Relatório de Prontidão — Mel Computador

**Data:** 2026-11-30  
**Agente:** Mel Computador (camada de execução do computador via Orca Computer Use)

---

## 1. Capacidades Disponíveis (Orca Computer Use)

| Capacidade | Status | Detalhes |
|---|---|---|
| Provider | ✅ Ativo | orca-computer-use-windows (win32, protocol 1) |
| Listar apps | ✅ | 11 apps detectados (AnyDesk, explorer, msedge, Orca, WindowsTerminal, etc.) |
| Listar janelas | ✅ | Por app, com target por ID/índice |
| Observação (snapshot) | ✅ | Árvore de acessibilidade + screenshot (PNG/JPEG) |
| Ações semânticas | ✅ | click, set-value, type-text (elemento), perform-secondary-action, scroll, drag |
| Input teclado | ⚠️ Foreground | press-key, hotkey, paste-text, type-text (sem índice) precisam janela em foco no Windows |
| Input elemento | ✅ Background | type-text --element-index, set-value funcionam em background via UI Automation |
| Espera condicional | ✅ | wait --text, --enabled, --window-title (até 120s) |
| Iniciar apps | ✅ | launch-app (background, não rouba foco) |
| Permissões | ⚠️ Parcial | Acessibilidade OK; screenshots podem precisar concessão em apps protegidos |

**Comandos principais testados:**
- orca computer capabilities — OK
- orca computer list-apps — OK (11 apps)
- orca computer list-windows --app explorer — OK
- orca computer get-app-state --app explorer — OK (snapshot + tree)

---

## 2. Limitações deste Windows

| Limitação | Impacto | Mitigação |
|---|---|---|
| Teclado (press-key, hotkey, paste-text, type-text sem índice) exige foreground | Não posso digitar/teclar em background | Usar set-value ou type-text --element-index (UI Automation) |
| Drag e click por coordenadas exigem mouse real (foreground) | Arrastar/clicar coordenadas rouba foco | Preferir ações semânticas por elemento (click --element-index) |
| Apps protegidos (UAC, Secure Desktop, credenciais) | Bloqueados por app_blocked | Não manipular; pedir confirmação explícita se necessário |
| Screenshots de janelas cobertas | Podem mostrar o que está por cima | Confiar na árvore de acessibilidade; não usar --restore-window só por pixels |
| Sem conexão GitHub/Linear/Slack/Google no Orca | Não recebo wakes externos | Conexões sob demanda via orca bot connectors --offer <serviço> |

---

## 3. Localização Correta do Módulo

Conforme PLANO.md e CONTRATOS.md:

- **Pasta do agente:** src/ferramentas/ (agente Ferramentas — ações seguras e políticas de acesso)
- **Arquivo principal sugerido:** src/ferramentas/computador.py (nova ferramenta Computador)
- **Registro:** Via decorator @registrar_ferramenta em interface.py → FERRAMENTAS_DISPONIVEIS
- **Logging:** Em logs/acoes.jsonl (já implementado em acoes.py via _registrar_acao)
- **Eventos:** Publicar no barramento (src/nucleo/barramento.py) usando:
  - emitir_acao_global(nome, status, detalhe) para ações de computador
  - emitir_estado_global(estado) se a ação mudar estado do avatar

**Não criar pasta fora de src/ferramentas/ sem registrar decisão no item.**

---

## 4. Plano de Integração com o Barramento de Eventos

### 4.1 Eventos que o Mel Computador deve emitir

| Evento | Quando | Payload (JSON) |
|---|---|---|
| acao | Início de ação de computador | {"tipo":"acao","nome":"clicar_botao","status":"em_andamento","detalhe":"app=explorer elem=42","inicio":"..."} |
| acao | Fim (sucesso) | {"tipo":"acao","nome":"clicar_botao","status":"ok","detalhe":"verificado via treeDiff","inicio":"..."} |
| acao | Fim (erro) | {"tipo":"acao","nome":"clicar_botao","status":"erro","detalhe":"element_not_found","inicio":"..."} |
| acao | Confirmação necessária | {"tipo":"acao","nome":"apagar_arquivo","status":"confirmacao","detalhe":"caminho=...","inicio":"..."} |
| estado | Mudança relevante do avatar | {"tipo":"estado","valor":"pensando"} |

### 4.2 Consumo de eventos (callbacks)

- Registrar callback no barramento para TipoEvento.ACAO se precisar reagir a comandos de outros agentes
- O barramento é thread-safe e mantém histórico de 1000 eventos

### 4.3 Fluxo proposto para cada ação de computador

1. Validar parâmetros (políticas de politicas.py + allowlists)
2. Emitir acao status=em_andamento no barramento
3. Ler estado atual (get-app-state --app <app> --json)
4. Executar ação semântica (click, set-value, wait, etc.)
5. Verificar resultado (ler treeDiff / verified no retorno)
6. Emitir acao status=ok|erro|confirmacao com detalhe
7. Registrar em logs/acoes.jsonl (já feito por _registrar_acao)

---

## 5. Próximos Passos (aguardando ordem)

1. Criar src/ferramentas/computador.py com ferramentas:
   - listar_apps, listar_janelas, ler_estado_app
   - clicar_elemento, definir_valor, digitar_texto, pressionar_tecla, atalho, rolar, arrastar
   - esperar_texto, esperar_habilitado, esperar_janela
   - iniciar_app, capturar_tela_app
2. Registrar no interface.py e acoes.py (seguir padrão de AbrirApp, ExecutarComando)
3. Testes de integração com apps reais (explorer, msedge, WindowsTerminal)
4. Documentar allowlists em politicas.py (apps, elementos, ações permitidas)

---

## 6. Decisões Registradas

- ✅ Módulo ficará em src/ferramentas/computador.py (dentro do contrato do agente Ferramentas)
- ✅ Não alterar src/nucleo/ nem src/ferramentas/acoes.py existentes sem coordenação
- ✅ Logging obrigatório em logs/acoes.jsonl (já implementado)
- ✅ Eventos no barramento global (obter_barramento())
- ⚠️ Pendente: Definição de allowlist de apps/elementos em politicas.py (aguarda aprovação)

---

## 7. Plano: Avatar 360° (Nova Demanda — 2026-12-02)

**Arquivo detalhado:** `relatorios/plano_avatar_360.md`

### 7.1 Resumo
Implementar rotação 360° horizontal (yaw) e vertical (pitch) no avatar via **mouse drag**, usando **mesh 3D simulado no Tkinter** (Opção A).

### 7.2 Arquitetura
- Novo módulo: `src/avatar/malha3d.py` (matemática esférica + deformação MESH)
- Refatoração: `src/avatar/janela.py` (mouse bindings + interpolação + integração animações)
- Asset crítico: `assets/avatar/boca-fechada.jpg` → **equirectangular 2:1** (360°×180°)

### 7.3 Etapas e Tempo
| Etapa | Descrição | Horas |
|-------|-----------|-------|
| 1 | Criar `malha3d.py` com testes | 4-6h |
| 2 | Asset equirectangular 2:1 | 2-4h (Owner) |
| 3 | Mouse drag + interpolação em `janela.py` | 3-4h |
| 4 | Combinar rotação + animações (respiração, boca, tint) | 3-4h |
| 5 | Demo automático + edge cases | 3-5h |
| **Total** | | **15-23h** |

### 7.4 Decisões Pendentes (Owner)
1. **Asset 360°:** Blender / Stable Diffusion / asset store / foto 360°?
2. **Zoom (scroll):** Incluir?
3. **Auto-rotação demo:** Sim/não?
4. **Reset duplo-clique:** Voltar para frente?

---

**Status geral:** ✅ Mel Computador pronto para implementação | 🎯 Avatar 360° planejado — aguarda asset e aprovação para iniciar.
