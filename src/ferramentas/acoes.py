"""
Implementação das ações/ferramentas da Mel.
Todas as ações registram execução em logs/acoes.jsonl.
"""

import json
import subprocess
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from .interface import (
    FerramentaBase,
    ParametrosAbrirApp,
    ParametrosApagarArquivo,
    ParametrosCapturarTela,
    ParametrosEscreverArquivo,
    ParametrosExecutarComando,
    ParametrosLerArquivo,
    ResultadoAcao,
    registrar_ferramenta,
)
from .politicas import (
    AcaoStatus,
    POLITICA_APP,
    POLITICA_CAPTURA_TELA,
    POLITICA_COMANDO,
    POLITICA_ESCRITA,
    validar_app,
    validar_caminho_escrita,
    validar_comando,
    validar_tamanho_arquivo,
)
from .politicas import _get_politica_captura_tela


# Caminho do arquivo de log
LOG_ACOES = Path.home() / "Mel" / "logs" / "acoes.jsonl"


def _registrar_acao(
    acao: str,
    status: str,
    parametros: Dict[str, Any],
    resultado: Optional[Dict[str, Any]] = None,
    erro: Optional[str] = None,
    inicio: Optional[float] = None,
) -> None:
    """Registra uma ação no arquivo de log JSONL."""
    try:
        LOG_ACOES.parent.mkdir(parents=True, exist_ok=True)
        registro = {
            "acao_id": str(uuid.uuid4())[:8],
            "timestamp": datetime.now().isoformat(),
            "acao": acao,
            "status": status,
            "parametros": parametros,
            "resultado": resultado,
            "erro": erro,
            "duracao_ms": int((time.time() - inicio) * 1000) if inicio else None,
        }
        with open(LOG_ACOES, "a", encoding="utf-8") as f:
            f.write(json.dumps(registro, ensure_ascii=False) + "\n")
    except Exception:
        # Falha silenciosa no logging para não quebrar a ação principal
        pass


@registrar_ferramenta
class AbrirApp(FerramentaBase):
    """Abre um aplicativo da allowlist."""
    
    @classmethod
    def get_nome(cls) -> str:
        return "abrir_app"
    
    @classmethod
    def get_descricao(cls) -> str:
        return "Abre um aplicativo permitido (allowlist explícita)"
    
    @property
    def nome(self) -> str:
        return "abrir_app"
    
    @property
    def descricao(self) -> str:
        return "Abre um aplicativo permitido (allowlist explícita)"
    
    def validar_parametros(self, **kwargs) -> tuple[bool, str]:
        app = kwargs.get("app", "")
        if not app:
            return False, "Parâmetro 'app' é obrigatório"
        return validar_app(app)
    
    def executar(self, **kwargs) -> ResultadoAcao:
        inicio = time.time()
        acao_id = str(uuid.uuid4())[:8]
        app = kwargs.get("app", "")
        args = kwargs.get("args") or []
        
        # Validação
        valido, msg = self.validar_parametros(**kwargs)
        if not valido:
            _registrar_acao("abrir_app", AcaoStatus.ERRO, {"app": app, "args": args}, erro=msg, inicio=inicio)
            return ResultadoAcao(
                status=AcaoStatus.ERRO,
                mensagem=msg,
                erro=msg,
                acao_id=acao_id,
            )
        
        # Constrói comando
        cmd = [app] + args
        
        try:
            # Executa sem shell=True
            processo = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
            )
            
            _registrar_acao(
                "abrir_app",
                AcaoStatus.OK,
                {"app": app, "args": args, "pid": processo.pid},
                {"pid": processo.pid},
                inicio=inicio,
            )
            
            return ResultadoAcao(
                status=AcaoStatus.OK,
                mensagem=f"Aplicativo '{app}' iniciado com PID {processo.pid}",
                dados={"pid": processo.pid, "comando": cmd},
                acao_id=acao_id,
            )
        except FileNotFoundError:
            msg = f"Aplicativo não encontrado: {app}"
            _registrar_acao("abrir_app", AcaoStatus.ERRO, {"app": app, "args": args}, erro=msg, inicio=inicio)
            return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=msg, acao_id=acao_id)
        except Exception as e:
            msg = f"Erro ao abrir aplicativo: {e}"
            _registrar_acao("abrir_app", AcaoStatus.ERRO, {"app": app, "args": args}, erro=msg, inicio=inicio)
            return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=str(e), acao_id=acao_id)


