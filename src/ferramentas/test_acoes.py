"""Testes para as ferramentas da Mel."""
import json
import tempfile
import shutil
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest

from src.ferramentas.interface import (
    ResultadoAcao, ParametrosAbrirApp, ParametrosExecutarComando,
    ParametrosCapturarTela, ParametrosLerArquivo, ParametrosEscreverArquivo,
    ParametrosApagarArquivo, listar_ferramentas, obter_ferramenta,
)
from src.ferramentas.acoes import (
    AbrirApp, ExecutarComando, CapturarTela, LerArquivo,
    EscreverArquivo, ApagarArquivo, _registrar_acao, LOG_ACOES,
)
import src.ferramentas.politicas as politicas_module
from src.ferramentas.politicas import AcaoStatus

# FIXTURES
@pytest.fixture
def temp_dir():
    tmp = Path(tempfile.mkdtemp(prefix="mel_test_"))
    yield tmp
    shutil.rmtree(tmp, ignore_errors=True)

@pytest.fixture
def temp_mel_dir(temp_dir):
    mel_dir = temp_dir / "Mel"
    mel_dir.mkdir(parents=True)
    (mel_dir / "logs").mkdir(parents=True)
    (mel_dir / "capturas").mkdir(parents=True)
    return mel_dir

@pytest.fixture(autouse=True)
def reset_log_file():
    if LOG_ACOES.exists():
        LOG_ACOES.write_text("")
    yield
    if LOG_ACOES.exists():
        LOG_ACOES.write_text("")

@pytest.fixture
def mock_politicas(temp_mel_dir):
    """Mock das políticas para usar diretório temporário."""
    # Cria objetos mock para as políticas
    mock_escrita = MagicMock()
    mock_escrita.diretorio_base = temp_mel_dir
    mock_escrita.extensoes_permitidas = frozenset({".txt", ".md", ".json", ".jsonl", ".py"})
    mock_escrita.tamanho_maximo_bytes = 1024 * 1024
    mock_escrita.exigir_confirmacao = True
    mock_escrita.exigir_confirmacao_apagar = True
    
    mock_comando = MagicMock()
    mock_comando.comandos_permitidos = frozenset({"echo", "python", "python3", "dir", "ls", "sleep"})
    mock_comando.args_proibidos = frozenset({"rm -rf", "del /f /s /q"})
    mock_comando.timeout_segundos = 5
    mock_comando.cwd_permitido = temp_mel_dir
    
    mock_app = MagicMock()
    mock_app.apps_permitidos = frozenset({"echo", "python", "python3", "notepad"})
    
    mock_captura = MagicMock()
    mock_captura.permitido = True
    mock_captura.formatos_permitidos = frozenset({"png", "jpg"})
    mock_captura.diretorio_capturas = temp_mel_dir / "capturas"
    
    # Patch nos módulos onde as políticas são USADAS
    with patch.object(politicas_module, "POLITICA_ESCRITA", mock_escrita), \
         patch.object(politicas_module, "POLITICA_COMANDO", mock_comando), \
         patch.object(politicas_module, "POLITICA_APP", mock_app), \
         patch.object(politicas_module, "POLITICA_CAPTURA_TELA", mock_captura), \
         patch("src.ferramentas.acoes.POLITICA_ESCRITA", mock_escrita), \
         patch("src.ferramentas.acoes.POLITICA_COMANDO", mock_comando), \
         patch("src.ferramentas.acoes.POLITICA_APP", mock_app), \
         patch("src.ferramentas.acoes.POLITICA_CAPTURA_TELA", mock_captura):
        yield {}

# TESTES DE POLÍTICAS - chamam via módulo para pegar o mock
class TestPoliticas:
    def test_validar_caminho_escrita_dentro_base(self, temp_mel_dir, mock_politicas):
        arquivo = temp_mel_dir / "teste.txt"
        valido, msg = politicas_module.validar_caminho_escrita(arquivo)
        assert valido is True
        assert msg == ""
    
    def test_validar_caminho_escrita_fora_base(self, temp_dir, mock_politicas):
        arquivo = temp_dir / "fora.txt"
        valido, msg = politicas_module.validar_caminho_escrita(arquivo)
        assert valido is False
        assert "fora do diretório permitido" in msg
    
    def test_validar_caminho_escrita_extensao_invalida(self, temp_mel_dir, mock_politicas):
        arquivo = temp_mel_dir / "teste.exe"
        valido, msg = politicas_module.validar_caminho_escrita(arquivo)
        assert valido is False
        assert "Extensão não permitida" in msg
    
    def test_validar_comando_permitido(self, mock_politicas):
        valido, msg = politicas_module.validar_comando(["echo", "hello"])
        assert valido is True
        assert msg == ""
    
    def test_validar_comando_nao_permitido(self, mock_politicas):
        valido, msg = politicas_module.validar_comando(["rm", "-rf", "/"])
        assert valido is False
        assert "não permitido" in msg or "perigoso" in msg
    
    def test_validar_comando_args_proibidos(self, mock_politicas):
        valido, msg = politicas_module.validar_comando(["echo", "teste", " and ", "rm", "-rf", "/"])
        assert valido is False
        assert "perigoso" in msg
    
    def test_validar_app_permitido(self, mock_politicas):
        valido, msg = politicas_module.validar_app("notepad")
        assert valido is True
        assert msg == ""
    
    def test_validar_app_nao_permitido(self, mock_politicas):
        valido, msg = politicas_module.validar_app("malware.exe")
        assert valido is False
        assert "não permitido" in msg
    
    def test_validar_tamanho_arquivo_ok(self, mock_politicas):
        valido, msg = politicas_module.validar_tamanho_arquivo(1000)
        assert valido is True
        assert msg == ""
    
    def test_validar_tamanho_arquivo_excedido(self, mock_politicas):
        valido, msg = politicas_module.validar_tamanho_arquivo(100 * 1024 * 1024)
        assert valido is False
        assert "muito grande" in msg

