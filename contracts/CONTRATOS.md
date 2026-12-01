# Contratos compartilhados da Mel

Documento normativo entre os agentes. Qualquer mudança deve ser registrada em `contracts/MUDANCAS.md`.

---

## 1. Estados do avatar

Enum obrigatório (valores exatos, minúsculos):

| Estado | Significado |
|---|---|
| `idle` | Repouso com respiração e piscada |
| `ouvindo` | Captando áudio / entrada |
| `pensando` | Processando no núcleo |
| `falando` | Reproduzindo fala (com lip sync) |
| `feliz` | Sucesso / feedback positivo |
| `confusa` | Erro ou ambiguidade |
| `alerta` | Atenção / confirmação necessária |
| `dormindo` | Inativa / pausada |

Implementação de referência: `src/nucleo/barramento.py` → `EstadoAvatar`.

---

## 2. Eventos do barramento (JSON)

Todos os eventos são objetos JSON em português nas chaves de negócio definidas abaixo. O barramento (`src/nucleo/barramento.py`) é thread-safe e mantém histórico de até 1000 eventos.

### 2.1 Evento de estado

```json
{"tipo": "estado", "valor": "pensando"}
```

- `tipo`: sempre `"estado"`
- `valor`: um dos 8 estados da seção 1

### 2.2 Evento de fala

```json
{"tipo": "fala", "texto": "Pronto!", "audio_path": "C:/Users/.../fala.wav"}
```

- `tipo`: sempre `"fala"`
- `texto`: texto falado (pt-BR)
- `audio_path`: caminho do áudio gerado pelo TTS (pode ser `""` se ainda não houver arquivo)

### 2.3 Evento de ação

```json
{
  "tipo": "acao",
  "nome": "abrir_app",
  "status": "ok",
  "detalhe": "notepad iniciado",
  "inicio": "2026-11-30T10:15:00"
}
```

- `tipo`: sempre `"acao"`
- `nome`: nome da ferramenta (seção 3)
- `status`: `ok` | `erro` | `confirmacao` | `em_andamento`
- `detalhe`: mensagem humana ou resumo
- `inicio`: ISO 8601 (`AAAA-MM-DDTHH:MM:SS` ou com fração)

### 2.4 API do barramento

| Função | Uso |
|---|---|
| `emitir_estado(estado)` | Núcleo / Voz / Integrador |
| `emitir_fala(texto, audio_path="")` | Voz / Núcleo |
| `emitir_acao(nome, status, detalhe="")` | Ferramentas / Núcleo |
| `registrar_callback(tipo, callback)` | UI, Painel, Integrador |
| `obter_barramento()` | Singleton global |

---

## 3. Ferramentas expostas ao modelo

Interface pública: `src/ferramentas/interface.py`.  
Implementação: `src/ferramentas/acoes.py`.  
Políticas: `src/ferramentas/politicas.py`.

Toda execução grava uma linha em `logs/acoes.jsonl` (ou `~/Mel/logs/acoes.jsonl`).

| Ferramenta | Assinatura | Restrições |
|---|---|---|
| `abrir_app` | `app: str`, `args?: list[str]` | Allowlist de apps; sem `shell=True` |
| `executar_comando` | `comando: list[str]`, `cwd?`, `timeout?` | Allowlist; timeout padrão 30 s; sem `shell=True` |
| `capturar_tela` | `formato?="png"`, `arquivo_saida?`, `regiao?=(x,y,w,h)` | Formatos: png/jpg/bmp; salva em `~/Mel/capturas` |
| `ler_arquivo` | `caminho: str`, `encoding?="utf-8"`, `max_tamanho?` | Somente leitura |
| `escrever_arquivo` | `caminho`, `conteudo`, `confirmacao=False`, `sobrescrever=False` | Restrito a `~/Mel`; exige confirmação |
| `apagar_arquivo` | `caminho`, `confirmacao=False` | Restrito a `~/Mel`; exige confirmação |

### 3.1 Resultado padronizado

```json
{
  "status": "ok|erro|confirmacao|em_andamento",
  "mensagem": "...",
  "dados": {},
  "erro": null,
  "requer_confirmacao": false,
  "acao_id": "a1b2c3d4"
}
```

### 3.2 Allowlists (resumo)

- **Apps:** notepad, code, cursor, calc, explorer, chrome, msedge, firefox, python, powershell, cmd, mspaint (e variantes `.exe`).
- **Comandos:** python, pip, node, npm, git, dir/ls, echo, copy/cp, move/mv, del/rm (com args perigosos bloqueados), notepad, code, cursor, ping, etc.
- **Escrita:** extensões `.txt`, `.md`, `.json`, `.py`, `.html`, …; tamanho máximo configurável (padrão 10 MB).
- **Args proibidos:** `rm -rf`, `del /f /s /q`, `format`, `shutdown`, `curl \| sh`, etc.

---

## 4. Contratos entre agentes

| De → Para | Contrato |
|---|---|
| Núcleo → Ferramentas | Chama `obter_ferramenta(nome)` / `executar(**kwargs)`; não implementa ações |
| Núcleo → Barramento | Emite `estado` (pensando/falando/feliz/confusa) e `acao` |
| Voz → Barramento | Emite `ouvindo` ao captar; `falando` + evento `fala` ao TTS |
| Voz → UI | Lista de visemas/amplitude (lip sync) associada ao `audio_path` |
| UI → Barramento | Consome `estado`, `fala` e visemas; não executa ferramentas |
| Painel → Barramento / logs | Consome `acao` e lê `logs/acoes.jsonl` |
| Integrador → todos | Orquestra só após aprovação do Validador |

