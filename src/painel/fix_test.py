import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from app import ler_logs_acoes, obter_acao_atual

LOG_FILE = Path(__file__).parent.parent.parent / "logs" / "acoes.jsonl"

def test_obter_acao_atual():
    """Testa obtencao da acao atual."""
    print("\n=== Teste: obter_acao_atual ===")

    # Cria logs simulados se não existirem
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not LOG_FILE.exists():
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
                "timestamp": "2026-11-30T10:01:00.000000",
                "acao": "executar_comando",
                "status": "em_andamento",
                "parametros": {"cmd": "echo hello", "allowlist": ["echo"]},
                "resultado": None,
                "erro": None,
                "duracao_ms": 0,
            },
        ]
        import json
        LOG_FILE.write_text("\n".join(json.dumps(a, ensure_ascii=False) for a in acoes), encoding="utf-8")

    acoes = ler_logs_acoes(limite=100)
    acao_atual = obter_acao_atual(acoes)
    assert acao_atual is not None, "Deve haver acao atual"
    # Deve retornar a acao com status em_andamento (a segunda acao)
    assert acao_atual["acao"] == "executar_comando", f"Esperado executar_comando (em_andamento), got {acao_atual['acao']}"
    assert acao_atual["status"] == "em_andamento", f"Esperado status em_andamento, got {acao_atual['status']}"
    print("OK: Acao atual = " + acao_atual["acao"] + " (status: " + acao_atual["status"] + ")")
