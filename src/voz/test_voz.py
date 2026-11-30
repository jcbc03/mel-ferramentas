
"""
Testes para o módulo de Voz da Mel.

Testes usam apenas mocks e áudio de exemplo - NÃO usam microfone real,
alto-falante real ou dados pessoais.
"""
import json
import tempfile
import wave
from pathlib import Path
import pytest

from voz.stt import (
    STTBackend,
    SegmentoTranscricao,
    ResultadoSTT,
    MockSTTAdapter,
    STTManager,
    obter_stt_manager,
    transcrever_audio,
)
from voz.tts import (
    TTSBackend,
    ResultadoTTS,
    MockTTSAdapter,
    TTSManager,
    obter_tts_manager,
    sintetizar_fala,
)
from voz.lipsync import (
    Visema,
    FrameLipSync,
    LipSyncData,
    LipSyncGenerator,
    gerar_lipsync_texto,
    gerar_lipsync_audio,
    salvar_lipsync_json,
    carregar_lipsync_json,
)


# ============================================================
# FIXTURES
# ============================================================

@pytest.fixture
def temp_dir():
    """Diretório temporário para arquivos de teste."""
    with tempfile.TemporaryDirectory() as tmp:
        yield Path(tmp)


@pytest.fixture
def mock_stt_adapter():
    """Adapter STT mock configurado."""
    return MockSTTAdapter(
        transcricoes_padrao={
            "ola": "Olá, como vai?",
            "teste_audio": "Teste de transcrição funcionando.",
        },
        latencia_simulada=0.01,
    )


@pytest.fixture
def mock_tts_adapter():
    """Adapter TTS mock configurado."""
    return MockTTSAdapter(
        criar_arquivo_real=True,
        latencia_simulada=0.01,
    )


@pytest.fixture
def sample_wav(temp_dir):
    """Cria arquivo WAV de teste válido (1 segundo, 22050 Hz, mono, 16-bit)."""
    wav_path = temp_dir / "teste_audio.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(22050)
        # 1 segundo de silêncio
        silence = b"\x00\x00" * 22050
        wf.writeframes(silence)
    return str(wav_path)


@pytest.fixture
def sample_wav_with_tone(temp_dir):
    """Cria arquivo WAV com tom simples para teste de envelope."""
    wav_path = temp_dir / "tom_teste.wav"
    sample_rate = 22050
    duration = 1.0
    freq = 440  # A4
    import math
    import struct
    
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        
        samples = []
        for i in range(int(sample_rate * duration)):
            t = i / sample_rate
            # Onda senoidal com envelope (fade in/out)
            envelope = 1.0
            if t < 0.1:
                envelope = t / 0.1
            elif t > 0.9:
                envelope = (1.0 - t) / 0.1
            value = int(10000 * envelope * math.sin(2 * math.pi * freq * t))
            samples.append(value)
        
        data = struct.pack("<" + "h" * len(samples), *samples)
        wf.writeframes(data)
    return str(wav_path)


# ============================================================
# TESTES STT
# ============================================================

class TestSTTBackend:
    """Testes para enum STTBackend."""
    
    def test_backends_existem(self):
        assert STTBackend.WHISPER_LOCAL.value == "whisper_local"
        assert STTBackend.MOCK.value == "mock"


class TestSegmentoTranscricao:
    """Testes para SegmentoTranscricao."""
    
    def test_criacao_basica(self):
        seg = SegmentoTranscricao(inicio=0.0, fim=2.5, texto="Olá mundo", probabilidade=0.95)
        assert seg.inicio == 0.0
        assert seg.fim == 2.5
        assert seg.texto == "Olá mundo"
        assert seg.probabilidade == 0.95


class TestResultadoSTT:
    """Testes para ResultadoSTT."""
    
    def test_criacao_completa(self):
        seg = SegmentoTranscricao(0.0, 1.0, "Teste")
        resultado = ResultadoSTT(
            texto="Teste completo",
            segmentos=[seg],
            idioma="pt",
            duracao_audio=2.0,
            backend_usado=STTBackend.MOCK,
            tempo_processamento=0.1,
        )
        assert resultado.texto == "Teste completo"
        assert len(resultado.segmentos) == 1
        assert resultado.idioma == "pt"
        assert resultado.backend_usado == STTBackend.MOCK


