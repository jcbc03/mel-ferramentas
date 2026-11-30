# Mel Avatar/UI — Documentação dos Estados

Este documento descreve os 8 estados do avatar da Mel, suas características visuais, transições e comportamentos.

---

## Visão Geral

O avatar é um overlay transparente, sempre no topo, arrastável, com controles de silenciar e pausar. Implementado com **Tauri 2** (Rust + WebView) para leveza, performance nativa e binário único.

### Escolha: Tauri vs Electron

| Critério | Tauri | Electron |
|----------|-------|----------|
| Tamanho do binário | ~3-5 MB | ~80-120 MB |
| Memória (RAM) | ~30-50 MB | ~150-300 MB |
| Startup | < 100ms | ~1-2s |
| WebView | Sistema (WebView2/GTK/WebKit) | Chromium empacotado |
| Segurança | Sandbox nativo, CSP rigoroso | Requer configuração extra |
| Licença | MIT/Apache-2.0 | MIT |
| Ecossistema Rust | Acesso a crates nativos | Node.js only |

**Decisão: Tauri 2** — binário leve, transparência nativa no Windows, always-on-top confiável, menor superfície de ataque.

---

## Estados do Avatar

### 1. idle — Neutro / Aguardando
- **Cores**: Amarelo suave (#FFF8E7 → #FFE4B5), borda dourada
- **Olhos**: Azuis (#4A90D9), abertos, piscada aleatória 3-6s
- **Boca**: Neutra, leve curva
- **Sobrancelhas**: Relaxadas
- **Animação**: Respiração contínua (4s ease-in-out)
- **Uso**: Estado padrão quando aguardando interação

### 2. ouvindo — Captando áudio
- **Cores**: Azul claro (#E8F5FF → #B8E0FF), borda azul
- **Olhos**: Azuis, atentos
- **Boca**: Levemente aberta (pronta para falar)
- **Sobrancelhas**: Levemente arqueadas (interesse)
- **Extra**: Ondas sonoras animadas à direita da cabeça
- **Uso**: STT ativo, microfone captando

### 3. pensando — Processando
- **Cores**: Roxo claro (#F0E8FF → #D8C8FF), borda roxa
- **Olhos**: Roxos (#9B59D6), olhar para \"cima\"
- **Boca**: Reta, concentrada
- **Sobrancelhas**: Assimétricas (uma arqueada, uma baixa)
- **Extra**: Bolha de pensamento com \"?\" no canto superior direito
- **Uso**: LLM processando, ferramentas executando

### 4. alando — Respondendo (TTS ativo)
- **Cores**: Rosa claro (#FFE8E8 → #FFC8C8), borda vermelha
- **Olhos**: Vermelhos (#E74C3C), expressivos
- **Boca**: **Animada via visemas** (lip sync), aberta conforme fonema
- **Dentes**: Visíveis em vogais abertas (AA, E, O)
- **Sobrancelhas**: Levemente arqueadas
- **Extra**: Barras de equalizador animadas (indicador de voz)
- **Uso**: TTS reproduzindo, lip sync ativo

### 5. eliz — Sucesso / Positivo
- **Cores**: Verde claro (#E8FFE8 → #C8FFC8), borda verde
- **Olhos**: Verdes (#27AE60), brilhantes
- **Boca**: Sorriso largo (curva para cima)
- **Sobrancelhas**: Arqueadas para cima (alegria)
- **Extra**: Bochechas coradas pulsando
- **Uso**: Tarefa concluída, feedback positivo

### 6. confusa — Erro / Não entendeu
- **Cores**: Laranja claro (#FFF0E8 → #FFE0C8), borda laranja
- **Olhos**: Laranjas (#F39C12)
- **Boca**: Torta/assimétrica (dúvida)
- **Sobrancelhas**: Assimétricas (uma alta, uma baixa)
- **Extra**: Interrogação \"?\" grande animada no topo (rotação + pulso)
- **Uso**: STT falhou, intent não reconhecida, erro de ferramenta

### 7. lerta — Atenção / Urgente
- **Cores**: Vermelho claro (#FFE8E8 → #FFB8B8), borda vermelha forte
- **Olhos**: Vermelhos (#E74C3C), bem abertos
- **Boca**: Linha reta tensa
- **Sobrancelhas**: Muito arqueadas (surpresa/urgência)
- **Extra**: Exclamação \"!\" vermelha pulsante no topo
- **Uso**: Confirmação perigosa, bateria baixa, erro crítico

### 8. dormindo — Inativa / Standby
- **Cores**: Azul-roxo claro (#E8E8FF → #C8C8FF), borda roxa
- **Olhos**: Roxos (#8E44AD), **fechados** (pupila achatada ry=2)
- **Boca**: Relaxada, fina
- **Sobrancelhas**: Curvadas para baixo (relaxadas)
- **Brilhos**: Desligados (opacity 0)
- **Extra**: \"Zzz\" animado flutuando (opacidade + translate Y)
- **Respiração**: **Pausada** (sem animação de scale)
- **Piscada**: **Desativada**
- **Uso**: Modo economia, usuário ausente, pausa longa

---

## Transições e Animações

### Easing Padronizado
- **Duração**: 200-400ms (padrão 300ms)
- **Curva**: cubic-bezier(0.4, 0, 0.2, 1) (Material Design standard)
- **Propriedades animadas**: ill, stroke, d (path), 	ransform, opacity, stroke-width

### Respiração Contínua
- **Estados**: Ativa em todos exceto dormindo
- **Duração**: 4s (ease-in-out infinite)
- **Escala**: 1.0 → 1.015 → 1.0
- **Translate Y**: 0 → -2px → 0
- **Origem**: Centro do corpo (200, 380)

### Piscada Aleatória
- **Intervalo**: 3-6 segundos (uniforme)
- **Duração**: 150ms
- **Curva**: ease-in-out (scaleY 1 → 0.05 → 1)
- **Estados**: Ativa em todos exceto dormindo
- **Ambos os olhos**: Sincronizados

### Lip Sync (Visemas)
- **FPS**: 30
- **Visemas suportados**: sil, PP, FF, DD, kk, CH, SS, NN, RR, AA, E, I, O, U
- **Amplitude**: 0.0-1.0 (controla abertura da boca)
- **Transição**: Suave entre frames (requestAnimationFrame)
- **Fonte**: Agente Voz (lipsync.py) via evento isemes

---

## Controles

| Controle | Ação | Tecla | Persistência |
|----------|------|-------|--------------|
| **Silenciar** | Mute/unmute TTS | M | Sessão |
| **Pausar** | Pausa animações + eventos | Espaço | Sessão |
| **Fechar** | Esconde janela (tray) | ESC | - |
| **Arrastar** | Move overlay | Mouse/Touch | Posição salva |

### Indicadores Visuais
- **Tooltip de estado**: Aparece no hover (topo central)
- **Botões ativos**: Fundo dourado (#FFD700) quando ligados
- **Hover controles**: Opacidade 0 → 1 (300ms)

---

## Integração com Barramento (Núcleo)

### Eventos Consumidos
`json
// Mudança de estado
{"tipo": "estado", "valor": "pensando"}

// Fala com texto e áudio opcional
{"tipo": "fala", "texto": "Olá!", "audio_path": "..."}

// Visemas para lip sync (array de frames)
{"tipo": "visemas", "payload": [
  {"tempo": 0.0, "visema": "sil", "amplitude": 0.0, "fonema": "", "palavra": ""},
  {"tempo": 0.1, "visema": "AA", "amplitude": 0.8, "fonema": "a", "palavra": "Olá"}
]}
`

### Eventos Emitidos (via Tauri invoke)
`ust
// Controles
invoke(\"set_muted\", { muted: true });
invoke(\"set_paused\", { paused: false });
`

---

## Acessibilidade

- **prefers-reduced-motion**: Desativa todas as animações (respiração, piscada, transições, lip sync)
- **ARIA labels**: Todos os botões têm ria-label em PT-BR
- **Contraste**: Cores testadas para WCAG AA
- **Foco visível**: Outline dourado 2px nos controles

---

## Estrutura de Arquivos

`
src/ui/
├── src-tauri/
│   ├── Cargo.toml
│   ├── tauri.conf.json
│   └── src/main.rs
├── src/
│   ├── index.html
│   ├── styles/main.css
│   └── components/avatar.js
├── assets/ (copiados para assets/mel/)
│   ├── idle.svg, ouvindo.svg, pensando.svg, falando.svg
│   ├── feliz.svg, confusa.svg, alerta.svg, dormindo.svg
│   └── mel-base.svg
├── package.json
└── README.md (este arquivo)
`

---

## Testes / Demonstração

### Modo Standalone (sem Tauri)
Abra src/ui/src/index.html diretamente no navegador. O avatar cicla automaticamente pelos 8 estados a cada 4s e simula lip sync no estado alando.

### Teclas de Teste Rápido
| Tecla | Estado |
|-------|--------|
| 1 | idle |
| 2 | ouvindo |
| 3 | pensando |
| 4 | falando |
| 5 | feliz |
| 6 | confusa |
| 7 | alerta |
| 8 | dormindo |

### Console API
`javascript
// Acesse via DevTools
window.melAvatar.setState('falando');
window.melAvatar.toggleMudo();
window.melAvatar.togglePausar();

// Gerar lip sync customizado
const gen = new window.LipSyncGenerator();
const data = gen.gerar_do_texto('Texto personalizado para teste', 2.5);
window.melAvatar.setVisemes(data.frames);
`

---

## Pendências / Melhorias Futuras

- [ ] Ícones de bandeja (tray) personalizados (.ico, .icns, .png)
- [ ] Persistência de posição da janela (localStorage / Tauri store)
- [ ] Suporte a múltiplos monitores (remember position per screen)
- [ ] Tema escuro/claro automático (prefers-color-scheme)
- [ ] Animações de transição entre estados mais elaboradas (morphing SVG)
- [ ] Integração real com barramento Tauri (event listen nativo)
- [ ] Testes automatizados (Playwright / Vitest)
- [ ] Documentação de API para outros agentes