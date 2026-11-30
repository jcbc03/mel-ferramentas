"""Testes de integração E2E mockados (Fase 5)."""
from unittest.mock import patch

from src.main import main
from src.main import demo_abrir_calculadora, demo_apagar_com_confirmacao
from src.ferramentas.politicas import AcaoStatus


def test_e2e_abrir_calculadora_mock():
    out = demo_abrir_calculadora()
    assert out["resultado"]["status"] in ("ok", AcaoStatus.OK.value)
    estados = [e["valor"] for e in out["eventos"] if e["tipo"] == "estado"]
    assert "pensando" in estados
    assert "falando" in estados
    assert "feliz" in estados
    acoes = [e for e in out["eventos"] if e["tipo"] == "acao"]
    assert any(a["status"] == "ok" for a in acoes)


def test_e2e_apagar_pede_confirmacao_sem_apagar():
    out = demo_apagar_com_confirmacao()
    assert out["arquivo_preservado"] is True
    assert out["resultado"]["status"] in ("confirmacao", AcaoStatus.CONFIRMACAO.value)
    assert out["resultado"]["requer_confirmacao"] is True
    estados = [e["valor"] for e in out["eventos"] if e["tipo"] == "estado"]
    assert "pensando" in estados
    assert "alerta" in estados
    falas = [e for e in out["eventos"] if e["tipo"] == "fala"]
    assert falas and "confirmação" in falas[0]["texto"].lower()


def test_cli_direciona_modo_chat_para_o_agente():
    with patch("src.main.executar_chat", return_value=0) as executar_chat:
        assert main(["--chat"]) == 0
    executar_chat.assert_called_once_with()
