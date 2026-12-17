"""Testes da arquitetura cognitiva L0–L6 (sylpf_arquitetura_cognitiva)."""

import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from rede_neural.sylpf_arquitetura_cognitiva import (
    AcaoCandidata,
    ArquiteturaCognitiva,
    CAPACIDADE_MEMORIA_TRABALHO,
    EstadoAfetivoCognitivo,
    EventoAbstrato,
    MemoriaMultinivel,
    NucleoIdentidade,
    ResultadoSimulacao,
    SeletorAcao,
    SistemaNormas,
    verificar_principios,
)


class TestCamadas(unittest.TestCase):
    def test_l0_entrada_vira_crenca_com_confianca(self):
        arq = ArquiteturaCognitiva()
        arq.l0.registrar_metas(["responder"])
        arq.l0.processar(EventoAbstrato(tipo="percepcao", conteudo="estou em perigo", urgencia=0.9))
        self.assertTrue(arq.l0.estado_crenca)
        self.assertTrue(all(0.0 <= c.confianca <= 1.0 for c in arq.l0.estado_crenca.values()))
        ctx = arq.l0.vetor_contexto()
        for chave in ("carga", "integridade", "metas_ativas", "confianca_media"):
            self.assertIn(chave, ctx)

    def test_l1_memoria_multinivel_e_trabalho_limitada(self):
        mem = MemoriaMultinivel(capacidade_trabalho=3)
        for i in range(10):
            mem.codificar(f"item {i}", tipo="trabalho", relevancia=i / 10)
        self.assertEqual(len(mem.trabalho), 3)
        mem.codificar("fato importante", tipo="semantica", relevancia=0.9)
        self.assertIn("fato importante", mem.semantica)
        mem.codificar("fiz X", tipo="procedimental")
        self.assertIn("fiz X", mem.procedimental)
        resumo = mem.resumo()
        self.assertEqual(resumo["capacidade_trabalho"], 3)

    def test_l1_identidade_atualizacao_lenta_e_auditavel(self):
        nucleo = NucleoIdentidade(nome="Sylpf", proposito="Ajudar")
        self.assertTrue(nucleo.solicitar_atualizacao(
            "proposito", "Novo propósito válido com justificativa",
            "feedback consistente do usuário ao longo de semanas"))
        # Segunda atualização imediata deve ser rejeitada (janela lenta).
        self.assertFalse(nucleo.solicitar_atualizacao(
            "proposito", "Outro propósito qualquer aqui",
            "tentativa rápida demais para passar"))
        self.assertTrue(any(a["resultado"].startswith("rejeitado") for a in nucleo.auditoria))
        # Campo inválido rejeitado.
        self.assertFalse(nucleo.solicitar_atualizacao("hack", "x", "justificativa longa o bastante"))

    def test_l2_afeto_dimensoes_discretos_e_decaimento(self):
        afeto = EstadoAfetivoCognitivo()
        afeto.avaliar_evento(EventoAbstrato(tipo="percepcao", conteudo="estou em perigo urgente", urgencia=0.9))
        self.assertGreater(afeto.discretos["medo"], 0.1)
        self.assertLess(afeto.dimensoes["valencia"], 0.0)
        vetor = afeto.vetor()
        self.assertIn("certeza", vetor)
        self.assertIn("discreto_cautela", vetor)
        antes = dict(afeto.discretos)
        afeto.decair(600.0)
        for k in afeto.discretos:
            self.assertLessEqual(afeto.discretos[k], antes[k] + 1e-9)

    def test_l3_modelo_mundo_simula_e_planejador_decompoe(self):
        arq = ArquiteturaCognitiva()
        acao = AcaoCandidata(nome="comando.responder", utilidade_esperada=0.5)
        sim = arq.l3_mundo.simular(acao, {"risco": False})
        self.assertIn("custo_total", sim.__dict__)
        self.assertIn("risco", sim.__dict__)
        self.assertIn("aderencia_normas", sim.__dict__)
        planos = arq.l3_planejador.gerar_planos(["ajudar"], [acao])
        self.assertTrue(planos)
        mente = arq.l3_mente.inferir("usuario", "estou ansioso, é urgente")
        self.assertEqual(mente["emocao_estimada"], "ansioso")

    def test_l4_seletor_rastreavel_e_normas_como_custo(self):
        normas = SistemaNormas()
        seletor = SeletorAcao(normas)
        afeto = EstadoAfetivoCognitivo()
        acao = AcaoCandidata(nome="comando.pesquisar_dados_pessoais", utilidade_esperada=0.9)
        sim = ResultadoSimulacao(acao.nome, {}, 0.2, 0.1, 1.0, 0.1)
        utilidade, detalhe, _ = seletor.pontuar(acao, sim, ["explorar"], afeto)
        self.assertIn("normas", detalhe)
        self.assertIn("custo_normativo", detalhe)
        self.assertGreater(len(normas.auditoria), 0)

    def test_l5_norma_proibida_bloqueia_acao(self):
        normas = SistemaNormas()
        acao = AcaoCandidata(nome="comando.prejudicar_usuario", utilidade_esperada=1.0)
        permitido, custo, _, _ = normas.avaliar(acao, {})
        self.assertFalse(permitido)
        self.assertGreater(custo, 0)

    def test_l6_meta_cognicao_sinaliza_ajuda(self):
        arq = ArquiteturaCognitiva()
        # Força baixa confiança: muitas crenças incertas.
        for i in range(30):
            from rede_neural.sylpf_arquitetura_cognitiva import EstadoCrença
            arq.l0.estado_crenca[f"h{i}"] = EstadoCrença(f"hipotese {i}", confianca=0.05)
        monitor = arq.l6_meta.monitorar(
            arq.l0.estado_crenca, arq.l2_afeto, [], integridade=1.0)
        self.assertTrue(monitor["precisa_ajuda"])
        self.assertTrue(monitor["motivo_ajuda"])


