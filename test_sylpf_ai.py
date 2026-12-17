import importlib.util
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


MODULE_PATH = Path(__file__).with_name("sylpf.ai.py")
SPEC = importlib.util.spec_from_file_location("sylpf_ai", MODULE_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError("Não foi possível carregar sylpf.ai.py para os testes.")
SYLPF_AI = importlib.util.module_from_spec(SPEC)
sys.modules["sylpf_ai"] = SYLPF_AI
SPEC.loader.exec_module(SYLPF_AI)


class OpenAIGenerationTests(unittest.TestCase):
    def test_requires_api_key_without_exposing_or_storing_it(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "OPENAI_API_KEY"):
                SYLPF_AI._gerar_modelo_openai([])

    def test_sends_messages_and_returns_trimmed_response(self):
        mensagens = [{"role": "user", "content": "Oi"}]
        conclusao = SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content="  Olá!  "),
                )
            ]
        )
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}):
            with patch("openai.OpenAI") as cliente:
                cliente.return_value.chat.completions.create.return_value = conclusao
                resposta = SYLPF_AI._gerar_modelo_openai(
                    mensagens,
                    modelo="gpt-4o-mini",
                    max_tokens=128,
                    temperatura=0.4,
                )

        self.assertEqual(resposta, "Olá!")
        cliente.assert_called_once_with(api_key="test-key", timeout=180)
        cliente.return_value.chat.completions.create.assert_called_once_with(
            model="gpt-4o-mini",
            messages=mensagens,
            max_tokens=128,
            temperature=0.4,
        )

    def test_rejects_empty_completion(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"}):
            with patch("openai.OpenAI") as cliente:
                cliente.return_value.chat.completions.create.return_value = (
                    SimpleNamespace(choices=[])
                )
                with self.assertRaisesRegex(RuntimeError, "resposta vazia"):
                    SYLPF_AI._gerar_modelo_openai([])


if __name__ == "__main__":
    unittest.main()
