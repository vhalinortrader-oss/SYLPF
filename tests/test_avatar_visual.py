import unittest
import queue
import sys
from io import BytesIO
from tempfile import TemporaryDirectory
from dataclasses import dataclass
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError

from assistente.avatar_visual import (
    AvatarSylpf,
    EstadoAvatar,
    ExpressaoFacial,
    InterfaceAssistentePessoal,
    InterfaceVhalinor,
)
from assistente.orquestrador import InteligenciaSylpf
from assistente.interact import interagir
from assistente.ia_sylpf import (
    InteligenciaSylpf as MotorSylpfLocal,
)
import assistente
from assistente.aprendizado_avancado import (
    _REQUIRED_PACKAGES,
    verificar_configuracao,
)


class _Master:
    def __init__(self):
        self.callbacks = []

    def after(self, delay, callback):
        self.callbacks.append((delay, callback))


class _Meter:
    def __init__(self):
        self.value = None

    def __setitem__(self, key, value):
        if key == "value":
            self.value = value


class _Label:
    def __init__(self):
        self.text = None

    def config(self, text):
        self.text = text


class AvatarEstadoAfetivoTests(unittest.TestCase):
    def _avatar(self, estado):
        avatar = AvatarSylpf.__new__(AvatarSylpf)
        avatar.ia = type("IA", (), {"sentir": lambda self: estado})()
        avatar.compact = True
        avatar.estado_atual = EstadoAvatar.NORMAL
        avatar.master = _Master()
        avatar.set_expressao = lambda expressao: setattr(
            avatar, "expressao_atual", expressao
        )
        return avatar

    def test_normaliza_estado_afetivo_da_ia(self):
        avatar = self._avatar({
            "valencia": 1.4,
            "excitacao": 0.8,
            "afeicao": -0.2,
        })

        self.assertEqual(
            avatar._obter_estado_afetivo(),
            {"valencia": 1.0, "excitacao": 0.8, "afeicao": 0.0},
        )

    def test_estado_invalido_usa_valores_neutros(self):
        avatar = self._avatar({
            "valencia": float("nan"),
            "excitacao": "inválida",
            "afeicao": None,
        })

        self.assertEqual(
            avatar._obter_estado_afetivo(),
            {"valencia": 0.0, "excitacao": 0.3, "afeicao": 0.5},
        )

    def test_atualiza_expressao_no_avatar_compacto(self):
        avatar = self._avatar({
            "valencia": -0.7,
            "excitacao": 0.8,
            "afeicao": 0.4,
        })

        avatar.atualizar_status()

        self.assertEqual(avatar.expressao_atual, ExpressaoFacial.PREOCUPADA)
        self.assertEqual(avatar.master.callbacks[0][0], 1000)
        self.assertEqual(avatar.estado_atual, EstadoAvatar.NORMAL)

    def test_atualiza_indicadores_do_avatar_completo(self):
        avatar = self._avatar({
            "valencia": 0.6,
            "excitacao": 0.75,
            "afeicao": 0.9,
        })
        avatar.compact = False
        avatar.valencia_bar = _Meter()
        avatar.excitacao_bar = _Meter()
        avatar.afeicao_bar = _Meter()
        avatar.valencia_label = _Label()
        avatar.excitacao_label = _Label()
        avatar.afeicao_label = _Label()
        avatar.emocao_label = _Label()

        avatar.atualizar_status()

        self.assertEqual(avatar.valencia_bar.value, 80.0)
        self.assertEqual(avatar.excitacao_bar.value, 75.0)
        self.assertEqual(avatar.afeicao_bar.value, 90.0)
        self.assertEqual(avatar.emocao_label.text, "✨ Empolgado")


class OrquestradorEstadoAfetivoTests(unittest.TestCase):
    def test_estado_neutro_nao_inicializa_modelo_local(self):
        ia = InteligenciaSylpf.__new__(InteligenciaSylpf)
        ia._motor_local = None

        self.assertEqual(
            ia.sentir(),
            {"valencia": 0.0, "excitacao": 0.3, "afeicao": 0.5},
        )
        self.assertIsNone(ia._motor_local)

    def test_converte_estado_do_motor_local(self):
        ia = InteligenciaSylpf.__new__(InteligenciaSylpf)
        ia._motor_local = SimpleNamespace(
            estado=SimpleNamespace(humor=0.8, energia=0.7, vinculo=0.6)
        )

        estado = ia.sentir()
        self.assertAlmostEqual(estado["valencia"], 0.6)
        self.assertAlmostEqual(estado["excitacao"], 0.7)
        self.assertAlmostEqual(estado["afeicao"], 0.6)


class AprendizadoAvancadoTests(unittest.TestCase):
    def test_status_avancado_tem_formato_publico(self):
        status = verificar_configuracao()

        self.assertEqual(status["versao"], "2.0.1")
        self.assertIn("dependencias", status)
        self.assertIn("modulos_disponiveis", status)

    def test_dependencias_anexadas_sao_declaradas(self):
        self.assertEqual(
            set(_REQUIRED_PACKAGES),
            {"numpy", "scikit-learn", "pandas", "deap"},
        )

    def test_api_lazy_expoe_verificacao_avancada(self):
        from assistente import verificar_aprendizado_avancado

        self.assertIs(
            verificar_aprendizado_avancado,
            verificar_configuracao,
        )


