
"""
Módulo de Speech-to-Text (STT) para a Mel.

Escolha técnica: Whisper local (faster-whisper) vs Web Speech API.

Justificativa para Whisper local (faster-whisper):
- Privacidade: áudio nunca sai da máquina do usuário
- Custo: zero custo por requisição (roda localmente)
- Offline: funciona sem conexão com internet
- Qualidade: excelente para português do Brasil com modelos medium/large
- Latência: aceitável em CPU moderna (~1-3s para 10s de áudio)
- Dependência: apenas faster-whisper (wrapper C++ otimizado do Whisper)

Web Speech API foi descartada porque:
- Requer navegador (não roda em background/headless)
- Envia áudio para servidores do Google/outros (privacidade)
- Não disponível em ambiente desktop nativo sem Electron/CEF
- Dependência de conexão e políticas de CORS

Arquitetura baseada em adapters para permitir troca de backend
e facilitar testes com mocks.
"""
import abc
import threading
import time
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Protocol
from enum import Enum


class STTBackend(str, Enum):
    """Backends de STT suportados."""
    WHISPER_LOCAL = "whisper_local"
    MOCK = "mock"  # Para testes


@dataclass
class SegmentoTranscricao:
    """Segmento de transcrição com timestamps."""
    inicio: float  # segundos
    fim: float     # segundos
    texto: str
    probabilidade: float = 1.0


@dataclass
class ResultadoSTT:
    """Resultado completo da transcrição."""
    texto: str
    segmentos: List[SegmentoTranscricao]
    idioma: str
    duracao_audio: float
    backend_usado: STTBackend
    tempo_processamento: float


class STTAdapter(Protocol):
    """Protocolo para adaptadores de STT."""
    
    def transcrever_arquivo(self, caminho_audio: str) -> ResultadoSTT:
        """Transcreve um arquivo de áudio (wav, mp3, etc)."""
        ...
    
    def transcrever_stream(self, chunks: Generator[bytes, None, None]) -> Generator[str, None, None]:
        """Transcreve stream de áudio em tempo real (opcional)."""
        ...
    
    def esta_disponivel(self) -> bool:
        """Verifica se o backend está disponível."""
        ...
    
    @property
    def backend(self) -> STTBackend:
        """Identifica o backend."""
        ...


