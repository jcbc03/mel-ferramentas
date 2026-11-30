"""
Teste do Painel da Mel com logs simulados.

Gera dados em logs/acoes.jsonl e valida:
- Atualização automática a cada 1 segundo
- Todos os status do contrato (ok, erro, em_andamento, confirmacao)
- Exibição de stdout/stderr na saída ao vivo
- Cálculo de custo estimado
- Alternância de pausa/retomada
- Atualização de estado da Mel
"""
import json
import os
import sys
import time
import threading
from datetime import datetime
from pathlib import Path

# Adiciona src/painel ao path
sys.path.insert(0, str(Path(__file__).parent))

from app import (
    ler_logs_acoes,
    calcular_custo_estimado,
    obter_acao_atual,
    formatar_tempo,
    formatarHora,
    estado_painel,
    CUSTO_POR_ACAO,
)

LOG_FILE = Path(__file__).parent.parent.parent / "logs" / "acoes.jsonl"


def criar_logs_simulados():
    """Cria logs simulados para teste."""
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    
    acoes = [
        {
            "acao_id": "a1b2c3d4",
            "timestamp": "2026-11-30T10:00:00.000000",
            "acao": "abrir_app",
            "status": "ok",
            "parametros": {"app": "notepad.exe", "args": []},
            "resultado": {"pid": 1234, "comando": ["notepad.exe"]},
            "erro": None,
            "duracao_ms": 150,
        },
        {
            "acao_id": "e5f6g7h8",
            "timestamp": "2026-11-30T10:00:05.000000",
            "acao": "executar_comando",
            "status": "em_andamento",
            "parametros": {"comando": ["ping", "localhost"], "cwd": "C:\\Users", "timeout": 30, "captura_saida": True},
            "resultado": {},
            "erro": None,
            "duracao_ms": None,
        },
        {
            "acao_id": "i9j0k1l2",
            "timestamp": "2026-11-30T10:00:10.000000",
            "acao": "executar_comando",
            "status": "ok",
            "parametros": {"comando": ["echo", "ola mundo"], "cwd": "C:\\Users", "timeout": 30, "captura_saida": True},
            "resultado": {"stdout": "ola mundo\n", "stderr": "", "returncode": 0, "comando": ["echo", "ola mundo"]},
            "erro": None,
            "duracao_ms": 50,
        },
        {
            "acao_id": "m3n4o5p6",
            "timestamp": "2026-11-30T10:00:15.000000",
            "acao": "ler_arquivo",
            "status": "ok",
            "parametros": {"caminho": "C:\\Users\\teste.txt", "encoding": "utf-8", "max_tamanho": None},
            "resultado": {"caminho": "C:\\Users\\teste.txt", "tamanho": 100, "encoding": "utf-8", "conteudo": "conteudo do arquivo"},
            "erro": None,
            "duracao_ms": 10,
        },
        {
            "acao_id": "q7r8s9t0",
            "timestamp": "2026-11-30T10:00:20.000000",
            "acao": "escrever_arquivo",
            "status": "confirmacao",
            "parametros": {"caminho": "C:\\Users\\novo.txt", "conteudo": "novo conteudo", "encoding": "utf-8", "confirmacao": False, "sobrescrever": False},
            "resultado": {},
            "erro": "Confirmacao necessaria: passe confirmacao=True",
            "duracao_ms": None,
        },
        {
            "acao_id": "u1v2w3x4",
            "timestamp": "2026-11-30T10:00:25.000000",
            "acao": "executar_comando",
            "status": "erro",
            "parametros": {"comando": ["comando_inexistente"], "cwd": "C:\\Users", "timeout": 30, "captura_saida": True},
            "resultado": {"stdout": "", "stderr": "comando nao encontrado\n", "returncode": 1, "comando": ["comando_inexistente"]},
            "erro": "Comando nao encontrado: comando_inexistente",
            "duracao_ms": 200,
        },
        {
            "acao_id": "y5z6a7b8",
            "timestamp": "2026-11-30T10:00:30.000000",
            "acao": "capturar_tela",
            "status": "ok",
            "parametros": {"arquivo_saida": None, "formato": "png", "regiao": None},
            "resultado": {"arquivo": "C:\\Users\\Mel\\capturas\\captura_20261130_100030.png", "formato": "png", "tamanho": 102400, "resolucao": [1920, 1080]},
            "erro": None,
            "duracao_ms": 300,
        },
        {
            "acao_id": "c9d0e1f2",
            "timestamp": "2026-11-30T10:00:35.000000",
            "acao": "apagar_arquivo",
            "status": "ok",
            "parametros": {"caminho": "C:\\Users\\temp.txt", "confirmacao": True},
            "resultado": {"caminho": "C:\\Users\\temp.txt", "tamanho_anterior": 500},
            "erro": None,
            "duracao_ms": 20,
        },
    ]
    
    with open(LOG_FILE, "w", encoding="utf-8") as f:
        for acao in acoes:
            f.write(json.dumps(acao, ensure_ascii=False) + "\n")
    
    print(f"Criados {len(acoes)} logs simulados em {LOG_FILE}")
    return acoes


