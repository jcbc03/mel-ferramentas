# Mel — Assistente Virtual para Windows

Assistente virtual em português do Brasil com avatar animado, voz local (TTS), ferramentas de sistema e integração completa via barramento de eventos.

---

## 🚀 Início Rápido (Produção)

### Executável Standalone (Windows)
```powershell
# Baixe o executável da release ou build local:
./dist/Mel.exe --demo todos      # Demo de integração
./dist/Mel.exe --demo calculadora # Demo abrir calculadora
./dist/Mel.exe --chat             # Modo chat interativo (precisa ANTHROPIC_API_KEY)
```

### Desenvolvimento (Python)
```powershell
# Pré-requisitos
pip install -r requirements.txt

# Demo de integração mock (sem API key)
python -m src.main --demo todos

# Modo chat completo
$env:ANTHROPIC_API_KEY="sua_chave_aqui"
python -m src.main --chat

# Avatar standalone (visual + lip sync)
python -m src.avatar.janela --demo

# Servidor UI local (Tauri-like)
python run_mel.py --ui
# Acesse http://localhost:8080
```

---

## 📦 Build de Produção

### Executável Windows (.exe)
```powershell
pip install pyinstaller
pyinstaller mel.spec --clean
# Resultado em ./dist/Mel.exe (~50MB)
```

### Instalador (opcional)
```powershell
# Com Inno Setup ou NSIS empacotando ./dist/Mel.exe + assets/
```

---

## 🎯 Componentes

| Componente | Tecnologia | Status |
|------------|------------|--------|
| **Núcleo** | Python + Anthropic API | ✅ |
| **Ferramentas** | Python (subprocess, mss, etc) | ✅ 57 testes |
| **Voz (TTS)** | pyttsx3 (local, offline) | ✅ 51 testes |
| **Avatar** | Tkinter + Mesh Deformation + Foto | ✅ 16 testes |
| **Painel** | FastAPI + polling JSONL | ✅ 11 testes |
| **Integração** | Barramento de eventos thread-safe | ✅ 3 testes |

---

## 🎭 8 Estados do Avatar

| Estado | Cor | Ícone | Trigger |
|--------|-----|-------|---------|
| `idle` | 🟡 Mel | — | Aguardando |
| `ouvindo` | 🔵 Azul | 🎧 | STT ativo |
| `pensando` | 🟣 Roxo | 💭 | LLM processando |
| `falando` | 🔴 Vermelho | 💬 | TTS reproduzindo |
| `feliz` | 🟢 Verde | 😊 | Sucesso |
| `confusa` | 🟠 Laranja | ❓ | Erro/ não entendeu |
| `alerta` | 🔴 Vermelho | ⚠️ | Confirmação perigosa |
| `dormindo` | 🟣 Roxo escuro | 💤 | Standby |

**Transições:** 300ms easing (cubic-bezier)  
**Lip Sync:** RMS envelope do WAV (30 FPS)  
**Respiração:** Contínua (exceto dormindo)  
**Piscada:** Aleatória 3-6s (exceto dormindo)

---

## 🌀 Avatar 360° (Planejado — `relatorios/plano_avatar_360.md`)

**Objetivo:** Rotação completa 360° horizontal (yaw) e vertical (pitch) via **mouse drag**.

| Item | Detalhe |
|------|---------|
| **Arquitetura** | Mesh 3D simulado no Tkinter (Opção A) — sem nova dependência |
| **Novo módulo** | `src/avatar/malha3d.py` — esfera UV + rotação + projeção MESH |
| **Refatoração** | `src/avatar/janela.py` — mouse bindings + interpolação + animações |
| **Asset crítico** | `assets/avatar/boca-fechada.jpg` → **equirectangular 2:1** (360°×180°) |
| **Controles** | Drag = rotacionar • Scroll = zoom (opcional) • Duplo-clique = reset frente |
| **Animações** | Respiração + boca + estados mantidos sobre rotação 3D |
| **Tempo estimado** | 15-23h (2-4 dias) |

### Pipeline Técnico
```
Imagem equirectangular (UV) 
    → Rotação esfera (yaw/pitch) 
    → Projeção ortográfica 2D 
    → Malha MESH (Pillow) 
    → + Deformação respiração/boca 
    → + Tint estado 
    → Frame final (30 FPS)
```

