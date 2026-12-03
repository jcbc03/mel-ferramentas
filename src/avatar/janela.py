"""
Janela da Mel — Avatar 360° com Mouse Drag

Imagem equirectangular (2:1) deformada via malha esférica com rotação yaw/pitch.
Mouse drag = rotação 360° horizontal (yaw) e vertical (pitch).
Animações: respiração, boca (lip-sync), estados emocionais (tint + ícone).

    python -m src.avatar.janela --demo

Controles:
    • Drag (botão esquerdo)  → Rotacionar avatar (yaw/pitch)
    • Scroll (roda do mouse) → Zoom (FOV)
    • Duplo-clique           → Reset para frente (yaw=0, pitch=0)
    • Tecla 'R'              → Reset para frente
    • Tecla 'D'              → Toggle demo auto-rotação
"""
from __future__ import annotations

import math
import sys
import time
import tkinter as tk
from pathlib import Path

import numpy as np
from PIL import Image, ImageTk

from .boca import obter_nivel_boca, obter_estado_avatar, _CORES_ESTADO
from .malha3d import (
    deformar_esferico, demo_rotacao_automatica, yaw_pitch_para_graus,
    PITCH_MIN, PITCH_MAX
)


def _obter_pasta_assets() -> Path:
    """Obtém pasta de assets compatível com PyInstaller e desenvolvimento."""
    if getattr(sys, 'frozen', False):
        base = Path(sys._MEIPASS)
    else:
        base = Path(__file__).resolve().parents[2]
    return base / "assets" / "avatar"


PASTA_ASSETS = _obter_pasta_assets()
FOTO = PASTA_ASSETS / "boca-fechada.jpg"


# Demo: ciclo automático dos 8 estados a cada 4s
_ESTADOS_DEMO = ["idle", "ouvindo", "pensando", "falando", "feliz", "confusa", "alerta", "dormindo"]


def nivel_demonstracao(t: float) -> float:
    """Sobe e desce entre 0 e 1, sem degrau."""
    return (1.0 - math.cos(t * 0.8)) * 0.5


def estado_demonstracao(t: float) -> str:
    """Cicla pelos 8 estados a cada 4 segundos."""
    idx = int(t / 4.0) % len(_ESTADOS_DEMO)
    return _ESTADOS_DEMO[idx]


def definir_estado_demo(estado: str) -> None:
    """Força estado no modo demo (escreve no arquivo temp)."""
    from .boca import definir_estado_avatar
    definir_estado_avatar(estado)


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

    if imagem.mode != 'RGBA':
        imagem = imagem.convert('RGBA')

    r = int(cor_tint[1:3], 16)
    g = int(cor_tint[3:5], 16)
    b = int(cor_tint[5:7], 16)

    tint_layer = Image.new('RGBA', imagem.size, (r, g, b, int(255 * intensidade)))
    resultado = Image.blend(imagem, tint_layer, intensidade * 0.6)
    return resultado


