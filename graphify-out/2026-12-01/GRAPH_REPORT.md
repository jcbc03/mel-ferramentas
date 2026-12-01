# Graph Report - MEL-2  (2026-12-01)

## Corpus Check
- Corpus is ~43,694 words - fits in a single context window. You may not need a graph.

## Summary
- 1017 nodes · 1981 edges · 79 communities (37 shown, 42 thin omitted)
- Extraction: 88% EXTRACTED · 12% INFERRED · 0% AMBIGUOUS · INFERRED: 236 edges (avg confidence: 0.89)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Tauri UI Framework
- Ferramentas Interface & Políticas
- Escrever Arquivo Ações
- Abrir App Ações
- Relatórios Fase 1
- Núcleo Loop Conversacional
- Painel App & Testes
- Avatar Boca & Áudio
- Voz Testes Mock TTS
- Assets Avatar Imagens
- Launcher & Cleanup
- Voz LipSync Generator
- Voz STT Mock Adapter
- Voz Testes TTS Manager
- Painel App Flask
- Núcleo Barramento Eventos
- Avatar Janela Tkinter
- Barramento Eventos Modelos
- Ferramentas Interface Parâmetros
- Voz LipSync Data JSON
- Voz STT Rationale
- Voz TTS Pyttsx3 Adapter
- Avatar Boca Estado
- Apagar Arquivo Ações
- Voz Testes TTS Global
- Ferramenta Base Interface
- UI Tauri Menu Emitter
- Ler Arquivo Ações
- Voz STT Whisper Local
- Voz Testes Mock STT/TTS
- Capturar Tela Ações
- Núcleo Barramento Global
- Voz STT Manager
- Contratos & Plano Projeto
- Avatar Boca Rationale
- NVIDIA Modelos
- Ferramentas Ações Registro
- Voz LipSync Analise
- Avatar Processo Janela
- Ferramentas Testes Mock
- Voz STT Protocol
- Voz TTS Protocol
- Voz LipSync Frames
- Voz STT Segmentos
- Voz LipSync Geração
- Voz Testes Integração Mock
- Voz Testes Resultado TTS
- Avatar Boca Estado Demo
- Núcleo NVIDIA Config
- UI Server MelHandler
- Contratos Allowlist Segurança
- Ferramenta Base Executar
- Loop Histórico Mensagem
- Avatar Janela Assets
- Avatar Processo Raiz
- Painel README API
- Voz Testes Backend TTS
- Contratos Eventos Estado/Fala
- Contratos Evento Ação
- Contratos Apagar Arquivo
- Contratos Capturar Tela
- Contratos Escrever Arquivo
- Contratos Ler Arquivo
- Readme Executável
- Relatórios Fase 5
- Relatórios README
- Requirements Build
- Requirements Dev
- Requirements Ferramentas
- Requirements Requisitos
- Screenshot Edge Orca
- Screenshot Fullscreen Bloqueio
- Screenshot Terminal

## God Nodes (most connected - your core abstractions)
1. `MelAvatar` - 38 edges
2. `LoopConversacional` - 30 edges
3. `LipSyncGenerator` - 30 edges
4. `AcaoStatus` - 26 edges
5. `BarramentoEventos` - 25 edges
6. `ExecutarComando` - 24 edges
7. `EscreverArquivo` - 24 edges
8. `LerArquivo` - 22 edges
9. `ApagarArquivo` - 21 edges
10. `AbrirApp` - 20 edges

## Surprising Connections (you probably didn't know these)
- `Imagem boca aberta (visema)` --represents--> `Visema / sincronia labial (lip sync)`  [AMBIGUOUS]
  assets/avatar/boca-aberta.jpg → src/ui/src/index.html
- `Imagem boca fechada (visema)` --represents--> `Visema / sincronia labial (lip sync)`  [AMBIGUOUS]
  assets/avatar/boca-fechada.jpg → src/ui/src/index.html
- `Imagem boca meio (visema)` --represents--> `Visema / sincronia labial (lip sync)`  [AMBIGUOUS]
  assets/avatar/boca-meio.jpg → src/ui/src/index.html
- `Modelo base do avatar Mel` --derives_from--> `Estado idle (neutro)`  [INFERRED]
  assets/mel/mel-base.svg → src/ui/src/index.html
- `Modelo base do avatar Mel` --derives_from--> `Estado ouvindo`  [INFERRED]
  assets/mel/mel-base.svg → src/ui/src/index.html

## Import Cycles
- None detected.

