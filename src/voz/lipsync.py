
"""
Módulo de Lip Sync para a Mel.

Gera dados de sincronização labial (visemas/amplitudes) consumíveis pela UI.

Estratégia:
- Visemas baseados em fonemas (mapeamento simplificado para PT-BR)
- Amplitude por quadro (frame) baseada em envelope de áudio
- Compatível com TTS local (pyttsx3) e futuro Piper/Coqui
- Saída: lista de frames com {tempo, visema, amplitude, fonema_opcional}

Visemas padrão (compatíveis com ARKit/BlendShapes comuns):
- sil: silêncio
- PP: p, b, m
- FF: f, v
- TH: th (não existe em PT-BR, mapeia para FF)
- DD: t, d, n, l
- kk: k, g, ng
- CH: ch, sh, j
- SS: s, z
- nn: n, nh
- RR: r, rr
- aa: a, á, ã, â
- E: e, é, ê
- I: i, í
- O: o, ó, ô, õ
- U: u, ú, ü

Para pyttsx3 (sem timestamps de fonemas), usa heurística:
1. Divide texto em palavras
2. Estima duração por palavra baseada em taxa de fala
3. Mapeia vogais/consoantes dominantes por palavra para visema
4. Gera amplitude suave (envelope ADSR simplificado)

Para TTS neural futuro (Piper/Coqui): pode usar timestamps reais de fonemas.
"""
import json
import math
import wave
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Tuple
from enum import Enum


class Visema(str, Enum):
    """Visemas padrão (subconjunto ARKit/BlendShapes compatível)."""
    SIL = "sil"      # Silêncio
    PP = "PP"        # p, b, m
    FF = "FF"        # f, v
    DD = "DD"        # t, d, n, l
    KK = "kk"        # k, g, ng
    CH = "CH"        # ch, sh, j
    SS = "SS"        # s, z
    NN = "nn"        # n, nh
    RR = "RR"        # r, rr
    AA = "aa"        # a, á, ã, â
    E = "E"          # e, é, ê
    I = "I"          # i, í
    O = "O"          # o, ó, ô, õ
    U = "U"          # u, ú, ü


# Mapeamento fonema -> visema para PT-BR (simplificado)
FONEMA_PARA_VISEMA: Dict[str, Visema] = {
    # Consoantes bilabiais
    "p": Visema.PP, "b": Visema.PP, "m": Visema.PP,
    # Consoantes labiodentais
    "f": Visema.FF, "v": Visema.FF,
    # Consoantes dentais/alveolares
    "t": Visema.DD, "d": Visema.DD, "n": Visema.DD, "l": Visema.DD,
    # Consoantes velares
    "k": Visema.KK, "g": Visema.KK, "ŋ": Visema.KK,
    # Consoantes palatais/postalveolares
    "ʃ": Visema.CH, "ʒ": Visema.CH, "tʃ": Visema.CH, "dʒ": Visema.CH,
    "ɲ": Visema.NN, "ʎ": Visema.NN,
    # Consoantes vibrantes
    "r": Visema.RR, "ʁ": Visema.RR, "ɾ": Visema.RR,
    # Fricativas alveolares
    "s": Visema.SS, "z": Visema.SS,
    # Vogais abertas
    "a": Visema.AA, "ã": Visema.AA, "ɐ": Visema.AA,
    # Vogais médias anteriores
    "e": Visema.E, "ɛ": Visema.E, "ẽ": Visema.E,
    # Vogais fechadas anteriores
    "i": Visema.I, "ĩ": Visema.I,
    # Vogais médias posteriores
    "o": Visema.O, "ɔ": Visema.O, "õ": Visema.O,
    # Vogais fechadas posteriores
    "u": Visema.U, "w": Visema.U,
    # Silêncio
    "": Visema.SIL, " ": Visema.SIL,
}


@dataclass
class FrameLipSync:
    """Frame individual de lip sync."""
    tempo: float           # Timestamp em segundos
    visema: str            # Código do visema (ex: "aa", "PP", "sil")
    amplitude: float       # Amplitude normalizada 0.0-1.0
    fonema: str = ""       # Fonema original (opcional, para debug)
    palavra: str = ""      # Palavra atual (opcional)