class TestMockSTTAdapter:
    """Testes para MockSTTAdapter."""
    
    def test_transcrever_arquivo_conhecido(self, mock_stt_adapter):
        resultado = mock_stt_adapter.transcrever_arquivo("ola.wav")
        assert resultado.texto == "Olá, como vai?"
        assert resultado.backend_usado == STTBackend.MOCK
        assert len(resultado.segmentos) == 1
    
    def test_transcrever_arquivo_desconhecido(self, mock_stt_adapter):
        resultado = mock_stt_adapter.transcrever_arquivo("desconhecido.wav")
        assert resultado.texto == "Transcrição simulada para teste."
    
    def test_esta_disponivel(self, mock_stt_adapter):
        assert mock_stt_adapter.esta_disponivel() is True
    
    def test_backend_property(self, mock_stt_adapter):
        assert mock_stt_adapter.backend == STTBackend.MOCK
    
    def test_historico_chamadas(self, mock_stt_adapter):
        mock_stt_adapter.transcrever_arquivo("a.wav")
        mock_stt_adapter.transcrever_arquivo("b.wav")
        chamadas = mock_stt_adapter.obter_chamadas()
        assert len(chamadas) == 2
        assert "a.wav" in chamadas[0]
        assert "b.wav" in chamadas[1]
    
    def test_limpar_historico(self, mock_stt_adapter):
        mock_stt_adapter.transcrever_arquivo("a.wav")
        mock_stt_adapter.limpar_historico()
        assert len(mock_stt_adapter.obter_chamadas()) == 0
    
    def test_transcrever_stream(self, mock_stt_adapter):
        def chunks():
            yield b"chunk1"
            yield b"chunk2"
        
        resultados = list(mock_stt_adapter.transcrever_stream(chunks()))
        assert "Simulando" in resultados[0]
        assert "streaming" in resultados[1]
        assert "de áudio" in resultados[2]


class TestSTTManager:
    """Testes para STTManager."""
    
    def test_registrar_e_obter_adapter(self):
        manager = STTManager()
        mock_adapter = MockSTTAdapter()
        manager.registrar_adapter(mock_adapter)
        
        adapter = manager.obter_adapter(STTBackend.MOCK)
        assert adapter is mock_adapter
    
    def test_fallback_para_mock(self):
        manager = STTManager(backend_preferido=STTBackend.WHISPER_LOCAL)
        # Whisper não está disponível, deve cair para mock
        adapter = manager.obter_adapter()
        assert adapter.backend == STTBackend.MOCK
    
    def test_transcrever_delegacao(self):
        manager = STTManager()
        resultado = manager.transcrever("teste.wav")
        assert isinstance(resultado, ResultadoSTT)
        assert resultado.backend_usado == STTBackend.MOCK
    
    def test_listar_backends_disponiveis(self):
        manager = STTManager()
        backends = manager.listar_backends_disponiveis()
        assert STTBackend.MOCK in backends


class TestSTTGlobalFunctions:
    """Testes para funções globais de STT."""
    
    def test_obter_stt_manager_singleton(self):
        m1 = obter_stt_manager()
        m2 = obter_stt_manager()
        assert m1 is m2
    
    def test_transcrever_audio_conveniente(self):
        resultado = transcrever_audio("qualquer.wav")
        assert isinstance(resultado, ResultadoSTT)


# ============================================================
# TESTES TTS
# ============================================================

class TestTTSBackend:
    """Testes para enum TTSBackend."""
    
    def test_backends_existem(self):
        assert TTSBackend.PYTTSX3.value == "pyttsx3"
        assert TTSBackend.MOCK.value == "mock"


class TestResultadoTTS:
    """Testes para ResultadoTTS."""
    
    def test_criacao_completa(self):
        resultado = ResultadoTTS(
            audio_path="/tmp/teste.wav",
            texto_original="Olá mundo",
            duracao_estimada=2.5,
            backend_usado=TTSBackend.MOCK,
            tempo_sintese=0.05,
            sample_rate=22050,
            canais=1,
        )
        assert resultado.audio_path == "/tmp/teste.wav"
        assert resultado.texto_original == "Olá mundo"
        assert resultado.duracao_estimada == 2.5


