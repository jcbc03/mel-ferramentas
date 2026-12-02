# Plano: Avatar 360° com Movimentação por Mouse Drag

**Data:** 2026-12-02  
**Versão:** 1.0  
**Status:** Planejado — aguarda aprovação para iniciar

---

## 1. Objetivo

Implementar avatar com **rotação completa 360° horizontal (yaw) e vertical (pitch)** controlada por **arraste do mouse (drag)**, mantendo animações atuais (respiração, boca, estados emocionais).

---

## 2. Arquitetura Escolhida: Opção A — Mesh 3D Simulado no Tkinter

**Por que:** Mantém stack atual (Tkinter + Pillow + numpy), sem nova dependência pesada, reutiliza `janela.py` e `boca.py`.

### Conceito
- Imagem base = **panorama equirectangular 2:1** (ex: 1024×512 px) cobrindo 360°×180°
- Malha UV regular na textura → cada vértice mapeia para ponto na esfera unitária
- Rotação da esfera (yaw/pitch) → reprojeta vértices → deforma malha via `Image.Transform.MESH`
- Mouse drag acumula deltaX/deltaY → alvo de yaw/pitch → interpolação suave (lerp + damping)

---

## 3. Estrutura de Arquivos

```
src/avatar/
├── janela.py          # (refatorar) integra malha3d + animações + mouse
├── boca.py            # (inalterado) nível de boca + estados
├── processo.py        # (inalterado) ciclo de vida janela
├── malha3d.py         # (NOVO) matemática esférica + deformação
└── assets/
    └── avatar/
        └── boca-fechada.jpg  # (SUBSTITUIR) panorama equirectangular 2:1
```

---

## 4. Módulo `malha3d.py` — API Proposta

```python
# src/avatar/malha3d.py

def criar_malha_uv(largura: int, altura: int, passo: int = 32) -> tuple[np.ndarray, np.ndarray]:
    """Gera grid UV (u,v ∈ [0,1]) com linhas extras na região da boca."""
    ...

def rotacionar_esfera(u: np.ndarray, v: np.ndarray, yaw: float, pitch: float) -> tuple[np.ndarray, np.ndarray]:
    """Aplica rotação yaw (horizontal) e pitch (vertical) nas coordenadas UV esféricas."""
    ...

def projetar_ortogonal(x: np.ndarray, y: np.ndarray, z: np.ndarray, 
                       largura: int, altura: int, fov: float = 1.0) -> tuple[np.ndarray, np.ndarray]:
    """Projeção ortográfica da esfera no plano 2D (tela)."""
    ...

def gerar_quads_pillow(xs: np.ndarray, ys: np.ndarray, 
                       px: np.ndarray, py: np.ndarray) -> list[tuple[tuple, tuple]]:
    """Converte grid projetado em lista de quads para Image.Transform.MESH."""
    ...

def deformar_3d(imagem: Image.Image, yaw: float, pitch: float, 
                nivel_boca: float, estado: str, passo: int = 32) -> Image.Image:
    """Pipeline completa: UV → rotação → projeção → mesh → deformação + animações."""
    ...
```

---

## 5. Integração em `janela.py`

### Novos bindings de mouse
```python
self.raiz.bind("<Button-1>", self._iniciar_drag)
self.raiz.bind("<B1-Motion>", self._arrastar)
self.raiz.bind("<ButtonRelease-1>", self._finalizar_drag)
self.raiz.bind("<MouseWheel>", self._zoom)  # opcional
```

### Estado de rotação
```python
self.yaw = 0.0          # alvo atual (radianos)
self.pitch = 0.0        # alvo atual (radianos)
self.yaw_atual = 0.0    # interpolado (suave)
self.pitch_atual = 0.0
self.drag_inicio = None
self.sensibilidade = 0.004  # radianos por pixel
self.damping = 0.15         # fator de suavização por frame
self.pitch_min, self.pitch_max = -1.48, 1.48  # ±85° (evita polo)
```