@registrar_ferramenta
class ExecutarComando(FerramentaBase):
    """Executa um comando da allowlist com timeout."""
    
    @classmethod
    def get_nome(cls) -> str:
        return "executar_comando"
    
    @classmethod
    def get_descricao(cls) -> str:
        return "Executa um comando permitido com timeout de 30s (sem shell=True)"
    
    @property
    def nome(self) -> str:
        return "executar_comando"
    
    @property
    def descricao(self) -> str:
        return "Executa um comando permitido com timeout de 30s (sem shell=True)"
    
    def validar_parametros(self, **kwargs) -> tuple[bool, str]:
        comando = kwargs.get("comando", [])
        if not comando:
            return False, "Parâmetro 'comando' (lista) é obrigatório"
        if not isinstance(comando, list):
            return False, "Parâmetro 'comando' deve ser uma lista de strings"
        return validar_comando(comando)
    
    def executar(self, **kwargs) -> ResultadoAcao:
        inicio = time.time()
        acao_id = str(uuid.uuid4())[:8]
        comando = kwargs.get("comando", [])
        cwd = kwargs.get("cwd")
        timeout = kwargs.get("timeout") or POLITICA_COMANDO.timeout_segundos
        captura_saida = kwargs.get("captura_saida", True)
        
        # Validação
        valido, msg = self.validar_parametros(**kwargs)
        if not valido:
            _registrar_acao("executar_comando", AcaoStatus.ERRO, {"comando": comando}, erro=msg, inicio=inicio)
            return ResultadoAcao(
                status=AcaoStatus.ERRO,
                mensagem=msg,
                erro=msg,
                acao_id=acao_id,
            )
        
        # Valida cwd
        if cwd:
            try:
                cwd_path = Path(cwd).resolve()
                base_path = POLITICA_COMANDO.cwd_permitido.resolve()
                cwd_path.relative_to(base_path)
            except (ValueError, Exception):
                msg = f"Diretório de trabalho não permitido: {cwd}. Permitido: {POLITICA_COMANDO.cwd_permitido}"
                _registrar_acao("executar_comando", AcaoStatus.ERRO, {"comando": comando, "cwd": cwd}, erro=msg, inicio=inicio)
                return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=msg, acao_id=acao_id)
        
        try:
            # Executa sem shell=True, com timeout
            resultado = subprocess.run(
                comando,
                cwd=cwd or str(POLITICA_COMANDO.cwd_permitido),
                capture_output=captura_saida,
                text=True,
                timeout=timeout,
                shell=False,  # EXPLÍCITO: nunca usar shell=True
            )
            
            dados = {
                "returncode": resultado.returncode,
                "stdout": resultado.stdout if captura_saida else "",
                "stderr": resultado.stderr if captura_saida else "",
                "comando": comando,
            }
            
            status = AcaoStatus.OK if resultado.returncode == 0 else AcaoStatus.ERRO
            msg = f"Comando executado (código {resultado.returncode})"
            
            _registrar_acao("executar_comando", status, {"comando": comando, "cwd": cwd, "timeout": timeout}, dados, inicio=inicio)
            
            return ResultadoAcao(
                status=status,
                mensagem=msg,
                dados=dados,
                erro=resultado.stderr if resultado.returncode != 0 and captura_saida else None,
                acao_id=acao_id,
            )
        except subprocess.TimeoutExpired:
            msg = f"Timeout ({timeout}s) ao executar comando"
            _registrar_acao("executar_comando", AcaoStatus.ERRO, {"comando": comando, "timeout": timeout}, erro=msg, inicio=inicio)
            return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=msg, acao_id=acao_id)
        except Exception as e:
            msg = f"Erro ao executar comando: {e}"
            _registrar_acao("executar_comando", AcaoStatus.ERRO, {"comando": comando}, erro=msg, inicio=inicio)
            return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=str(e), acao_id=acao_id)