# TESTES DE REGISTRO DE AÇÕES
class TestRegistrarAcao:
    def test_registrar_acao_cria_arquivo(self, temp_mel_dir):
        _registrar_acao("teste", "ok", {"param": "valor"}, {"resultado": "ok"}, inicio=0)
        assert LOG_ACOES.exists()
    
    def test_registrar_acao_conteudo_jsonl(self, temp_mel_dir):
        _registrar_acao("teste", "ok", {"param": "valor"}, {"resultado": "ok"}, inicio=0)
        linhas = LOG_ACOES.read_text(encoding="utf-8").strip().split("\n")
        assert len(linhas) == 1
        registro = json.loads(linhas[0])
        assert registro["acao"] == "teste"
        assert registro["status"] == "ok"
        assert registro["parametros"]["param"] == "valor"
        assert registro["resultado"]["resultado"] == "ok"
        assert "acao_id" in registro
        assert "timestamp" in registro
        assert "duracao_ms" in registro

# TESTES ABRIR_APP
class TestAbrirApp:
    def test_abrir_app_sem_parametro(self, mock_politicas):
        ferramenta = AbrirApp()
        resultado = ferramenta.executar(app="")
        assert resultado.status == AcaoStatus.ERRO
        assert "obrigatório" in resultado.mensagem
    
    def test_abrir_app_nao_permitido(self, mock_politicas):
        ferramenta = AbrirApp()
        resultado = ferramenta.executar(app="malware.exe")
        assert resultado.status == AcaoStatus.ERRO
        assert "não permitido" in resultado.mensagem
    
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
        assert "não encontrado" in resultado.mensagem

# TESTES EXECUTAR_COMANDO
class TestExecutarComando:
    def test_executar_comando_sem_parametro(self, mock_politicas):
        ferramenta = ExecutarComando()
        resultado = ferramenta.executar(comando=[])
        assert resultado.status == AcaoStatus.ERRO
        assert "obrigatório" in resultado.mensagem
    
    def test_executar_comando_nao_lista(self, mock_politicas):
        ferramenta = ExecutarComando()
        resultado = ferramenta.executar(comando="echo hello")
        assert resultado.status == AcaoStatus.ERRO
        assert "deve ser uma lista" in resultado.mensagem
    
    def test_executar_comando_nao_permitido(self, mock_politicas):
        ferramenta = ExecutarComando()
        resultado = ferramenta.executar(comando=["rm", "-rf", "/"])
        assert resultado.status == AcaoStatus.ERRO
        assert "não permitido" in resultado.mensagem or "perigoso" in resultado.mensagem
    
    def test_executar_comando_args_proibidos(self, mock_politicas):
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
        assert "não permitido" in resultado.mensagem