## Hyperedges (group relationships)
- **Barramento de Eventos — participantes** — contracts_contratos_barramento_de_eventos, prompts_agentes_nucleo_agente_nucleo, prompts_agentes_voz_agente_voz, prompts_agentes_avatar_ui_agente_avatar_ui, prompts_agentes_painel_agente_painel, prompts_agentes_integrador_agente_integrador [EXTRACTED 1.00]
- **Ecossistema dos 8 Estados do Avatar** — contracts_contratos_estado_do_avatar, prompt_mel_completo_personagem_mel, assets_mel_readme_svg_mel_base_e_estados_do_avatar, prompts_agentes_avatar_ui_agente_avatar_ui [INFERRED 0.90]
- **Controles de Segurança e Allowlists** — contracts_contratos_allowlist_de_aplicativos, contracts_contratos_allowlist_de_comandos, prompt_mel_completo_regras_gerais_de_seguranca, contracts_contratos_ferramenta_executar_comando [INFERRED 0.85]
- **Ciclo de Vida do Projeto (Fases 1-6)** — relatorios_fase-1_relatorio_fase_1, relatorios_fase-2_relatorio_fase_2, relatorios_fase-3_relatorio_fase_3, relatorios_fase-4_relatorio_fase_4, relatorios_fase-5_relatorio_fase_5, relatorios_final_relatorio_final [EXTRACTED 0.95]
- **Pipeline de Voz STT → TTS → LipSync** — relatorios_fase-3_voz, src_nucleo_personagem_system_prompt, src_ui_readme_integracao_barramento [INFERRED 0.85]
- **Sistema de 8 Estados do Avatar** — src_nucleo_personagem_estados, src_ui_readme_estados_avatar, src_ui_readme_transicoes_animacoes [EXTRACTED 0.95]
- **Maquina de estados do avatar Mel (8 estados)** — concept_estado_idle, concept_estado_ouvindo, concept_estado_pensando, concept_estado_falando, concept_estado_feliz, concept_estado_confusa, concept_estado_alerta, concept_estado_dormindo [INFERRED 0.85]
- **Sistema lip sync / visema** — concept_visema_lipsync, concept_controlador_avatar, assets_avatar_boca_aberta_imagem, assets_avatar_boca_fechada_imagem, assets_avatar_boca_meio_imagem [INFERRED 0.70]

## Communities (79 total, 42 thin omitted)

### Community 0 - "Tauri UI Framework"
Cohesion: 0.07
Nodes (16): @tauri-apps/api, @tauri-apps/cli, dependencies, @tauri-apps/api@^2.0.0, description, devDependencies, @tauri-apps/cli@^2.0.0, name (+8 more)

### Community 1 - "Ferramentas Interface & Políticas"
Cohesion: 0.07
Nodes (20): executar_ferramenta(), AcaoStatus, _get_politica_app(), _get_politica_comando(), PoliticaApp, PoliticaCapturaTela, PoliticaComando, _coletar_eventos() (+12 more)

### Community 2 - "Escrever Arquivo Ações"
Cohesion: 0.08
Nodes (9): EscreverArquivo, _get_politica_escrita(), PoliticaEscrita, validar_app(), validar_caminho_escrita(), validar_comando(), validar_tamanho_arquivo(), TestEscreverArquivo (+1 more)

### Community 3 - "Abrir App Ações"
Cohesion: 0.12
Nodes (5): AbrirApp, ExecutarComando, TestAbrirApp, TestExecutarComando, TestSegurancaShell

### Community 4 - "Relatórios Fase 1"
Cohesion: 0.08
Nodes (32): Assets-base assets/mel/ (9 SVGs + README), Contratos Compartilhados, Ferramentas src/ferramentas/ (acoes, interface, politicas), Núcleo src/nucleo/ (barramento, loop, personagem), Plano do Projeto PLANO.md, Relatório da Fase 1 — Estrutura, Contratos, Plano e Assets-base, Contratos Preenchidos (CONTRATOS.md, MUDANCAS.md), Relatório da Fase 2 — Núcleo e Ferramentas (+24 more)

### Community 5 - "Núcleo Loop Conversacional"
Cohesion: 0.11
Nodes (4): executar_ferramenta(), LoopConversacional, RespostaAPI, TestIntegracaoAvatarAgente

### Community 6 - "Painel App & Testes"
Cohesion: 0.11
Nodes (13): formatar_tempo(), formatarHora(), criar_logs_simulados(), executar_todos_testes(), test_api_endpoints(), test_custo_por_acao(), test_estado_mel(), test_estado_painel() (+5 more)