@registrar_ferramenta
class CapturarTela(FerramentaBase):
    """Captura a tela e salva em arquivo."""
    
    @classmethod
    def get_nome(cls) -> str:
        return "capturar_tela"
    
    @classmethod
    def get_descricao(cls) -> str:
        return "Captura a tela e salva como imagem (formatos: png, jpg, bmp)"
    
    @property
    def nome(self) -> str:
        return "capturar_tela"
    
    @property
    def descricao(self) -> str:
        return "Captura a tela e salva como imagem (formatos: png, jpg, bmp)"
    
    def validar_parametros(self, **kwargs) -> tuple[bool, str]:
        politica = _get_politica_captura_tela()
        formato = kwargs.get("formato", "png").lower()
        if formato not in politica.formatos_permitidos:
            return False, f"Formato não permitido: {formato}. Permitidos: {POLITICA_CAPTURA_TELA.formatos_permitidos}"
        
        if not politica.permitido:
            return False, "Captura de tela não permitida pela política"
        
        arquivo_saida = kwargs.get("arquivo_saida")
        if arquivo_saida:
            caminho = Path(arquivo_saida)
            valido, msg = validar_caminho_escrita(caminho)
            if not valido:
                return False, msg
        
        return True, ""
    
    def executar(self, **kwargs) -> ResultadoAcao:
        inicio = time.time()
        acao_id = str(uuid.uuid4())[:8]
        arquivo_saida = kwargs.get("arquivo_saida")
        formato = kwargs.get("formato", "png").lower()
        regiao = kwargs.get("regiao")
        
        # Validação
        valido, msg = self.validar_parametros(**kwargs)
        if not valido:
            _registrar_acao("capturar_tela", AcaoStatus.ERRO, kwargs, erro=msg, inicio=inicio)
            return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=msg, acao_id=acao_id)
        
        try:
            # Tenta usar PIL/Pillow se disponível
            try:
                from PIL import ImageGrab
            except ImportError:
                msg = "Biblioteca Pillow não instalada. Instale com: pip install pillow"
                _registrar_acao("capturar_tela", AcaoStatus.ERRO, kwargs, erro=msg, inicio=inicio)
                return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=msg, acao_id=acao_id)
            
            # Define arquivo de saída
            if not arquivo_saida:
                politica = _get_politica_captura_tela()
                politica.diretorio_capturas.mkdir(parents=True, exist_ok=True)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                arquivo_saida = str(politica.diretorio_capturas / f"captura_{timestamp}.{formato}")
            
            # Captura a tela
            if regiao:
                x, y, w, h = regiao
                imagem = ImageGrab.grab(bbox=(x, y, x + w, y + h))
            else:
                imagem = ImageGrab.grab()
            
            # Salva
            imagem.save(arquivo_saida, format=formato.upper())
            
            dados = {
                "arquivo": arquivo_saida,
                "formato": formato,
                "tamanho": Path(arquivo_saida).stat().st_size,
                "resolucao": imagem.size,
            }
            
            _registrar_acao("capturar_tela", AcaoStatus.OK, kwargs, dados, inicio=inicio)
            
            return ResultadoAcao(
                status=AcaoStatus.OK,
                mensagem=f"Captura de tela salva em {arquivo_saida}",
                dados=dados,
                acao_id=acao_id,
            )
        except Exception as e:
            msg = f"Erro ao capturar tela: {e}"
            _registrar_acao("capturar_tela", AcaoStatus.ERRO, kwargs, erro=msg, inicio=inicio)
            return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=str(e), acao_id=acao_id)