class WhisperLocalAdapter:
    """
    Adapter para Whisper local via faster-whisper.
    
    Requer: pip install faster-whisper
    Modelos: tiny, base, small, medium, large-v3 (download automático na 1ª vez)
    
    Limitações:
    - Primeira execução baixa modelo (~150MB-3GB)
    - Uso de CPU intensivo (recomenda GPU/CUDA se disponível)
    - Não suporta streaming nativo (processa arquivo completo)
    """
    
    def __init__(
        self,
        modelo: str = "base",
        dispositivo: str = "cpu",
        compute_type: str = "int8",
        idioma: str = "pt",
        beam_size: int = 5,
    ):
        self._modelo_nome = modelo
        self._dispositivo = dispositivo
        self._compute_type = compute_type
        self._idioma = idioma
        self._beam_size = beam_size
        self._modelo = None
        self._lock = threading.Lock()
    
    def _carregar_modelo(self):
        """Carrega o modelo lazy-loading thread-safe."""
        if self._modelo is None:
            with self._lock:
                if self._modelo is None:
                    try:
                        from faster_whisper import WhisperModel
                        self._modelo = WhisperModel(
                            self._modelo_nome,
                            device=self._dispositivo,
                            compute_type=self._compute_type,
                        )
                    except ImportError:
                        raise RuntimeError(
                            "faster-whisper não instalado. Execute: pip install faster-whisper"
                        )
    
    def transcrever_arquivo(self, caminho_audio: str) -> ResultadoSTT:
        """Transcreve arquivo de áudio usando Whisper local."""
        inicio = time.time()
        self._carregar_modelo()
        
        # Valida arquivo
        path = Path(caminho_audio)
        if not path.exists():
            raise FileNotFoundError(f"Arquivo de áudio não encontrado: {caminho_audio}")
        
        # Obtém duração do áudio (para wav)
        duracao = self._obter_duracao_wav(caminho_audio)
        
        # Transcreve
        segmentos_iter, info = self._modelo.transcribe(
            caminho_audio,
            language=self._idioma,
            beam_size=self._beam_size,
            vad_filter=True,
            vad_parameters=dict(min_silence_duration_ms=500),
        )
        
        segmentos = []
        texto_completo = []
        
        for seg in segmentos_iter:
            segmento = SegmentoTranscricao(
                inicio=seg.start,
                fim=seg.end,
                texto=seg.text.strip(),
                probabilidade=seg.avg_logprob if hasattr(seg, "avg_logprob") else 1.0,
            )
            segmentos.append(segmento)
            texto_completo.append(seg.text.strip())
        
        tempo_proc = time.time() - inicio
        
        return ResultadoSTT(
            texto=" ".join(texto_completo).strip(),
            segmentos=segmentos,
            idioma=info.language if info else self._idioma,
            duracao_audio=duracao,
            backend_usado=STTBackend.WHISPER_LOCAL,
            tempo_processamento=tempo_proc,
        )
    
    def transcrever_stream(self, chunks: Generator[bytes, None, None]) -> Generator[str, None, None]:
        """
        Streaming não nativamente suportado pelo faster-whisper.
        Implementação futura: acumular chunks e processar em janelas.
        """
        raise NotImplementedError(
            "Streaming não implementado para Whisper local. "
            "Use transcrever_arquivo ou implemente buffering de janelas."
        )
    
    def esta_disponivel(self) -> bool:
        """Verifica se faster-whisper está instalado."""
        try:
            import faster_whisper
            return True
        except ImportError:
            return False
    
    @property
    def backend(self) -> STTBackend:
        return STTBackend.WHISPER_LOCAL
    
    def _obter_duracao_wav(self, caminho: str) -> float:
        """Obtém duração de arquivo WAV."""
        try:
            with wave.open(caminho, "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                return frames / float(rate) if rate > 0 else 0.0
        except Exception:
            return 0.0


class MockSTTAdapter:
    """
    Adapter mock para testes e desenvolvimento.
    
    Não captura áudio real. Retorna transcrições pré-definidas
    baseadas no nome do arquivo ou configuração.
    
    Uso em testes:
    - Simula latência de processamento
    - Retorna texto conhecido para validação
    - Não requer dependências externas
    """
    
    def __init__(
        self,
        transcricoes_padrao: Optional[Dict[str, str]] = None,
        latencia_simulada: float = 0.1,
    ):
        # Sempre garante que "default" existe
        base = {
            "ola": "Olá, como posso ajudar?",
            "tchau": "Tchau, até logo!",
            "teste": "Este é um teste de transcrição.",
            "default": "Transcrição simulada para teste.",
        }
        if transcricoes_padrao:
            base.update(transcricoes_padrao)
        self._transcricoes = base
        self._latencia = latencia_simulada
        self._chamadas: List[str] = []
    
    def transcrever_arquivo(self, caminho_audio: str) -> ResultadoSTT:
        """Retorna transcrição simulada baseada no nome do arquivo."""
        time.sleep(self._latencia)
        self._chamadas.append(caminho_audio)
        
        # Tenta match por nome do arquivo
        nome_base = Path(caminho_audio).stem.lower()
        texto = self._transcricoes.get(nome_base, self._transcricoes["default"])
        
        # Cria segmentos simulados
        segmentos = [
            SegmentoTranscricao(
                inicio=0.0,
                fim=2.0,
                texto=texto,
                probabilidade=0.99,
            )
        ]
        
        return ResultadoSTT(
            texto=texto,
            segmentos=segmentos,
            idioma="pt",
            duracao_audio=2.0,
            backend_usado=STTBackend.MOCK,
            tempo_processamento=self._latencia,
        )
    
    def transcrever_stream(self, chunks: Generator[bytes, None, None]) -> Generator[str, None, None]:
        """Simula streaming retornando texto parcial."""
        yield "Simulando "
        time.sleep(0.05)
        yield "streaming "
        time.sleep(0.05)
        yield "de áudio."
    
    def esta_disponivel(self) -> bool:
        return True
    
    @property
    def backend(self) -> STTBackend:
        return STTBackend.MOCK
    
    def obter_chamadas(self) -> List[str]:
        """Retorna histórico de chamadas para verificação em testes."""
        return list(self._chamadas)
    
    def limpar_historico(self) -> None:
        self._chamadas.clear()


class STTManager:
    """
    Gerenciador de STT que seleciona e gerencia o adapter ativo.
    
    Permite troca de backend em runtime e fallback automático.
    """
    
    def __init__(self, backend_preferido: STTBackend = STTBackend.WHISPER_LOCAL):
        self._adapters: Dict[STTBackend, STTAdapter] = {}
        self._backend_atual: Optional[STTBackend] = None
        self._backend_preferido = backend_preferido
        self._lock = threading.Lock()
        
        # Registra mock sempre (fallback garantido)
        self._adapters[STTBackend.MOCK] = MockSTTAdapter()
    
    def registrar_adapter(self, adapter: STTAdapter) -> None:
        """Registra um novo adapter."""
        with self._lock:
            self._adapters[adapter.backend] = adapter
    
    def obter_adapter(self, backend: Optional[STTBackend] = None) -> STTAdapter:
        """Obtém adapter para o backend especificado ou o atual."""
        with self._lock:
            target = backend or self._backend_atual or self._backend_preferido
            
            if target in self._adapters and self._adapters[target].esta_disponivel():
                self._backend_atual = target
                return self._adapters[target]
            
            # Fallback para mock
            if self._backend_atual != STTBackend.MOCK:
                print(f"[STT] Backend {target.value} indisponível, usando MOCK")
                self._backend_atual = STTBackend.MOCK
            
            return self._adapters[STTBackend.MOCK]
    
    def transcrever(self, caminho_audio: str, backend: Optional[STTBackend] = None) -> ResultadoSTT:
        """Transcreve usando o adapter ativo."""
        adapter = self.obter_adapter(backend)
        return adapter.transcrever_arquivo(caminho_audio)
    
    @property
    def backend_atual(self) -> Optional[STTBackend]:
        return self._backend_atual
    
    def listar_backends_disponiveis(self) -> List[STTBackend]:
        """Lista backends que estão disponíveis."""
        with self._lock:
            return [
                b for b, a in self._adapters.items()
                if a.esta_disponivel()
            ]


# Instância global para uso conveniente
_stt_manager: Optional[STTManager] = None
_stt_lock = threading.Lock()


def obter_stt_manager() -> STTManager:
    """Retorna instância singleton do gerenciador STT."""
    global _stt_manager
    if _stt_manager is None:
        with _stt_lock:
            if _stt_manager is None:
                _stt_manager = STTManager()
    return _stt_manager


def transcrever_audio(caminho_audio: str, backend: Optional[STTBackend] = None) -> ResultadoSTT:
    """Função de conveniência para transcrição rápida."""
    return obter_stt_manager().transcrever(caminho_audio, backend)


def inicializar_whisper_local(
    modelo: str = "base",
    dispositivo: str = "cpu",
    compute_type: str = "int8",
) -> bool:
    """Inicializa e registra o adapter Whisper local."""
    try:
        adapter = WhisperLocalAdapter(
            modelo=modelo,
            dispositivo=dispositivo,
            compute_type=compute_type,
        )
        if adapter.esta_disponivel():
            obter_stt_manager().registrar_adapter(adapter)
            return True
    except Exception as e:
        print(f"[STT] Falha ao inicializar Whisper local: {e}")
    return False

