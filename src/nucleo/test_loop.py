"""
Testes do loop conversacional da Mel.
"""
import unittest
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from nucleo.barramento import BarramentoEventos, EstadoAvatar, TipoEvento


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


if __name__ == "__main__":
    unittest.main(verbosity=2)
