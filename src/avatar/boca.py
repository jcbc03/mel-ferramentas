"""
Boca da Mel a partir do nível de áudio.

A voz chama `notificar_audio(caminho_wav)` depois de sintetizar, ou
`definir_nivel_boca(nivel)` com um valor de 0 a 1. A janela
(`python -m src.avatar.janela`) lê o mesmo estado, também entre processos,
pelo arquivo em tempo real na pasta temporária.

Limiares de `boca_de_nivel` (nível já em 0..1):
- abaixo de 0.15: fechada
- abaixo de 0.45: meio aberta
- resto: aberta
"""
from __future__ import annotations

import json
import math
import os
import tempfile
import threading
import time
import wave
from pathlib import Path

BOCA_FECHADA = "fechada"
BOCA_MEIO = "meio"
BOCA_ABERTA = "aberta"

LIMIAR_MEIO = 0.15
LIMIAR_ABERTA = 0.45
# RMS absoluto (pico int16 = 1) abaixo disto conta como silêncio.
SILENCIO_RMS = 0.008
FPS_ENVELOPE = 30

ARQUIVO_ESTADO = Path(tempfile.gettempdir()) / "mel-ferramentas-avatar-boca.json"

_trava = threading.Lock()
_nivel = 0.0


def boca_de_nivel(nivel: float) -> str:
    """Converte um nível de áudio 0..1 no quadro da boca. Fora da faixa, corta."""
    if nivel < LIMIAR_MEIO:
        return BOCA_FECHADA
    if nivel < LIMIAR_ABERTA:
        return BOCA_MEIO
    return BOCA_ABERTA


def nivel_de_amostras(amostras) -> float:
    """RMS de um bloco. Inteiros tratados como int16; floats até 1.5 como -1..1."""
    amostras = list(amostras)
    if not amostras:
        return 0.0
    pico = max(abs(float(v)) for v in amostras)
    escala = 1.0 if pico <= 1.5 else 32767.0
    energia = 0.0
    for v in amostras:
        x = float(v) / escala
        energia += x * x
    return max(0.0, min(1.0, math.sqrt(energia / len(amostras))))


def normalizar_envelope(bruto: list[float]) -> list[float]:
    """Leva o pico do trecho a 1. Silêncio fica em zero, senão a fala não abre a boca."""
    if not bruto:
        return []
    pico = max(bruto)
    if pico < SILENCIO_RMS:
        return [0.0] * len(bruto)
    return [max(0.0, min(1.0, v / pico)) for v in bruto]


def envelope_de_wav(caminho: str, fps: int = FPS_ENVELOPE) -> list[float]:
    """RMS por quadro de vídeo, normalizado pelo pico do arquivo. WAV 16-bit."""
    try:
        with wave.open(caminho, "rb") as wf:
            canais = wf.getnchannels()
            largura = wf.getsampwidth()
            taxa = wf.getframerate()
            n = wf.getnframes()
            bruto = wf.readframes(n)
    except (wave.Error, FileNotFoundError, OSError):
        return []
    if largura != 2 or n <= 0 or taxa <= 0:
        return []
    import struct
    try:
        amostras = struct.unpack("<" + "h" * (n * canais), bruto)
    except struct.error:
        return []
    if canais == 2:
        amostras = [
            (amostras[i] + amostras[i + 1]) / 2
            for i in range(0, len(amostras), 2)
        ]
    por_quadro = max(1, int(taxa / fps))
    niveis = []
    for i in range(0, len(amostras), por_quadro):
        bloco = amostras[i:i + por_quadro]
        if bloco:
            niveis.append(nivel_de_amostras(bloco))
    return normalizar_envelope(niveis)


def _gravar(payload: dict) -> None:
    texto = json.dumps(payload, ensure_ascii=False)
    tmp = ARQUIVO_ESTADO.with_suffix(".tmp")
    tmp.write_text(texto, encoding="utf-8")
    os.replace(tmp, ARQUIVO_ESTADO)


def _ler() -> dict | None:
    try:
        return json.loads(ARQUIVO_ESTADO.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def definir_nivel_boca(nivel: float) -> str:
    """A voz (ou qualquer módulo) chama isto com o nível RMS de 0 a 1."""
    global _nivel
    try:
        valor = float(nivel)
    except (TypeError, ValueError):
        valor = 0.0
    valor = max(0.0, min(1.0, valor))
    boca = boca_de_nivel(valor)
    with _trava:
        _nivel = valor
    _gravar({"modo": "nivel", "nivel": valor, "inicio": time.time()})
    return boca


def definir_falando(falando: bool) -> str:
    """Atalho sim/não quando não há nível de áudio."""
    return definir_nivel_boca(0.8 if falando else 0.0)


def notificar_audio(caminho: str, fps: int = FPS_ENVELOPE) -> None:
    """Agenda a boca pelo envelope RMS de um WAV. Não reproduz o som."""
    if not caminho:
        return
    niveis = envelope_de_wav(caminho, fps=fps)
    if not niveis:
        definir_nivel_boca(0.0)
        return
    inicio = time.time()
    with _trava:
        global _nivel
        _nivel = niveis[0]
    _gravar({
        "modo": "envelope",
        "inicio": inicio,
        "fps": fps,
        "niveis": [round(v, 4) for v in niveis],
    })


def obter_nivel_boca() -> float:
    """Nível que a janela deve mostrar agora. 0 se ninguém estiver falando."""
    dados = _ler()
    if not dados:
        with _trava:
            return _nivel
    if dados.get("modo") == "envelope":
        niveis = dados.get("niveis") or []
        if not niveis:
            return 0.0
        fps = float(dados.get("fps") or FPS_ENVELOPE)
        idx = int((time.time() - float(dados.get("inicio") or 0)) * fps)
        if idx < 0 or idx >= len(niveis):
            return 0.0
        return float(niveis[idx])
    try:
        return max(0.0, min(1.0, float(dados.get("nivel", 0.0))))
    except (TypeError, ValueError):
        return 0.0