@registrar_ferramenta
class LerArquivo(FerramentaBase):
    """Lê o conteúdo de um arquivo."""
    
    @classmethod
    def get_nome(cls) -> str:
        return "ler_arquivo"
    
    @classmethod
    def get_descricao(cls) -> str:
        return "Lê o conteúdo de um arquivo de texto"
    
    @property
    def nome(self) -> str:
        return "ler_arquivo"
    
    @property
    def descricao(self) -> str:
        return "Lê o conteúdo de um arquivo de texto"
    
    def validar_parametros(self, **kwargs) -> tuple[bool, str]:
        caminho = kwargs.get("caminho", "")
        if not caminho:
            return False, "Parâmetro 'caminho' é obrigatório"
        
        path = Path(caminho)
        if not path.exists():
            return False, f"Arquivo não encontrado: {caminho}"
        if not path.is_file():
            return False, f"Não é um arquivo: {caminho}"
        
        return True, ""
    
    def executar(self, **kwargs) -> ResultadoAcao:
        inicio = time.time()
        acao_id = str(uuid.uuid4())[:8]
        caminho = kwargs.get("caminho", "")
        encoding = kwargs.get("encoding", "utf-8")
        max_tamanho = kwargs.get("max_tamanho")
        
        # Validação
        valido, msg = self.validar_parametros(**kwargs)
        if not valido:
            _registrar_acao("ler_arquivo", AcaoStatus.ERRO, kwargs, erro=msg, inicio=inicio)
            return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=msg, acao_id=acao_id)
        
        try:
            path = Path(caminho)
            tamanho = path.stat().st_size
            
            if max_tamanho and tamanho > max_tamanho:
                msg = f"Arquivo muito grande: {tamanho} bytes (máximo: {max_tamanho})"
                _registrar_acao("ler_arquivo", AcaoStatus.ERRO, kwargs, erro=msg, inicio=inicio)
                return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=msg, acao_id=acao_id)
            
            conteudo = path.read_text(encoding=encoding)
            
            dados = {
                "caminho": str(path.resolve()),
                "tamanho": tamanho,
                "encoding": encoding,
                "conteudo": conteudo,
            }
            
            _registrar_acao("ler_arquivo", AcaoStatus.OK, kwargs, dados, inicio=inicio)
            
            return ResultadoAcao(
                status=AcaoStatus.OK,
                mensagem=f"Arquivo lido: {caminho} ({tamanho} bytes)",
                dados=dados,
                acao_id=acao_id,
            )
        except UnicodeDecodeError as e:
            msg = f"Erro de encoding ({encoding}): {e}"
            _registrar_acao("ler_arquivo", AcaoStatus.ERRO, kwargs, erro=msg, inicio=inicio)
            return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=str(e), acao_id=acao_id)
        except Exception as e:
            msg = f"Erro ao ler arquivo: {e}"
            _registrar_acao("ler_arquivo", AcaoStatus.ERRO, kwargs, erro=msg, inicio=inicio)
            return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=str(e), acao_id=acao_id)


@registrar_ferramenta
class EscreverArquivo(FerramentaBase):
    """Escreve conteúdo em um arquivo (restrito a ~/Mel, exige confirmação)."""
    
    @classmethod
    def get_nome(cls) -> str:
        return "escrever_arquivo"
    
    @classmethod
    def get_descricao(cls) -> str:
        return "Escreve conteúdo em arquivo (restrito a ~/Mel, exige confirmação)"
    
    @property
    def nome(self) -> str:
        return "escrever_arquivo"
    
    @property
    def descricao(self) -> str:
        return "Escreve conteúdo em arquivo (restrito a ~/Mel, exige confirmação)"
    
    def validar_parametros(self, **kwargs) -> tuple[bool, str]:
        caminho = kwargs.get("caminho", "")
        if not caminho:
            return False, "Parâmetro 'caminho' é obrigatório"
        
        path = Path(caminho)
        valido, msg = validar_caminho_escrita(path)
        if not valido:
            return False, msg
        
        conteudo = kwargs.get("conteudo", "")
        valido, msg = validar_tamanho_arquivo(len(conteudo.encode("utf-8")))
        if not valido:
            return False, msg
        
        # Verifica se arquivo existe e se sobrescrever é permitido
        if path.exists() and not kwargs.get("sobrescrever", False):
            return False, f"Arquivo já existe: {caminho}. Use sobrescrever=True"
        
        # Verifica confirmação
        if POLITICA_ESCRITA.exigir_confirmacao and not kwargs.get("confirmacao", False):
            return False, "Confirmação necessária: passe confirmacao=True"
        
        return True, ""
    
    def executar(self, **kwargs) -> ResultadoAcao:
        inicio = time.time()
        acao_id = str(uuid.uuid4())[:8]
        caminho = kwargs.get("caminho", "")
        conteudo = kwargs.get("conteudo", "")
        encoding = kwargs.get("encoding", "utf-8")
        confirmacao = kwargs.get("confirmacao", False)
        sobrescrever = kwargs.get("sobrescrever", False)
        
        # Validação
        valido, msg = self.validar_parametros(**kwargs)
        if not valido:
            status = AcaoStatus.CONFIRMACAO if "Confirmação necessária" in msg else AcaoStatus.ERRO
            _registrar_acao("escrever_arquivo", status, {"caminho": caminho, "tamanho": len(conteudo)}, erro=msg, inicio=inicio)
            return ResultadoAcao(
                status=status,
                mensagem=msg,
                erro=msg if status == AcaoStatus.ERRO else None,
                requer_confirmacao=status == AcaoStatus.CONFIRMACAO,
                acao_id=acao_id,
            )
        
        try:
            path = Path(caminho)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(conteudo, encoding=encoding)
            
            tamanho = path.stat().st_size
            dados = {
                "caminho": str(path.resolve()),
                "tamanho": tamanho,
                "encoding": encoding,
                "sobrescreveu": sobrescrever and path.exists(),
            }
            
            _registrar_acao("escrever_arquivo", AcaoStatus.OK, {"caminho": caminho, "tamanho": tamanho}, dados, inicio=inicio)
            
            return ResultadoAcao(
                status=AcaoStatus.OK,
                mensagem=f"Arquivo escrito: {caminho} ({tamanho} bytes)",
                dados=dados,
                acao_id=acao_id,
            )
        except Exception as e:
            msg = f"Erro ao escrever arquivo: {e}"
            _registrar_acao("escrever_arquivo", AcaoStatus.ERRO, {"caminho": caminho}, erro=msg, inicio=inicio)
            return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=str(e), acao_id=acao_id)


