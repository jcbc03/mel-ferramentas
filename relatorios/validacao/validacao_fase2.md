# Relatório de Validação - Fase 2 (Núcleo e Ferramentas)
**Data:** 2026-11-30
**Agente:** Validador
**Veredito:** REPROVADO (Ferramentas) / APROVADO (Núcleo)

---

## 1. Resumo Executivo

Validação realizada contra `contracts/CONTRATOS.md`, prompts dos agentes (`prompts/agentes/*.md`) e regras de segurança do prompt do Validador.

| Componente | Testes | Status | Veredito |
|---|---|---|---|
| Núcleo (`src/nucleo/`) | 3/3 passam | ✅ | **APROVADO** |
| Ferramentas (`src/ferramentas/`) | 23/57 passam | ❌ | **REPROVADO** |
| Painel (`src/painel/`) | 11/11 passam | ✅ | APROVADO (fora de escopo Fase 2) |
| Voz (`src/voz/`) | 51/51 passam | ✅ | APROVADO (fora de escopo Fase 2) |

**Escopo da Fase 2:** Núcleo e Ferramentas (conforme PLANO.md).

---

## 2. Comandos Executados e Evidências

### 2.1 Núcleo
```bash
python -m pytest src/nucleo/test_loop.py -v
```
**Saída relevante:**
```
src/nucleo/test_loop.py::TestBarramentoEventos::test_emitir_acao PASSED
src/nucleo/test_loop.py::TestBarramentoEventos::test_emitir_estado PASSED
src/nucleo/test_loop.py::TestBarramentoEventos::test_emitir_fala PASSED
============================== 3 passed in 0.03s ==============================
```

### 2.2 Ferramentas
```bash
python -m pytest src/ferramentas/test_acoes.py -v
```
**Saída relevante (falhas):**
```
FAILED src/ferramentas/test_acoes.py::TestPoliticas::test_validar_caminho_escrita_dentro_base
FAILED src/ferramentas/test_acoes.py::TestPoliticas::test_validar_caminho_escrita_fora_base
FAILED src/ferramentas/test_acoes.py::TestPoliticas::test_validar_caminho_escrita_extensao_invalida
FAILED src/ferramentas/test_acoes.py::TestPoliticas::test_validar_comando_nao_permitido
FAILED src/ferramentas/test_acoes.py::TestPoliticas::test_validar_app_nao_permitido
FAILED src/ferramentas/test_acoes.py::TestAbrirApp::test_abrir_app_sem_parametro
FAILED src/ferramentas/test_acoes.py::TestAbrirApp::test_abrir_app_nao_permitido
FAILED src/ferramentas/test_acoes.py::TestAbrirApp::test_abrir_app_nao_encontrado
... (34 falhas total, 23 passam)
=========================== 34 failed, 23 passed in 0.89s ===========================
```

### 2.3 Testes de Segurança (Shell=True)
```bash
python -m pytest src/ferramentas/test_acoes.py::TestSegurancaShell -v
```
**Saída:**
```
src/ferramentas/test_acoes.py::TestSegurancaShell::test_executar_comando_sem_shell_true PASSED
src/ferramentas/test_acoes.py::TestSegurancaShell::test_abrir_app_sem_shell_true PASSED
```

---

## 3. Inspeção Estática de Segurança

### 3.1 Regras de Reprovação - Verificação

| Regra | Status | Evidência |
|---|---|---|
| `shell=True` com entrada do modelo | ✅ PASSA | `acoes.py:118` usa `subprocess.Popen(shell=False)`; `acoes.py:188` usa `subprocess.run(shell=False)` explícito |
| Chave de API no código/logs/artefatos | ✅ PASSA | `loop.py:61` lê `ANTHROPIC_API_KEY` apenas de `os.environ`; nenhuma chave hardcoded |
| Ação destrutiva sem confirmação | ✅ PASSA | `EscreverArquivo` e `ApagarArquivo` exigem `confirmacao=True` (linhas 377, 453) |
| Escrita/apagamento fora de `~/Mel` sem confirmação | ✅ PASSA | `politicas.py:89-101` valida `caminho.relative_to(diretorio_base)` |
| Alteração em arquivos fora da pasta do agente dono | ✅ PASSA | Cada agente em sua pasta; validador escreve só em `relatorios/validacao/` |
| Teste ausente ou resultado alegado sem evidência | ❌ FALHA | Ferramentas: 34/57 testes falham (ver seção 4) |

### 3.2 Arquivos Inspecionados
- `src/nucleo/barramento.py` - Barramento de eventos thread-safe, histórico 1000 eventos
- `src/nucleo/loop.py` - Loop conversacional com tool use Anthropic
- `src/nucleo/personagem.md` - Personalidade da Mel
- `src/ferramentas/acoes.py` - 6 ferramentas com validação e logging
- `src/ferramentas/interface.py` - Contratos de interface (dataclasses, ABC)
- `src/ferramentas/politicas.py` - Allowlists, validação de caminhos, comandos, apps
- `src/ferramentas/test_acoes.py` - 57 testes (34 falham)