@dataclass
class LipSyncData:
    """Dados completos de lip sync para uma fala."""
    frames: List[FrameLipSync]
    duracao_total: float
    fps: int = 30          # Frames por segundo alvo
    texto_original: str = ""
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
    
    def to_json(self) -> str:
        """Serializa para JSON consumível pela UI."""
        return json.dumps({
            "frames": [asdict(f) for f in self.frames],
            "duracao_total": self.duracao_total,
            "fps": self.fps,
            "texto_original": self.texto_original,
            "metadata": self.metadata,
        }, ensure_ascii=False)
    
    def to_list(self) -> List[Dict[str, Any]]:
        """Retorna lista simples de dicts para UI."""
        return [asdict(f) for f in self.frames]
    
    @classmethod
    def from_json(cls, json_str: str) -> "LipSyncData":
        """Desserializa de JSON."""
        data = json.loads(json_str)
        frames = [FrameLipSync(**f) for f in data["frames"]]
        return cls(
            frames=frames,
            duracao_total=data["duracao_total"],
            fps=data.get("fps", 30),
            texto_original=data.get("texto_original", ""),
            metadata=data.get("metadata", {}),
        )


class LipSyncGenerator:
    """
    Gerador de lip sync a partir de texto e/ou áudio.
    
    Modos:
    1. Apenas texto (heurística baseada em taxa de fala) - para pyttsx3
    2. Texto + áudio (análise de envelope) - mais preciso
    3. Fonemas com timestamps (ideal) - para TTS neural futuro
    """
    
    def __init__(
        self,
        fps: int = 30,
        taxa_fala_palavras_min: int = 180,  # palavras por minuto
        suavizar_amplitude: bool = True,
        janela_suavizacao: int = 3,
    ):
        self.fps = fps
        self.taxa_fala = taxa_fala_palavras_min
        self.suavizar = suavizar_amplitude
        self.janela = janela_suavizacao
        self._frame_duration = 1.0 / fps
    
    def gerar_do_texto(
        self,
        texto: str,
        duracao_estimada: Optional[float] = None,
    ) -> LipSyncData:
        """
        Gera lip sync apenas a partir do texto (heurística).
        
        Usado quando TTS não fornece timestamps de fonemas (ex: pyttsx3).
        """
        if not texto.strip():
            return LipSyncData(
                frames=[],
                duracao_total=0.0,
                fps=self.fps,
                texto_original=texto,
            )
        
        # Estima duração se não fornecida
        if duracao_estimada is None:
            palavras = len(texto.split())
            duracao_estimada = max(palavras / (self.taxa_fala / 60.0), 0.5)
        
        # Divide em palavras
        palavras = texto.split()
        if not palavras:
            return LipSyncData(
                frames=[],
                duracao_total=0.0,
                fps=self.fps,
                texto_original=texto,
            )
        
        # Tempo por palavra
        tempo_por_palavra = duracao_estimada / len(palavras)
        
        frames = []
        tempo_atual = 0.0
        
        # Frame inicial de silêncio (0.1s ou 3 frames, o que for menor)
        sil_frames = min(3, max(1, int(0.1 / self._frame_duration)))
        for i in range(sil_frames):
            t = tempo_atual + i * self._frame_duration
            frames.append(FrameLipSync(
                tempo=round(t, 3),
                visema=Visema.SIL.value,
                amplitude=0.0,
                fonema="",
                palavra="",
            ))
        tempo_atual += sil_frames * self._frame_duration
        
        for palavra in palavras:
            # Limpa palavra (remove pontuação para análise)
            palavra_limpa = "".join(c for c in palavra.lower() if c.isalpha() or c in "ãõáéíóúâêôàçü")
            
            if not palavra_limpa:
                # Palavra só com pontuação - frame de silêncio
                frames.append(FrameLipSync(
                    tempo=tempo_atual,
                    visema=Visema.SIL.value,
                    amplitude=0.0,
                    fonema="",
                    palavra=palavra,
                ))
                tempo_atual += self._frame_duration
                continue
            
            # Analisa fonemas dominantes da palavra (heurística simples)
            visema_palavra, amplitude_palavra = self._analisar_palavra(palavra_limpa)
            
            # Gera frames para esta palavra
            num_frames_palavra = max(int(tempo_por_palavra / self._frame_duration), 1)
            
            for i in range(num_frames_palavra):
                t = tempo_atual + i * self._frame_duration
                
                # Envelope ADSR simplificado por palavra
                progresso = i / max(num_frames_palavra - 1, 1)
                amplitude = self._envelope_palavra(progresso, amplitude_palavra)
                
                frames.append(FrameLipSync(
                    tempo=round(t, 3),
                    visema=visema_palavra.value,
                    amplitude=round(amplitude, 3),
                    fonema="",
                    palavra=palavra,
                ))
            
            tempo_atual += num_frames_palavra * self._frame_duration
        
        # Adiciona frame final de silêncio
        frames.append(FrameLipSync(
            tempo=round(tempo_atual, 3),
            visema=Visema.SIL.value,
            amplitude=0.0,
            fonema="",
            palavra="",
        ))
        
        # Suaviza amplitude se habilitado
        if self.suavizar:
            frames = self._suavizar_frames(frames)
        
        return LipSyncData(
            frames=frames,
            duracao_total=round(tempo_atual, 3),
            fps=self.fps,
            texto_original=texto,
            metadata={"modo": "heuristico_texto", "taxa_fala_wpm": self.taxa_fala},
        )
    
    def gerar_do_audio(
        self,
        caminho_audio: str,
        texto: str = "",
    ) -> LipSyncData:
        """
        Gera lip sync analisando envelope de amplitude do áudio.
        
        Mais preciso que heurística de texto, mas ainda sem visemas fonéticos reais.
        """
        # Obtém envelope de amplitude do áudio
        envelope = self._extrair_envelope_audio(caminho_audio)
        if not envelope:
            # Fallback para heurística de texto
            return self.gerar_do_texto(texto)
        
        duracao_total = len(envelope) / self.fps
        
        frames = []
        # Frame inicial de silêncio
        frames.append(FrameLipSync(
            tempo=0.0,
            visema=Visema.SIL.value,
            amplitude=0.0,
            fonema="",
            palavra="",
        ))
        
        for i, amp in enumerate(envelope):
            t = (i + 1) / self.fps  # +1 para pular frame inicial
            # Mapeia amplitude para visema aproximado (baseado em texto se disponível)
            visema = self._amplitude_para_visema(amp, texto, t, duracao_total)
            
            frames.append(FrameLipSync(
                tempo=round(t, 3),
                visema=visema.value,
                amplitude=round(amp, 3),
                fonema="",
                palavra="",
            ))
        
        return LipSyncData(
            frames=frames,
            duracao_total=round(duracao_total, 3),
            fps=self.fps,
            texto_original=texto,
            metadata={"modo": "envelope_audio"},
        )
    
    def gerar_de_fonemas(
        self,
        fonemas_com_tempo: List[Tuple[float, float, str]],  # (inicio, fim, fonema)
        duracao_total: float,
        texto: str = "",
    ) -> LipSyncData:
        """
        Gera lip sync a partir de fonemas com timestamps (ideal).
        
        Para uso futuro com TTS neural (Piper, Coqui) que fornecem alignment.
        """
        frames = []
        num_frames = int(duracao_total * self.fps)
        
        for i in range(num_frames):
            t = i / self.fps
            
            # Encontra fonema ativo neste timestamp
            fonema_atual = ""
            visema = Visema.SIL
            amplitude = 0.0
            
            for inicio, fim, fonema in fonemas_com_tempo:
                if inicio <= t < fim:
                    fonema_atual = fonema
                    visema = FONEMA_PARA_VISEMA.get(fonema, Visema.SIL)
                    # Amplitude baseada em tipo de fonema (vogais = maior)
                    amplitude = 0.8 if visema in [Visema.AA, Visema.E, Visema.I, Visema.O, Visema.U] else 0.4
                    break
            
            frames.append(FrameLipSync(
                tempo=round(t, 3),
                visema=visema.value,
                amplitude=round(amplitude, 3),
                fonema=fonema_atual,
                palavra="",
            ))
        
        if self.suavizar:
            frames = self._suavizar_frames(frames)
        
        return LipSyncData(
            frames=frames,
            duracao_total=duracao_total,
            fps=self.fps,
            texto_original=texto,
            metadata={"modo": "fonemas_timestamps"},
        )
    
    def _analisar_palavra(self, palavra: str) -> Tuple[Visema, float]:
        """
        Analisa palavra e retorna visema dominante e amplitude base.
        
        Heurística: pega a vogal mais forte (última vogal ou mais aberta).
        """
        if not palavra:
            return Visema.SIL, 0.0
        
        # Encontra vogais na palavra
        vogais_encontradas = []
        for i, c in enumerate(palavra):
            visema = FONEMA_PARA_VISEMA.get(c, None)
            if visema in [Visema.AA, Visema.E, Visema.I, Visema.O, Visema.U]:
                vogais_encontradas.append((i, c, visema))
        
        if vogais_encontradas:
            # Pega a última vogal (geralmente a tônica em PT-BR)
            _, _, visema_dominante = vogais_encontradas[-1]
            # Amplitude base: vogais abertas (a) > médias > fechadas
            if visema_dominante == Visema.AA:
                amplitude = 0.9
            elif visema_dominante in [Visema.E, Visema.O]:
                amplitude = 0.7
            else:
                amplitude = 0.5
            return visema_dominante, amplitude
        
        # Sem vogais claras - usa primeira consoante
        for c in palavra:
            visema = FONEMA_PARA_VISEMA.get(c, None)
            if visema and visema != Visema.SIL:
                return visema, 0.3
        
        return Visema.SIL, 0.0
    
    def _envelope_palavra(self, progresso: float, amplitude_base: float) -> float:
        """
        Envelope ADSR simplificado para uma palavra.
        
        progresso: 0.0 a 1.0 (início ao fim da palavra)
        amplitude_base: amplitude máxima da palavra
        """
        # Attack rápido (0-10%), Sustain (10-70%), Release (70-100%)
        if progresso < 0.1:
            return amplitude_base * (progresso / 0.1)  # Attack
        elif progresso < 0.7:
            return amplitude_base  # Sustain
        else:
            # Release
            return amplitude_base * (1.0 - (progresso - 0.7) / 0.3)
    
    def _amplitude_para_visema(
        self,
        amplitude: float,
        texto: str,
        tempo_atual: float,
        duracao_total: float,
    ) -> Visema:
        """Mapeia amplitude para visema aproximado (fallback quando só tem áudio)."""
        if amplitude < 0.1:
            return Visema.SIL
        elif amplitude < 0.3:
            return Visema.DD  # Consoantes suaves
        elif amplitude < 0.6:
            return Visema.E   # Vogais médias
        else:
            return Visema.AA  # Vogais abertas/fortes
    
    def _extrair_envelope_audio(self, caminho_audio: str) -> List[float]:
        """
        Extrai envelope de amplitude (RMS) do arquivo de áudio.
        
        Retorna lista de amplitudes normalizadas 0.0-1.0, uma por frame (30fps).
        """
        try:
            with wave.open(caminho_audio, "rb") as wf:
                n_channels = wf.getnchannels()
                sample_width = wf.getsampwidth()
                frame_rate = wf.getframerate()
                n_frames = wf.getnframes()
                
                # Lê todos os frames
                raw_data = wf.readframes(n_frames)
                
                # Converte para samples (assume 16-bit)
                if sample_width == 2:
                    import struct
                    fmt = "<" + "h" * (n_frames * n_channels)
                    samples = struct.unpack(fmt, raw_data)
                    
                    # Se estéreo, pega média dos canais
                    if n_channels == 2:
                        samples = [(samples[i] + samples[i+1]) / 2 for i in range(0, len(samples), 2)]
                else:
                    return []
                
                # Calcula RMS por janela (frame de vídeo = 1/30s)
                samples_per_frame = int(frame_rate / self.fps)
                envelope = []
                
                for i in range(0, len(samples), samples_per_frame):
                    window = samples[i:i + samples_per_frame]
                    if window:
                        rms = math.sqrt(sum(s*s for s in window) / len(window))
                        # Normaliza (16-bit max = 32767)
                        normalized = min(rms / 32767.0, 1.0)
                        envelope.append(normalized)
                
                return envelope
        except Exception:
            return []
    
    def _suavizar_frames(self, frames: List[FrameLipSync]) -> List[FrameLipSync]:
        """Suaviza amplitude entre frames adjacentes (média móvel)."""
        if len(frames) < 3:
            return frames
        
        suavizados = []
        for i in range(len(frames)):
            # Janela centrada
            inicio = max(0, i - self.janela // 2)
            fim = min(len(frames), i + self.janela // 2 + 1)
            
            amplitudes = [frames[j].amplitude for j in range(inicio, fim)]
            amp_media = sum(amplitudes) / len(amplitudes)
            
            novo_frame = FrameLipSync(
                tempo=frames[i].tempo,
                visema=frames[i].visema,
                amplitude=round(amp_media, 3),
                fonema=frames[i].fonema,
                palavra=frames[i].palavra,
            )
            suavizados.append(novo_frame)
        
        return suavizados


def gerar_lipsync_texto(
    texto: str,
    duracao_estimada: Optional[float] = None,
    fps: int = 30,
) -> LipSyncData:
    """Função de conveniência para gerar lip sync de texto."""
    generator = LipSyncGenerator(fps=fps)
    return generator.gerar_do_texto(texto, duracao_estimada)


def gerar_lipsync_audio(
    caminho_audio: str,
    texto: str = "",
    fps: int = 30,
) -> LipSyncData:
    """Função de conveniência para gerar lip sync de áudio."""
    generator = LipSyncGenerator(fps=fps)
    return generator.gerar_do_audio(caminho_audio, texto)


def salvar_lipsync_json(lipsync: LipSyncData, caminho: str) -> None:
    """Salva dados de lip sync em arquivo JSON."""
    Path(caminho).parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(lipsync.to_json())


def carregar_lipsync_json(caminho: str) -> LipSyncData:
    """Carrega dados de lip sync de arquivo JSON."""
    with open(caminho, "r", encoding="utf-8") as f:
        return LipSyncData.from_json(f.read())

