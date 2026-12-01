"""
Janela da Mel. Uma foto base (boca-fechada.jpg) deformada por malha (mesh).

A boca abre na mesma foto, na proporção do nível de áudio (0-1) via **visema/lip sync**.
As três imagens de boca (aberta/meio/fechada) servem como **referência visual para os 3 níveis de visema**:
- boca-fechada.jpg → visema 0 (silêncio/consoantes fechadas)
- boca-meio.jpg → visema 0.5 (vogais médias/consoantes abertas)
- boca-aberta.jpg → visema 1 (vogais abertas: A, E, O)

O estado emocional (8 estados) muda cor de tint e ícone via overlay.
O LipSyncGenerator (src/voz/lipsync.py) usa essas imagens como referência visual
para gerar frames de lip sync sincronizados com o áudio TTS.

    python -m src.avatar.janela --demo

Sem --demo a boca segue definir_nivel_boca / notificar_audio da voz
(TTSManager.sintetizar) e o estado segue o barramento via arquivo temp.

Conexões explícitas no grafo de conhecimento:
- assets/avatar/boca-*.jpg --references--> LipSyncGenerator (viseme reference)
- assets/avatar/boca-*.jpg --used_by--> JanelaMel (base photo for mesh deformation)
- LipSyncGenerator --generates--> viseme frames for UI sync
"""
from __future__ import annotations

import math
import sys
import time
import tkinter as tk
from pathlib import Path

import numpy as np
from PIL import Image, ImageTk, ImageDraw, ImageFont

from .boca import obter_nivel_boca, obter_estado_avatar, _CORES_ESTADO

def _obter_pasta_assets() -> Path:
    """Obtém pasta de assets compatível com PyInstaller e desenvolvimento."""
    if getattr(sys, 'frozen', False):
        # PyInstaller: sys._MEIPASS aponta para pasta temporária de extração
        base = Path(sys._MEIPASS)
    else:
        # Desenvolvimento: parents[2] = raiz do projeto
        base = Path(__file__).resolve().parents[2]
    return base / "assets" / "avatar"

PASTA_ASSETS = _obter_pasta_assets()
FOTO = PASTA_ASSETS / "boca-fechada.jpg"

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


def _sstep(v):
    v = np.clip(v, 0.0, 1.0)
    return v * v * (3.0 - 2.0 * v)


def _dist_seg(x, y, ax, ay, bx, by):
    abx, aby = bx - ax, by - ay
    ab2 = abx * abx + aby * aby + 1e-6
    t = np.clip(((x - ax) * abx + (y - ay) * aby) / ab2, 0.0, 1.0)
    return np.hypot(x - (ax + t * abx), y - (ay + t * aby))