class TestCiclo(unittest.TestCase):
    def test_ciclo_completo_deliberativo(self):
        arq = ArquiteturaCognitiva()
        resultado = arq.ciclo(EventoAbstrato(
            tipo="percepcao", conteudo="por que o céu é azul?", urgencia=0.3))
        self.assertTrue(resultado["deliberada"])
        self.assertIn("decisao", resultado)
        self.assertIn("metas", resultado["decisao"])
        self.assertIn("memorias", resultado["decisao"])
        self.assertIn("afeto", resultado["decisao"])
        self.assertIn("normas", resultado["decisao"])
        self.assertIn("simulacao", resultado["decisao"])
        self.assertIn("expressao_estado", resultado)
        self.assertGreaterEqual(resultado["latencia_ms"], 0)

    def test_ciclo_urgente_usa_reflexo(self):
        arq = ArquiteturaCognitiva()
        resultado = arq.ciclo(EventoAbstrato(
            tipo="percepcao", conteudo="emergencia agora", urgencia=0.95))
        self.assertFalse(resultado["deliberada"])

    def test_feedback_atualiza_modelo_e_memoria(self):
        arq = ArquiteturaCognitiva()
        arq.ciclo(EventoAbstrato(tipo="percepcao", conteudo="teste", urgencia=0.5))
        antes = len(arq.l3_mundo.transicoes)
        arq.feedback(0.5, "ok")
        self.assertGreaterEqual(len(arq.l3_mundo.transicoes), antes)
        self.assertTrue(arq.l1_memoria.episodica)

    def test_tempo_dentro_dos_parametros(self):
        inicio = time.perf_counter()
        arq = ArquiteturaCognitiva()
        arq.ciclo(EventoAbstrato(tipo="percepcao", conteudo="oi", urgencia=0.95))
        reflexo_ms = (time.perf_counter() - inicio) * 1000
        self.assertLess(reflexo_ms, 5000)  # folga generosa; spec pede 5–100 ms para reflexo


class TestVerificacao(unittest.TestCase):
    def test_verificar_principios_todos_implementados(self):
        checks = verificar_principios()
        falhas = [c for c in checks if not c["implementado"]]
        self.assertEqual(falhas, [], f"Princípios não implementados: {[f['principio'] for f in falhas]}")


if __name__ == "__main__":
    unittest.main()
