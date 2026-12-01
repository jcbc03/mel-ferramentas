
"""
Módulo de Text-to-Speech (TTS) para a Mel.

Estratégia TTS compatível com privacidade e custo:

Opções consideradas:
1. pyttsx3 (local, offline, gratuito) - ESCOLHIDO
   + Privacidade total: roda localmente, nenhum dado sai da máquina
   + Custo zero: sem API keys, sem cobrança por caractere
   + Offline: funciona sem internet
   + Multiplataforma: Windows (SAPI5), macOS (NSSpeechSynthesizer), Linux (espeak)
   - Qualidade: vozes robóticas, menos natural que neural TTS
   - Vozes PT-BR: dependem do SO (Windows tem "Maria", Linux precisa espeak-ng + mbrola)

2. Coqui TTS (local, neural, open source)
   + Qualidade neural muito superior
   + Privacidade total
   - Pesado: modelos ~100MB-1GB, GPU recomendada
   - Latência alta em CPU
   - Complexidade de setup

3. Edge TTS / gTTS / Azure / AWS / Google Cloud (cloud)
   + Qualidade excelente (neural)
   - Privacidade: áudio/texto enviados para nuvem
   - Custo: gratuito até limite, depois pago
   - Requer internet
   - Latência de rede

4. Piper TTS (local, neural, leve) - ALTERNATIVA FUTURA
   + Rápido, leve (~50MB), qualidade neural boa
   + Privacidade total
   - Vozes PT-BR limitadas
   - Ainda em desenvolvimento ativo

Decisão: pyttsx3 como padrão (privacidade, custo zero, simplicidade).
Piper TTS como evolução futura quando voices PT-BR amadurecerem.

Arquitetura baseada em adapters para troca de backend.
"""
import threading
import time
import uuid
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Protocol
from enum import Enum
from abc import ABC, abstractmethod


class TTSBackend(str, Enum):
    """Backends de TTS suportados."""
    PYTTSX3 = "pyttsx3"
    MOCK = "mock"  # Para testes


@dataclass
class ResultadoTTS:
    """Resultado da síntese de fala."""
    audio_path: str
    texto_original: str
    duracao_estimada: float  # segundos
    backend_usado: TTSBackend
    tempo_sintese: float
    sample_rate: int = 22050
    canais: int = 1


class TTSAdapter(Protocol):
    """Protocolo para adaptadores de TTS."""
    
    def sintetizar(self, texto: str, arquivo_saida: Optional[str] = None) -> ResultadoTTS:
        """Sintetiza texto em arquivo de áudio."""
        ...
    
    def sintetizar_stream(self, texto: str) -> Generator[bytes, None, None]:
        """Sintetiza em stream de chunks de áudio (opcional)."""
        ...
    
    def esta_disponivel(self) -> bool:
        """Verifica se o backend está disponível."""
        ...
    
    def listar_vozes(self) -> List[Dict[str, Any]]:
        """Lista vozes disponíveis."""
        ...
    
    def definir_voz(self, voz_id: str) -> bool:
        """Define a voz ativa."""
        ...
    
    @property
    def backend(self) -> TTSBackend:
        """Identifica o backend."""
        ...