---

## 5. Log de auditoria (`acoes.jsonl`)

Uma linha JSON por registro:

```json
{
  "acao_id": "a1b2c3d4",
  "timestamp": "2026-11-30T10:15:00.123456",
  "acao": "escrever_arquivo",
  "status": "ok",
  "parametros": {"caminho": "..."},
  "resultado": {"tamanho": 12},
  "erro": null,
  "duracao_ms": 8
}
```

---

## 6. Idioma e segurança

- Comunicação, UI, logs visíveis e respostas da Mel: **português do Brasil**.
- Chave Anthropic apenas via `ANTHROPIC_API_KEY` (nunca no código).
- Testes usam mocks e pastas temporárias; nunca apagam dados reais nem usam `shell=True`.

---

## 7. Nós-ponte arquiteturais (bridge nodes)

Componentes com alto **betweenness centrality** — pontos de cruzamento entre múltiplas comunidades. Mudanças aqui propagam amplamente.

| Nó | Comunidades conectadas | Papel | Documentação |
|---|---|---|---|
| `TTSBackend` | 8 comunidades | Interface/protocol base para TTS (Pyttsx3, Mock, futuros Piper/Coqui) | `src/voz/tts.py` |
| `LipSyncGenerator` | 5 comunidades | Pipeline STT→TTS→Visema; gera frames de lip sync do áudio TTS | `src/voz/lipsync.py` |
| `LoopConversacional` | 7+ comunidades | Orquestrador central: NVIDIA API + tool use + barramento + TTS | `src/nucleo/loop.py` |
| `BarramentoEventos` | 6+ comunidades | Event bus thread-safe; estado, fala, ação | `src/nucleo/barramento.py` |

**Regra:** Mudanças nesses nós exigem atualização em `MUDANCAS.md` e revisão cruzada nas comunidades afetadas.

---

## 8. Visema / Lip Sync — Especificação visual

Três imagens de referência para os 3 níveis de visema (boca):

| Imagem | Nível | Uso |
|---|---|---|
| `assets/avatar/boca-fechada.jpg` | 0.0 (silêncio/consoantes fechadas) | Referência visema 0 |
| `assets/avatar/boca-meio.jpg` | 0.5 (vogais médias/consoantes abertas) | Referência visema 0.5 |
| `assets/avatar/boca-aberta.jpg` | 1.0 (vogais abertas: A, E, O) | Referência visema 1.0 |

Gerador: `LipSyncGenerator` (`src/voz/lipsync.py`) extrai envelope RMS do áudio WTS e mapeia amplitude → nível de boca (0-1) → interpola entre as 3 imagens.

Consumidor visual: `JanelaMel` (`src/avatar/janela.py`) usa `boca-fechada.jpg` como foto base; `LipSyncGenerator` gera frames de visema para sincronia labial na UI.

---

## 9. Isolamento e acoplamento

| Componente | Status | Ação necessária |
|---|---|---|
| `Tauri UI Framework` (cohesion 0.07) | **Baixa coesão** — considerar dividir em submódulos (`api`, `cli`, `menu`, `window`) | Refatorar em submódulos |
| `Evento de Estado` / `Evento de Fala` / `Evento de Ação` | **Isolados** (≤1 conexão) | Adicionar edges em `CONTRATOS.md` seção 2; conectar a `BarramentoEventos` |
| `Agente Relatórios` | **Isolado** | Verificar `prompts/agentes/relatorios.md`; adicionar edges a `Integrador` |
| `Ferramenta abrir_app` | **Isolado** | Conectar a `Contratos → Ferramentas` seção 3 |

---

## 10. Grafo de dependências — resumo

```
LoopConversacional (orchestrator)
    ├── BarramentoEventos (event bus)
    │   ├── EstadoAvatar (enum 8 estados)
    │   ├── EventoEstado / EventoFala / EventoAcao
    │   └── callbacks (UI, Painel, Integrador)
    ├── TTSBackend (protocol/interface)
    │   ├── Pyttsx3Adapter (implementação)
    │   ├── MockTTSAdapter (testes)
    │   └── TTSManager (gerencia backends)
    ├── LipSyncGenerator (pipeline visema)
    │   ├── LipSyncData (JSON frames)
    │   ├── gerar_lipsync_audio / gerar_lipsync_texto
    │   └── viseme frames (0, 0.5, 1.0) → assets/avatar/boca-*.jpg
    ├── Ferramentas (tool use loop)
    │   ├── AbrirApp / ExecutarComando / CapturarTela
    │   ├── LerArquivo / EscreverArquivo / ApagarArquivo
    │   └── Políticas (allowlists apps/comandos)
    ├── NVIDIA API (chat + function calling)
    │   ├── Modelos por tarefa (Nemotron 3 Ultra, etc.)
    │   └── Function calling schema (ferramentas)
    └── Personagem (system prompt + 8 estados + regras)
```

---

## 6. Idioma e segurança

- Comunicação, UI, logs visíveis e respostas da Mel: **português do Brasil**.
- Chave Anthropic apenas via `ANTHROPIC_API_KEY` (nunca no código).
- Testes usam mocks e pastas temporárias; nunca apagam dados reais nem usam `shell=True`.