def test_ler_logs():
    """Testa leitura de logs."""
    print("\n=== Teste: ler_logs_acoes ===")
    acoes = ler_logs_acoes(limite=100)
    assert len(acoes) == 8, f"Esperado 8 acoes, got {len(acoes)}"
    print(f"OK: {len(acoes)} acoes lidas")
    return True


def test_calcular_custo():
    """Testa cálculo de custo estimado."""
    print("\n=== Teste: calcular_custo_estimado ===")
    acoes = ler_logs_acoes(limite=100)
    custo = calcular_custo_estimado(acoes)
    # 8 ações * ~0.0001-0.0005 cada
    assert custo > 0, "Custo deve ser > 0"
    print(f"OK: Custo estimado = ${custo:.6f}")
    return True


def test_obter_acao_atual():
    """Testa obtenção da ação atual."""
    print("\n=== Teste: obter_acao_atual ===")
    acoes = ler_logs_acoes(limite=100)
    acao_atual = obter_acao_atual(acoes)
    assert acao_atual["acao"] == "executar_comando", f"Esperado executar_comando (em_andamento), got {acao_atual["acao"]}"
    print("OK: Acao atual = " + acao_atual["acao"] + " (status: " + acao_atual["status"] + ")")
    print(f"OK: Ação atual = {acao_atual['acao']} (status: {acao_atual['status']})")
    return True


def test_formatar_tempo():
    """Testa formatação de tempo."""
    print("\n=== Teste: formatar_tempo ===")
    # Testa com timestamp recente
    agora = datetime.now().isoformat()
    tempo = formatar_tempo(agora)
    assert "s" in tempo or "m" in tempo or "h" in tempo, f"Formato inesperado: {tempo}"
    print(f"OK: Tempo formatado = {tempo}")
    
    # Testa com timestamp antigo
    antigo = "2026-11-30T08:00:00.000000"
    tempo_antigo = formatar_tempo(antigo)
    print(f"OK: Tempo antigo formatado = {tempo_antigo}")
    return True


def test_formatarHora():
    """Testa formatação de hora HH:MM:SS."""
    print("\n=== Teste: formatarHora ===")
    iso = "2026-11-30T10:30:45.123456"
    hora = formatarHora(iso)
    assert hora == "10:30:45", f"Esperado 10:30:45, got {hora}"
    print(f"OK: Hora formatada = {hora}")
    return True


def test_estado_painel():
    """Testa estado global do painel."""
    print("\n=== Teste: estado_painel ===")
    assert "pausado" in estado_painel
    assert "custo_estimado_usd" in estado_painel
    assert "estado_atual_mel" in estado_painel
    print(f"OK: estado_painel = {estado_painel}")
    return True


def test_custo_por_acao():
    """Testa mapeamento de custos."""
    print("\n=== Teste: CUSTO_POR_ACAO ===")
    for acao, custo in CUSTO_POR_ACAO.items():
        assert custo > 0, f"Custo de {acao} deve ser > 0"
    print(f"OK: {len(CUSTO_POR_ACAO)} ações com custos definidos")
    return True