# TESTES CAPTURAR_TELA
class TestCapturarTela:
    def test_capturar_tela_formato_invalido(self, mock_politicas):
        ferramenta = CapturarTela()
        resultado = ferramenta.executar(formato="gif")
        assert resultado.status == AcaoStatus.ERRO
        assert "não permitido" in resultado.mensagem
    
    @patch("PIL.ImageGrab.grab")
    def test_capturar_tela_sucesso(self, mock_imagegrab, mock_politicas, temp_mel_dir):
        mock_img = MagicMock()
        mock_img.size = (1920, 1080)
        mock_img.save.side_effect = lambda path, format=None: Path(path).write_bytes(b"fake image data")
        mock_imagegrab.return_value = mock_img
        ferramenta = CapturarTela()
        resultado = ferramenta.executar(formato="png")
        assert resultado.status == AcaoStatus.OK
        assert "salva em" in resultado.mensagem
        assert resultado.dados["formato"] == "png"
        assert resultado.dados["resolucao"] == (1920, 1080)
        mock_img.save.assert_called_once()
    
    @patch("PIL.ImageGrab.grab")
    def test_capturar_tela_com_regiao(self, mock_imagegrab, mock_politicas):
        mock_img = MagicMock()
        mock_img.size = (100, 100)
        mock_img.save.side_effect = lambda path, format=None: Path(path).write_bytes(b"fake image data")
        mock_imagegrab.return_value = mock_img
        ferramenta = CapturarTela()
        resultado = ferramenta.executar(regiao=(10, 20, 100, 100))
        assert resultado.status == AcaoStatus.OK
        mock_imagegrab.assert_called_with(bbox=(10, 20, 110, 120))
    
    def test_capturar_tela_sem_pillow(self, mock_politicas):
        with patch.dict("sys.modules", {"PIL": None, "PIL.ImageGrab": None}):
            ferramenta = CapturarTela()
            resultado = ferramenta.executar()
            assert resultado.status == AcaoStatus.ERRO
            assert "Pillow não instalada" in resultado.mensagem

# TESTES LER_ARQUIVO
class TestLerArquivo:
    def test_ler_arquivo_sem_parametro(self, mock_politicas):
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho="")
        assert resultado.status == AcaoStatus.ERRO
        assert "obrigatório" in resultado.mensagem
    
    def test_ler_arquivo_nao_existe(self, mock_politicas):
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho="/inexistente.txt")
        assert resultado.status == AcaoStatus.ERRO
        assert "não encontrado" in resultado.mensagem
    
    def test_ler_arquivo_sucesso(self, temp_mel_dir, mock_politicas):
        arquivo = temp_mel_dir / "teste.txt"
        arquivo.write_text("Olá, mundo!", encoding="utf-8")
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo))
        assert resultado.status == AcaoStatus.OK
        assert resultado.dados["conteudo"] == "Olá, mundo!"
        assert resultado.dados["tamanho"] > 0
    
    def test_ler_arquivo_max_tamanho(self, temp_mel_dir, mock_politicas):
        arquivo = temp_mel_dir / "grande.txt"
        arquivo.write_text("x" * 1000, encoding="utf-8")
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo), max_tamanho=100)
        assert resultado.status == AcaoStatus.ERRO
        assert "muito grande" in resultado.mensagem
    
    def test_ler_arquivo_encoding_erro(self, temp_mel_dir, mock_politicas):
        arquivo = temp_mel_dir / "binario.bin"
        arquivo.write_bytes(b"\xff\xfe\xfd")
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo), encoding="utf-8")
        assert resultado.status == AcaoStatus.ERRO
        assert "encoding" in resultado.mensagem.lower()

# TESTES ESCREVER_ARQUIVO
class TestEscreverArquivo:
    def test_escrever_arquivo_sem_parametro(self, mock_politicas):
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho="", conteudo="teste")
        assert resultado.status == AcaoStatus.ERRO
        assert "obrigatório" in resultado.mensagem
    
    def test_escrever_arquivo_fora_base(self, temp_dir, mock_politicas):
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(temp_dir / "fora.txt"), conteudo="teste", confirmacao=True)
        assert resultado.status == AcaoStatus.ERRO
        assert "fora do diretório permitido" in resultado.mensagem
    
    def test_escrever_arquivo_extensao_invalida(self, temp_mel_dir, mock_politicas):
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(temp_mel_dir / "teste.exe"), conteudo="teste", confirmacao=True)
        assert resultado.status == AcaoStatus.ERRO
        assert "Extensão não permitida" in resultado.mensagem
    
    def test_escrever_arquivo_sem_confirmacao(self, temp_mel_dir, mock_politicas):
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(temp_mel_dir / "teste.txt"), conteudo="teste", confirmacao=False)
        assert resultado.status == AcaoStatus.CONFIRMACAO
        assert resultado.requer_confirmacao is True
        assert "Confirmação necessária" in resultado.mensagem
    
    def test_escrever_arquivo_ja_existe_sem_sobrescrever(self, temp_mel_dir, mock_politicas):
        arquivo = temp_mel_dir / "existente.txt"
        arquivo.write_text("original", encoding="utf-8")
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo), conteudo="novo", confirmacao=True)
        assert resultado.status == AcaoStatus.ERRO
        assert "já existe" in resultado.mensagem
    
    def test_escrever_arquivo_sucesso(self, temp_mel_dir, mock_politicas):
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(temp_mel_dir / "novo.txt"), conteudo="Olá, teste!", confirmacao=True)
        assert resultado.status == AcaoStatus.OK
        assert "escrito" in resultado.mensagem
        assert (temp_mel_dir / "novo.txt").read_text(encoding="utf-8") == "Olá, teste!"
    
    def test_escrever_arquivo_sobrescrever(self, temp_mel_dir, mock_politicas):
        arquivo = temp_mel_dir / "existente.txt"
        arquivo.write_text("original", encoding="utf-8")
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo), conteudo="sobrescrito", confirmacao=True, sobrescrever=True)
        assert resultado.status == AcaoStatus.OK
        assert arquivo.read_text(encoding="utf-8") == "sobrescrito"
        assert resultado.dados["sobrescreveu"] is True
    
    def test_escrever_arquivo_tamanho_excedido(self, temp_mel_dir, mock_politicas):
        ferramenta = EscreverArquivo()
        conteudo_grande = "x" * (2 * 1024 * 1024)
        resultado = ferramenta.executar(caminho=str(temp_mel_dir / "grande.txt"), conteudo=conteudo_grande, confirmacao=True)
        assert resultado.status == AcaoStatus.ERRO
        assert "muito grande" in resultado.mensagem

