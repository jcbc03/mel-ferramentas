# Registro de mudanças dos contratos

- 2026-11-30 — Estrutura inicial criada; contratos aguardando definição formal na Fase 1.
- 2026-11-30 — `CONTRATOS.md` preenchido: estados do avatar, schemas de eventos (estado/fala/acao), ferramentas, allowlists, resultado padronizado, contratos entre agentes e formato de `acoes.jsonl`. Motivo: desbloquear validação transversal e integração (Fases 4–5) após Ferramentas 57/57.
- 2026-11-30 — `LoopConversacional` inicia a janela do avatar no Windows e publica `audio_path` nas respostas sintetizadas; `avatar_automatico=False` mantém execução headless. `src.main --chat` expõe o loop real e reproduz o WAV via `winsound` quando o TTS local está disponível. Motivo: integrar Avatar/UI e Voz ao ciclo real do agente sem acoplar o núcleo ao painel Tauri.
