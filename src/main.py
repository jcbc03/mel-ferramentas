"""
Integrador da Mel — orquestra Núcleo, Ferramentas, Voz e Painel via barramento.

Modo padrão: mock (sem API real, sem ações destrutivas reais).
Uso:
  python -m src.main
  python -m src.main --demo calculadora
  python -m src.main --demo apagar
  python -m src.main --chat
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock, patch

# Garante raiz do projeto no path
_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.nucleo.barramento import (  # noqa: E402
    EstadoAvatar,
    TipoEvento,
    obter_barramento,
    resetar_barramento,
)
import src.ferramentas.acoes  # noqa: E402,F401
from src.ferramentas.interface import executar_ferramenta  # noqa: E402
from src.ferramentas.politicas import AcaoStatus  # noqa: E402
import src.ferramentas.politicas as politicas_module  # noqa: E402


def _coletar_eventos() -> List[Dict[str, Any]]:
    """Registra callbacks e devolve a lista mutável de eventos capturados."""
    eventos: List[Dict[str, Any]] = []
    bus = obter_barramento()

    def on_estado(ev: Any) -> None:
        eventos.append({"tipo": "estado", "valor": getattr(ev, "valor", None)})

    def on_fala(ev: Any) -> None:
        eventos.append({
            "tipo": "fala",
            "texto": getattr(ev, "texto", ""),
            "audio_path": getattr(ev, "audio_path", ""),
        })

    def on_acao(ev: Any) -> None:
        eventos.append({
            "tipo": "acao",
            "nome": getattr(ev, "nome", ""),
            "status": getattr(ev, "status", ""),
            "detalhe": getattr(ev, "detalhe", ""),
        })

    bus.registrar_callback(TipoEvento.ESTADO, on_estado)
    bus.registrar_callback(TipoEvento.FALA, on_fala)
    bus.registrar_callback(TipoEvento.ACAO, on_acao)
    return eventos


def _politicas_temp(base: Path):
    """Context manager de políticas apontando para pasta temporária."""
    mock_escrita = MagicMock()
    mock_escrita.diretorio_base = base
    mock_escrita.extensoes_permitidas = frozenset({".txt", ".md", ".json", ".jsonl", ".py"})
    mock_escrita.tamanho_maximo_bytes = 1024 * 1024
    mock_escrita.exigir_confirmacao = True
    mock_escrita.exigir_confirmacao_apagar = True

    mock_app = MagicMock()
    mock_app.apps_permitidos = frozenset({"calc", "calc.exe", "calculator", "notepad", "echo"})

    mock_comando = MagicMock()
    mock_comando.comandos_permitidos = frozenset({"echo", "python"})
    mock_comando.args_proibidos = frozenset({"rm -rf", "del /f /s /q"})
    mock_comando.timeout_segundos = 5
    mock_comando.cwd_permitido = base

    mock_captura = MagicMock()
    mock_captura.permitido = True
    mock_captura.formatos_permitidos = frozenset({"png", "jpg"})
    mock_captura.diretorio_capturas = base / "capturas"
    mock_captura.diretorio_capturas.mkdir(parents=True, exist_ok=True)

    return (
        patch.object(politicas_module, "POLITICA_ESCRITA", mock_escrita),
        patch.object(politicas_module, "POLITICA_APP", mock_app),
        patch.object(politicas_module, "POLITICA_COMANDO", mock_comando),
        patch.object(politicas_module, "POLITICA_CAPTURA_TELA", mock_captura),
        patch("src.ferramentas.acoes.POLITICA_ESCRITA", mock_escrita),
        patch("src.ferramentas.acoes.POLITICA_APP", mock_app),
        patch("src.ferramentas.acoes.POLITICA_COMANDO", mock_comando),
        patch("src.ferramentas.acoes.POLITICA_CAPTURA_TELA", mock_captura),
    )


def demo_abrir_calculadora() -> Dict[str, Any]:
    """
    Fluxo E2E mock: 'abre a calculadora'.
    Emite pensando → ação → falando/feliz. Não abre app real (Popen mockado).
    """
    resetar_barramento()
    bus = obter_barramento()
    eventos = _coletar_eventos()

    with tempfile.TemporaryDirectory(prefix="mel_e2e_") as tmp:
        base = Path(tmp) / "Mel"
        base.mkdir()
        patches = _politicas_temp(base)
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7]:
            bus.emitir_estado(EstadoAvatar.PENSANDO)
            bus.emitir_acao("abrir_app", "em_andamento", "Abrindo calculadora")

            with patch("subprocess.Popen") as mock_popen:
                proc = MagicMock()
                proc.pid = 4242
                mock_popen.return_value = proc
                resultado = executar_ferramenta("abrir_app", app="calc")

            status = resultado.get("status")
            if status == AcaoStatus.OK.value or status == "ok":
                bus.emitir_acao("abrir_app", "ok", resultado.get("mensagem", ""))
                bus.emitir_estado(EstadoAvatar.FALANDO)
                bus.emitir_fala("Pronto! Abri a calculadora.", audio_path="")
                bus.emitir_estado(EstadoAvatar.FELIZ)
            else:
                bus.emitir_acao("abrir_app", "erro", resultado.get("erro") or resultado.get("mensagem", ""))
                bus.emitir_estado(EstadoAvatar.CONFUSA)

    return {"resultado": resultado, "eventos": eventos}


def demo_apagar_com_confirmacao() -> Dict[str, Any]:
    """
    Fluxo E2E mock: 'apaga o arquivo X' sem confirmação → alerta/confirmação.
    Não apaga nada real.
    """
    resetar_barramento()
    bus = obter_barramento()
    eventos = _coletar_eventos()

    with tempfile.TemporaryDirectory(prefix="mel_e2e_") as tmp:
        base = Path(tmp) / "Mel"
        base.mkdir()
        alvo = base / "rascunho.txt"
        alvo.write_text("conteúdo temporário", encoding="utf-8")

        patches = _politicas_temp(base)
        with patches[0], patches[1], patches[2], patches[3], patches[4], patches[5], patches[6], patches[7]:
            bus.emitir_estado(EstadoAvatar.PENSANDO)
            bus.emitir_acao("apagar_arquivo", "em_andamento", f"Pedido para apagar {alvo.name}")

            # Sem confirmação → deve pedir confirmação
            resultado = executar_ferramenta(
                "apagar_arquivo",
                caminho=str(alvo),
                confirmacao=False,
            )

            if resultado.get("requer_confirmacao") or resultado.get("status") in (
                AcaoStatus.CONFIRMACAO.value,
                "confirmacao",
            ):
                bus.emitir_acao("apagar_arquivo", "confirmacao", resultado.get("mensagem", ""))
                bus.emitir_estado(EstadoAvatar.ALERTA)
                bus.emitir_fala(
                    f"Posso apagar {alvo.name}? Preciso da sua confirmação.",
                    audio_path="",
                )
            else:
                bus.emitir_acao("apagar_arquivo", "erro", "Esperava confirmação")
                bus.emitir_estado(EstadoAvatar.CONFUSA)

            # Arquivo ainda existe (nada real apagado)
            ainda_existe = alvo.exists()

    return {
        "resultado": resultado,
        "eventos": eventos,
        "arquivo_preservado": ainda_existe,
    }


def executar_chat() -> int:
    """Executa o loop real no terminal, com avatar e voz local quando disponíveis."""
    from src.nucleo.loop import criar_loop

    resetar_barramento()
    bus = obter_barramento()

    def reproduzir_fala(evento: Any) -> None:
        if not evento.audio_path:
            return
        try:
            import winsound
            winsound.PlaySound(evento.audio_path, winsound.SND_FILENAME)
        except (ImportError, OSError, RuntimeError):
            pass

    bus.registrar_callback(TipoEvento.FALA, reproduzir_fala)
    loop = criar_loop(barramento=bus)
    print("Mel pronta. Digite 'sair' para encerrar.")
    try:
        while True:
            mensagem = input("Você: ").strip()
            if mensagem.lower() in {"sair", "/sair"}:
                break
            if mensagem:
                print(f"Mel: {loop.processar_mensagem(mensagem)}")
    except (EOFError, KeyboardInterrupt):
        print()
    finally:
        bus.remover_callback(TipoEvento.FALA, reproduzir_fala)
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Agente conversacional da Mel")
    parser.add_argument(
        "--chat",
        action="store_true",
        help="Inicia o agente conversacional com janela do avatar",
    )
    parser.add_argument(
        "--demo",
        choices=["calculadora", "apagar", "todos"],
        default="todos",
        help="Fluxo de demonstração mockado",
    )
    args = parser.parse_args(argv)

    if args.chat:
        return executar_chat()

    print("Mel — integrador (modo mock, sem API real)")
    print("-" * 50)

    ok = True
    if args.demo in ("calculadora", "todos"):
        out = demo_abrir_calculadora()
        estados = [e["valor"] for e in out["eventos"] if e["tipo"] == "estado"]
        print(f"[calculadora] status={out['resultado'].get('status')} estados={estados}")
        if out["resultado"].get("status") not in ("ok", AcaoStatus.OK.value):
            ok = False
        if "pensando" not in estados or "feliz" not in estados:
            ok = False

    if args.demo in ("apagar", "todos"):
        out = demo_apagar_com_confirmacao()
        estados = [e["valor"] for e in out["eventos"] if e["tipo"] == "estado"]
        print(
            f"[apagar] status={out['resultado'].get('status')} "
            f"estados={estados} preservado={out['arquivo_preservado']}"
        )
        if not out["arquivo_preservado"]:
            ok = False
        if "alerta" not in estados:
            ok = False

    print("-" * 50)
    print("OK" if ok else "FALHOU")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
