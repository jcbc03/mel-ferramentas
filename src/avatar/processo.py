"""Ciclo de vida da janela do avatar quando usada pelo agente."""
from __future__ import annotations

import atexit
import logging
import subprocess
import sys
import threading
from pathlib import Path

def _obter_raiz() -> Path:
    """Obtém raiz do projeto compatível com PyInstaller e desenvolvimento."""
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parents[2]

_RAIZ = _obter_raiz()
_trava = threading.Lock()
_processo: subprocess.Popen | None = None
_limpeza_registrada = False


def iniciar_janela() -> subprocess.Popen | None:
    """Abre uma única janela para o processo do agente no Windows."""
    global _processo, _limpeza_registrada
    if sys.platform != "win32":
        return None

    with _trava:
        if _processo is not None and _processo.poll() is None:
            return _processo

        # Inicia a janela Tkinter SEM CREATE_NO_WINDOW para permitir que a GUI apareça
        # Use DETACHED_PROCESS para desanexar do console pai, mas permitir GUI
        creation_flags = getattr(subprocess, "DETACHED_PROCESS", 0)

        try:
            _processo = subprocess.Popen(
                [sys.executable, "-m", "src.avatar.janela"],
                cwd=_RAIZ,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creation_flags,
            )
        except OSError:
            logging.getLogger(__name__).exception("Não foi possível iniciar a janela da Mel")
            _processo = None
            return None

        if not _limpeza_registrada:
            atexit.register(fechar_janela)
            _limpeza_registrada = True
        return _processo


def fechar_janela() -> None:
    """Fecha apenas a janela iniciada por este processo do agente."""
    global _processo
    with _trava:
        processo = _processo
        _processo = None

    if processo is None or processo.poll() is not None:
        return
    processo.terminate()
    try:
        processo.wait(timeout=2)
    except subprocess.TimeoutExpired:
        processo.kill()
        processo.wait(timeout=2)
