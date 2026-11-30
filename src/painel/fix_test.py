def test_obter_acao_atual():
    """Testa obtencao da acao atual."""
    print("\n=== Teste: obter_acao_atual ===")
    acoes = ler_logs_acoes(limite=100)
    acao_atual = obter_acao_atual(acoes)
    assert acao_atual is not None, "Deve haver acao atual"
    # Deve retornar a acao com status em_andamento (a segunda acao)
    assert acao_atual["acao"] == "executar_comando", f"Esperado executar_comando (em_andamento), got {acao_atual[\"acao\"]}"
    assert acao_atual["status"] == "em_andamento", f"Esperado status em_andamento, got {acao_atual[\"status\"]}"
    print("OK: Acao atual = " + acao_atual["acao"] + " (status: " + acao_atual["status"] + ")")
    return True
