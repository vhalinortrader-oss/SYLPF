import json
import threading
import unittest
from http import HTTPStatus
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from sylpf_server import criar_servidor


class MotorFalso:
    modelo_local = "teste"
    contador = 0

    def __init__(self):
        self.mensagens = []
        self.ultima_interacao = None

    def sentir(self):
        return {"valencia": 0.0}

    def interagir(self, mensagem, recompensa=None, usar_contexto=True, on_token=None):
        if mensagem == "falha":
            raise RuntimeError("Modelo não configurado.")
        self.ultima_interacao = (recompensa, usar_contexto)
        self.mensagens.append(mensagem)
        self.contador += 1
        if on_token is not None:
            for trecho in ("Olá", "!", " ", "mundo"):
                on_token(trecho)
        return "Olá! mundo"

    def ensinar(self, entrada, resposta):
        if not entrada.strip() or not resposta.strip():
            raise ValueError("Entrada e resposta não podem estar vazias.")
        self.contador += 1

    def encerrar_conversa(self):
        return None


class SylpfServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.motor = MotorFalso()
        cls.servidor = criar_servidor("127.0.0.1", 0, cls.motor)
        cls.thread = threading.Thread(target=cls.servidor.serve_forever)
        cls.thread.start()
        cls.base_url = "http://127.0.0.1:{}".format(cls.servidor.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.servidor.shutdown()
        cls.servidor.server_close()
        cls.thread.join()

    def requisitar(self, metodo, caminho, dados=None, content_type="application/json"):
        corpo = None if dados is None else json.dumps(dados).encode("utf-8")
        requisicao = Request(
            self.base_url + caminho,
            data=corpo,
            headers={"Content-Type": content_type} if corpo is not None else {},
            method=metodo,
        )
        try:
            with urlopen(requisicao, timeout=3) as resposta:
                return resposta.status, json.loads(resposta.read())
        except HTTPError as erro:
            try:
                return erro.code, json.loads(erro.read())
            finally:
                erro.close()

    def test_health_and_state(self):
        status, corpo = self.requisitar("GET", "/health")
        self.assertEqual(status, HTTPStatus.OK)
        self.assertEqual(corpo["status"], "ok")

        status, corpo = self.requisitar("GET", "/api/state")
        self.assertEqual(status, HTTPStatus.OK)
        self.assertEqual(corpo["modelo"], "teste")

    def test_chat_forwards_message_options(self):
        status, corpo = self.requisitar(
            "POST",
            "/api/chat",
            {
                "message": "Oi",
                "recompensa": 0.5,
                "usar_contexto": False,
            },
        )
        self.assertEqual(status, HTTPStatus.OK)
        self.assertEqual(corpo["resposta"], "Olá! mundo")
        self.assertEqual(self.motor.ultima_interacao, (0.5, False))

    def test_chat_stream_envia_eventos_sse(self):
        requisicao = Request(
            self.base_url + "/api/chat",
            data=json.dumps({"message": "Oi", "stream": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(requisicao, timeout=5) as resposta:
            self.assertEqual(resposta.status, HTTPStatus.OK)
            self.assertIn("text/event-stream", resposta.headers["Content-Type"])
            bruto = resposta.read().decode("utf-8")

        self.assertIn("data: [DONE]", bruto)
        self.assertIn('"token"', bruto)
        final = [
            json.loads(linha[5:].strip())
            for linha in bruto.splitlines()
            if linha.startswith("data: ") and linha[5:].strip() != "[DONE]"
        ]
        tokens = "".join(e["token"] for e in final if "token" in e)
        self.assertEqual(tokens, "Olá! mundo")
        resultado = next(e for e in final if "resposta" in e)
        self.assertEqual(resultado["resposta"], "Olá! mundo")
        self.assertIn("estado", resultado)

    def test_chat_stream_valida_flag_booleana(self):
        status, _ = self.requisitar(
            "POST", "/api/chat", {"message": "oi", "stream": "sim"}
        )
        self.assertEqual(status, HTTPStatus.BAD_REQUEST)

    def test_chat_validates_input_and_returns_model_failure(self):
        status, _ = self.requisitar("POST", "/api/chat", {"message": "   "})
        self.assertEqual(status, HTTPStatus.BAD_REQUEST)

        status, corpo = self.requisitar("POST", "/api/chat", {"message": "falha"})
        self.assertEqual(status, HTTPStatus.SERVICE_UNAVAILABLE)
        self.assertEqual(corpo["error"], "Modelo não configurado.")

    def test_teaching_and_ending_session(self):
        status, corpo = self.requisitar(
            "POST",
            "/api/teach",
            {"entrada": "Oi", "resposta": "Olá"},
        )
        self.assertEqual(status, HTTPStatus.OK)
        self.assertTrue(corpo["ensinado"])

        status, corpo = self.requisitar("POST", "/api/session/end", {})
        self.assertEqual(status, HTTPStatus.OK)
        self.assertTrue(corpo["encerrada"])

    def test_rejects_non_json_content_type(self):
        status, _ = self.requisitar(
            "POST",
            "/api/chat",
            {"message": "oi"},
            content_type="text/plain",
        )
        self.assertEqual(status, HTTPStatus.BAD_REQUEST)

    def test_rejects_unknown_route_and_non_local_host(self):
        status, _ = self.requisitar("POST", "/not-a-route", {})
        self.assertEqual(status, HTTPStatus.NOT_FOUND)
        with self.assertRaises(ValueError):
            criar_servidor("0.0.0.0", 0, self.motor)


if __name__ == "__main__":
    unittest.main()