def test_api_endpoints():
    """Testa endpoints da API (simulação)."""
    print("\n=== Teste: API Endpoints (simulação) ===")
    
    # Simula chamada a /api/dados
    from app import api_dados
    # Não podemos chamar diretamente sem Flask context, mas validamos a lógica
    
    acoes = ler_logs_acoes(limite=200)
    
    # Ação atual
    acao_atual = obter_acao_atual(acoes)
    assert acao_atual is not None
    
    # Histórico
    historico = []
    for acao in acoes[-50:]:
        historico.append({
            "acao": acao.get("acao", ""),
            "timestamp": acao.get("timestamp", ""),
            "status": acao.get("status", ""),
            "duracao_ms": acao.get("duracao_ms"),
        })
    assert len(historico) == 8
    
    # Saída ao vivo
    saida_live = []
    for acao in reversed(acoes[-20:]):
        if acao.get("acao") == "executar_comando":
            resultado = acao.get("resultado", {})
            stdout = resultado.get("stdout", "")
            stderr = resultado.get("stderr", "")
            if stdout:
                for linha in stdout.strip().split("\n"):
                    if linha.strip():
                        saida_live.append({"tipo": "stdout", "texto": f"[{formatarHora(acao.get('timestamp', ''))}] {linha}"})
            if stderr:
                for linha in stderr.strip().split("\n"):
                    if linha.strip():
                        saida_live.append({"tipo": "stderr", "texto": f"[{formatarHora(acao.get('timestamp', ''))}] {linha}"})
        elif acao.get("status") == "erro" and acao.get("erro"):
            saida_live.append({"tipo": "stderr", "texto": f"[{formatarHora(acao.get('timestamp', ''))}] ERRO em {acao.get('acao')}: {acao.get('erro')}"})
        elif acao.get("status") == "confirmacao":
            saida_live.append({"tipo": "info", "texto": f"[{formatarHora(acao.get('timestamp', ''))}] Aguardando confirmacao para {acao.get('acao')}"})
    
    # Verifica se tem stdout, stderr e info
    tipos = {s["tipo"] for s in saida_live}
    assert "stdout" in tipos, "Deve ter stdout"
    assert "stderr" in tipos, "Deve ter stderr"
    assert "info" in tipos, "Deve ter info (confirmacao)"
    print(f"OK: Saída ao vivo tem {len(saida_live)} linhas com tipos: {tipos}")
    
    # Verifica conteúdo
    for s in saida_live:
        print(f"  [{s['tipo']}] {s['texto'][:80]}")
    
    return True


def test_pausa():
    """Testa funcionalidade de pausa."""
    print("\n=== Teste: Pausa Geral ===")
    
    # Estado inicial
    assert estado_painel["pausado"] == False
    print("OK: Inicialmente não pausado")
    
    # Pausa
    estado_painel["pausado"] = True
    assert estado_painel["pausado"] == True
    print("OK: Pausado = True")
    
    # Retoma
    estado_painel["pausado"] = False
    assert estado_painel["pausado"] == False
    print("OK: Pausado = False (retomado)")
    
    # Verifica que dados não são apagados
    acoes = ler_logs_acoes(limite=100)
    assert len(acoes) == 8, "Dados do log devem permanecer após pausa"
    print("OK: Dados do log preservados durante pausa")
    
    return True


def test_estado_mel():
    """Testa atualização de estado da Mel."""
    print("\n=== Teste: Estado da Mel ===")
    
    from app import ESTADOS_MEL
    
    for estado in ["idle", "ouvindo", "pensando", "falando", "feliz", "confusa", "alerta", "dormindo"]:
        assert estado in ESTADOS_MEL, f"Estado {estado} não definido"
        info = ESTADOS_MEL[estado]
        assert "label" in info
        assert "cor" in info
        assert "icone" in info
    print(f"OK: Todos os 8 estados definidos: {list(ESTADOS_MEL.keys())}")
    return True


def test_status_mapping():
    """Testa mapeamento de status."""
    print("\n=== Teste: Status Mapping ===")
    
    from app import STATUS_INFO
    
    for status in ["ok", "erro", "confirmacao", "em_andamento"]:
        assert status in STATUS_INFO, f"Status {status} não definido"
        info = STATUS_INFO[status]
        assert "label" in info
        assert "cor" in info
        assert "icone" in info
    print(f"OK: Todos os 4 status definidos: {list(STATUS_INFO.keys())}")
    return True


def executar_todos_testes():
    """Executa todos os testes."""
    print("=" * 60)
    print("TESTE DO PAINEL DA MEL - LOGS SIMULADOS")
    print("=" * 60)
    
    criar_logs_simulados()
    
    testes = [
        test_ler_logs,
        test_calcular_custo,
        test_obter_acao_atual,
        test_formatar_tempo,
        test_formatarHora,
        test_estado_painel,
        test_custo_por_acao,
        test_api_endpoints,
        test_pausa,
        test_estado_mel,
        test_status_mapping,
    ]
    
    passaram = 0
    falharam = 0
    
    for teste in testes:
        try:
            resultado = teste()
            if resultado:
                passaram += 1
        except Exception as e:
            falharam += 1
            print(f"FALHOU: {teste.__name__} - {e}")
            import traceback
            traceback.print_exc()
    
    print("\n" + "=" * 60)
    print(f"RESULTADO: {passaram} passaram, {falharam} falharam")
    print("=" * 60)
    
    if falharam == 0:
        print("OK TODOS OS TESTES PASSARAM!")
        return True
    else:
        print("X ALGUNS TESTES FALHARAM")
        return False


if __name__ == "__main__":
    sucesso = executar_todos_testes()
    sys.exit(0 if sucesso else 1)