class _EstadoAfetivo:
    def __init__(self):
        self.ultima_interacao = 0.0
        self.afeicao = 0.5
        self.recompensa = None

    def decair(self, _dt):
        pass

    def reforcar(self, recompensa):
        self.recompensa = recompensa


@dataclass
class _Episodio:
    entrada: str
    resposta: str
    recompensa: float
    ts: float


class InteracaoAssistenteTests(unittest.TestCase):
    def _ia_falsa(self):
        return SimpleNamespace(
            estado=_EstadoAfetivo(),
            memoria=[],
            vocab=object(),
            contador=0,
            passo_treino=5,
            max_memoria=10,
            _gerar=lambda _prompt: "Resposta local.",
            salvar=lambda: None,
        )

    def test_interact_registra_mensagem_com_sentimento_e_memoria(self):
        ia = self._ia_falsa()
        ia.memoria.append(
            _Episodio(
                "Odeio essa resposta.",
                "Resposta local.",
                3.0,
                0.0,
            )
        )
        modulo_ia = ModuleType("assistente.ia_sylpf")
        modulo_ia.Episodio = _Episodio
        modulo_ia.SEP = "\x00"
        modulo_ia._FRASES_CARINHO = ["Estou aqui para ajudar."]

        with patch.dict(sys.modules, {"assistente.ia_sylpf": modulo_ia}):
            resposta = interagir(
                ia,
                "Odeio essa resposta.",
                usar_contexto=False,
                salvar_automatico=False,
            )

        self.assertEqual(resposta, "Resposta local.")
        self.assertLess(ia.estado.recompensa, 0)
        self.assertEqual(ia.memoria[0].entrada, "Odeio essa resposta.")
        self.assertTrue(hasattr(ia.memoria[0], "ts"))

    def test_interact_sem_treino_usa_modelo_pre_treinado(self):
        ia = self._ia_falsa()
        modulo_ia = ModuleType("assistente.ia_sylpf")
        modulo_ia.Episodio = _Episodio
        modulo_ia.SEP = "\x00"
        modulo_ia._FRASES_CARINHO = ["Estou aqui para ajudar."]

        with patch.dict(sys.modules, {"assistente.ia_sylpf": modulo_ia}):
            resposta = interagir(
                ia,
                "Como você pode me ajudar?",
                usar_contexto=False,
                salvar_automatico=False,
            )

        self.assertEqual(resposta, "Resposta local.")

    def test_motor_local_ensina_e_persiste_resposta(self):
        with TemporaryDirectory() as diretorio:
            motor = MotorSylpfLocal(diretorio=diretorio)
            motor.ensinar("Qual é a capital do Brasil?", "Brasília.")

            self.assertEqual(
                motor.interagir("Qual é a capital do Brasil?"),
                "Brasília.",
            )

            recarregado = MotorSylpfLocal(diretorio=diretorio)
            self.assertEqual(
                recarregado.interagir("Qual é a capital do Brasil?"),
                "Brasília.",
            )

    def test_primeira_resposta_chama_modelo_local_e_inclui_exemplos(self):
        with TemporaryDirectory() as diretorio:
            motor = MotorSylpfLocal(diretorio=diretorio)
            motor.ensinar("Qual é meu nome?", "Alex.")
            motor_mod = sys.modules[MotorSylpfLocal.__module__]

            with patch.object(
                motor_mod,
                "_gerar_modelo_qwen",
                return_value="Você se chama Alex.",
            ) as gerar:
                resposta = motor.interagir(
                    "Conte-me algo sobre mim.",
                    usar_contexto=False,
                )

        self.assertIn("Alex", resposta)
        mensagens = gerar.call_args.args[0]
        self.assertIn("Qual é meu nome?", mensagens[0]["content"])
        self.assertEqual(mensagens[1]["role"], "user")

    def test_sem_configuracao_qwen_orienta_como_configurar(self):
        motor_mod = sys.modules[MotorSylpfLocal.__module__]
        with patch.object(
            motor_mod,
            "_resolver_configuracao_qwen",
            return_value=("", "http://localhost:11434/v1", "qwen2.5:7b"),
        ):
            with self.assertRaisesRegex(RuntimeError, "QWEN_API_KEY"):
                motor_mod._gerar_modelo_qwen(
                    [{"role": "user", "content": "Oi"}],
                    modelo="qwen2.5:7b",
                )

    def test_avatar_assistente_processa_resposta_sem_tocar_na_interface(self):
        app = InterfaceAssistentePessoal.__new__(InterfaceAssistentePessoal)
        app.ia = SimpleNamespace(interagir=lambda _mensagem: "Olá!")
        app.respostas = queue.Queue()

        app.gerar_resposta("Oi")

        self.assertEqual(app.respostas.get_nowait(), ("resposta", "Olá!"))

    def test_avatar_expoe_falha_do_motor_local(self):
        def falhar(_mensagem):
            raise RuntimeError("modelo indisponível")

        app = InterfaceAssistentePessoal.__new__(InterfaceAssistentePessoal)
        app.ia = SimpleNamespace(interagir=falhar)
        app.respostas = queue.Queue()

        app.gerar_resposta("Oi")

        self.assertEqual(
            app.respostas.get_nowait(),
            ("erro", "modelo indisponível"),
        )

    def test_interface_antiga_aponta_para_assistente_pessoal(self):
        self.assertIs(InterfaceVhalinor, InterfaceAssistentePessoal)


if __name__ == "__main__":
    unittest.main()