### Community 7 - "Avatar Boca & Áudio"
Cohesion: 0.15
Nodes (16): boca_de_nivel(), envelope_de_wav(), nivel_de_amostras(), normalizar_envelope(), deslocamento_em(), nivel_demonstracao(), test_boca_abre_na_proporcao_do_nivel(), test_envelope_de_silencio_nao_abre() (+8 more)

### Community 9 - "Assets Avatar Imagens"
Cohesion: 0.14
Nodes (25): Imagem boca aberta (visema), Imagem boca fechada (visema), Imagem boca meio (visema), SVG estado alerta, SVG estado confusa, SVG estado dormindo, SVG estado falando, SVG estado feliz (+17 more)

### Community 10 - "Launcher & Cleanup"
Cohesion: 0.14
Nodes (7): cleanup(), main(), run_chat(), run_demo(), signal_handler(), start_avatar(), start_ui_server()

### Community 11 - "Voz LipSync Generator"
Cohesion: 0.16
Nodes (3): LipSyncGenerator, TestEdgeCases, TestLipSyncGenerator

### Community 13 - "Voz Testes TTS Manager"
Cohesion: 0.15
Nodes (3): TestTTSManager, TTSBackend, TTSManager

### Community 14 - "Painel App Flask"
Cohesion: 0.16
Nodes (10): api_dados(), api_estado_mel(), api_pausar(), calcular_custo_estimado(), index(), ler_logs_acoes(), obter_acao_atual(), test_obter_acao_atual() (+2 more)

### Community 16 - "Avatar Janela Tkinter"
Cohesion: 0.15
Nodes (9): abrir_janela(), _aplicar_tint(), campo(), deformar(), _dist_seg(), _eixos(), main(), _sstep() (+1 more)

### Community 17 - "Barramento Eventos Modelos"
Cohesion: 0.10
Nodes (6): EventoAcao, EventoEstado, EventoFala, criar_loop(), definir_estado_avatar(), iniciar_janela()

### Community 18 - "Ferramentas Interface Parâmetros"
Cohesion: 0.16
Nodes (6): listar_ferramentas(), obter_ferramenta(), ParametrosAbrirApp, ParametrosEscreverArquivo, ParametrosExecutarComando, TestInterface

### Community 19 - "Voz LipSync Data JSON"
Cohesion: 0.16
Nodes (4): carregar_lipsync_json(), LipSyncData, salvar_lipsync_json(), TestLipSyncData

### Community 22 - "Avatar Boca Estado"
Cohesion: 0.19
Nodes (8): definir_falando(), definir_nivel_boca(), _gravar(), _ler(), notificar_audio(), obter_cor_estado(), obter_nivel_boca(), test_definir_falando_e_nivel()

### Community 23 - "Apagar Arquivo Ações"
Cohesion: 0.21
Nodes (3): ApagarArquivo, TestApagarArquivo, TestStatusAcoes

### Community 24 - "Voz Testes TTS Global"
Cohesion: 0.14
Nodes (5): TestTTSGlobalFunctions, _avisar_boca(), inicializar_pyttsx3(), obter_tts_manager(), sintetizar_fala()

### Community 25 - "Ferramenta Base Interface"
Cohesion: 0.12
Nodes (3): FerramentaBase, registrar_ferramenta(), on_acao()

### Community 29 - "Voz Testes Mock STT/TTS"
Cohesion: 0.16
Nodes (6): mock_stt_adapter(), mock_tts_adapter(), sample_wav(), sample_wav_with_tone(), temp_dir(), TestSTTBackend

### Community 30 - "Capturar Tela Ações"
Cohesion: 0.23
Nodes (3): CapturarTela, _get_politica_captura_tela(), TestCapturarTela

### Community 31 - "Núcleo Barramento Global"
Cohesion: 0.19
Nodes (3): emitir_estado_global(), EstadoAvatar, TipoEvento

### Community 32 - "Voz STT Manager"
Cohesion: 0.17
Nodes (4): obter_stt_manager(), STTBackend, transcrever_audio(), TestSTTGlobalFunctions

### Community 33 - "Contratos & Plano Projeto"
Cohesion: 0.22
Nodes (14): Barramento de Eventos, Log de Auditoria acoes.jsonl, Fases do Projeto (PLANO.md), Ponto Único de Aprovação, Agente Avatar/UI, Agente Ferramentas, Agente Integrador, Agente Núcleo (+6 more)

### Community 34 - "Avatar Boca Rationale"
Cohesion: 0.15
Nodes (5): _ler_estado(), obter_estado_avatar(), estado_demonstracao(), JanelaMel, _lerp_cor()

### Community 35 - "NVIDIA Modelos"
Cohesion: 0.19
Nodes (4): ConfigModelo, listar_modelos_disponiveis(), ModeloNVIDIA, obter_config_tarefa()