### Decisões Pendentes
- [ ] Asset 360°: Blender / Stable Diffusion / asset store / foto 360°?
- [ ] Zoom (scroll): incluir?
- [ ] Auto-rotação no `--demo`: sim/não?
- [ ] Reset duplo-clique: voltar para frente?

---

## 🔧 Arquitetura

```
src/main.py (Integrador)
    │
    ├─► src/nucleo/loop.py          # Loop conversacional + tool use
    │       │
    │       ├─► src/ferramentas/    # Abrir app, cmd, arquivo, tela
    │       │
    │       ├─► src/voz/tts.py      # pyttsx3 + envelope RMS
    │       │
    │       └─► src/nucleo/barramento.py  # Eventos: estado, fala, ação
    │
    ├─► src/avatar/janela.py        # Tkinter + Mesh deformation
    │       │
    │       └─► src/avatar/boca.py  # Estado compartilhado (temp file)
    │
    └─► src/painel/app.py           # FastAPI + WebSocket (opcional)
```

**Barramento de Eventos** (thread-safe, in-memory + temp file sync):
- `estado`: `idle | ouvindo | pensando | falando | feliz | confusa | alerta | dormindo`
- `fala`: `{texto, audio_path}`
- `acao`: `{nome, status, detalhe, inicio}`

---

## 🧪 Testes

```powershell
# Todos os testes (148)
python -m pytest src/ -v

# Por módulo
python -m pytest src/nucleo/ src/ferramentas/ src/voz/ src/avatar/ src/painel/ -v

# Integração E2E
python -m pytest src/test_integracao.py -v
```

---

## 📁 Estrutura

```
mel/
├── assets/
│   ├── avatar/           # Fotos JPG (boca fechada/meio/aberta)
│   └── mel/              # SVGs vetoriais (referência)
├── contracts/            # CONTRATOS.md + MUDANCAS.md
├── dist/                 # Executável PyInstaller
├── logs/                 # acoes.jsonl (painel)
├── src/
│   ├── avatar/           # Tkinter mesh + lip sync
│   ├── ferramentas/      # 5 ferramentas + políticas
│   ├── nucleo/           # Loop + barramento + personagem
│   ├── painel/           # FastAPI + polling
│   ├── voz/              # TTS + lip sync
│   ├── ui/               # Tauri 2 + SVG (dev)
│   └── main.py           # Integrador CLI
├── mel.spec              # PyInstaller spec
├── run_mel.py            # Launcher unificado
├── PLANO.md
├── AGENTES.md
└── README.md
```

---

## ⚙️ Configuração

### Variáveis de Ambiente
```powershell
$env:ANTHROPIC_API_KEY="sk-ant-..."     # Obrigatório para chat real
$env:MEL_TTS_BACKEND="pyttsx3"          # pyttsx3 | mock
$env:MEL_AVATAR_MODE="tkinter"          # tkinter | tauri
```

### Allowlist Ferramentas (`src/ferramentas/politicas.py`)
```python
APPS_PERMITIDOS = {"calc", "calc.exe", "calculator", "notepad", "echo"}
COMANDOS_PERMITIDOS = {"echo", "python"}
```

---

## 🌐 Servidor Local (UI Web)

```powershell
# Terminal 1: UI Server
python run_mel.py --ui
# http://localhost:8080

# Terminal 2: Avatar + Backend
python run_mel.py --avatar

# Ou tudo junto
python run_mel.py --all
```

**API UI Server:**
- `GET  /api/health` — Health check
- `GET  /api/estado` — Estado atual
- `POST /api/estado` — `{estado: "falando"}`
- `POST /api/fala` — `{texto, audio_path}`
- `POST /api/visemes` — `{payload: [...frames...]}`

---

## 📋 Próximos Passos

- [ ] **Avatar 360°** — Mesh 3D + Mouse Drag (`relatorios/plano_avatar_360.md`)
- [ ] Piper TTS (voz neural local)
- [ ] Build Tauri 2 nativo (requer Rust + MSVC/MinGW)
- [ ] System Tray + persistência posição
- [ ] Multi-monitor support
- [ ] Tema escuro/claro automático
- [ ] Testes Playwright (UI)

---

## 📄 Licença

Projeto interno — Unique Rubber Technologies LTDA.

---

**Desenvolvido com:** Python 3.12, Tkinter, PyInstaller, pyttsx3, Anthropic SDK.