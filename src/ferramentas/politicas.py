
"""
Políticas de segurança e allowlists para as ferramentas da Mel.
Define quais ações são permitidas, restrições de caminhos e confirmações necessárias.
"""

from pathlib import Path
from typing import FrozenSet, List
from dataclasses import dataclass
from enum import Enum


class AcaoStatus(str, Enum):
    """Status possíveis de uma ação registrada."""
    OK = "ok"
    ERRO = "erro"
    CONFIRMACAO = "confirmacao"
    EM_ANDAMENTO = "em_andamento"


@dataclass(frozen=True)
class PoliticaEscrita:
    """Política para operações de escrita/apagamento."""
    # Diretório base permitido para escrita (padrão: ~/Mel)
    diretorio_base: Path = Path.home() / "Mel"
    # Extensões de arquivo permitidas para escrita
    extensoes_permitidas: FrozenSet[str] = frozenset({
        ".txt", ".md", ".json", ".jsonl", ".yaml", ".yml",
        ".py", ".js", ".ts", ".html", ".css", ".csv",
        ".log", ".ini", ".cfg", ".toml", ".xml"
    })
    # Tamanho máximo de arquivo para escrita (10 MB)
    tamanho_maximo_bytes: int = 10 * 1024 * 1024
    # Exige confirmação explícita para escrita
    exigir_confirmacao: bool = True
    # Exige confirmação explícita para apagamento
    exigir_confirmacao_apagar: bool = True


@dataclass(frozen=True)
class PoliticaComando:
    """Política para execução de comandos."""
    # Comandos permitidos (allowlist explícita)
    comandos_permitidos: FrozenSet[str] = frozenset({
        "python", "python3", "pip", "pip3",
        "node", "npm", "npx",
        "git", "git.exe",
        "dir", "ls", "find", "grep", "cat", "type",
        "echo", "pwd", "cd", "mkdir", "rmdir",
        "copy", "cp", "move", "mv", "del", "rm",
        "notepad", "code", "cursor",
        "ping", "ipconfig", "netstat",
        "python -m pytest", "python -m unittest",
    })
    # Argumentos perigosos proibidos
    args_proibidos: FrozenSet[str] = frozenset({
        "rm -rf", "del /f /s /q", "format", "fdisk",
        "shutdown", "reboot", "halt", "poweroff",
        "mkfs", "dd if=", "> /dev/", "curl | sh",
        "wget | sh", "eval ", "exec ", "source ",
    })
    # Timeout padrão em segundos
    timeout_segundos: int = 30
    # Diretório de trabalho permitido (padrão: ~/Mel)
    cwd_permitido: Path = Path.home() / "Mel"


@dataclass(frozen=True)
class PoliticaApp:
    """Política para abertura de aplicativos."""
    # Aplicativos permitidos (allowlist explícita)
    apps_permitidos: FrozenSet[str] = frozenset({
        "notepad", "notepad.exe",
        "code", "code.exe", "cursor", "cursor.exe",
        "calc", "calc.exe", "calculator", "calculator.exe",
        "mspaint", "mspaint.exe",
        "explorer", "explorer.exe",
        "cmd", "cmd.exe", "powershell", "powershell.exe",
        "python", "python.exe", "python3", "python3.exe",
        "chrome", "chrome.exe", "msedge", "msedge.exe",
        "firefox", "firefox.exe",
    })


@dataclass(frozen=True)
class PoliticaCapturaTela:
    """Política para captura de tela."""
    # Permitir captura de tela
    permitido: bool = True
    # Formatos permitidos
    formatos_permitidos: FrozenSet[str] = frozenset({"png", "jpg", "jpeg", "bmp"})
    # Diretório para salvar capturas (padrão: ~/Mel/capturas)
    diretorio_capturas: Path = Path.home() / "Mel" / "capturas"