### Loop `_tick` atualizado
```python
def _tick(self):
    # 1. Interpola yaw/pitch alvo → atual (lerp exponencial)
    self.yaw_atual   += (self.yaw   - self.yaw_atual)   * self.damping
    self.pitch_atual += (self.pitch - self.pitch_atual) * self.damping
    
    # 2. Deforma com malha3d.deformar_3d (rotação + respiração + boca + tint)
    frame = deformar_3d(self.base, self.yaw_atual, self.pitch_atual, nivel, estado)
    
    # 3. Aplica tint, atualiza UI...
```

---

## 6. Assets Necessários

| Asset | Especificação | Fonte |
|-------|--------------|-------|
| `boca-fechada.jpg` | **Equirectangular 2:1** (ex: 1024×512, 2048×1024), 360° horizontal × 180° vertical | Blender render / SD panorâmico / asset comprado / foto 360° real |

> **Crítico:** A imagem atual (frontal) **não serve**. Precisa ser panorama esférico completo.

### Como gerar no Blender (gratuito)
1. Importar modelo 3D da Mel (ou criar base)
2. Camera → Panoramic → Equirectangular
3. Render → 2048×1024 → salvar como `boca-fechada.jpg`
4. Colocar em `assets/avatar/`

---

## 7. Cronograma Estimado

| Etapa | Descrição | Horas | Dependência |
|-------|-----------|-------|-------------|
| 1 | Criar `malha3d.py` com matemática esférica + testes unitários | 4-6 | — |
| 2 | Gerar/obter asset equirectangular 2:1 | 2-4 | **Owner** |
| 3 | Integrar mouse drag + interpolação em `janela.py` | 3-4 | 1, 2 |
| 4 | Combinar rotação 3D + animações (respiração, boca, tint) | 3-4 | 3 |
| 5 | Demo automático (`--demo`) com rotação lenta + estados | 1-2 | 4 |
| 6 | Testes edge cases (polos, zoom, inversão, performance) | 2-3 | 5 |
| **Total** | | **15-23h** | |

---

## 8. Riscos e Mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|-------|---------------|---------|-----------|
| Asset 360° não disponível | Alta | Bloqueia tudo | Owner providencia Blender/SD/asset store antes da Etapa 3 |
| Performance Tkinter < 30 FPS | Média | UX ruim | Otimizar `passo` da malha (32→48), usar `numpy` vetorizado, cache de quads |
| Polo superior/inferior distorce | Certa | Visual quebrado | Clamp pitch ±85°; fallback: não renderizar acima/abaixo |
| Inversão esquerda/direita no drag | Média | Confusão | Testar sinal do deltaX; inverter se necessário |
| Conflito animações + rotação | Baixa | Artefatos | Separar deformação: rotação (global) + respiração/boca (local aditivo) |

---

## 9. Decisões Pendentes (Owner)

1. **Asset 360°:** Você gera no Blender / usa Stable Diffusion / compra / tem foto 360°?
2. **Zoom (scroll):** Incluir? (Fácil: `bind("<MouseWheel>")` + FOV)
3. **Auto-rotação demo:** Rotação lenta automática no `--demo`?
4. **Reset duplo-clique:** Voltar para frente (yaw=0, pitch=0)?
5. **FPS alvo:** 30 FPS (atual) OK ou tentar 60 FPS?

---

## 10. Atualização de Documentos Relacionados

- [x] `relatorios/plano_avatar_360.md` (este arquivo)
- [ ] `relatorios/prontidao_mel_computador.md` — adicionar seção "Avatar 360°"
- [ ] `PLANO.md` — atualizar Fase 3 status
- [ ] `README.md` — documentar nova funcionalidade

---

## 11. Próximos Passos Imediatos

1. **Owner** decide/providencia asset equirectangular 2:1
2. **Owner** aprova início da Etapa 1 (`malha3d.py`)
3. **Bot** cria `malha3d.py` com testes
4. **Bot** integra em `janela.py` após asset disponível

---

*Documento gerado pelo Mel Computador para rastreamento no GitHub.*