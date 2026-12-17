"""Testes dos módulos centrais da rede neural da SYLPF."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import torch

from rede_neural.neural import SylphNeuralNetwork
from rede_neural.aprendizado_profundo_sylpf import RedeNeuralIntencoes
from rede_neural.evolucao_aprendizado_sylpf import EvolucaoAprendizadoSylpf


class RedeNeuralSylpfTests(unittest.TestCase):
    def test_forward_aceita_entrada_2d_e_retorna_num_classes(self):
        modelo = SylphNeuralNetwork(input_dim=32, num_classes=9, hidden_dim=16, num_heads=4)
        saida = modelo(torch.randn(4, 32))
        self.assertEqual(tuple(saida.shape), (4, 9))

    def test_forward_aceita_sequencia_3d_com_atencao(self):
        modelo = SylphNeuralNetwork(input_dim=32, num_classes=9, hidden_dim=16, num_heads=4)
        saida = modelo(torch.randn(2, 5, 32))
        self.assertEqual(tuple(saida.shape), (2, 9))

    def test_predict_proba_soma_um(self):
        modelo = SylphNeuralNetwork(input_dim=16, num_classes=4, hidden_dim=8, num_heads=2)
        probabilidades = modelo.predict_proba(torch.randn(3, 16))
        self.assertTrue(torch.allclose(probabilidades.sum(dim=-1), torch.ones(3), atol=1e-5))

    def test_dimensoes_invalidas_levantam_erro(self):
        with self.assertRaises(ValueError):
            SylphNeuralNetwork(input_dim=0)
        with self.assertRaises(ValueError):
            SylphNeuralNetwork(input_dim=16, hidden_dim=10, num_heads=3)


class RedeNeuralIntencoesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.rede = RedeNeuralIntencoes(self.tmp.name)

    def test_prever_reconhece_saudacao(self):
        resultado = self.rede.prever("oi, tudo bem com você?")
        self.assertIn(resultado["intencao"], RedeNeuralIntencoes.INTENCOES + ("conversa_geral",))
        self.assertTrue(0.0 <= resultado["confianca"] <= 1.0)

    def test_prever_entrada_invalida_nao_quebra(self):
        for texto in ("", "   ", None, 42):
            resultado = self.rede.prever(texto)
            self.assertEqual(resultado["intencao"], "conversa_geral")
            self.assertEqual(resultado["confianca"], 0.0)

    def test_treinar_exemplo_persiste_e_melhora(self):
        self.rede.treinar_exemplo("xyzzy frase estranha sem sentido", "humor")
        self.assertTrue(self.rede.caminho.is_file())
        recarregada = RedeNeuralIntencoes(self.tmp.name)
        self.assertGreaterEqual(recarregada._treinamentos, 1)

    def test_treinar_exemplos_valida_limites(self):
        with self.assertRaises(ValueError):
            self.rede.treinar_exemplos([])
        with self.assertRaises(ValueError):
            self.rede.treinar_exemplos([("texto", "intencao_inexistente")] * 1)


class EvolucaoAprendizadoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.evolucao = EvolucaoAprendizadoSylpf(self.tmp.name)

    def test_feedback_positivo_nao_aumenta_cautela(self):
        for _ in range(10):
            self.evolucao.registrar_feedback(1.0)
        self.assertEqual(self.evolucao.cautela, 0)
        self.assertEqual(self.evolucao.geracao, 0)

    def test_feedback_negativo_repetido_aumenta_cautela(self):
        for _ in range(15):
            self.evolucao.registrar_feedback(-1.0)
        self.assertGreaterEqual(self.evolucao.cautela, 1)
        self.assertGreaterEqual(self.evolucao.geracao, 1)
        self.assertTrue(self.evolucao.orientacao_resposta())

    def test_recompensa_invalida_levantam_erro(self):
        for valor in (float("nan"), float("inf"), "alto", True):
            with self.assertRaises(ValueError):
                self.evolucao.registrar_feedback(valor)

    def test_estado_persiste_entre_instancias(self):
        for _ in range(10):
            self.evolucao.registrar_feedback(-1.0)
        recarregada = EvolucaoAprendizadoSylpf(self.tmp.name)
        self.assertEqual(recarregada.cautela, self.evolucao.cautela)
        self.assertEqual(recarregada.geracao, self.evolucao.geracao)

    def test_status_resume_desempenho(self):
        self.evolucao.registrar_feedback(0.5, intencao="saudacao")
        status = self.evolucao.get_status()
        self.assertEqual(status["avaliacoes_registradas"], 1)
        self.assertIn("saudacao", status["desempenho_por_intencao"])


class MontarRedeNeuralTests(unittest.TestCase):
    def test_montar_com_motor_minimo_instancia_subsistemas(self):
        from rede_neural import montar_rede_neural

        class MotorFalso:
            pass

        with TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            motor = MotorFalso()
            motor.dir = raiz
            motor.memoria_dir = raiz / "memorias"
            motor.memoria_dir.mkdir()
            motor.diretorio_recursos = raiz
            motor.config = {}
            subsistemas = montar_rede_neural(motor)
            self.assertIsInstance(subsistemas, dict)
            self.assertTrue(subsistemas)
            self.assertIsNotNone(subsistemas["rede_neural"])
            self.assertIsNotNone(subsistemas["cognicao"])


if __name__ == "__main__":
    unittest.main()
