import subprocess
import unittest
from unittest.mock import Mock, patch

from src.avatar import processo


class TestProcessoAvatar(unittest.TestCase):
    def setUp(self):
        processo.fechar_janela()
        processo._processo = None

    def tearDown(self):
        processo.fechar_janela()

    @patch("src.avatar.processo.subprocess.Popen")
    def test_inicia_no_windows_e_reusa_processo_ativo(self, popen):
        fake = Mock()
        fake.poll.return_value = None
        popen.return_value = fake

        with patch("src.avatar.processo.sys.platform", "win32"):
            primeiro = processo.iniciar_janela()
            segundo = processo.iniciar_janela()

        self.assertIs(primeiro, fake)
        self.assertIs(segundo, fake)
        popen.assert_called_once()
        self.assertEqual(
            popen.call_args.args[0][1:],
            ["-m", "src.avatar.janela"],
        )

    @patch("src.avatar.processo.subprocess.Popen")
    def test_nao_abre_janela_fora_do_windows(self, popen):
        with patch("src.avatar.processo.sys.platform", "linux"):
            self.assertIsNone(processo.iniciar_janela())
        popen.assert_not_called()

    def test_fecha_apenas_processo_gerenciado(self):
        fake = Mock()
        fake.poll.return_value = None
        processo._processo = fake

        processo.fechar_janela()

        fake.terminate.assert_called_once_with()
        fake.wait.assert_called_once_with(timeout=2)
        self.assertIsNone(processo._processo)


if __name__ == "__main__":
    unittest.main(verbosity=2)