class Pyttsx3Adapter:
    """
    Adapter para pyttsx3 (TTS local offline).
    
    Requer: pip install pyttsx3
    
    No Windows: usa SAPI5 (voz "Maria" para PT-BR se instalada)
    No Linux: usa espeak/espeak-ng
    No macOS: usa NSSpeechSynthesizer
    
    Limitações:
    - Qualidade de voz robótica (não neural)
    - Vozes PT-BR dependem do SO instalado
    - Não suporta streaming nativo de chunks de áudio
    - Controle limitado de prosódia (velocidade, volume, pitch básico)
    """
    
    def __init__(
        self,
        voz_preferida: Optional[str] = None,
        velocidade: int = 180,  # palavras por minuto
        volume: float = 1.0,    # 0.0 a 1.0
    ):
        self._voz_preferida = voz_preferida
        self._velocidade = velocidade
        self._volume = volume
        self._engine = None
        self._lock = threading.Lock()
        self._voz_atual = None
    
    def _inicializar_engine(self):
        """Inicializa engine pyttsx3 lazy-loading thread-safe."""
        if self._engine is None:
            with self._lock:
                if self._engine is None:
                    try:
                        import pyttsx3
                        self._engine = pyttsx3.init()
                        self._engine.setProperty("rate", self._velocidade)
                        self._engine.setProperty("volume", self._volume)
                        
                        # Tenta selecionar voz PT-BR
                        self._selecionar_voz_ptbr()
                    except ImportError:
                        raise RuntimeError(
                            "pyttsx3 não instalado. Execute: pip install pyttsx3"
                        )
    
    def _selecionar_voz_ptbr(self):
        """Tenta selecionar uma voz em português do Brasil."""
        if not self._engine:
            return
        
        vozes = self._engine.getProperty("voices")
        if not vozes:
            return
        
        # Prioridade: voz preferida > voz PT-BR > primeira disponível
        voz_escolhida = None
        
        if self._voz_preferida:
            for v in vozes:
                if self._voz_preferida.lower() in v.id.lower() or self._voz_preferida.lower() in v.name.lower():
                    voz_escolhida = v.id
                    break
        
        if not voz_escolhida:
            # Procura vozes PT-BR conhecidas
            for v in vozes:
                nome_lower = v.name.lower()
                id_lower = v.id.lower()
                if any(kw in nome_lower or kw in id_lower for kw in ["portuguese", "português", "brazil", "brasil", "maria", "pt-br", "pt_br"]):
                    voz_escolhida = v.id
                    break
        
        if voz_escolhida:
            self._engine.setProperty("voice", voz_escolhida)
            self._voz_atual = voz_escolhida
    
    def sintetizar(self, texto: str, arquivo_saida: Optional[str] = None) -> ResultadoTTS:
        """Sintetiza texto em arquivo WAV."""
        inicio = time.time()
        self._inicializar_engine()
        
        # Gera nome de arquivo se não fornecido
        if arquivo_saida is None:
            arquivo_saida = f"tts_output_{uuid.uuid4().hex[:8]}.wav"
        
        caminho_saida = Path(arquivo_saida)
        caminho_saida.parent.mkdir(parents=True, exist_ok=True)
        
        # pyttsx3 salva em WAV
        self._engine.save_to_file(texto, str(caminho_saida))
        self._engine.runAndWait()
        
        tempo_sintese = time.time() - inicio
        
        # Estima duração baseada em taxa de fala (~180 wpm = ~3 palavras/seg)
        palavras = len(texto.split())
        duracao_estimada = max(palavras / 3.0, 0.5)
        
        # Obtém info do arquivo gerado
        sample_rate, canais = self._obter_info_wav(caminho_saida)
        
        return ResultadoTTS(
            audio_path=str(caminho_saida),
            texto_original=texto,
            duracao_estimada=duracao_estimada,
            backend_usado=TTSBackend.PYTTSX3,
            tempo_sintese=tempo_sintese,
            sample_rate=sample_rate,
            canais=canais,
        )
    
    def sintetizar_stream(self, texto: str) -> Generator[bytes, None, None]:
        """
        Streaming não nativamente suportado pelo pyttsx3.
        Implementação futura: usar callback de palavra/visema.
        """
        raise NotImplementedError(
            "Streaming de áudio não implementado para pyttsx3. "
            "Use sintetizar() para arquivo completo."
        )
    
    def esta_disponivel(self) -> bool:
        """Verifica se pyttsx3 está instalado."""
        try:
            import pyttsx3
            return True
        except ImportError:
            return False
    
    def listar_vozes(self) -> List[Dict[str, Any]]:
        """Lista vozes disponíveis no sistema."""
        self._inicializar_engine()
        if not self._engine:
            return []
        
        vozes = self._engine.getProperty("voices")
        if not vozes:
            return []
        
        return [
            {
                "id": v.id,
                "nome": v.name,
                "idiomas": getattr(v, "languages", []),
                "genero": getattr(v, "gender", "unknown"),
                "idade": getattr(v, "age", None),
            }
            for v in vozes
        ]
    
    def definir_voz(self, voz_id: str) -> bool:
        """Define a voz ativa pelo ID."""
        self._inicializar_engine()
        if not self._engine:
            return False
        
        vozes = self._engine.getProperty("voices")
        for v in vozes:
            if v.id == voz_id:
                self._engine.setProperty("voice", voz_id)
                self._voz_atual = voz_id
                return True
        return False
    
    @property
    def backend(self) -> TTSBackend:
        return TTSBackend.PYTTSX3
    
    def _obter_info_wav(self, caminho: Path) -> tuple[int, int]:
        """Obtém sample rate e canais de arquivo WAV."""
        try:
            with wave.open(str(caminho), "rb") as wf:
                return wf.getframerate(), wf.getnchannels()
        except Exception:
            return 22050, 1