# TESTES APAGAR_ARQUIVO
class TestApagarArquivo:
    def test_apagar_arquivo_sem_parametro(self, mock_politicas):
        ferramenta = ApagarArquivo()
        resultado = ferramenta.executar(caminho="")
        assert resultado.status == AcaoStatus.ERRO
        assert "obrigatório" in resultado.mensagem
    
    def test_apagar_arquivo_fora_base(self, temp_dir, mock_politicas):
        ferramenta = ApagarArquivo()
        arquivo = temp_dir / "fora.txt"
        arquivo.write_text("teste", encoding="utf-8")
        resultado = ferramenta.executar(caminho=str(arquivo), confirmacao=True)
        assert resultado.status == AcaoStatus.ERRO
        assert "fora do diretório permitido" in resultado.mensagem
    
    def test_apagar_arquivo_nao_existe(self, temp_mel_dir, mock_politicas):
        ferramenta = ApagarArquivo()
        resultado = ferramenta.executar(caminho=str(temp_mel_dir / "inexistente.txt"), confirmacao=True)
        assert resultado.status == AcaoStatus.ERRO
        assert "não encontrado" in resultado.mensagem
    
    def test_apagar_arquivo_sem_confirmacao(self, temp_mel_dir, mock_politicas):
        arquivo = temp_mel_dir / "teste.txt"
        arquivo.write_text("teste", encoding="utf-8")
        ferramenta = ApagarArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo), confirmacao=False)
        assert resultado.status == AcaoStatus.CONFIRMACAO
        assert resultado.requer_confirmacao is True
        assert "Confirmação necessária" in resultado.mensagem
        assert arquivo.exists()
    
    def test_apagar_arquivo_sucesso(self, temp_mel_dir, mock_politicas):
        arquivo = temp_mel_dir / "para_apagar.txt"
        arquivo.write_text("conteúdo", encoding="utf-8")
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
        assert cls.get_nome() == "ler_arquivo"
    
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

# TESTES DE SEGURANÇA: AUSÊNCIA DE SHELL=TRUE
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
        assert kwargs.get("shell") is False, "shell=True NÃO deve ser usado!"
    
    @patch("subprocess.Popen")
    def test_abrir_app_sem_shell_true(self, mock_popen, mock_politicas):
        mock_processo = MagicMock()
        mock_processo.pid = 12345
        mock_popen.return_value = mock_processo
        ferramenta = AbrirApp()
        ferramenta.executar(app="notepad")
        args, kwargs = mock_popen.call_args
        assert kwargs.get("shell") is not True, "shell=True NÃO deve ser usado!"

# TESTES DE STATUS: OK, ERRO, CONFIRMACAO, EM_ANDAMENTO
class TestStatusAcoes:
    def test_status_ok(self, temp_mel_dir, mock_politicas):
        arquivo = temp_mel_dir / "teste.txt"
        arquivo.write_text("conteúdo", encoding="utf-8")
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho=str(arquivo))
        assert resultado.status == AcaoStatus.OK
    
    def test_status_erro(self, mock_politicas):
        ferramenta = LerArquivo()
        resultado = ferramenta.executar(caminho="/inexistente.txt")
        assert resultado.status == AcaoStatus.ERRO
    
    def test_status_confirmacao_escrita(self, temp_mel_dir, mock_politicas):
        ferramenta = EscreverArquivo()
        resultado = ferramenta.executar(caminho=str(temp_mel_dir / "teste.txt"), conteudo="teste", confirmacao=False)
        assert resultado.status == AcaoStatus.CONFIRMACAO
        assert resultado.requer_confirmacao is True
    
    def test_status_confirmacao_apagar(self, temp_mel_dir, mock_politicas):
        arquivo = temp_mel_dir / "teste.txt"
        arquivo.write_text("teste", encoding="utf-8")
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