@registrar_ferramenta
class ApagarArquivo(FerramentaBase):
    """Apaga um arquivo (restrito a ~/Mel, exige confirmação)."""
    
    @classmethod
    def get_nome(cls) -> str:
        return "apagar_arquivo"
    
    @classmethod
    def get_descricao(cls) -> str:
        return "Apaga um arquivo (restrito a ~/Mel, exige confirmação)"
    
    @property
    def nome(self) -> str:
        return "apagar_arquivo"
    
    @property
    def descricao(self) -> str:
        return "Apaga um arquivo (restrito a ~/Mel, exige confirmação)"
    
    def validar_parametros(self, **kwargs) -> tuple[bool, str]:
        caminho = kwargs.get("caminho", "")
        if not caminho:
            return False, "Parâmetro 'caminho' é obrigatório"
        
        path = Path(caminho)
        valido, msg = validar_caminho_escrita(path)
        if not valido:
            return False, msg
        
        if not path.exists():
            return False, f"Arquivo não encontrado: {caminho}"
        if not path.is_file():
            return False, f"Não é um arquivo: {caminho}"
        
        # Verifica confirmação
        if POLITICA_ESCRITA.exigir_confirmacao_apagar and not kwargs.get("confirmacao", False):
            return False, "Confirmação necessária: passe confirmacao=True"
        
        return True, ""
    
    def executar(self, **kwargs) -> ResultadoAcao:
        inicio = time.time()
        acao_id = str(uuid.uuid4())[:8]
        caminho = kwargs.get("caminho", "")
        confirmacao = kwargs.get("confirmacao", False)
        
        # Validação
        valido, msg = self.validar_parametros(**kwargs)
        if not valido:
            status = AcaoStatus.CONFIRMACAO if "Confirmação necessária" in msg else AcaoStatus.ERRO
            _registrar_acao("apagar_arquivo", status, {"caminho": caminho}, erro=msg, inicio=inicio)
            return ResultadoAcao(
                status=status,
                mensagem=msg,
                erro=msg if status == AcaoStatus.ERRO else None,
                requer_confirmacao=status == AcaoStatus.CONFIRMACAO,
                acao_id=acao_id,
            )
        
        try:
            path = Path(caminho)
            tamanho = path.stat().st_size
            path.unlink()
            
            dados = {
                "caminho": str(path.resolve()),
                "tamanho_anterior": tamanho,
            }
            
            _registrar_acao("apagar_arquivo", AcaoStatus.OK, {"caminho": caminho}, dados, inicio=inicio)
            
            return ResultadoAcao(
                status=AcaoStatus.OK,
                mensagem=f"Arquivo apagado: {caminho} ({tamanho} bytes)",
                dados=dados,
                acao_id=acao_id,
            )
        except Exception as e:
            msg = f"Erro ao apagar arquivo: {e}"
            _registrar_acao("apagar_arquivo", AcaoStatus.ERRO, {"caminho": caminho}, erro=msg, inicio=inicio)
            return ResultadoAcao(status=AcaoStatus.ERRO, mensagem=msg, erro=str(e), acao_id=acao_id)