class TestMockTTSAdapter:
    """Testes para MockTTSAdapter."""
    
    def test_sintetizar_cria_resultado(self, mock_tts_adapter, temp_dir):
        arquivo = temp_dir / "saida.wav"
        resultado = mock_tts_adapter.sintetizar("Olá mundo", str(arquivo))
        
        assert isinstance(resultado, ResultadoTTS)
        assert resultado.texto_original == "Olá mundo"
        assert resultado.backend_usado == TTSBackend.MOCK
        assert Path(resultado.audio_path).exists()
    
    def test_sintetizar_sem_arquivo_gera_nome(self, mock_tts_adapter):
        resultado = mock_tts_adapter.sintetizar("Teste")
        assert "mock_tts_" in resultado.audio_path
        assert resultado.audio_path.endswith(".wav")
    
    def test_esta_disponivel(self, mock_tts_adapter):
        assert mock_tts_adapter.esta_disponivel() is True
    
    def test_listar_vozes(self, mock_tts_adapter):
        vozes = mock_tts_adapter.listar_vozes()
        assert len(vozes) >= 2
        # Mock usa códigos lowercase: "pt-BR", "pt_BR"
        assert any("pt" in " ".join(v.get("idiomas", [])) for v in vozes)
    
    def test_definir_voz(self, mock_tts_adapter):
        assert mock_tts_adapter.definir_voz("mock_voice_1") is True
    
    def test_historico_chamadas(self, mock_tts_adapter, temp_dir):
        mock_tts_adapter.sintetizar("Teste 1", str(temp_dir / "1.wav"))
        mock_tts_adapter.sintetizar("Teste 2", str(temp_dir / "2.wav"))
        chamadas = mock_tts_adapter.obter_chamadas()
        assert len(chamadas) == 2
        assert chamadas[0]["texto"] == "Teste 1"
        assert chamadas[1]["texto"] == "Teste 2"
    
    def test_sintetizar_stream(self, mock_tts_adapter):
        chunks = list(mock_tts_adapter.sintetizar_stream("Teste"))
        assert len(chunks) == 3
        assert all(isinstance(c, bytes) for c in chunks)


class TestTTSManager:
    """Testes para TTSManager."""
    
    def test_registrar_e_obter_adapter(self):
        manager = TTSManager()
        mock_adapter = MockTTSAdapter()
        manager.registrar_adapter(mock_adapter)
        
        adapter = manager.obter_adapter(TTSBackend.MOCK)
        assert adapter is mock_adapter
    
    def test_fallback_para_mock(self):
        manager = TTSManager(backend_preferido=TTSBackend.PYTTSX3)
        adapter = manager.obter_adapter()
        assert adapter.backend == TTSBackend.MOCK
    
    def test_sintetizar_delegacao(self, temp_dir):
        manager = TTSManager()
        arquivo = temp_dir / "tts_out.wav"
        resultado = manager.sintetizar("Teste delegação", str(arquivo))
        assert isinstance(resultado, ResultadoTTS)
        assert Path(resultado.audio_path).exists()
    
    def test_listar_backends_disponiveis(self):
        manager = TTSManager()
        backends = manager.listar_backends_disponiveis()
        assert TTSBackend.MOCK in backends


class TestTTSGlobalFunctions:
    """Testes para funções globais de TTS."""
    
    def test_obter_tts_manager_singleton(self):
        m1 = obter_tts_manager()
        m2 = obter_tts_manager()
        assert m1 is m2
    
    def test_sintetizar_fala_conveniente(self, temp_dir):
        arquivo = temp_dir / "global.wav"
        resultado = sintetizar_fala("Teste global", str(arquivo))
        assert isinstance(resultado, ResultadoTTS)
        assert Path(resultado.audio_path).exists()


# ============================================================
# TESTES LIPSYNC
# ============================================================

class TestVisema:
    """Testes para enum Visema."""
    
    def test_visemas_principais_existem(self):
        assert Visema.SIL.value == "sil"
        assert Visema.PP.value == "PP"
        assert Visema.AA.value == "aa"
        assert Visema.E.value == "E"
        assert Visema.I.value == "I"
        assert Visema.O.value == "O"
        assert Visema.U.value == "U"


class TestFrameLipSync:
    """Testes para FrameLipSync."""
    
    def test_criacao_completa(self):
        frame = FrameLipSync(
            tempo=0.5,
            visema="aa",
            amplitude=0.8,
            fonema="a",
            palavra="olá",
        )
        assert frame.tempo == 0.5
        assert frame.visema == "aa"
        assert frame.amplitude == 0.8
        assert frame.fonema == "a"
        assert frame.palavra == "olá"