class MockTTSAdapter:
    """
    Adapter mock para testes e desenvolvimento.
    
    Não gera áudio real. Cria arquivo WAV silencioso mínimo
    ou apenas simula o resultado.
    
    Uso em testes:
    - Valida fluxo sem reproduzir som
    - Rápido e determinístico
    - Não requer dependências de áudio
    """
    
    def __init__(
        self,
        criar_arquivo_real: bool = False,
        latencia_simulada: float = 0.05,
    ):
        self._criar_arquivo = criar_arquivo_real
        self._latencia = latencia_simulada
        self._chamadas: List[Dict[str, Any]] = []
    
    def sintetizar(self, texto: str, arquivo_saida: Optional[str] = None) -> ResultadoTTS:
        """Simula síntese criando arquivo WAV mínimo ou apenas retornando path."""
        time.sleep(self._latencia)
        
        if arquivo_saida is None:
            arquivo_saida = f"mock_tts_{uuid.uuid4().hex[:8]}.wav"
        
        caminho = Path(arquivo_saida)
        caminho.parent.mkdir(parents=True, exist_ok=True)
        
        if self._criar_arquivo:
            # Cria WAV silencioso válido (1 segundo, 22050 Hz, mono, 16-bit)
            self._criar_wav_silencioso(caminho, duracao=1.0)
        
        # Estima duração
        palavras = len(texto.split())
        duracao_estimada = max(palavras / 3.0, 0.5)
        
        resultado = ResultadoTTS(
            audio_path=str(caminho),
            texto_original=texto,
            duracao_estimada=duracao_estimada,
            backend_usado=TTSBackend.MOCK,
            tempo_sintese=self._latencia,
            sample_rate=22050,
            canais=1,
        )
        
        self._chamadas.append({
            "texto": texto,
            "arquivo": str(caminho),
            "resultado": resultado,
        })
        
        return resultado
    
    def sintetizar_stream(self, texto: str) -> Generator[bytes, None, None]:
        """Simula streaming de chunks de áudio."""
        yield b"fake_audio_chunk_1"
        time.sleep(0.01)
        yield b"fake_audio_chunk_2"
        time.sleep(0.01)
        yield b"fake_audio_chunk_3"
    
    def esta_disponivel(self) -> bool:
        return True
    
    def listar_vozes(self) -> List[Dict[str, Any]]:
        return [
            {"id": "mock_voice_1", "nome": "Mock Voice PT-BR", "idiomas": ["pt-BR", "pt_BR"]},
            {"id": "mock_voice_2", "nome": "Mock Voice EN-US", "idiomas": ["en-US", "en_US"]},
        ]
    
    def definir_voz(self, voz_id: str) -> bool:
        return True
    
    @property
    def backend(self) -> TTSBackend:
        return TTSBackend.MOCK
    
    def _criar_wav_silencioso(self, caminho: Path, duracao: float = 1.0, sample_rate: int = 22050):
        """Cria arquivo WAV silencioso válido."""
        num_samples = int(duracao * sample_rate)
        with wave.open(str(caminho), "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)  # 16-bit
            wf.setframerate(sample_rate)
            # Escreve frames de silêncio (zeros)
            silence = b"\x00\x00" * num_samples
            wf.writeframes(silence)
    
    def obter_chamadas(self) -> List[Dict[str, Any]]:
        """Retorna histórico para verificação em testes."""
        return list(self._chamadas)
    
    def limpar_historico(self) -> None:
        self._chamadas.clear()


class TTSManager:
    """
    Gerenciador de TTS que seleciona e gerencia o adapter ativo.
    """
    
    def __init__(self, backend_preferido: TTSBackend = TTSBackend.PYTTSX3):
        self._adapters: Dict[TTSBackend, TTSAdapter] = {}
        self._backend_atual: Optional[TTSBackend] = None
        self._backend_preferido = backend_preferido
        self._lock = threading.Lock()
        
        # Registra mock sempre (fallback garantido)
        self._adapters[TTSBackend.MOCK] = MockTTSAdapter(criar_arquivo_real=True)
    
    def registrar_adapter(self, adapter: TTSAdapter) -> None:
        """Registra um novo adapter."""
        with self._lock:
            self._adapters[adapter.backend] = adapter
    
    def obter_adapter(self, backend: Optional[TTSBackend] = None) -> TTSAdapter:
        """Obtém adapter para o backend especificado ou o atual."""
        with self._lock:
            target = backend or self._backend_atual or self._backend_preferido
            
            if target in self._adapters and self._adapters[target].esta_disponivel():
                self._backend_atual = target
                return self._adapters[target]
            
            # Fallback para mock
            if self._backend_atual != TTSBackend.MOCK:
                print(f"[TTS] Backend {target.value} indisponível, usando MOCK")
                self._backend_atual = TTSBackend.MOCK
            
            return self._adapters[TTSBackend.MOCK]
    
    def sintetizar(self, texto: str, arquivo_saida: Optional[str] = None, backend: Optional[TTSBackend] = None) -> ResultadoTTS:
        """Sintetiza usando o adapter ativo."""
        adapter = self.obter_adapter(backend)
        resultado = adapter.sintetizar(texto, arquivo_saida)
        # Liga a boca da janela ao WAV. Falha aqui não pode quebrar a síntese.
        _avisar_boca(getattr(resultado, "audio_path", "") or "")
        return resultado
    
    @property
    def backend_atual(self) -> Optional[TTSBackend]:
        return self._backend_atual
    
    def listar_backends_disponiveis(self) -> List[TTSBackend]:
        """Lista backends que estão disponíveis."""
        with self._lock:
            return [
                b for b, a in self._adapters.items()
                if a.esta_disponivel()
            ]


# Instância global
_tts_manager: Optional[TTSManager] = None
_tts_lock = threading.Lock()


def obter_tts_manager() -> TTSManager:
    """Retorna instância singleton do gerenciador TTS."""
    global _tts_manager
    if _tts_manager is None:
        with _tts_lock:
            if _tts_manager is None:
                _tts_manager = TTSManager()
    return _tts_manager


def sintetizar_fala(texto: str, arquivo_saida: Optional[str] = None, backend: Optional[TTSBackend] = None) -> ResultadoTTS:
    """Função de conveniência para síntese rápida."""
    return obter_tts_manager().sintetizar(texto, arquivo_saida, backend)


def _avisar_boca(audio_path: str) -> None:
    """Ponto de ligação: a janela lê o envelope RMS deste WAV."""
    if not audio_path:
        return
    notificar = None
    for nome in ("avatar.boca", "src.avatar.boca"):
        try:
            modulo = __import__(nome, fromlist=["notificar_audio"])
            notificar = modulo.notificar_audio
            break
        except Exception:
            continue
    if notificar is None:
        return
    try:
        notificar(audio_path)
    except Exception:
        return


def inicializar_pyttsx3(voz_preferida: Optional[str] = None) -> bool:
    """Inicializa e registra o adapter pyttsx3."""
    try:
        adapter = Pyttsx3Adapter(voz_preferida=voz_preferida)
        if adapter.esta_disponivel():
            obter_tts_manager().registrar_adapter(adapter)
            return True
    except Exception as e:
        print(f"[TTS] Falha ao inicializar pyttsx3: {e}")
    return False