# Instâncias globais das políticas (podem ser sobrescritas em testes)
POLITICA_ESCRITA = PoliticaEscrita()
POLITICA_COMANDO = PoliticaComando()
POLITICA_APP = PoliticaApp()
POLITICA_CAPTURA_TELA = PoliticaCapturaTela()


def _get_politica_escrita() -> PoliticaEscrita:
    """Obtém a política de escrita atual (leitura dinâmica para suportar mocks em testes)."""
    from . import politicas as _pol
    return _pol.POLITICA_ESCRITA


def _get_politica_comando() -> PoliticaComando:
    """Obtém a política de comando atual (leitura dinâmica para suportar mocks em testes)."""
    from . import politicas as _pol
    return _pol.POLITICA_COMANDO


def _get_politica_app() -> PoliticaApp:
    """Obtém a política de app atual (leitura dinâmica para suportar mocks em testes)."""
    from . import politicas as _pol
    return _pol.POLITICA_APP


def _get_politica_captura_tela() -> PoliticaCapturaTela:
    """Obtém a política de captura de tela atual (leitura dinâmica para suportar mocks em testes)."""
    from . import politicas as _pol
    return _pol.POLITICA_CAPTURA_TELA


def validar_caminho_escrita(caminho: Path) -> tuple[bool, str]:
    """
    Valida se um caminho está dentro do diretório base permitido para escrita.
    
    Returns:
        (valido, mensagem_erro)
    """
    try:
        caminho_resolvido = caminho.resolve()
        base_resolvido = _get_politica_escrita().diretorio_base.resolve()
        
        # Verifica se está dentro do diretório base
        caminho_resolvido.relative_to(base_resolvido)
    except ValueError:
        return False, f"Caminho fora do diretório permitido: {_get_politica_escrita().diretorio_base}"
    except Exception as e:
        return False, f"Erro ao resolver caminho: {e}"
    
    # Verifica extensão
    politica = _get_politica_escrita()
    if caminho.suffix.lower() not in politica.extensoes_permitidas:
        return False, f"Extensão não permitida: {caminho.suffix}. Permitidas: {politica.extensoes_permitidas}"
    
    return True, ""


def validar_comando(comando: List[str]) -> tuple[bool, str]:
    """
    Valida se um comando está na allowlist e não contém argumentos perigosos.
    
    Returns:
        (valido, mensagem_erro)
    """
    if not comando:
        return False, "Comando vazio"
    
    cmd_base = comando[0].lower()
    
    # Verifica se o comando base está na allowlist
    comando_permitido = False
    politica = _get_politica_comando()
    for permitido in politica.comandos_permitidos:
        if permitido.lower() == cmd_base or permitido.lower().startswith(cmd_base + " "):
            comando_permitido = True
            break
    
    if not comando_permitido:
        return False, f"Comando não permitido: {cmd_base}. Permitidos: {sorted(politica.comandos_permitidos)}"
    
    # Verifica argumentos perigosos
    comando_str = " ".join(comando).lower()
    for proibido in politica.args_proibidos:
        if proibido.lower() in comando_str:
            return False, f"Argumento perigoso detectado: {proibido}"
    
    return True, ""


def validar_app(app: str) -> tuple[bool, str]:
    """
    Valida se um aplicativo está na allowlist.
    
    Returns:
        (valido, mensagem_erro)
    """
    app_lower = app.lower()
    politica = _get_politica_app()
    for permitido in politica.apps_permitidos:
        if permitido.lower() == app_lower or (permitido.lower().endswith(".exe") and permitido.lower().startswith(app_lower)):
            return True, ""
    
    return False, f"Aplicativo não permitido: {app}. Permitidos: {sorted(politica.apps_permitidos)}"


def validar_tamanho_arquivo(tamanho: int) -> tuple[bool, str]:
    """Valida se o tamanho do arquivo está dentro do limite."""
    politica = _get_politica_escrita()
    if tamanho > politica.tamanho_maximo_bytes:
        return False, f"Arquivo muito grande: {tamanho} bytes (máximo: {politica.tamanho_maximo_bytes})"
    return True, ""
