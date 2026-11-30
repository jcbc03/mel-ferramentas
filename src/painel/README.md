# Painel da Mel - Acompanhamento em Tempo Real

Painel web para monitorar as ações da Mel em tempo real, lendo o arquivo `logs/acoes.jsonl`.

## Funcionalidades

- **Ação Atual**: Mostra a ação em execução agora com horário de início e tempo decorrido
- **Histórico**: Lista as últimas 50 ações com status (ok, erro, em_andamento, confirmação)
- **Saída ao Vivo**: Exibe stdout/stderr dos comandos executados em tempo real
- **Estado da Mel**: Mostra o estado atual do avatar (idle, ouvindo, pensando, falando, feliz, confusa, alerta, dormindo)
- **Custo Estimado**: Calcula custo aproximado das chamadas à API baseado nas ações executadas
- **Pausa Geral**: Botão para pausar/retomar o monitoramento sem apagar dados

## Como Executar

### Pré-requisitos

```bash
pip install flask
```

### Iniciar o Painel

```bash
cd src/painel
python app.py
```

O painel estará disponível em: **http://localhost:5001**

### Testar com Logs Simulados

```bash
cd src/painel
python test_painel.py
```

Isso cria logs simulados em `logs/acoes.jsonl` e você pode ver o painel atualizando em tempo real.

## API Endpoints

- `GET /` - Interface web do painel
- `GET /api/dados` - Retorna dados atuais (ação atual, histórico, estado, custo, saída ao vivo)
- `POST /api/pausar` - Alterna estado de pausa (`{"pausado": true/false}`)
- `POST /api/estado_mel` - Atualiza estado da Mel (`{"estado": "pensando"}`)

## Estrutura do Log (logs/acoes.jsonl)

Cada linha é um JSON com:
```json
{
  "acao_id": "abc12345",
  "timestamp": "2026-11-30T10:30:45.123456",
  "acao": "executar_comando",
  "status": "ok",
  "parametros": {"comando": ["echo", "ola"]},
  "resultado": {"stdout": "ola\n", "stderr": "", "returncode": 0},
  "erro": null,
  "duracao_ms": 150
}
```

## Estados da Mel Suportados

- `idle` - Ocioso
- `ouvindo` - Ouvindo
- `pensando` - Pensando
- `falando` - Falando
- `feliz` - Feliz
- `confusa` - Confusa
- `alerta` - Alerta
- `dormindo` - Dormindo

## Status de Ação

- `ok` - Sucesso
- `erro` - Erro
- `confirmacao` - Aguardando confirmação do usuário
- `em_andamento` - Em execução

## Integração com o Núcleo

O núcleo pode atualizar o estado da Mel via POST para `/api/estado_mel`:

```python
import requests
requests.post("http://localhost:5001/api/estado_mel", json={"estado": "pensando"})
```

## Pausa Geral

O botão "Pausar Monitoramento" no painel:
- Para a atualização automática (polling de 1s)
- **Não apaga** nenhum dado do log
- Mantém o último estado conhecido visível
- Ao retomar, continua de onde parou

## Testes

Execute `python test_painel.py` para gerar logs simulados e validar:
1. Atualização automática a cada 1 segundo
2. Todos os status do contrato (ok, erro, em_andamento, confirmação)
3. Exibição de stdout/stderr na saída ao vivo
4. Cálculo de custo estimado
5. Alternância de pausa/retomada
6. Atualização de estado da Mel

## Arquivos

- `app.py` - Aplicação principal (Flask + HTML/JS)
- `README.md` - Esta documentação
- `test_painel.py` - Script de teste com logs simulados