class TestLipSyncData:
    """Testes para LipSyncData."""
    
    def test_criacao_e_serializacao(self):
        frames = [
            FrameLipSync(0.0, "sil", 0.0),
            FrameLipSync(0.033, "aa", 0.8, "a", "olá"),
            FrameLipSync(0.066, "sil", 0.0),
        ]
        data = LipSyncData(
            frames=frames,
            duracao_total=1.0,
            fps=30,
            texto_original="olá",
            metadata={"teste": True},
        )
        
        # Testa to_json
        json_str = data.to_json()
        assert "olá" in json_str
        assert "aa" in json_str
        assert "0.8" in json_str
        
        # Testa to_list
        lista = data.to_list()
        assert len(lista) == 3
        assert lista[1]["visema"] == "aa"
        
        # Testa from_json
        data2 = LipSyncData.from_json(json_str)
        assert data2.texto_original == "olá"
        assert len(data2.frames) == 3
        assert data2.frames[1].visema == "aa"
        assert data2.metadata["teste"] is True


class TestLipSyncGenerator:
    """Testes para LipSyncGenerator."""
    
    def test_gerar_do_texto_basico(self):
        generator = LipSyncGenerator(fps=30, taxa_fala_palavras_min=180)
        lipsync = generator.gerar_do_texto("Olá mundo", duracao_estimada=1.0)
        
        assert isinstance(lipsync, LipSyncData)
        assert lipsync.texto_original == "Olá mundo"
        assert lipsync.duracao_total > 0
        assert len(lipsync.frames) > 0
        assert lipsync.fps == 30
        # Primeiro e último frame devem ser silêncio
        assert lipsync.frames[0].visema == "sil"
        assert lipsync.frames[-1].visema == "sil"
    
    def test_gerar_do_texto_vazio(self):
        generator = LipSyncGenerator()
        lipsync = generator.gerar_do_texto("")
        assert lipsync.duracao_total == 0.0
        assert len(lipsync.frames) == 0
    
    def test_gerar_do_texto_palavras_com_pontuacao(self):
        generator = LipSyncGenerator(fps=30)
        lipsync = generator.gerar_do_texto("Olá, mundo! Tudo bem?", duracao_estimada=2.0)
        
        # Deve ter frames para cada palavra
        palavras_frames = [f for f in lipsync.frames if f.palavra]
        assert len(palavras_frames) > 0
    
    def test_gerar_do_audio_com_arquivo_valido(self, sample_wav_with_tone):
        generator = LipSyncGenerator(fps=30)
        lipsync = generator.gerar_do_audio(sample_wav_with_tone, "Teste de áudio")
        
        assert isinstance(lipsync, LipSyncData)
        assert lipsync.duracao_total > 0
        assert len(lipsync.frames) > 0
        assert lipsync.metadata.get("modo") == "envelope_audio"
    
    def test_gerar_do_audio_arquivo_inexistente(self):
        generator = LipSyncGenerator()
        lipsync = generator.gerar_do_audio("/inexistente.wav", "Fallback texto")
        # Deve cair para heurística de texto
        assert lipsync.metadata.get("modo") == "heuristico_texto"
    
    def test_gerar_de_fonemas(self):
        generator = LipSyncGenerator(fps=30)
        fonemas = [
            (0.0, 0.3, "o"),
            (0.3, 0.5, "l"),
            (0.5, 0.8, "a"),
        ]
        lipsync = generator.gerar_de_fonemas(fonemas, 1.0, "ola")
        
        assert lipsync.duracao_total == 1.0
        assert len(lipsync.frames) == 30  # 30 fps * 1s
        # Verifica se visemas foram mapeados
        visemas_usados = set(f.visema for f in lipsync.frames)
        assert "aa" in visemas_usados or "O" in visemas_usados


class TestLipSyncConvenienceFunctions:
    """Testes para funções de conveniência de lip sync."""
    
    def test_gerar_lipsync_texto(self):
        lipsync = gerar_lipsync_texto("Olá mundo", duracao_estimada=1.0, fps=30)
        assert isinstance(lipsync, LipSyncData)
        assert lipsync.texto_original == "Olá mundo"
    
    def test_gerar_lipsync_audio(self, sample_wav_with_tone):
        lipsync = gerar_lipsync_audio(sample_wav_with_tone, "Teste", fps=30)
        assert isinstance(lipsync, LipSyncData)
    
    def test_salvar_e_carregar_json(self, temp_dir):
        lipsync = gerar_lipsync_texto("Teste salvamento", duracao_estimada=1.0)
        arquivo = temp_dir / "lipsync.json"
        
        salvar_lipsync_json(lipsync, str(arquivo))
        assert arquivo.exists()
        
        lipsync2 = carregar_lipsync_json(str(arquivo))
        assert lipsync2.texto_original == lipsync.texto_original
        assert len(lipsync2.frames) == len(lipsync.frames)
        assert lipsync2.frames[0].visema == lipsync.frames[0].visema