class JanelaMel:
    def __init__(self, demo: bool = False):
        self.demo = demo
        self.inicio = time.perf_counter()
        self._foto = None

        # Carregar imagem base (equirectangular 2:1)
        origem = Image.open(FOTO).convert("RGB")

        # Configuração da janela
        self.raiz = tk.Tk()
        self.raiz.title("Mel 360°")
        self.raiz.configure(bg="#070b18")

        # Tamanho responsivo baseado na altura da tela
        tela_h = self.raiz.winfo_screenheight()
        altura = min(origem.height, max(480, tela_h - 160))
        escala = altura / origem.height
        self.largura = int(origem.width * escala)
        self.altura = altura
        self.base = origem.resize((self.largura, self.altura), Image.Resampling.LANCZOS)

        # Posicionamento: canto superior direito com margem
        self.margem = 16
        x = max(20, self.raiz.winfo_screenwidth() - (self.largura + self.margem * 2) - 24)
        self.raiz.geometry(f"+{x}+40")
        self.raiz.attributes("-topmost", True)
        self.raiz.resizable(False, False)

        # === ESTADO DE ROTAÇÃO 360° ===
        self.yaw_alvo = 0.0          # Rotação horizontal alvo (radianos)
        self.pitch_alvo = 0.0        # Rotação vertical alvo (radianos)
        self.yaw_atual = 0.0         # Valor interpolado (suave)
        self.pitch_atual = 0.0
        self.fov_atual = 1.0         # Zoom atual
        self.fov_alvo = 1.0          # Zoom alvo

        # Parâmetros de controle
        self.sensibilidade = 0.004   # Radianos por pixel de drag
        self.damping = 0.15          # Suavização por frame (0-1, maior = mais rápido)
        self.zoom_sensibilidade = 0.08  # Zoom por notch de scroll
        self.fov_min, self.fov_max = 0.5, 2.5

        # Demo auto-rotação
        self.auto_rotacao = False
        self.auto_rotacao_velocidade = 0.15

        # Drag state
        self._drag_ativo = False
        self._drag_inicio_x = 0
        self._drag_inicio_y = 0
        self._drag_yaw_inicio = 0.0
        self._drag_pitch_inicio = 0.0

        # UI: Avatar
        self.quadro = tk.Label(self.raiz, bg="#070b18", bd=0, cursor="hand2")
        self.quadro.pack(padx=self.margem, pady=(self.margem, 0))

        # UI: Status bar
        self.status_frame = tk.Frame(self.raiz, bg="#070b18")
        self.status_frame.pack(pady=(6, 10))

        self.icone_label = tk.Label(
            self.status_frame, text="", fg="#e8e4dc", bg="#070b18", font=("Segoe UI", 18)
        )
        self.icone_label.pack(side=tk.LEFT, padx=(0, 8))

        self.status = tk.Label(
            self.status_frame, text="Em espera", fg="#e8e4dc", bg="#070b18", font=("Segoe UI", 11)
        )
        self.status.pack(side=tk.LEFT)

        # Info de rotação (debug)
        self.rot_label = tk.Label(
            self.status_frame, text="", fg="#888", bg="#070b18", font=("Consolas", 9)
        )
        self.rot_label.pack(side=tk.LEFT, padx=(12, 0))

        # === BINDINGS DE MOUSE/TECLADO ===
        self.quadro.bind("<Button-1>", self._iniciar_drag)
        self.quadro.bind("<B1-Motion>", self._arrastar)
        self.quadro.bind("<ButtonRelease-1>", self._finalizar_drag)
        self.quadro.bind("<Double-Button-1>", self._reset_visao)
        self.quadro.bind("<MouseWheel>", self._zoom)  # Windows
        self.quadro.bind("<Button-4>", lambda e: self._zoom_delta(+1))  # Linux scroll up
        self.quadro.bind("<Button-5>", lambda e: self._zoom_delta(-1))  # Linux scroll down
        self.raiz.bind("<Key-r>", lambda e: self._reset_visao())
        self.raiz.bind("<Key-R>", lambda e: self._reset_visao())
        self.raiz.bind("<Key-d>", lambda e: self._toggle_auto_rotacao())
        self.raiz.bind("<Key-D>", lambda e: self._toggle_auto_rotacao())

        # Foco para capturar teclas
        self.quadro.focus_set()

        self.raiz.protocol("WM_DELETE_WINDOW", self.raiz.destroy)
        self._tick()

    # -------------------------------------------------------------------------
    # MOUSE DRAG — ROTAÇÃO 360°
    # -------------------------------------------------------------------------

    def _iniciar_drag(self, event: tk.Event) -> None:
        """Inicia drag: captura posição inicial e yaw/pitch atuais."""
        self._drag_ativo = True
        self._drag_inicio_x = event.x
        self._drag_inicio_y = event.y
        self._drag_yaw_inicio = self.yaw_alvo
        self._drag_pitch_inicio = self.pitch_alvo
        self.quadro.configure(cursor="fleur")
        # Desativar auto-rotação durante drag manual
        self.auto_rotacao = False

    def _arrastar(self, event: tk.Event) -> None:
        """Atualiza yaw/pitch alvo baseado no deslocamento do mouse."""
        if not self._drag_ativo:
            return

        dx = event.x - self._drag_inicio_x
        dy = event.y - self._drag_inicio_y

        # dx → yaw (horizontal), dy → pitch (vertical, invertido)
        self.yaw_alvo = self._drag_yaw_inicio - dx * self.sensibilidade
        self.pitch_alvo = self._drag_pitch_inicio + dy * self.sensibilidade

        # Clamp pitch para evitar polos
        self.pitch_alvo = max(PITCH_MIN, min(PITCH_MAX, self.pitch_alvo))

    def _finalizar_drag(self, event: tk.Event) -> None:
        """Finaliza drag."""
        self._drag_ativo = False
        self.quadro.configure(cursor="hand2")

    def _reset_visao(self, event=None) -> None:
        """Reset para visão frontal (yaw=0, pitch=0, fov=1)."""
        self.yaw_alvo = 0.0
        self.pitch_alvo = 0.0
        self.fov_alvo = 1.0
        self.auto_rotacao = False

    def _zoom(self, event: tk.Event) -> None:
        """Zoom via roda do mouse (Windows)."""
        delta = event.delta / 120  # +1 para cima, -1 para baixo
        self._zoom_delta(delta)

    def _zoom_delta(self, delta: float) -> None:
        """Ajusta FOV alvo."""
        self.fov_alvo = max(self.fov_min, min(self.fov_max, self.fov_alvo - delta * self.zoom_sensibilidade))

    def _toggle_auto_rotacao(self) -> None:
        """Liga/desliga rotação automática demo."""
        self.auto_rotacao = not self.auto_rotacao
        if self.auto_rotacao:
            self._drag_ativo = False  # Garantir que drag não conflite

    # -------------------------------------------------------------------------
    # LOOP PRINCIPAL
    # -------------------------------------------------------------------------

    def _tick(self) -> None:
        if not self.raiz.winfo_exists():
            return

        t = time.perf_counter() - self.inicio

        # Nível da boca (demo ou real)
        nivel = nivel_demonstracao(t) if self.demo else obter_nivel_boca()

        # Estado do avatar
        if self.demo:
            estado_demo = estado_demonstracao(t)
            from .boca import definir_estado_avatar
            definir_estado_avatar(estado_demo)
            estado_info = obter_estado_avatar()
        else:
            estado_info = obter_estado_avatar()

        # --- Auto-rotação demo ---
        if self.auto_rotacao and not self._drag_ativo:
            yaw_auto, pitch_auto = demo_rotacao_automatica(t, self.auto_rotacao_velocidade)
            self.yaw_alvo = yaw_auto
            self.pitch_alvo = pitch_auto

        # --- Interpolação suave (lerp exponencial) ---
        self.yaw_atual += (self.yaw_alvo - self.yaw_atual) * self.damping
        self.pitch_atual += (self.pitch_alvo - self.pitch_atual) * self.damping
        self.fov_atual += (self.fov_alvo - self.fov_atual) * self.damping

        # Normalizar yaw para [-π, π] (evita drift infinito)
        self.yaw_atual = ((self.yaw_atual + math.pi) % (2 * math.pi)) - math.pi
        self.yaw_alvo = ((self.yaw_alvo + math.pi) % (2 * math.pi)) - math.pi

        # --- Deformação esférica + animações ---
        frame = deformar_esferico(
            self.base,
            yaw=self.yaw_atual,
            pitch=self.pitch_atual,
            nivel_boca=nivel,
            estado=estado_info["estado"],
            t=t,
            passo=32,        # Resolução da malha
            fov=self.fov_atual
        )

        # --- Tint de estado emocional ---
        if estado_info.get("em_transicao", False):
            prog = estado_info["progresso_transicao"]
            cor_anterior = _CORES_ESTADO.get(estado_info["anterior"], _CORES_ESTADO["idle"])[0]
            cor_atual = estado_info["cor_primaria"]
            cor_tint = _lerp_cor(cor_anterior, cor_atual, prog)
            intensidade = 0.25 + 0.15 * prog
        else:
            cor_tint = estado_info["cor_primaria"]
            intensidade = 0.35

        frame = _aplicar_tint(frame, cor_tint, intensidade)

        # --- Atualizar display ---
        self._foto = ImageTk.PhotoImage(frame)
        self.quadro.configure(image=self._foto)

        # --- Status bar ---
        estado = estado_info["estado"]
        icone = estado_info["icone"]
        labels_estado = {
            "idle": "Em espera", "ouvindo": "Ouvindo...", "pensando": "Pensando...",
            "falando": "Falando", "feliz": "Feliz!", "confusa": "Confusa",
            "alerta": "Alerta!", "dormindo": "Dormindo...",
        }
        self.icone_label.configure(text=icone, fg=estado_info["cor_primaria"])
        self.status.configure(text=labels_estado.get(estado, estado.capitalize()))

        # Info de rotação (debug)
        yaw_g, pitch_g = yaw_pitch_para_graus(self.yaw_atual, self.pitch_atual)
        auto_tag = " 🔄AUTO" if self.auto_rotacao else ""
        drag_tag = " 🖱️DRAG" if self._drag_ativo else ""
        self.rot_label.configure(
            text=f"Yaw: {yaw_g:+.1f}°  Pitch: {pitch_g:+.1f}°  FOV: {self.fov_atual:.2f}x{auto_tag}{drag_tag}"
        )

        # Próximo frame (~30 FPS)
        self.raiz.after(33, self._tick)

    def abrir(self) -> None:
        self.raiz.mainloop()


def abrir_janela(demo: bool = False) -> None:
    JanelaMel(demo=demo).abrir()


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    demo = "--demo" in args
    print("Janela da Mel 360° aberta.")
    print("Controles: Drag=Rotacionar | Scroll=Zoom | Duplo-clique/R=Reset | D=Auto-rotação")
    print("Feche a janela para sair.")
    abrir_janela(demo=demo)


if __name__ == "__main__":
    main()