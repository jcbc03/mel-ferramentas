"""Cálculo da boca a partir do nível de áudio. Não abre janela."""
import math
import sys
import wave
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from avatar.boca import (  # noqa: E402
    BOCA_ABERTA,
    BOCA_FECHADA,
    BOCA_MEIO,
    boca_de_nivel,
    definir_falando,
    definir_nivel_boca,
    envelope_de_wav,
    nivel_de_amostras,
    normalizar_envelope,
)
from avatar.janela import (  # noqa: E402
    W_QUADRIL,
    deformar,
    deslocamento_em,
    nivel_demonstracao,
)


def test_silencio_fecha_a_boca():
    assert boca_de_nivel(0.0) == BOCA_FECHADA
    assert boca_de_nivel(nivel_de_amostras([0] * 400)) == BOCA_FECHADA


def test_tom_medio_abre_pela_metade():
    amostras = [int(9000 * math.sin(i / 3)) for i in range(600)]
    nivel = nivel_de_amostras(amostras)
    assert 0.15 <= nivel < 0.45
    assert boca_de_nivel(nivel) == BOCA_MEIO


def test_tom_forte_abre_a_boca():
    amostras = [int(28000 * math.sin(i / 3)) for i in range(600)]
    nivel = nivel_de_amostras(amostras)
    assert nivel >= 0.45
    assert boca_de_nivel(nivel) == BOCA_ABERTA


def test_nivel_fora_da_faixa_e_cortado_pela_boca():
    assert boca_de_nivel(-0.4) == BOCA_FECHADA
    assert boca_de_nivel(2.0) == BOCA_ABERTA


def test_envelope_de_silencio_nao_abre(tmp_path):
    caminho = tmp_path / "silencio.wav"
    with wave.open(str(caminho), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(8000)
        wf.writeframes(b"\x00\x00" * 8000)
    niveis = envelope_de_wav(str(caminho), fps=20)
    assert niveis
    assert all(v == 0.0 for v in niveis)
    assert boca_de_nivel(max(niveis)) == BOCA_FECHADA


def test_envelope_normaliza_o_pico_da_fala():
    bruto = [0.0, 0.02, 0.05, 0.01]
    niveis = normalizar_envelope(bruto)
    assert niveis[2] == pytest.approx(1.0)
    assert boca_de_nivel(niveis[0]) == BOCA_FECHADA
    assert boca_de_nivel(niveis[2]) == BOCA_ABERTA


def test_definir_falando_e_nivel():
    assert definir_falando(False) == BOCA_FECHADA
    assert definir_nivel_boca(0.3) == BOCA_MEIO
    assert definir_nivel_boca(0.9) == BOCA_ABERTA


def test_boca_abre_na_proporcao_do_nivel():
    y_boca = int(0.19 * 1280)
    _, fechada = deslocamento_em(360, y_boca, 0.0, 0.0)
    _, meia = deslocamento_em(360, y_boca, 0.0, 0.5)
    _, aberta = deslocamento_em(360, y_boca, 0.0, 1.0)
    assert aberta > meia > fechada
    assert meia - fechada == pytest.approx(aberta - meia, abs=0.05)


def test_pes_nao_andam():
    for t in (0.0, 0.7, 1.4, 2.2):
        dx, dy = deslocamento_em(360, 1240, t, 1.0)
        assert abs(dx) < 0.35
        assert abs(dy) < 0.35


def test_quadril_contrario_aos_ombros():
    t = (math.pi / 2) / W_QUADRIL
    quadril, _ = deslocamento_em(360, int(0.58 * 1280), t, 0.0)
    ombro, _ = deslocamento_em(int(0.34 * 720), int(0.29 * 1280), t, 0.0)
    assert quadril > 2.0
    assert ombro < -1.0


def test_movimento_continuo_sem_degrau():
    dx0, dy0 = deslocamento_em(360, int(0.36 * 1280), 1.0, 0.4)
    dx1, dy1 = deslocamento_em(360, int(0.36 * 1280), 1.02, 0.42)
    assert math.hypot(dx1 - dx0, dy1 - dy0) < 1.2
    niveis = [nivel_demonstracao(i * 0.05) for i in range(80)]
    saltos = [abs(b - a) for a, b in zip(niveis, niveis[1:])]
    assert max(saltos) < 0.05
    assert min(niveis) < 0.05
    assert max(niveis) > 0.95


def test_malha_mexe_a_boca_e_deixa_a_borda():
    from PIL import Image

    imagem = Image.new("RGB", (360, 640), (8, 12, 20))
    pix = imagem.load()
    for y in range(640):
        cor = (y % 256, 40, 80)
        for x in range(360):
            pix[x, y] = cor
    fechada = deformar(imagem, 0.0, 0.0, passo=40)
    aberta = deformar(imagem, 0.0, 1.0, passo=40)
    assert fechada.size == imagem.size
    assert fechada.getpixel((0, 0)) == imagem.getpixel((0, 0))
    assert aberta.getpixel((0, 0)) == imagem.getpixel((0, 0))
    y_boca = int(0.20 * 640)
    assert fechada.getpixel((180, y_boca)) != aberta.getpixel((180, y_boca))


def test_tick_nao_reescala_o_quadro_inteiro():
    texto = Path(__file__).with_name("janela.py").read_text(encoding="utf-8")
    tick = texto.split("def _tick", 1)[1].split("\n    def ", 1)[0]
    assert ".resize(" not in tick
    assert ".paste(" not in tick
    assert "deformar(" in tick