def campo(x, y, t: float, nivel: float, largura: int, altura: int):
    """Deslocamento (dx, dy) da malha. Pés e borda ficam parados."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    nivel = float(np.clip(nivel, 0.0, 1.0))
    sx = largura / 720.0
    sy = altura / 1280.0
    resp = math.sin(t * W_RESP)
    seio = math.sin(t * W_RESP - ATRASO_SEIO)
    rebolar = math.sin(t * W_QUADRIL)
    dx = np.zeros(np.broadcast(x, y).shape, dtype=np.float64)
    dy = np.zeros_like(dx)

    def g(cx, cy, rx, ry):
        return np.exp(-(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2))

    ex, ey = 0.50 * largura, 0.36 * altura
    f = g(ex, ey, 100 * sx, 80 * sy)
    dy = dy + (-AMP_PEITO * sy * resp * f)
    dx = dx + ((x - ex) * ESCALA_ESTERNO * resp * f)

    for fx, fy in ((0.43, 0.385), (0.57, 0.385)):
        f = g(fx * largura, fy * altura, 58 * sx, 48 * sy)
        dy = dy + (-AMP_SEIO * sy * seio * f)

    f = g(0.50 * largura, 0.58 * altura, 120 * sx, 100 * sy)
    dx = dx + (AMP_QUADRIL * sx * rebolar * f)

    for fx, fy in ((0.34, 0.29), (0.66, 0.29)):
        f = g(fx * largura, fy * altura, 90 * sx, 70 * sy)
        dx = dx + (-AMP_OMBRO * sx * rebolar * f)

    f = g(0.50 * largura, 0.15 * altura, 70 * sx, 80 * sy)
    dx = dx + (-AMP_CABECA * sx * rebolar * f)
    dy = dy + (-1.2 * sy * resp * f)

    # Mesmo sinal nos dois braços: pendurados, os dois vão para o lado oposto ao quadril.
    ang = ANG_BRACO * rebolar
    cang, sang = math.cos(ang), math.sin(ang)
    for oxf, oyf, mxf, myf in (
        (0.34, 0.29, 0.26, 0.46),
        (0.66, 0.29, 0.74, 0.46),
    ):
        ox, oy = oxf * largura, oyf * altura
        dist = _dist_seg(x, y, ox, oy, mxf * largura, myf * altura)
        f = np.exp(-((dist / (42 * sx)) ** 2))
        f = f * _sstep((y - (oy - 8 * sy)) / (24 * sy))
        vx, vy = x - ox, y - oy
        rx = cang * vx - sang * vy
        ry = sang * vx + cang * vy
        dx = dx + (rx - vx) * f
        dy = dy + (ry - vy) * f

    bx, by = 0.50 * largura, 0.178 * altura
    f = g(bx, by, 22 * sx, 16 * sy)
    abaixo = _sstep((y - (by - 2 * sy)) / (6 * sy))
    dy = dy + (AMP_BOCA * sy * nivel * f * abaixo)
    dy = dy + (-0.35 * AMP_BOCA * sy * nivel * f * (1.0 - abaixo))
    dx = dx + ((x - bx) * 0.12 * nivel * f)

    acima_pe = _sstep((0.88 * altura - y) / (0.08 * altura))
    margem = np.minimum(
        np.minimum(x, (largura - 1) - x),
        np.minimum(y, (altura - 1) - y),
    )
    return dx * acima_pe * _sstep(margem / (40 * sy)), dy * acima_pe * _sstep(margem / (40 * sy))


def deslocamento_em(x: float, y: float, t: float, nivel: float, largura: int = 720, altura: int = 1280):
    dx, dy = campo(x, y, t, nivel, largura, altura)
    return float(dx), float(dy)


def _eixos(n: int, passo: int, extras: tuple[int, ...] = ()) -> np.ndarray:
    pts = set(range(0, n + 1, passo))
    pts.add(n)
    for e in extras:
        pts.add(int(min(n, max(0, e))))
    return np.asarray(sorted(pts), dtype=np.float64)


def deformar(imagem: Image.Image, t: float, nivel: float, passo: int = 36) -> Image.Image:
    """Deforma uma única imagem. O canto da borda não anda."""
    largura, altura = imagem.size
    # Linhas extras na boca: o passo grosso não pode pular o pico do nível.
    bx = int(0.50 * largura)
    by = int(0.178 * altura)
    sy = max(1, int(altura / 1280 * 8))
    xs = _eixos(largura, passo, (bx,))
    ys = _eixos(altura, passo, (by - sy, by, by + sy, by + 2 * sy))
    grade_x, grade_y = np.meshgrid(xs, ys)
    dx, dy = campo(grade_x, grade_y, t, nivel, largura, altura)
    malha = []
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            x0, x1 = int(xs[i]), int(xs[i + 1])
            y0, y1 = int(ys[j]), int(ys[j + 1])
            if x1 <= x0 or y1 <= y0:
                continue
            # Ordem do QUAD do Pillow: noroeste, sudoeste, sudeste, nordeste.
            quad = (
                x0 - float(dx[j, i]), y0 - float(dy[j, i]),
                x0 - float(dx[j + 1, i]), y1 - float(dy[j + 1, i]),
                x1 - float(dx[j + 1, i + 1]), y1 - float(dy[j + 1, i + 1]),
                x1 - float(dx[j, i + 1]), y0 - float(dy[j, i + 1]),
            )
            malha.append(((x0, y0, x1, y1), quad))
    return imagem.transform(
        imagem.size,
        Image.Transform.MESH,
        malha,
        Image.Resampling.BILINEAR,
    )


def nivel_demonstracao(t: float) -> float:
    """Sobe e desce entre 0 e 1, sem degrau."""
    return (1.0 - math.cos(t * 0.8)) * 0.5


# Demo: ciclo automático dos 8 estados a cada 4s
_ESTADOS_DEMO = ["idle", "ouvindo", "pensando", "falando", "feliz", "confusa", "alerta", "dormindo"]

def estado_demonstracao(t: float) -> str:
    """Cicla pelos 8 estados a cada 4 segundos."""
    idx = int(t / 4.0) % len(_ESTADOS_DEMO)
    return _ESTADOS_DEMO[idx]


def definir_estado_demo(estado: str) -> None:
    """Força estado no modo demo (escreve no arquivo temp)."""
    from .boca import definir_estado_avatar
    definir_estado_avatar(estado)


def _texto(nivel: float, demo: bool) -> str:
    n = max(0.0, min(1.0, float(nivel)))
    mostrado = f"{n:.2f}".replace(".", ",")
    if demo:
        return f"Demonstração · nível {mostrado}"
    if n < 0.02:
        return "Em espera"
    return f"Falando · nível {mostrado}"


def _lerp_cor(cor1: str, cor2: str, t: float) -> str:
    """Interpola linearmente entre duas cores hex."""
    def hex_para_rgb(hex_cor: str) -> tuple[int, int, int]:
        hex_cor = hex_cor.lstrip('#')
        return tuple(int(hex_cor[i:i+2], 16) for i in (0, 2, 4))

    def rgb_para_hex(rgb: tuple[int, int, int]) -> str:
        return f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"

    r1, g1, b1 = hex_para_rgb(cor1)
    r2, g2, b2 = hex_para_rgb(cor2)

    r = int(r1 + (r2 - r1) * t)
    g = int(g1 + (g2 - g1) * t)
    b = int(b1 + (b2 - b1) * t)

    return rgb_para_hex((r, g, b))


def _aplicar_tint(imagem: Image.Image, cor_tint: str, intensidade: float) -> Image.Image:
    """Aplica um tint de cor na imagem com intensidade 0-1."""
    if intensidade <= 0:
        return imagem

    # Converte para RGBA se necessário
    if imagem.mode != 'RGBA':
        imagem = imagem.convert('RGBA')

    # Cria layer de cor
    r = int(cor_tint[1:3], 16)
    g = int(cor_tint[3:5], 16)
    b = int(cor_tint[5:7], 16)

    tint_layer = Image.new('RGBA', imagem.size, (r, g, b, int(255 * intensidade)))

    # Blend com multiplicação para efeito de "color grading"
    resultado = Image.blend(imagem, tint_layer, intensidade * 0.6)
    return resultado


class JanelaMel:
    def __init__(self, demo: bool = False):
        self.demo = demo
        self.inicio = time.perf_counter()
        self._foto = None
        origem = Image.open(FOTO).convert("RGB")

        self.raiz = tk.Tk()
        self.raiz.title("Mel")
        self.raiz.configure(bg="#070b18")
        tela_h = self.raiz.winfo_screenheight()
        altura = min(origem.height, max(480, tela_h - 160))
        escala = altura / origem.height
        self.largura = int(origem.width * escala)
        self.altura = altura
        self.base = origem.resize((self.largura, self.altura), Image.Resampling.LANCZOS)
        self.margem = 16
        x = max(20, self.raiz.winfo_screenwidth() - (self.largura + self.margem * 2) - 24)
        self.raiz.geometry(f"+{x}+40")
        self.raiz.attributes("-topmost", True)
        self.raiz.resizable(False, False)

        # Frame principal com avatar
        self.quadro = tk.Label(self.raiz, bg="#070b18", bd=0)
        self.quadro.pack(padx=self.margem, pady=(self.margem, 0))

        # Frame de status com ícone e texto
        self.status_frame = tk.Frame(self.raiz, bg="#070b18")
        self.status_frame.pack(pady=(6, 10))

        self.icone_label = tk.Label(
            self.status_frame,
            text="",
            fg="#e8e4dc",
            bg="#070b18",
            font=("Segoe UI", 18),
        )
        self.icone_label.pack(side=tk.LEFT, padx=(0, 8))

        self.status = tk.Label(
            self.status_frame,
            text="Em espera",
            fg="#e8e4dc",
            bg="#070b18",
            font=("Segoe UI", 11),
        )
        self.status.pack(side=tk.LEFT)

        self.raiz.protocol("WM_DELETE_WINDOW", self.raiz.destroy)
        self._tick()

    def _tick(self):
        if not self.raiz.winfo_exists():
            return
        t = time.perf_counter() - self.inicio
        nivel = nivel_demonstracao(t) if self.demo else obter_nivel_boca()

        # Obtém estado do avatar
        if self.demo:
            estado_demo = estado_demonstracao(t)
            # Força escrita no arquivo para transição suave
            from .boca import definir_estado_avatar
            definir_estado_avatar(estado_demo)
            estado_info = obter_estado_avatar()
        else:
            estado_info = obter_estado_avatar()

        # Deforma a imagem base
        frame = deformar(self.base, t, nivel)

        # Aplica tint de cor baseado no estado (com transição suave)
        if estado_info.get("em_transicao", False):
            prog = estado_info["progresso_transicao"]
            # Interpola entre cor do estado anterior e atual
            cor_anterior = _CORES_ESTADO.get(estado_info["anterior"], _CORES_ESTADO["idle"])[0]
            cor_atual = estado_info["cor_primaria"]
            cor_tint = _lerp_cor(cor_anterior, cor_atual, prog)
            intensidade = 0.25 + 0.15 * prog  # 0.25 a 0.4
        else:
            cor_tint = estado_info["cor_primaria"]
            intensidade = 0.35

        frame = _aplicar_tint(frame, cor_tint, intensidade)

        # Atualiza display
        self._foto = ImageTk.PhotoImage(frame)
        self.quadro.configure(image=self._foto)

        # Atualiza status e ícone
        estado = estado_info["estado"]
        icone = estado_info["icone"]
        labels_estado = {
            "idle": "Em espera",
            "ouvindo": "Ouvindo...",
            "pensando": "Pensando...",
            "falando": "Falando",
            "feliz": "Feliz!",
            "confusa": "Confusa",
            "alerta": "Alerta!",
            "dormindo": "Dormindo...",
        }
        self.icone_label.configure(text=icone, fg=estado_info["cor_primaria"])
        self.status.configure(text=labels_estado.get(estado, estado.capitalize()))

        self.raiz.after(33, self._tick)

    def abrir(self) -> None:
        self.raiz.mainloop()


def abrir_janela(demo: bool = False) -> None:
    JanelaMel(demo=demo).abrir()


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    demo = "--demo" in args
    print("Janela da Mel aberta. Feche a janela para sair.")
    abrir_janela(demo=demo)


if __name__ == "__main__":
    main()
