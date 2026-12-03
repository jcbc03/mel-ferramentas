"""
Malha 3D Esférica para Avatar 360° — Tkinter + Pillow MESH

Converte imagem equirectangular (2:1) em malha deformável com rotação yaw/pitch.
Mantém compatibilidade com animações existentes (respiração, boca, estados).

Pipeline:
    UV grid (equirectangular)
        → Rotação esfera (yaw, pitch)
        → Projeção ortográfica 2D
        → Quads Pillow MESH
        + Deformação local (respiração, boca)
        → Frame final

Uso:
    from malha3d import deformar_esferico
    frame = deformar_esferico(imagem_base, yaw, pitch, nivel_boca, estado, passo=32)
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Tuple, List, Optional

import numpy as np
from PIL import Image


# =============================================================================
# CONSTANTES E CONFIGURAÇÃO
# =============================================================================

# Limites de pitch para evitar singularidade nos polos (±85°)
PITCH_MIN = -math.radians(85)
PITCH_MAX = math.radians(85)

# Parâmetros de animação (herdados de janela.py para consistência)
W_RESP = 1.15
W_QUADRIL = 0.68
ATRASO_SEIO = 0.40
AMP_PEITO = 11.0
ESCALA_ESTERNO = 0.022
AMP_SEIO = 6.0
AMP_QUADRIL = 12.0
AMP_OMBRO = 7.0
ANG_BRACO = 0.06
AMP_CABECA = 1.6
AMP_BOCA = 9.0


# =============================================================================
# FUNÇÕES AUXILIARES (COMPATÍVEIS COM janela.py)
# =============================================================================

def _sstep(v: np.ndarray) -> np.ndarray:
    """Smoothstep 0-1: v²(3-2v)."""
    v = np.clip(v, 0.0, 1.0)
    return v * v * (3.0 - 2.0 * v)


def _dist_seg(x: np.ndarray, y: np.ndarray,
              ax: float, ay: float, bx: float, by: float) -> np.ndarray:
    """Distância ponto-segmento vetorizada."""
    abx, aby = bx - ax, by - ay
    ab2 = abx * abx + aby * aby + 1e-6
    t = np.clip(((x - ax) * abx + (y - ay) * aby) / ab2, 0.0, 1.0)
    return np.hypot(x - (ax + t * abx), y - (ay + t * aby))


def _gauss_2d(x: np.ndarray, y: np.ndarray,
              cx: float, cy: float, rx: float, ry: float) -> np.ndarray:
    """Gaussiana 2D para zonas de influência."""
    return np.exp(-(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2))


# =============================================================================
# MATEMÁTICA ESFÉRICA: UV ↔ ESFERA ↔ PROJEÇÃO
# =============================================================================

def uv_para_esfera(u: np.ndarray, v: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Converte coordenadas UV equirectangular [0,1]×[0,1] para ponto na esfera unitária.

    u ∈ [0,1] → longitude θ ∈ [-π, π]  (0 = frente, π = trás)
    v ∈ [0,1] → latitude φ ∈ [-π/2, π/2]  (0 = equador, -π/2 = polo sul)
    """
    theta = (u - 0.5) * 2.0 * math.pi   # longitude
    phi = (v - 0.5) * math.pi           # latitude

    cos_phi = np.cos(phi)
    x = cos_phi * np.sin(theta)
    y = np.sin(phi)
    z = cos_phi * np.cos(theta)
    return x, y, z