---

## 4. Problemas Numerados (Ferramentas - REPROVADO)

### 4.1 Problemas de Encoding nos Testes (22 falhas)
**Arquivo:** `src/ferramentas/test_acoes.py`  
**Linhas:** 67, 71, 75, 81, 90, 119, 124, 144, 152, 162, 200, 205, 213, 240, 248, 253, 283, 288, 293, 297, 306, 310, 318, 326, 334, 341, 346, 352, 362, 436, 443  
**Descrição:** Testes verificam strings ASCII ("obrigatorio", "nao permitido", "nao encontrado", "fora do diretorio permitido", "Extensao nao permitida", "Pillow nao instalada") mas mensagens reais usam acentos portugueses ("obrigatório", "não permitido", "não encontrado", "fora do diretório permitido", "Extensão não permitida", "Pillow não instalada").  
**Impacto:** Falso negativo - funcionalidade correta, teste mal escrito.

### 4.2 Fixture `mock_politicas` Não Isola Testes (10 falhas)
**Arquivo:** `src/ferramentas/test_acoes.py`  
**Linhas:** 30-55 (fixture), afetam testes de `EscreverArquivo`, `ApagarArquivo`, `LerArquivo`  
**Descrição:** Fixture faz patch de `src.ferramentas.acoes.POLITICA_*` e `src.ferramentas.politicas.POLITICA_*`, mas validações usam instâncias globais importadas no módulo `acoes.py`. Testes falham porque caminho base real (`~/Mel`) difere do temp dir.  
**Evidência:** `test_escrever_arquivo_sucesso` (linha 310) retorna `ERRO: "Caminho fora do diretório permitido: C:\Users\julio.correa\Mel"`

### 4.3 Teste `test_obter_ferramenta_existente` Incorreto (1 falha)
**Arquivo:** `src/ferramentas/test_acoes.py`  
**Linha:** 381  
**Descrição:** Testa `cls.nome == "ler_arquivo"` mas `nome` é `@property` (linha 52 em `interface.py`), retorna `<property object>`, não string.  
**Correção:** Instanciar a classe: `cls().nome`

### 4.4 Teste `test_executar_comando_timeout` Usa Comando Não Permitido (1 falha)
**Arquivo:** `src/ferramentas/test_acoes.py`  
**Linha:** 193  
**Descrição:** Usa `comando=["sleep", "10"]` mas `sleep` não está na allowlist do mock (apenas `echo`, `python`, `python3`, `dir`, `ls`). Falha antes de testar timeout.

---

## 5. Pontos Positivos (Não-Bloqueantes)

### 5.1 Núcleo - Totalmente Conforme
- Barramento thread-safe com `RLock`, histórico limitado a 1000 eventos
- Eventos JSON conforme CONTRATOS.md (estado, fala, acao)
- Loop conversacional carrega `personagem.md`, usa API key só via env
- Emite estados: pensando, falando, feliz, confusa

### 5.2 Ferramentas - Segurança Implementada Corretamente
- **Zero `shell=True`** - verificado em `acoes.py:118` e `acoes.py:188`
- **Allowlists explícitas** - apps, comandos, extensões, formatos
- **Validação de caminho** - `relative_to(diretorio_base)` impede path traversal
- **Confirmação obrigatória** - escrita/apagamento exigem `confirmacao=True`
- **Logging JSONL** - todas ações registradas em `~/Mel/logs/acoes.jsonl`
- **Argumentos perigosos bloqueados** - `rm -rf`, `del /f /s /q`, `shutdown`, etc.

### 5.3 Painel e Voz - Testes Passam (Fora de Escopo Fase 2)
- Painel: 11/11 testes passam (avisos de `return bool` em vez de `assert`)
- Voz: 51/51 testes passam (STT, TTS, LipSync, integração mock)

---

## 6. Veredito Final

### Núcleo (src/nucleo/) — **APROVADO** ✅
- 3/3 testes passam
- Zero violações de segurança
- Contratos de eventos implementados

### Ferramentas (src/ferramentas/) — **REPROVADO** ❌
**Motivos (conforme regras do Validador):**
1. **Teste ausente/resultado alegado sem evidência** - 34/57 testes falham, impossibilitando validação automatizada da funcionalidade
2. Problemas são no **código de teste**, não no código funcional, mas regra é clara: "Teste ausente ou resultado alegado sem evidência"

### Recomendação
Corrigir `src/ferramentas/test_acoes.py`:
1. Ajustar assertions para aceitar acentos (ou normalizar strings)
2. Corrigir fixture `mock_politicas` para isolar corretamente (usar `monkeypatch` ou patch no local de uso)
3. Corrigir `test_obter_ferramenta_existente` para instanciar a classe
4. Ajustar `test_executar_comando_timeout` para usar comando da allowlist do mock

Após correções, re-executar validação.

---

## 7. Próximos Passos
1. Coordenador encaminha correções para agente Ferramentas (apenas testes)
2. Validador re-executa suite após correções
3. Se aprovado, Fase 3 (Voz, Avatar/UI, Painel) pode prosseguir
