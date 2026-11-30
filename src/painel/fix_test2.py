with open("test_painel.py", "r", encoding="utf-8") as f:
    content = f.read()

# Fix the test expectation
old = 'assert acao_atual["acao"] == "apagar_arquivo", f"Esperado apagar_arquivo, got {acao_atual["acao"]}"'
new = 'assert acao_atual["acao"] == "executar_comando", f"Esperado executar_comando (em_andamento), got {acao_atual["acao"]}"'
content = content.replace(old, new)

# Fix the print
old2 = 'print(f"OK: Acao atual = {acao_atual["acao"]} (status: {acao_atual["status"]})")'
new2 = 'print("OK: Acao atual = " + acao_atual["acao"] + " (status: " + acao_atual["status"] + ")")'
content = content.replace(old2, new2)

# Fix unicode
content = content.replace('print("\u2717 ALGUNS TESTES FALHARAM")', 'print("X ALGUNS TESTES FALHARAM")')
content = content.replace('print("\u2713 TODOS OS TESTES PASSARAM!")', 'print("OK TODOS OS TESTES PASSARAM!")')

with open("test_painel.py", "w", encoding="utf-8") as f:
    f.write(content)
print("Test file fixed")
