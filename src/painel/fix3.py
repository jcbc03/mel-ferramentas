with open("test_painel.py", "r", encoding="utf-8") as f:
    lines = f.readlines()

# Fix line 156 (0-indexed = 155)
lines[155] = '    assert acao_atual["acao"] == "executar_comando", f"Esperado executar_comando (em_andamento), got {acao_atual[\"acao\"]}"\n'

# Fix line 157 (the print)
lines[156] = '    print("OK: Acao atual = " + acao_atual["acao"] + " (status: " + acao_atual["status"] + ")")\n'

with open("test_painel.py", "w", encoding="utf-8") as f:
    f.writelines(lines)
print("Fixed")