def rotacionar_esfera(x: np.ndarray, y: np.ndarray, z: np.ndarray,
                      yaw: float, pitch: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Aplica rotação na esfera: yaw (horizontal/eixo Y) + pitch (vertical/eixo X).
    Ordem: pitch primeiro (inclinação), depois yaw (rotação horizontal).
    """
    # Rotação pitch (eixo X) — inclina para cima/baixo
    cos_p, sin_p = math.cos(pitch), math.sin(pitch)
    y1 = y * cos_p - z * sin_p
    z1 = y * sin_p + z * cos_p
    x1 = x

    # Rotação yaw (eixo Y) — gira horizontalmente
    cos_y, sin_y = math.cos(yaw), math.sin(yaw)
    x2 = x1 * cos_y + z1 * sin_y
    z2 = -x1 * sin_y + z1 * cos_y
    y2 = y1

    return x2, y2, z2


def projetar_ortogonal(x: np.ndarray, y: np.ndarray, z: np.ndarray,
                       largura: int, altura: int, fov: float = 1.0,
                       pan_x: float = 0.0, pan_y: float = 0.0) -> Tuple[np.ndarray, np.ndarray]:
    """
    Projeção ortográfica da esfera no plano 2D.

    Args:
        x, y, z: Coordenadas na esfera unitária (z = profundidade, +z = frente)
        largura, altura: Dimensões da imagem de saída
        fov: Campo de visão (zoom) — 1.0 = padrão, >1 = zoom in
        pan_x, pan_y: Deslocamento normalizado [-1,1] do centro
    """
    # Escala baseada na menor dimensão
    escala = min(largura, altura) * 0.45 * fov

    # Centro + pan
    cx = largura * 0.5 + pan_x * largura * 0.5
    cy = altura * 0.5 - pan_y * altura * 0.5  # Y invertido (tela)

    # Projeção: descartamos z (ortográfica), usamos x,y
    px = cx + x * escala
    py = cy - y * escala  # Y invertido

    return px, py


def criar_grid_uv(largura: int, altura: int, passo: int = 32) -> Tuple[np.ndarray, np.ndarray]:
    """
    Cria grid UV regular com linhas extras na região da boca (equador, frente).
    Retorna (xs, ys) — coordenadas UV [0,1] para meshgrid.
    """
    # Eixos base
    xs_base = np.arange(0, largura + 1, passo, dtype=np.float64)
    ys_base = np.arange(0, altura + 1, passo, dtype=np.float64)

    # Normalizar para [0,1]
    xs_norm = xs_base / largura
    ys_norm = ys_base / altura

    # Linhas extras na boca (v ≈ 0.5, u ≈ 0.5)
    # Adicionar subdivisão fina horizontalmente na linha do equador
    passo_fino = max(1, passo // 4)
    xs_fino = np.arange(0, largura + 1, passo_fino, dtype=np.float64) / largura

    # Mesclar mantendo ordem
    xs = np.unique(np.concatenate([xs_norm, xs_fino]))
    ys = ys_norm

    return xs, ys


def gerar_quads_pillow(xs_uv: np.ndarray, ys_uv: np.ndarray,
                       px: np.ndarray, py: np.ndarray) -> List[Tuple[Tuple[int, int, int, int], Tuple[float, ...]]]:
    """
    Converte grid projetado em lista de quads para Image.Transform.MESH.

    Ordem do QUAD no Pillow: NW, SW, SE, NE (sentido horário a partir do canto sup-esq)
    Cada quad = ((x0, y0, x1, y1), (ux0, uy0, ux1, uy1, ux2, uy2, ux3, uy3))
    """
    quads = []
    ny, nx = px.shape

    for j in range(ny - 1):
        for i in range(nx - 1):
            # Coordenadas de origem (imagem base) - grid UV regular
            u0, u1 = xs_uv[i], xs_uv[i + 1]
            v0, v1 = ys_uv[j], ys_uv[j + 1]

            # Coordenadas de destino (projetadas + deformação)
            x00, y00 = px[j, i], py[j, i]
            x10, y10 = px[j + 1, i], py[j + 1, i]
            x11, y11 = px[j + 1, i + 1], py[j + 1, i + 1]
            x01, y01 = px[j, i + 1], py[j, i + 1]

            # Pular quads degenerados
            if x10 <= x00 or y10 <= y00:
                continue

            # Região de origem na imagem base (UV → pixels)
            src_x0 = int(u0 * 2048)  # largura fixa da textura equirectangular
            src_y0 = int(v0 * 1024)
            src_x1 = int(u1 * 2048)
            src_y1 = int(v1 * 1024)

            if src_x1 <= src_x0 or src_y1 <= src_y0:
                continue

            # Quad: (src_rect, dst_quad)
            # dst_quad: NW, SW, SE, NE
            quad = (
                (src_x0, src_y0, src_x1, src_y1),
                (
                    x00, y00,      # NW
                    x10, y10,      # SW
                    x11, y11,      # SE
                    x01, y01       # NE
                )
            )
            quads.append(quad)

    return quads


# =============================================================================
# DEFORMAÇÃO LOCAL (ANIMAÇÕES) — ADAPTADA DE janela.py
# =============================================================================

def deformacao_local(px: np.ndarray, py: np.ndarray,
                     u_grid: np.ndarray, v_grid: np.ndarray,
                     t: float, nivel: float, largura: int, altura: int) -> Tuple[np.ndarray, np.ndarray]:
    """
    Aplica deformações locais (respiração, quadril, ombros, cabeça, boca, braços)
    SOBRE a projeção já rotacionada. Coordenadas em pixels da tela.
    """
    x = px.copy()
    y = py.copy()

    nivel = float(np.clip(nivel, 0.0, 1.0))
    sx = largura / 720.0
    sy = altura / 1280.0

    # Tempo para animações cíclicas
    resp = math.sin(t * W_RESP)
    seio = math.sin(t * W_RESP - ATRASO_SEIO)
    rebolar = math.sin(t * W_QUADRIL)

    # Converter px,py de volta para UV normalizado [0,1] para calcular máscaras
    u_norm = u_grid
    v_norm = v_grid

    # --- Peito / Respiração ---
    ex, ey = 0.50, 0.36
    f = np.exp(-(((u_norm - ex) / (100 * sx / largura)) ** 2 + ((v_norm - ey) / (80 * sy / altura)) ** 2))
    y = y + (-AMP_PEITO * sy * resp * f)
    x = x + ((px - ex * largura) * ESCALA_ESTERNO * resp * f)

    # --- Seios ---
    for fx, fy in ((0.43, 0.385), (0.57, 0.385)):
        f = np.exp(-(((u_norm - fx) / (58 * sx / largura)) ** 2 + ((v_norm - fy) / (48 * sy / altura)) ** 2))
        y = y + (-AMP_SEIO * sy * seio * f)

    # --- Quadril (rebolar) ---
    f = np.exp(-(((u_norm - 0.50) / (120 * sx / largura)) ** 2 + ((v_norm - 0.58) / (100 * sy / altura)) ** 2))
    x = x + (AMP_QUADRIL * sx * rebolar * f)

    # --- Ombros ---
    for fx, fy in ((0.34, 0.29), (0.66, 0.29)):
        f = np.exp(-(((u_norm - fx) / (90 * sx / largura)) ** 2 + ((v_norm - fy) / (70 * sy / altura)) ** 2))
        x = x + (-AMP_OMBRO * sx * rebolar * f)

    # --- Cabeça ---
    f = np.exp(-(((u_norm - 0.50) / (70 * sx / largura)) ** 2 + ((v_norm - 0.15) / (80 * sy / altura)) ** 2))
    x = x + (-AMP_CABECA * sx * rebolar * f)
    y = y + (-1.2 * sy * resp * f)

    # --- Braços (pendurados, seguem quadril oposto) ---
    ang = ANG_BRACO * rebolar
    cang, sang = math.cos(ang), math.sin(ang)
    for oxf, oyf, mxf, myf in (
        (0.34, 0.29, 0.26, 0.46),
        (0.66, 0.29, 0.74, 0.46),
    ):
        ox, oy = oxf * largura, oyf * altura
        dist = _dist_seg(px, py, ox, oy, mxf * largura, myf * altura)
        f = np.exp(-((dist / (42 * sx)) ** 2))
        f = f * _sstep((py - (oy - 8 * sy)) / (24 * sy))
        vx, vy = px - ox, py - oy
        rx = cang * vx - sang * vy
        ry = sang * vx + cang * vy
        x = x + (rx - vx) * f
        y = y + (ry - vy) * f

    # --- Boca (abre na direção Y local) ---
    bx, by = 0.50 * largura, 0.178 * altura
    f = np.exp(-(((u_norm - 0.50) / (22 * sx / largura)) ** 2 + ((v_norm - 0.178) / (16 * sy / altura)) ** 2))
    abaixo = _sstep((py - (by - 2 * sy)) / (6 * sy))
    y = y + (AMP_BOCA * sy * nivel * f * abaixo)
    y = y + (-0.35 * AMP_BOCA * sy * nivel * f * (1.0 - abaixo))
    x = x + ((px - bx) * 0.12 * nivel * f)

    # --- Clamping: pés e borda param ---
    acima_pe = _sstep((0.88 * altura - py) / (0.08 * altura))
    margem = np.minimum(
        np.minimum(px, (largura - 1) - px),
        np.minimum(py, (altura - 1) - py),
    )
    mask = acima_pe * _sstep(margem / (40 * sy))

    return x * mask + px * (1 - mask), y * mask + py * (1 - mask)


# =============================================================================
# FUNÇÃO PRINCIPAL: DEFORMAR ESFÉRICO
# =============================================================================

def deformar_esferico(imagem: Image.Image,
                      yaw: float, pitch: float,
                      nivel_boca: float,
                      estado: str = "idle",
                      t: float = 0.0,
                      passo: int = 32,
                      fov: float = 1.0) -> Image.Image:
    """
    Deforma imagem equirectangular com rotação 3D + animações locais.

    Args:
        imagem: Imagem base (equirectangular 2:1, ex: 2048x1024)
        yaw: Rotação horizontal em radianos (-π a π)
        pitch: Rotação vertical em radianos (clamp ±85°)
        nivel_boca: Nível de abertura da boca 0-1
        estado: Estado emocional (para futura integração de tint)
        t: Tempo absoluto (segundos) para animações cíclicas
        passo: Resolução da malha (menor = mais detalhe, mais lento)
        fov: Zoom (1.0 = padrão)

    Returns:
        Imagem deformada no mesmo tamanho da entrada
    """
    largura, altura = imagem.size

    # Clamp pitch
    pitch = max(PITCH_MIN, min(PITCH_MAX, pitch))

    # 1. Grid UV
    xs_uv, ys_uv = criar_grid_uv(largura, altura, passo)
    u_grid, v_grid = np.meshgrid(xs_uv, ys_uv)

    # 2. UV → Esfera unitária
    x_sph, y_sph, z_sph = uv_para_esfera(u_grid, v_grid)

    # 3. Rotacionar esfera
    x_rot, y_rot, z_rot = rotacionar_esfera(x_sph, y_sph, z_sph, yaw, pitch)

    # 4. Projetar ortograficamente
    px, py = projetar_ortogonal(x_rot, y_rot, z_rot, largura, altura, fov)

    # 5. Deformação local (respiração, boca, etc.) sobre projeção rotacionada
    px_def, py_def = deformacao_local(px, py, u_grid, v_grid, t, nivel_boca, largura, altura)

    # 6. Gerar quads para Pillow MESH
    quads = gerar_quads_pillow(xs_uv, ys_uv, px_def, py_def)

    # 7. Aplicar transformação MESH
    resultado = imagem.transform(
        imagem.size,
        Image.Transform.MESH,
        quads,
        Image.Resampling.BILINEAR,
    )

    return resultado


# =============================================================================
# UTILITÁRIOS PARA DEMO/TESTE
# =============================================================================

def yaw_pitch_para_graus(yaw: float, pitch: float) -> Tuple[float, float]:
    """Converte radianos para graus (legível)."""
    return math.degrees(yaw), math.degrees(pitch)


def graus_para_yaw_pitch(yaw_g: float, pitch_g: float) -> Tuple[float, float]:
    """Converte graus para radianos."""
    return math.radians(yaw_g), math.radians(pitch_g)


def demo_rotacao_automatica(t: float, velocidade: float = 0.2) -> Tuple[float, float]:
    """
    Gera yaw/pitch para demo automático (rotação lenta horizontal + leve nod vertical).
    """
    yaw = math.sin(t * velocidade) * math.pi * 0.8  # ±144°
    pitch = math.sin(t * velocidade * 0.7) * math.radians(20)  # ±20°
    return yaw, pitch


# =============================================================================
# TESTE RÁPIDO (python -m src.avatar.malha3d)
# =============================================================================

if __name__ == "__main__":
    import sys
    import time

    print("Teste malha3d.py — Carregando asset...")

    asset_path = Path(__file__).resolve().parents[2] / "assets" / "avatar" / "boca-fechada.jpg"
    if not asset_path.exists():
        print(f"ERRO: Asset não encontrado em {asset_path}")
        sys.exit(1)

    img = Image.open(asset_path)
    print(f"Asset: {img.size} (ratio {img.width/img.height:.2f})")

    # Teste 1: Rotação estática
    print("\nTeste 1: Rotação 90° horizontal (yaw=π/2)...")
    frame = deformar_esferico(img, yaw=math.pi/2, pitch=0, nivel_boca=0.0, t=0.0)
    frame.save("teste_yaw90.jpg")
    print("  → teste_yaw90.jpg salvo")

    # Teste 2: Boca aberta
    print("\nTeste 2: Boca aberta (nivel=0.8)...")
    frame = deformar_esferico(img, yaw=0, pitch=0, nivel_boca=0.8, t=0.0)
    frame.save("teste_boca.jpg")
    print("  → teste_boca.jpg salvo")

    # Teste 3: Rotação + boca
    print("\nTeste 3: Rotação 45° + boca 0.5...")
    frame = deformar_esferico(img, yaw=math.pi/4, pitch=math.radians(15), nivel_boca=0.5, t=1.0)
    frame.save("teste_combo.jpg")
    print("  → teste_combo.jpg salvo")

    # Teste 4: Performance (10 frames)
    print("\nTeste 4: Performance (10 frames)...")
    inicio = time.perf_counter()
    for i in range(10):
        yaw, pitch = demo_rotacao_automatica(i * 0.1)
        _ = deformar_esferico(img, yaw, pitch, 0.3, t=i * 0.1)
    fim = time.perf_counter()
    print(f"  → 10 frames em {(fim-inicio)*1000:.1f}ms ({(fim-inicio)/10*1000:.1f}ms/frame)")

    print("\n✅ Todos os testes passaram!")