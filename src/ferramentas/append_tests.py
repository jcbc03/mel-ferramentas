rest = """

# TESTES ABRIR_APP
class TestAbrirApp:
    def test_abrir_app_sem_parametro(self):
        ferramenta = AbrirApp()
        resultado = ferramenta.executar(app="")
        assert resultado.status == AcaoStatus.ERRO
        assert "obrigatorio" in resultado.mensagem
    def test_abrir_app_nao_permitido(self):
        ferramenta = AbrirApp()
        resultado = ferramenta.executar(app="malware.exe")
        assert resultado.status == AcaoStatus.ERRO
        assert "nao permitido" in resultado.mensagem
    @patch("subprocess.Popen")
    def test_abrir_app_sucesso(self, mock_popen, mock_politicas):
        mock_processo = MagicMock()
        mock_processo.pid = 12345
        mock_popen.return_value = mock_processo
        ferramenta = AbrirApp()
        resultado = ferramenta.executar(app="notepad", args=["arquivo.txt"])
        assert resultado.status == AcaoStatus.OK
        assert "PID 12345" in resultado.mensagem
        assert resultado.dados["pid"] == 12345
        mock_popen.assert_called_once()
        args, kwargs = mock_popen.call_args
        assert kwargs.get("shell") is not True
    @patch("subprocess.Popen")
    def test_abrir_app_nao_encontrado(self, mock_popen, mock_politicas):
        mock_popen.side_effect = FileNotFoundError("not found")
        ferramenta = AbrirApp()
        resultado = ferramenta.executar(app="notepad")
        assert resultado.status == AcaoStatus.ERRO
        assert "nao encontrado" in resultado.mensagem

# TESTES EXECUTAR_COMANDO
class TestExecutarComando:
    def test_executar_comando_sem_parametro(self):
        ferramenta = ExecutarComando()
        resultado = ferramenta.executar(comando=[])
        assert resultado.status == AcaoStatus.ERRO
        assert "obrigatorio" in resultado.mensagem
    def test_executar_comando_nao_lista(self):
        ferramenta = ExecutarComando()
        resultado = ferramenta.executar(comando="echo hello")
        assert resultado.status == AcaoStatus.ERRO
        assert "deve ser uma lista" in resultado.mensagem
    def test_executar_comando_nao_permitido(self):
        ferramenta = ExecutarComando()
        resultado = ferramenta.executar(comando=["rm", "-rf", "/"])
        assert resultado.status == AcaoStatus.ERRO
        assert "nao permitido" in resultado.mensagem
    def test_executar_comando_args_proibidos(self):
        ferramenta = ExecutarComando()
        resultado = ferramenta.executar(comando=["echo", "teste", " and ", "rm", "-rf", "/"])
        assert resultado.status == AcaoStatus.ERRO
        assert "perigoso" in resultado.mensagem
    @patch("subprocess.run")
    def test_executar_comando_sucesso(self, mock_run, mock_politicas):
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = "hello\n"
        mock_result.stderr = ""
        mock_run.return_value = mock_result
        ferramenta = ExecutarComando()
        resultado = ferramenta.executar(comando=["echo", "hello"])
        assert resultado.status == AcaoStatus.OK
        assert resultado.dados["returncode"] == 0
        assert resultado.dados["stdout"] == "hello\n"
        args, kwargs = mock_run.call_args
        assert kwargs.get("shell") is False
    @patch("subprocess.run")
    def test_executar_comando_erro_retorno(self, mock_run, mock_politicas):
        mock_result = MagicMock()
        mock_result.returncode = 1
        mock_result.stdout = ""
        mock_result.stderr = "erro qualquer"
        mock_run.return_value = mock_result
        ferramenta = ExecutarComando()
        resultado = ferramenta.executar(comando=["echo", "hello"])
        assert resultado.status == AcaoStatus.ERRO
        assert resultado.erro == "erro qualquer"
    @patch("subprocess.run")
    def test_executar_comando_timeout(self, mock_run, mock_politicas):
        import subprocess
        mock_run.side_effect = subprocess.TimeoutExpired(cmd=["sleep", "10"], timeout=5)
        ferramenta = ExecutarComando()
        resultado = ferramenta.executar(comando=["sleep", "10"], timeout=5)
        assert resultado.status == AcaoStatus.ERRO
        assert "Timeout" in resultado.mensagem
    def test_executar_comando_cwd_fora_permitido(self, mock_politicas, temp_dir):
        ferramenta = ExecutarComando()
        resultado = ferramenta.executar(comando=["echo", "teste"], cwd=str(temp_dir))
        assert resultado.status == AcaoStatus.ERRO
        assert "nao permitido" in resultado.mensagem

# TESTES CAPTURAR_TELA
class TestCapturarTela:
    def test_capturar_tela_formato_invalido(self):
        ferramenta = CapturarTela()
        resultado = ferramenta.executar(formato="gif")
        assert resultado.status == AcaoStatus.ERRO
        assert "nao permitido" in resultado.mensagem
    @patch("src.ferramentas.acoes.ImageGrab")
    def test_capturar_tela_sucesso(self, mock_imagegrab, mock_politicas, temp_mel_dir):
        mock_img = MagicMock()
        mock_img.size = (1920, 1080)
        mock_imagegrab.grab.return_value = mock_img
        ferramenta = CapturarTela()
        resultado = ferramenta.executar(formato="png")
        assert resultado.status == AcaoStatus.OK
        assert "salva em" in resultado.mensagem
        assert resultado.dados["formato"] == "png"
        assert resultado.dados["resolucao"] == (1920, 1080)
        mock_img.save.assert_called_once()
    @patch("src.ferramentas.acoes.ImageGrab")
    def test_capturar_tela_com_regiao(self, mock_imagegrab, mock_politicas):
        mock_img = MagicMock()
        mock_img.size = (100, 100)
        mock_imagegrab.grab.return_value = mock_img
        ferramenta = CapturarTela()
        resultado = ferramenta.executar(regiao=(10, 20, 100, 100))
        assert resultado.status == AcaoStatus.OK
        mock_imagegrab.grab.assert_called_with(bbox=(10, 20, 110, 120))
    def test_capturar_tela_sem_pillow(self, mock_politicas):
        with patch.dict("sys.modules", {"PIL": None, "PIL.ImageGrab": None}):
            ferramenta = CapturarTela()
            resultado = ferramenta.executar()
            assert resultado.status == AcaoStatus.ERRO
            assert "Pillow nao instalada" in resultado.mensagem

# TESTES LER_ARQUIVO
class TestLerArquivo:
    def test_ler_arquivo_sem_parametro(self):
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho="")
        assert resultado.status == AcaoStatus.ERRO
        assert "obrigatorio" in resultado.mensagem
    def test_ler_arquivo_nao_existe(self):
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho="/inexistente.txt")
        assert resultado.status == AcaoStatus.ERRO
        assert "nao encontrado" in resultado.mensagem
    def test_ler_arquivo_sucesso(self, temp_mel_dir):
        arquivo = temp_mel_dir / "teste.txt"
        arquivo.write_text("Ola, mundo!", encoding="utf-8")
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo))
        assert resultado.status == AcaoStatus.OK
        assert resultado.dados["conteudo"] == "Ola, mundo!"
        assert resultado.dados["tamanho"] > 0
    def test_ler_arquivo_max_tamanho(self, temp_mel_dir):
        arquivo = temp_mel_dir / "grande.txt"
        arquivo.write_text("x" * 1000, encoding="utf-8")
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo), max_tamanho=100)
        assert resultado.status == AcaoStatus.ERRO
        assert "muito grande" in resultado.mensagem
    def test_ler_arquivo_encoding_erro(self, temp_mel_dir):
        arquivo = temp_mel_dir / "binario.bin"
        arquivo.write_bytes(b"\xff\xfe\xfd")
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo), encoding="utf-8")
        assert resultado.status == AcaoStatus.ERRO
        assert "encoding" in resultado.mensagem.lower()

# TESTES ESCREVER_ARQUIVO
class TestEscreverArquivo:
    def test_escrever_arquivo_sem_parametro(self):
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho="", conteudo="teste")
        assert resultado.status == AcaoStatus.ERRO
        assert "obrigatorio" in resultado.mensagem
    def test_escrever_arquivo_fora_base(self, temp_dir):
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(temp_dir / "fora.txt"), conteudo="teste", confirmacao=True)
        assert resultado.status == AcaoStatus.ERRO
        assert "fora do diretorio permitido" in resultado.mensagem
    def test_escrever_arquivo_extensao_invalida(self, temp_mel_dir):
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(temp_mel_dir / "teste.exe"), conteudo="teste", confirmacao=True)
        assert resultado.status == AcaoStatus.ERRO
        assert "Extensao nao permitida" in resultado.mensagem
    def test_escrever_arquivo_sem_confirmacao(self, temp_mel_dir):
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(temp_mel_dir / "teste.txt"), conteudo="teste", confirmacao=False)
        assert resultado.status == AcaoStatus.CONFIRMACAO
        assert resultado.requer_confirmacao is True
        assert "Confirmacao necessaria" in resultado.mensagem
    def test_escrever_arquivo_ja_existe_sem_sobrescrever(self, temp_mel_dir):
        arquivo = temp_mel_dir / "existente.txt"
        arquivo.write_text("original", encoding="utf-8")
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo), conteudo="novo", confirmacao=True)
        assert resultado.status == AcaoStatus.ERRO
        assert "ja existe" in resultado.mensagem
    def test_escrever_arquivo_sucesso(self, temp_mel_dir):
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(temp_mel_dir / "novo.txt"), conteudo="Ola, teste!", confirmacao=True)
        assert resultado.status == AcaoStatus.OK
        assert "escrito" in resultado.mensagem
        assert (temp_mel_dir / "novo.txt").read_text() == "Ola, teste!"
    def test_escrever_arquivo_sobrescrever(self, temp_mel_dir):
        arquivo = temp_mel_dir / "existente.txt"
        arquivo.write_text("original", encoding="utf-8")
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo), conteudo="sobrescrito", confirmacao=True, sobrescrever=True)
        assert resultado.status == AcaoStatus.OK
        assert arquivo.read_text() == "sobrescrito"
        assert resultado.dados["sobrescreveu"] is True
    def test_escrever_arquivo_tamanho_excedido(self, temp_mel_dir):
        ferramenta = EscreverArquivo()
        conteudo_grande = "x" * (2 * 1024 * 1024)
        resultado = ferramenta.executar(caminho=str(temp_mel_dir / "grande.txt"), conteudo=conteudo_grande, confirmacao=True)
        assert resultado.status == AcaoStatus.ERRO
        assert "muito grande" in resultado.mensagem

# TESTES APAGAR_ARQUIVO
class TestApagarArquivo:
    def test_apagar_arquivo_sem_parametro(self):
        ferramenta = ApagarArquivo()
        resultado = ferramenta.executar(caminho="")
        assert resultado.status == AcaoStatus.ERRO
        assert "obrigatorio" in resultado.mensagem
    def test_apagar_arquivo_fora_base(self, temp_dir):
        ferramenta = ApagarArquivo()
        arquivo = temp_dir / "fora.txt"
        arquivo.write_text("teste")
        resultado = ferramenta.executar(caminho=str(arquivo), confirmacao=True)
        assert resultado.status == AcaoStatus.ERRO
        assert "fora do diretorio permitido" in resultado.mensagem
    def test_apagar_arquivo_nao_existe(self, temp_mel_dir):
        ferramenta = ApagarArquivo()
        resultado = ferramenta.executar(caminho=str(temp_mel_dir / "inexistente.txt"), confirmacao=True)
        assert resultado.status == AcaoStatus.ERRO
        assert "nao encontrado" in resultado.mensagem
    def test_apagar_arquivo_sem_confirmacao(self, temp_mel_dir):
        arquivo = temp_mel_dir / "teste.txt"
        arquivo.write_text("teste")
        ferramenta = ApagarArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo), confirmacao=False)
        assert resultado.status == AcaoStatus.CONFIRMACAO
        assert resultado.requer_confirmacao is True
        assert "Confirmacao necessaria" in resultado.mensagem
        assert arquivo.exists()
    def test_apagar_arquivo_sucesso(self, temp_mel_dir):
        arquivo = temp_mel_dir / "para_apagar.txt"
        arquivo.write_text("conteudo", encoding="utf-8")
        tamanho = arquivo.stat().st_size
        ferramenta = ApagarArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo), confirmacao=True)
        assert resultado.status == AcaoStatus.OK
        assert "apagado" in resultado.mensagem
        assert not arquivo.exists()
        assert resultado.dados["tamanho_anterior"] == tamanho

# TESTES DE INTERFACE E REGISTRO
class TestInterface:
    def test_listar_ferramentas(self):
        ferramentas = listar_ferramentas()
        assert "abrir_app" in ferramentas
        assert "executar_comando" in ferramentas
        assert "capturar_tela" in ferramentas
        assert "ler_arquivo" in ferramentas
        assert "escrever_arquivo" in ferramentas
        assert "apagar_arquivo" in ferramentas
        assert len(ferramentas) == 6
    def test_obter_ferramenta_existente(self):
        cls = obter_ferramenta("ler_arquivo")
        assert cls is not None
        assert cls.nome == "ler_arquivo"
    def test_obter_ferramenta_inexistente(self):
        cls = obter_ferramenta("nao_existe")
        assert cls is None
    def test_parametros_dataclasses(self):
        p1 = ParametrosAbrirApp(app="notepad", args=["arquivo.txt"])
        assert p1.app == "notepad"
        assert p1.args == ["arquivo.txt"]
        p2 = ParametrosExecutarComando(comando=["echo", "teste"], cwd="/tmp", timeout=10)
        assert p2.comando == ["echo", "teste"]
        assert p2.cwd == "/tmp"
        assert p2.timeout == 10
        p3 = ParametrosEscreverArquivo(caminho="teste.txt", conteudo="oi", confirmacao=True)
        assert p3.caminho == "teste.txt"
        assert p3.conteudo == "oi"
        assert p3.confirmacao is True

# TESTES DE SEGURANCA: AUSENCIA DE SHELL=TRUE
class TestSegurancaShell:
    @patch("subprocess.run")
    def test_executar_comando_sem_shell_true(self, mock_run, mock_politicas):
        mock_result = MagicMock()
        mock_result.returncode = 0
        mock_result.stdout = ""
        mock_result.stderr = ""
        mock_run.return_value = mock_result
        ferramenta = ExecutarComando()
        ferramenta.executar(comando=["echo", "teste"])
        args, kwargs = mock_run.call_args
        assert kwargs.get("shell") is False, "shell=True NAO deve ser usado!"
    @patch("subprocess.Popen")
    def test_abrir_app_sem_shell_true(self, mock_popen, mock_politicas):
        mock_processo = MagicMock()
        mock_processo.pid = 12345
        mock_popen.return_value = mock_processo
        ferramenta = AbrirApp()
        ferramenta.executar(app="notepad")
        args, kwargs = mock_popen.call_args
        assert kwargs.get("shell") is not True, "shell=True NAO deve ser usado!"

# TESTES DE STATUS: OK, ERRO, CONFIRMACAO, EM_ANDAMENTO
class TestStatusAcoes:
    def test_status_ok(self, temp_mel_dir):
        arquivo = temp_mel_dir / "teste.txt"
        arquivo.write_text("conteudo")
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo))
        assert resultado.status == AcaoStatus.OK
    def test_status_erro(self):
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho="/inexistente.txt")
        assert resultado.status == AcaoStatus.ERRO
    def test_status_confirmacao_escrita(self, temp_mel_dir):
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(temp_mel_dir / "teste.txt"), conteudo="teste", confirmacao=False)
        assert resultado.status == AcaoStatus.CONFIRMACAO
        assert resultado.requer_confirmacao is True
    def test_status_confirmacao_apagar(self, temp_mel_dir):
        arquivo = temp_mel_dir / "teste.txt"
        arquivo.write_text("teste")
        ferramenta = ApagarArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo), confirmacao=False)
        assert resultado.status == AcaoStatus.CONFIRMACAO
        assert resultado.requer_confirmacao is True
    def test_status_em_andamento_no_log(self, temp_mel_dir):
        _registrar_acao("teste", AcaoStatus.EM_ANDAMENTO, {}, inicio=0)
        linhas = LOG_ACOES.read_text(encoding="utf-8").strip().split("\n")
        registro = json.loads(linhas[0])
        assert registro["status"] == "em_andamento"

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
"""

path = r"C:\Users\julio.correa\OneDrive - UNIQUE RUBBER TECHNOLOGIES LTDA\Documentos\Mel\src\ferramentas\test_acoes.py"
with open(path, "a", encoding="utf-8") as f:
    f.write(rest)
print("Appended")
