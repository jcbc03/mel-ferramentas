"""
Testes do loop conversacional da Mel.
"""
import unittest
import sys
import os
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from nucleo.barramento import BarramentoEventos, EstadoAvatar, TipoEvento
from nucleo.loop import LoopConversacional, RespostaAPI


class TestBarramentoEventos(unittest.TestCase):
    def test_emitir_estado(self):
        b = BarramentoEventos()
        eventos = []
        b.registrar_callback(TipoEvento.ESTADO, lambda e: eventos.append(e))
        b.emitir_estado(EstadoAvatar.PENSANDO)
        self.assertEqual(len(eventos), 1)
        self.assertEqual(eventos[0].valor, "pensando")
    def test_emitir_fala(self):
        b = BarramentoEventos()
        eventos = []
        b.registrar_callback(TipoEvento.FALA, lambda e: eventos.append(e))
        b.emitir_fala("Ola, mundo!")
        self.assertEqual(len(eventos), 1)
        self.assertEqual(eventos[0].texto, "Ola, mundo!")
    def test_emitir_acao(self):
        b = BarramentoEventos()
        eventos = []
        b.registrar_callback(TipoEvento.ACAO, lambda e: eventos.append(e))
        b.emitir_acao("abrir_app", "ok", "Calculadora aberta")
        self.assertEqual(len(eventos), 1)
        self.assertEqual(eventos[0].nome, "abrir_app")
        self.assertEqual(eventos[0].status, "ok")


class TestIntegracaoAvatarAgente(unittest.TestCase):
    def test_loop_inicia_janela_por_padrao(self):
        with patch("nucleo.loop.iniciar_janela") as iniciar:
            LoopConversacional()
        iniciar.assert_called_once_with()

    def test_loop_permite_modo_sem_janela(self):
        with patch("nucleo.loop.iniciar_janela") as iniciar:
            LoopConversacional(avatar_automatico=False)
        iniciar.assert_not_called()

    def test_resposta_publica_wav_no_evento_de_fala(self):
        barramento = BarramentoEventos()
        falas = []
        barramento.registrar_callback(TipoEvento.FALA, falas.append)
        loop = LoopConversacional(barramento=barramento, avatar_automatico=False)
        loop._chamar_api = lambda *args, **kwargs: RespostaAPI("Olá!", [], "end_turn")
        loop._sintetizar_resposta = lambda texto: "C:/temp/mel-fala.wav"

        resposta = loop.processar_mensagem("Oi")

        self.assertEqual(resposta, "Olá!")
        self.assertEqual(falas[0].texto, "Olá!")
        self.assertEqual(falas[0].audio_path, "C:/temp/mel-fala.wav")

    def test_falha_no_tts_preserva_resposta_textual(self):
        barramento = BarramentoEventos()
        falas = []
        barramento.registrar_callback(TipoEvento.FALA, falas.append)
        loop = LoopConversacional(barramento=barramento, avatar_automatico=False)
        loop._chamar_api = lambda *args, **kwargs: RespostaAPI("Resposta sem áudio", [], "end_turn")

        def falhar(_):
            raise RuntimeError("TTS indisponível")

        loop._sintetizar_resposta = falhar
        resposta = loop.processar_mensagem("Oi")

        self.assertEqual(resposta, "Resposta sem áudio")
        self.assertEqual(falas[0].texto, "Resposta sem áudio")
        self.assertEqual(falas[0].audio_path, "")

    def test_tts_e_inicializado_uma_vez_e_gera_arquivo_temporario(self):
        loop = LoopConversacional(avatar_automatico=False)
        with (
            patch("src.voz.tts.inicializar_pyttsx3") as inicializar,
            patch(
                "src.voz.tts.sintetizar_fala",
                return_value=SimpleNamespace(audio_path="C:/temp/fala.wav"),
            ) as sintetizar,
        ):
            self.assertEqual(loop._sintetizar_resposta("Oi"), "C:/temp/fala.wav")
            self.assertEqual(loop._sintetizar_resposta("Tudo bem?"), "C:/temp/fala.wav")

        inicializar.assert_called_once_with()
        self.assertEqual(sintetizar.call_count, 2)
        for chamada in sintetizar.call_args_list:
            caminho = chamada.args[1]
            self.assertTrue(caminho.endswith(".wav"))
            self.assertIn("mel-fala-", caminho)

    def test_sem_backend_de_voz_nao_cria_wav_mock(self):
        loop = LoopConversacional(avatar_automatico=False)
        with patch("src.voz.tts.inicializar_pyttsx3", return_value=False) as inicializar:
            self.assertEqual(loop._sintetizar_resposta("Oi"), "")
            self.assertEqual(loop._sintetizar_resposta("Oi de novo"), "")
        inicializar.assert_called_once_with()


if __name__ == "__main__":
    unittest.main(verbosity=2)
