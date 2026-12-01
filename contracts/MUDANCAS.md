# Registro de mudanças dos contratos

- 2026-11-30 — Estrutura inicial criada; contratos aguardando definição formal na Fase 1.
- 2026-11-30 — `CONTRATOS.md` preenchido: estados do avatar, schemas de eventos (estado/fala/acao), ferramentas, allowlists, resultado padronizado, contratos entre agentes e formato de `acoes.jsonl`. Motivo: desbloquear validação transversal e integração (Fases 4–5) após Ferramentas 57/57.
- 2026-11-30 — `LoopConversacional` inicia a janela do avatar no Windows e publica `audio_path` nas respostas sintetizadas; `avatar_automatico=False` mantém execução headless. `src.main --chat` expõe o loop real e reproduz o WAV via `winsound` quando o TTS local está disponível. Motivo: integrar Avatar/UI e Voz ao ciclo real do agente sem acoplar o núcleo ao painel Tauri.
- 2026-12-01 — **Atualização baseada em análise de grafo (graphify):**
  - `CONTRATOS.md` expandido com seções 7-10: nós-ponte (TTSBackend, LipSyncGenerator, LoopConversacional, BarramentoEventos), especificação Visema/Lip Sync, isolamento/acoplamento, resumo de dependências.
  - `src/avatar/janela.py` docstring expandida: conexões explícitas das 3 imagens de boca (visema 0, 0.5, 1.0) ao LipSyncGenerator e JanelaMel.
  - `src/nucleo/loop.py` docstring expandida: todas as conexões do LoopConversacional marcadas como EXTRACTED (imports/chamadas diretas).
  - `CONTRATOS.md` seções 7-10 adicionadas: nós-ponte (TTSBackend, LipSyncGenerator, LoopConversacional, BarramentoEventos), especificação Visema/Lip Sync (3 níveis), isolamento/acoplamento (Tauri UI baixa coesão, 53 nós isolados), resumo de dependências em ASCII.
  - Identificados para correção futura: 3 edges AMBIGUOUS (visema ↔ 3 imagens boca), 176 dangling edges, 53 nós isolados, Tauri UI baixa coesão (0.07).