# ============================================================
# TESTES DE INTEGRAÇÃO (MOCKS)
# ============================================================

class TestIntegracaoVozMock:
    """Testes de integração STT -> TTS -> LipSync usando mocks."""
    
    def test_pipeline_completo_mock(self, temp_dir):
        """Testa pipeline: STT mock -> TTS mock -> LipSync."""
        # 1. STT
        stt_manager = STTManager()
        stt_result = stt_manager.transcrever("comando.wav")
        assert stt_result.texto == "Transcrição simulada para teste."
        
        # 2. TTS com texto transcrito
        tts_manager = TTSManager()
        audio_path = temp_dir / "resposta.wav"
        tts_result = tts_manager.sintetizar(stt_result.texto, str(audio_path))
        assert Path(tts_result.audio_path).exists()
        
        # 3. LipSync do texto da resposta
        lipsync = gerar_lipsync_texto(tts_result.texto_original, tts_result.duracao_estimada)
        assert lipsync.duracao_total > 0
        assert len(lipsync.frames) > 0
        
        # 4. Verifica se lip sync é consumível pela UI (JSON)
        json_str = lipsync.to_json()
        data = json.loads(json_str)
        assert "frames" in data
        assert "duracao_total" in data
        assert data["texto_original"] == tts_result.texto_original
    
    def test_lipsync_amplitudes_normalizadas(self):
        """Verifica que amplitudes estão no range 0.0-1.0."""
        generator = LipSyncGenerator()
        lipsync = generator.gerar_do_texto("Olá mundo tudo bem", duracao_estimada=2.0)
        
        for frame in lipsync.frames:
            assert 0.0 <= frame.amplitude <= 1.0, f"Amplitude fora do range: {frame.amplitude}"
    
    def test_lipsync_tem_visemas_validos(self):
        """Verifica que visemas são do enum Visema."""
        generator = LipSyncGenerator()
        lipsync = generator.gerar_do_texto("Teste de visemas", duracao_estimada=1.0)
        
        visemas_validos = set(v.value for v in Visema)
        for frame in lipsync.frames:
            assert frame.visema in visemas_validos, f"Visema inválido: {frame.visema}"
    
    def test_lipsync_fps_correto(self):
        """Verifica que número de frames corresponde ao FPS e duração."""
        fps = 30
        duracao = 2.0
        generator = LipSyncGenerator(fps=fps)
        lipsync = generator.gerar_do_texto("Teste FPS", duracao_estimada=duracao)
        
        # Deve ter aproximadamente fps * duracao frames (mais frames de silêncio)
        expected_min = int(fps * duracao * 0.8)  # margem
        expected_max = int(fps * duracao * 1.5)
        assert expected_min <= len(lipsync.frames) <= expected_max
        assert lipsync.fps == fps


# ============================================================
# TESTES DE REGRESSÃO / EDGE CASES
# ============================================================

class TestEdgeCases:
    """Testes de casos extremos."""
    
    def test_texto_muito_longo(self):
        generator = LipSyncGenerator(fps=30)
        texto_longo = " ".join(["palavra"] * 100)  # 100 palavras
        lipsync = generator.gerar_do_texto(texto_longo, duracao_estimada=30.0)
        
        assert lipsync.duracao_total > 0
        assert len(lipsync.frames) > 100
    
    def test_texto_apenas_pontuacao(self):
        generator = LipSyncGenerator()
        lipsync = generator.gerar_do_texto("!!! ??? ...", duracao_estimada=1.0)
        # Deve gerar frames de silêncio
        assert all(f.visema == "sil" for f in lipsync.frames)
    
    def test_unicode_ptbr(self):
        generator = LipSyncGenerator()
        lipsync = generator.gerar_do_texto("Olá, coração! Ação, café, piñata.", duracao_estimada=2.0)
        assert lipsync.texto_original == "Olá, coração! Ação, café, piñata."
        assert len(lipsync.frames) > 0
    
    def test_wav_invalido_lipsync(self, temp_dir):
        # Cria arquivo não-WAV
        bad_file = temp_dir / "bad.wav"
        bad_file.write_text("not a wav file")
        
        generator = LipSyncGenerator()
        lipsync = generator.gerar_do_audio(str(bad_file), "fallback")
        # Deve cair para heurística de texto
        assert lipsync.metadata.get("modo") == "heuristico_texto"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

