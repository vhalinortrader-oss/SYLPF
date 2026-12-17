"""Testes do motor principal sylpf.ai.InteligenciaSylpf."""

import importlib.machinery
import importlib.util
import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ARQUIVO_SYLPF = Path(__file__).resolve().parents[1] / "sylpf.ai.py"
_loader = importlib.machinery.SourceFileLoader("sylpf_ai_module", str(ARQUIVO_SYLPF))
_spec = importlib.util.spec_from_loader(_loader.name, _loader)
sylpf_ai = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = sylpf_ai
_loader.exec_module(sylpf_ai)


class SylpfAiTests(unittest.TestCase):
    def test_inicializa_e_responde_no_modo_local(self):
        with TemporaryDirectory() as diretorio:
            sylpf = sylpf_ai.InteligenciaSylpf(diretorio=diretorio)
            resposta = sylpf.interagir("Olá, Sylpf!")
            self.assertIsInstance(resposta, str)
            self.assertTrue(resposta.strip())
            # Memória episódica registra a interação.
            self.assertTrue(sylpf.memoria)
            self.assertEqual(sylpf.memoria[-1].entrada, "Olá, Sylpf!")

    def test_ensinar_e_recuperar_resposta_persistida(self):
        with TemporaryDirectory() as diretorio:
            sylpf = sylpf_ai.InteligenciaSylpf(diretorio=diretorio)
            sylpf.ensinar("Qual é a capital do Brasil?", "Brasília.")
            resposta = sylpf.interagir("Qual é a capital do Brasil?")
            self.assertEqual(resposta, "Brasília.")

            recarregado = sylpf_ai.InteligenciaSylpf(diretorio=diretorio)
            self.assertEqual(
                recarregado.interagir("Qual é a capital do Brasil?"),
                "Brasília.",
            )

    def test_estado_afetivo_persiste_entre_sessoes(self):
        with TemporaryDirectory() as diretorio:
            sylpf = sylpf_ai.InteligenciaSylpf(diretorio=diretorio)
            sylpf.interagir("obrigado, você é ótimo!", recompensa=0.8)
            recarregado = sylpf_ai.InteligenciaSylpf(diretorio=diretorio)
            self.assertGreaterEqual(recarregado.estado.valencia, 0.0)

    def test_rejeita_max_memoria_invalida(self):
        with TemporaryDirectory() as diretorio:
            with self.assertRaises(ValueError):
                sylpf_ai.InteligenciaSylpf(diretorio=diretorio, max_memoria=0)

    def test_ensinar_varios_limita_lote(self):
        with TemporaryDirectory() as diretorio:
            sylpf = sylpf_ai.InteligenciaSylpf(diretorio=diretorio)
            with self.assertRaises(ValueError):
                sylpf.ensinar_varios([])
            adicionados = sylpf.ensinar_varios([
                {"entrada": f"pergunta {i}", "resposta": f"resposta {i}"}
                for i in range(3)
            ])
            self.assertEqual(adicionados, 3)

    def test_memoria_curto_prazo_registra_contexto(self):
        with TemporaryDirectory() as diretorio:
            sylpf = sylpf_ai.InteligenciaSylpf(diretorio=diretorio)
            sylpf.interagir("primeira mensagem")
            sylpf.interagir("segunda mensagem")
            self.assertEqual(len(sylpf.memoria_curto_prazo), 2)
            self.assertEqual(
                sylpf.memoria_curto_prazo[-1]["entrada"], "segunda mensagem")


if __name__ == "__main__":
    unittest.main()