### Community 36 - "Ferramentas Ações Registro"
Cohesion: 0.18
Nodes (4): _registrar_acao(), ParametrosApagarArquivo, ParametrosLerArquivo, TestRegistrarAcao

### Community 38 - "Avatar Processo Janela"
Cohesion: 0.24
Nodes (3): fechar_janela(), iniciar_janela(), TestProcessoAvatar

### Community 39 - "Ferramentas Testes Mock"
Cohesion: 0.25
Nodes (5): ParametrosCapturarTela, mock_politicas(), reset_log_file(), temp_dir(), temp_mel_dir()

### Community 43 - "Voz STT Segmentos"
Cohesion: 0.27
Nodes (4): ResultadoSTT, SegmentoTranscricao, TestResultadoSTT, TestSegmentoTranscricao

### Community 44 - "Voz LipSync Geração"
Cohesion: 0.25
Nodes (3): gerar_lipsync_audio(), gerar_lipsync_texto(), TestLipSyncConvenienceFunctions

### Community 48 - "Avatar Boca Estado Demo"
Cohesion: 0.33
Nodes (3): definir_estado_avatar(), _gravar_estado(), definir_estado_demo()

### Community 51 - "Contratos Allowlist Segurança"
Cohesion: 0.40
Nodes (5): Allowlist de Aplicativos, Allowlist de Comandos, Ferramenta abrir_app, Ferramenta executar_comando, Regras Gerais de Segurança

### Community 52 - "Ferramenta Base Executar"
Cohesion: 0.50
Nodes (4): SVG mel-base e estados do avatar, Estado do Avatar (enum), Evento de Estado, Personagem Mel

### Community 57 - "Voz Testes Backend TTS"
Cohesion: 0.67
Nodes (3): API Endpoints do Painel (GET /, GET /api/dados, POST /api/pausar, POST /api/estado_mel), Funcionalidades do Painel (Ação Atual, Histórico, Saída ao Vivo, Estado da Mel, Custo Estimado, Pausa Geral), Painel da Mel - Acompanhamento em Tempo Real

## Ambiguous Edges - Review These
- `Visema / sincronia labial (lip sync)` → `Imagem boca aberta (visema)`  [AMBIGUOUS]
  assets/avatar/boca-aberta.jpg · relation: represents
- `Visema / sincronia labial (lip sync)` → `Imagem boca fechada (visema)`  [AMBIGUOUS]
  assets/avatar/boca-fechada.jpg · relation: represents
- `Visema / sincronia labial (lip sync)` → `Imagem boca meio (visema)`  [AMBIGUOUS]
  assets/avatar/boca-meio.jpg · relation: represents

## Knowledge Gaps
- **53 isolated node(s):** `Agente Relatórios`, `Evento de Estado`, `Evento de Fala`, `Evento de Ação`, `Ferramenta abrir_app` (+48 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 425 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **42 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `TTSBackend` connect `Voz Testes TTS Manager` to `Núcleo Loop Conversacional`, `Voz Testes Mock TTS`, `Voz Testes Resultado TTS`, `Barramento Eventos Modelos`, `Voz TTS Pyttsx3 Adapter`, `Voz Testes TTS Global`, `Contratos Eventos Estado/Fala`, `Voz Testes Mock STT/TTS`?**
  _High betweenness centrality (0.044) - this node is a cross-community bridge._
- **Are the 7 inferred relationships involving `LoopConversacional` (e.g. with `BarramentoEventos` and `EstadoAvatar`) actually correct?**
  _`LoopConversacional` has 7 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Agente Relatórios`, `Evento de Estado`, `Evento de Fala` to the rest of the system?**
  _53 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Tauri UI Framework` be split into smaller, more focused modules?**
  _Cohesion score 0.06885245901639345 - nodes in this community are weakly interconnected._
- **Why does `LipSyncGenerator` connect `Voz LipSync Generator` to `Voz LipSync Analise`, `Voz LipSync Frames`, `Voz LipSync Geração`, `Voz Testes Integração Mock`, `Voz Testes Mock STT/TTS`?**
  _High betweenness centrality (0.035) - this node is a cross-community bridge._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `Visema / sincronia labial (lip sync)` and `Imagem boca aberta (visema)`?**
  _Edge tagged AMBIGUOUS (relation: represents) - confidence is low._
- **What is the exact relationship between `Visema / sincronia labial (lip sync)` and `Imagem boca fechada (visema)`?**
  _Edge tagged AMBIGUOUS (relation: represents) - confidence is low._