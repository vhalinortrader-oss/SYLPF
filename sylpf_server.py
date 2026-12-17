"""API HTTP local para o programa SYLPF.

Inicie com ``python sylpf_server.py``. A API escuta somente em 127.0.0.1:8000.
Endpoints: GET /health, GET /api/state, GET /api/memory, GET /api/senses, POST /api/chat,
POST /api/teach, POST /api/research, POST /api/import/social e
POST /api/session/end. GET /api/security e /api/defcom relatam proteções;
POST /api/defcom/scan-local verifica somente portas da própria máquina.
"""

from __future__ import annotations

import importlib.util
import base64
import hmac
import json
import logging
import math
import os
import sys
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import RLock
from typing import Any, Dict, Optional

from sylpf_web import PAGINA
from sylpf_paths import diretorio_dados

LOGGER = logging.getLogger("SylpfServer")
BASE_DIR = Path(__file__).resolve().parent
ENGINE_FILE = BASE_DIR / "sylpf.ai.py"
MAX_REQUEST_BYTES = 1_048_576


def carregar_motor():
    spec = importlib.util.spec_from_file_location("sylpf_ai", ENGINE_FILE)
    if spec is None or spec.loader is None:
        raise RuntimeError("Não foi possível carregar o motor da Sylpf.")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules["sylpf_ai"] = modulo
    spec.loader.exec_module(modulo)
    return modulo.InteligenciaSylpf(
        diretorio=str(diretorio_dados()),
        diretorio_recursos=str(BASE_DIR),
    )


class SylpfAPIHandler(BaseHTTPRequestHandler):
    motor: Any = None
    motor_lock = RLock()

    def _autorizado(self) -> bool:
        """Protect local UI/API when local login credentials are configured."""
        usuario = os.environ.get("SYLPF_USERNAME", "")
        senha = os.environ.get("SYLPF_PASSWORD", "")
        if not usuario and not senha:
            return True
        if not usuario or not senha:
            return False
        cabecalho = self.headers.get("Authorization", "")
        esquema, _, credencial = cabecalho.partition(" ")
        if esquema.lower() != "basic" or not credencial:
            return False
        try:
            decodificado = base64.b64decode(credencial, validate=True).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            return False
        usuario_recebido, separador, senha_recebida = decodificado.partition(":")
        return (
            bool(separador)
            and hmac.compare_digest(usuario_recebido, usuario)
            and hmac.compare_digest(senha_recebida, senha)
        )

    def _exigir_autenticacao(self) -> bool:
        if self._autorizado():
            return True
        self.send_response(HTTPStatus.UNAUTHORIZED)
        self.send_header("WWW-Authenticate", 'Basic realm="SYLPF", charset="UTF-8"')
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()
        return False

    def do_GET(self) -> None:
        if self.path != "/health" and not self._exigir_autenticacao():
            return
        if self.path == "/":
            corpo = PAGINA.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(corpo)
            return

        if self.path in ("/avatar", "/avatar/animacao"):
            if self.path == "/avatar/animacao":
                avatar = BASE_DIR / "avatar" / "animacoes" / "sylpf_avatar_3d.gif"
                tipo = "image/gif"
            else:
                avatar = BASE_DIR / "avatar" / "avatar_render.png"
                tipo = "image/png"
                if not avatar.is_file():
                    avatar = BASE_DIR / "avatar" / "sylpf_avatar.jpeg"
                    tipo = "image/jpeg"
            try:
                corpo = avatar.read_bytes()
            except OSError:
                self._responder(HTTPStatus.NOT_FOUND, {"error": "Avatar indisponível."})
                return
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "public, max-age=3600")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(corpo)
            return

        if self.path == "/health":
            self._responder(
                HTTPStatus.OK,
                {"status": "ok", "service": "SYLPF"},
            )
            return

        if self.path == "/api/state":
            with self.motor_lock:
                estado = self.motor.sentir()
                resposta = {
                    "motor_principal": "sylpf.ai.py",
                    "modelo": self.motor.modelo_local,
                    "modelo_auxiliar": getattr(
                        self.motor, "modelo_auxiliar", self.motor.modelo_local
                    ),
                    "estado": estado,
                    "contador": self.motor.contador,
                }
            self._responder(HTTPStatus.OK, resposta)
            return

        if self.path == "/api/history":
            with self.motor_lock:
                mensagens = []
                for episodio in self.motor.memoria[-30:]:
                    hora = time.strftime("%H:%M", time.localtime(episodio.ts))
                    mensagens.append(
                        {"papel": "user", "texto": episodio.entrada, "hora": hora}
                    )
                    mensagens.append(
                        {"papel": "assistant", "texto": episodio.resposta, "hora": hora}
                    )
            self._responder(HTTPStatus.OK, {"mensagens": mensagens})
            return

        if self.path == "/api/memory":
            with self.motor_lock:
                resposta = {
                    "local": str(self.motor.memoria_dir),
                    "diretorio_dados": str(self.motor.dir),
                    "conversas": len(self.motor.memoria),
                    "itens_aprendidos": len(self.motor.aprendizado),
                    "blocos_de_conhecimento": len(
                        self.motor.conhecimento.get("blocos", [])
                    ),
                }
            self._responder(HTTPStatus.OK, resposta)
            return

        if self.path == "/api/senses":
            with self.motor_lock:
                sentidos = getattr(self.motor, "sentidos", None)
                resposta = sentidos.get_status() if sentidos is not None else {
                    "disponivel": False,
                    "captura_automatica": False,
                }
            self._responder(HTTPStatus.OK, resposta)
            return

        if self.path == "/api/security":
            from sylpf_seguranca import status_seguranca

            self._responder(HTTPStatus.OK, status_seguranca(self.motor.memoria_dir))
            return

        if self.path == "/api/defcom":
            from sylpf_defcom import verificar_defesas

            self._responder(HTTPStatus.OK, verificar_defesas())
            return

        self._responder(HTTPStatus.NOT_FOUND, {"error": "Rota não encontrada."})

    def do_POST(self) -> None:
        if not self._exigir_autenticacao():
            return
        rotas = {
            "/api/chat", "/api/teach", "/api/research",
            "/api/feedback",
            "/api/senses/audio/start", "/api/senses/audio/stop",
            "/api/senses/audio/utterance", "/api/senses/vision/capture",
            "/api/senses/vision/sequence", "/api/senses/speech/speak",
            "/api/import/social", "/api/session/end",
            "/api/defcom/scan-local", "/api/import/dialogos",
            "/api/import/knowledge",
        }
        if self.path not in rotas:
            self._responder(HTTPStatus.NOT_FOUND, {"error": "Rota não encontrada."})
            return

        origem = self.headers.get("Origin")
        if origem and origem != f"http://127.0.0.1:{self.server.server_port}":
            self._responder(
                HTTPStatus.FORBIDDEN,
                {"error": "Origem não permitida para a API local."},
            )
            return

        try:
            dados = self._ler_json()
        except ValueError as erro:
            self._responder(HTTPStatus.BAD_REQUEST, {"error": str(erro)})
            return

        if self.path == "/api/chat":
            self._chat(dados)
        elif self.path == "/api/feedback":
            self._feedback(dados)
        elif self.path.startswith("/api/senses/"):
            self._sentidos(self.path, dados)
        elif self.path == "/api/teach":
            self._ensinar(dados)
        elif self.path == "/api/session/end":
            self._encerrar_sessao(dados)
        elif self.path == "/api/research":
            self._pesquisar(dados)
        elif self.path == "/api/import/social":
            self._importar_rede(dados)
        elif self.path == "/api/import/dialogos":
            self._importar_dialogos(dados)
        elif self.path == "/api/import/knowledge":
            self._importar_conhecimento(dados)
        elif self.path == "/api/defcom/scan-local":
            from sylpf_defcom import verificar_portas_locais

            self._responder(HTTPStatus.OK, verificar_portas_locais())
        else:
            self._responder(HTTPStatus.NOT_FOUND, {"error": "Rota não encontrada."})

    def _sentidos(self, rota: str, dados: Dict[str, Any]) -> None:
        dispositivo = dados.get("dispositivo", 0)
        if rota not in {"/api/senses/audio/utterance", "/api/senses/speech/speak"} and (
            isinstance(dispositivo, bool)
            or not isinstance(dispositivo, int)
            or dispositivo < 0
        ):
            self._responder(
                HTTPStatus.BAD_REQUEST,
                {"error": "O dispositivo precisa ser um índice inteiro não negativo."},
            )
            return
        duracao = dados.get("duracao_segundos", 5.0)
        fps = dados.get("fps", 5)
        if rota == "/api/senses/vision/sequence" and (
            not isinstance(duracao, (int, float))
            or isinstance(duracao, bool)
            or not math.isfinite(duracao)
            or not 0.1 <= duracao <= 30
            or isinstance(fps, bool)
            or not isinstance(fps, int)
            or not 1 <= fps <= 10
        ):
            self._responder(
                HTTPStatus.BAD_REQUEST,
                {"error": "Informe duração entre 0,1 e 30 segundos e fps entre 1 e 10."},
            )
            return
        texto = dados.get("texto")
        if rota == "/api/senses/speech/speak" and (
            not isinstance(texto, str) or not texto.strip() or len(texto) > 1000
        ):
            self._responder(
                HTTPStatus.BAD_REQUEST,
                {"error": "O texto de fala precisa ter de 1 a 1000 caracteres."},
            )
            return
        try:
            with self.motor_lock:
                sentidos = getattr(self.motor, "sentidos", None)
                if sentidos is None:
                    raise RuntimeError("A camada de sentidos não está disponível.")
            if rota == "/api/senses/audio/start":
                resultado = sentidos.iniciar_ouvidos(dispositivo)
            elif rota == "/api/senses/audio/stop":
                resultado = sentidos.parar_ouvidos()
            elif rota == "/api/senses/audio/utterance":
                resultado = sentidos.gravar_fala()
            elif rota == "/api/senses/vision/capture":
                resultado = sentidos.abrir_olhos(dispositivo)
            elif rota == "/api/senses/vision/sequence":
                resultado = sentidos.capturar_sequencia(duracao, fps, dispositivo)
            else:
                resultado = sentidos.falar(texto)
        except ValueError as erro:
            self._responder(HTTPStatus.BAD_REQUEST, {"error": str(erro)})
            return
        except Exception as erro:
            LOGGER.info("Captura sensorial indisponível: %s", erro)
            self._responder(
                HTTPStatus.SERVICE_UNAVAILABLE,
                {"error": "Não foi possível acessar o dispositivo. Confira as permissões e as bibliotecas de mídia."},
            )
            return
        self._responder(HTTPStatus.OK, resultado)

    def _feedback(self, dados: Dict[str, Any]) -> None:
        recompensa = dados.get("recompensa")
        intencao = dados.get("intencao", "geral")
        if (
            not isinstance(recompensa, (int, float))
            or isinstance(recompensa, bool)
            or not math.isfinite(recompensa)
            or recompensa not in (-1, 1)
            or not isinstance(intencao, str)
        ):
            self._responder(
                HTTPStatus.BAD_REQUEST,
                {"error": "Envie recompensa -1 ou 1 e uma intenção textual opcional."},
            )
            return
        try:
            with self.motor_lock:
                evolucao = getattr(self.motor, "evolucao_aprendizado", None)
                if evolucao is None:
                    raise RuntimeError("O módulo evolutivo não está disponível.")
                evolucao.registrar_feedback(float(recompensa), intencao[:80])
                estado = evolucao.get_status()
        except Exception:
            LOGGER.exception("Não foi possível registrar o feedback.")
            self._responder(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "Não foi possível salvar a avaliação."},
            )
            return
        self._responder(HTTPStatus.OK, {"registrado": True, "evolucao": estado})

    def _chat(self, dados: Dict[str, Any]) -> None:
        mensagem = dados.get("message")
        if not isinstance(mensagem, str) or not mensagem.strip():
            self._responder(
                HTTPStatus.BAD_REQUEST,
                {"error": "O campo 'message' deve ser um texto não vazio."},
            )
            return

        usar_contexto = dados.get("usar_contexto", True)
        if not isinstance(usar_contexto, bool):
            self._responder(
                HTTPStatus.BAD_REQUEST,
                {"error": "O campo 'usar_contexto' deve ser booleano."},
            )
            return

        recompensa = dados.get("recompensa")
        if recompensa is not None and (
            not isinstance(recompensa, (int, float))
            or isinstance(recompensa, bool)
            or not math.isfinite(recompensa)
        ):
            self._responder(
                HTTPStatus.BAD_REQUEST,
                {"error": "O campo 'recompensa' deve ser um número finito."},
            )
            return

        streaming = dados.get("stream", False)
        if not isinstance(streaming, bool):
            self._responder(
                HTTPStatus.BAD_REQUEST,
                {"error": "O campo 'stream' deve ser booleano."},
            )
            return
        if streaming:
            self._chat_stream(mensagem, recompensa, usar_contexto)
            return

        try:
            with self.motor_lock:
                resposta = self.motor.interagir(
                    mensagem,
                    recompensa=recompensa,
                    usar_contexto=usar_contexto,
                )
                estado = self.motor.sentir()
                contador = self.motor.contador
        except RuntimeError as erro:
            self._responder(
                HTTPStatus.SERVICE_UNAVAILABLE,
                {"error": str(erro)},
            )
            return
        except ValueError as erro:
            self._responder(HTTPStatus.BAD_REQUEST, {"error": str(erro)})
            return
        except Exception:
            LOGGER.exception("Falha ao processar mensagem.")
            self._responder(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "Falha interna ao processar a mensagem."},
            )
            return

        self._responder(
            HTTPStatus.OK,
            {"resposta": resposta, "estado": estado, "contador": contador},
        )

    def _evento_sse(self, dados: Dict[str, Any]) -> None:
        corpo = f"data: {json.dumps(dados, ensure_ascii=False)}\n\n".encode("utf-8")
        self.wfile.write(corpo)
        self.wfile.flush()

    def _chat_stream(
        self,
        mensagem: str,
        recompensa: Any,
        usar_contexto: bool,
    ) -> None:
        """Responde /api/chat em Server-Sent Events quando 'stream' é true."""
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        def emitir_token(trecho: str) -> None:
            if trecho:
                self._evento_sse({"token": trecho})

        try:
            with self.motor_lock:
                resposta = self.motor.interagir(
                    mensagem,
                    recompensa=recompensa,
                    usar_contexto=usar_contexto,
                    on_token=emitir_token,
                )
                estado = self.motor.sentir()
                contador = self.motor.contador
        except RuntimeError as erro:
            self._evento_sse({"error": str(erro)})
            self.close_connection = True
            return
        except ValueError as erro:
            self._evento_sse({"error": str(erro)})
            self.close_connection = True
            return
        except Exception:
            LOGGER.exception("Falha ao processar mensagem em streaming.")
            self._evento_sse({"error": "Falha interna ao processar a mensagem."})
            self.close_connection = True
            return

        self._evento_sse(
            {"resposta": resposta, "estado": estado, "contador": contador}
        )
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()
        self.close_connection = True

    def _ensinar(self, dados: Dict[str, Any]) -> None:
        exemplos = dados.get("exemplos")
        if exemplos is not None:
            if not isinstance(exemplos, list) or not 1 <= len(exemplos) <= 100:
                self._responder(HTTPStatus.BAD_REQUEST, {"error": "Informe de 1 a 100 exemplos."})
                return
            if any(
                not isinstance(item, dict)
                or not isinstance(item.get("entrada"), str)
                or not item["entrada"].strip()
                or not isinstance(item.get("resposta"), str)
                or not item["resposta"].strip()
                or (item.get("intencao") is not None and not isinstance(item.get("intencao"), str))
                for item in exemplos
            ):
                self._responder(
                    HTTPStatus.BAD_REQUEST,
                    {"error": "Cada exemplo precisa de entrada, resposta e intenção opcional em texto."},
                )
                return
            try:
                with self.motor_lock:
                    adicionados = self.motor.ensinar_varios(exemplos)
                    contador = self.motor.contador
            except ValueError as erro:
                self._responder(HTTPStatus.BAD_REQUEST, {"error": str(erro)})
                return
            except Exception:
                LOGGER.exception("Falha ao salvar lote de exemplos ensinados.")
                self._responder(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"error": "Falha interna ao salvar o lote de exemplos."},
                )
                return
            self._responder(
                HTTPStatus.OK,
                {"exemplos_enviados": len(exemplos), "adicionados": adicionados, "contador": contador},
            )
            return

        entrada = dados.get("entrada")
        resposta = dados.get("resposta")
        intencao = dados.get("intencao")
        if not isinstance(entrada, str) or not isinstance(resposta, str):
            self._responder(
                HTTPStatus.BAD_REQUEST,
                {"error": "Os campos 'entrada' e 'resposta' devem ser textos."},
            )
            return

        try:
            with self.motor_lock:
                if intencao is None:
                    self.motor.ensinar(entrada, resposta)
                else:
                    self.motor.ensinar(entrada, resposta, intencao=intencao)
                contador = self.motor.contador
        except ValueError as erro:
            self._responder(HTTPStatus.BAD_REQUEST, {"error": str(erro)})
            return
        except Exception:
            LOGGER.exception("Falha ao salvar exemplo ensinado.")
            self._responder(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "Falha interna ao salvar o exemplo."},
            )
            return

        self._responder(
            HTTPStatus.OK,
            {"ensinado": True, "contador": contador, "intencao_treinada": intencao},
        )

    def _importar_dialogos(self, dados: Dict[str, Any]) -> None:
        blocos = dados.get("blocos")
        if not isinstance(blocos, list) or not blocos or len(blocos) > 40:
            self._responder(HTTPStatus.BAD_REQUEST, {"error": "Informe de 1 a 40 blocos de diálogo."})
            return
        if any(
            not isinstance(item, dict)
            or not isinstance(item.get("titulo"), str)
            or not isinstance(item.get("texto"), str)
            or not item["titulo"].strip()
            or not item["texto"].strip()
            or len(item["texto"]) > 12000
            for item in blocos
        ):
            self._responder(HTTPStatus.BAD_REQUEST, {"error": "Cada bloco precisa de título e texto com até 12.000 caracteres."})
            return
        try:
            with self.motor_lock:
                for item in blocos:
                    self.motor.aprender_conteudo_local(
                        item["texto"], "catálogo de diálogos Sylpf", item["titulo"]
                    )
                quantidade = len(self.motor.conhecimento.get("blocos", []))
        except Exception:
            LOGGER.exception("Falha ao importar o catálogo de diálogos.")
            self._responder(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Falha interna ao importar os diálogos."})
            return
        self._responder(HTTPStatus.OK, {"blocos_importados": len(blocos), "blocos_de_conhecimento": quantidade})

    def _importar_conhecimento(self, dados: Dict[str, Any]) -> None:
        blocos = dados.get("blocos")
        if not isinstance(blocos, list) or not 1 <= len(blocos) <= 40:
            self._responder(HTTPStatus.BAD_REQUEST, {"error": "Informe de 1 a 40 blocos de conhecimento."})
            return
        if any(
            not isinstance(item, dict)
            or not isinstance(item.get("titulo"), str)
            or not isinstance(item.get("texto"), str)
            or not item["titulo"].strip()
            or not item["texto"].strip()
            or len(item["texto"]) > 12000
            for item in blocos
        ):
            self._responder(HTTPStatus.BAD_REQUEST, {"error": "Cada bloco precisa de título e texto com até 12.000 caracteres."})
            return
        try:
            with self.motor_lock:
                resultado = self.motor.aprender_conteudos_locais(
                    blocos, "domínios básicos de conhecimento Sylpf"
                )
        except Exception:
            LOGGER.exception("Falha ao importar domínios básicos de conhecimento.")
            self._responder(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "Falha interna ao importar conhecimentos."})
            return
        self._responder(HTTPStatus.OK, {
            "blocos_enviados": len(blocos),
            "blocos_importados": resultado["importados"],
            "blocos_repetidos": len(blocos) - resultado["importados"],
            "blocos_de_conhecimento": resultado["total"],
        })

    def _encerrar_sessao(self, dados: Dict[str, Any]) -> None:
        del dados
        try:
            with self.motor_lock:
                self.motor.encerrar_conversa()
        except Exception:
            LOGGER.exception("Falha ao encerrar a sessão.")
            self._responder(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "Falha ao encerrar a sessão."},
            )
            return
        self._responder(HTTPStatus.OK, {"encerrada": True})

    def _pesquisar(self, dados: Dict[str, Any]) -> None:
        consulta = dados.get("consulta")
        if not isinstance(consulta, str) or not consulta.strip():
            self._responder(HTTPStatus.BAD_REQUEST, {"error": "Informe 'consulta'."})
            return
        try:
            from sylpf_pesquisa_web import pesquisar

            resultados = pesquisar(consulta)
            if not resultados:
                self._responder(HTTPStatus.OK, {
                    "consulta": consulta.strip(),
                    "resultados": [],
                    "aprendidos": 0,
                    "resposta_amigavel": (
                        "Não encontrei resultados para esta busca desta vez. "
                        "Se quiser, tente termos mais específicos ou escolha outro recorte do tema."
                    ),
                })
                return
            resposta_amigavel = [
                f"Claro! Pesquisei ‘{consulta.strip()}’ e encontrei algumas fontes para começarmos.",
                "Os resultados abaixo são um ponto de partida; mantive os links para você conferir o contexto original:",
            ]
            for indice, item in enumerate(resultados[:5], start=1):
                titulo = str(item.get("titulo", "Fonte consultada")).strip()
                resumo = str(item.get("resumo", "")).strip()
                trecho = resumo[:700] if resumo else "Abra a fonte para consultar os detalhes e o contexto completo."
                resposta_amigavel.append(f"{indice}. {titulo}\n{trecho}\nFonte: {item['url']}")
            resposta_amigavel.append(
                "Espero que isso ajude a orientar sua pesquisa. Vale conferir a data e as evidências em cada página."
            )
            resposta_amigavel = "\n\n".join(resposta_amigavel)
            texto = "\n\n".join(
                f"{item['titulo']}\n{item.get('resumo', '')}\nFonte: {item['url']}"
                for item in resultados
            )
            with self.motor_lock:
                quantidade = self.motor.aprender_conteudo_local(
                    texto, "pesquisa web", consulta.strip()
                )
            self._responder(
                HTTPStatus.OK,
                {"consulta": consulta.strip(), "resultados": resultados,
                 "resposta_amigavel": resposta_amigavel,
                 "blocos_de_conhecimento": quantidade},
            )
        except ValueError as erro:
            self._responder(HTTPStatus.BAD_REQUEST, {"error": str(erro)})
        except RuntimeError as erro:
            self._responder(HTTPStatus.BAD_GATEWAY, {"error": str(erro)})
        except Exception:
            LOGGER.exception("Falha ao pesquisar na web.")
            self._responder(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": "Falha ao guardar os resultados da pesquisa."},
            )

    def _importar_rede(self, dados: Dict[str, Any]) -> None:
        plataforma = dados.get("plataforma")
        conteudo = dados.get("conteudo")
        if not isinstance(plataforma, str) or not plataforma.strip():
            self._responder(
                HTTPStatus.BAD_REQUEST, {"error": "Informe o nome da plataforma."}
            )
            return

        if isinstance(conteudo, str):
            itens = [{"texto": conteudo}]
        elif isinstance(conteudo, list):
            itens = conteudo
        elif isinstance(conteudo, dict):
            itens = next(
                (conteudo.get(chave) for chave in ("posts", "items", "data")
                 if isinstance(conteudo.get(chave), list)),
                [conteudo],
            )
        else:
            self._responder(
                HTTPStatus.BAD_REQUEST,
                {"error": "'conteudo' deve ser texto ou JSON exportado."},
            )
            return

        guardados = 0
        try:
            with self.motor_lock:
                for item in itens[:100]:
                    if isinstance(item, str):
                        texto, titulo = item, ""
                    elif isinstance(item, dict):
                        texto = next(
                            (item.get(chave) for chave in
                             ("texto", "text", "content", "message", "caption")
                             if isinstance(item.get(chave), str)),
                            "",
                        )
                        titulo = next(
                            (item.get(chave) for chave in ("titulo", "title")
                             if isinstance(item.get(chave), str)),
                            "",
                        )
                    else:
                        continue
                    if texto.strip():
                        self.motor.aprender_conteudo_local(
                            texto, f"exportação {plataforma.strip()}", titulo
                        )
                        guardados += 1
            self._responder(
                HTTPStatus.OK,
                {"importados": guardados, "limite_por_importacao": 100,
                 "memoria_local": str(self.motor.memoria_dir)},
            )
        except (ValueError, OSError) as erro:
            self._responder(HTTPStatus.BAD_REQUEST, {"error": str(erro)})

    def _ler_json(self) -> Dict[str, Any]:
        content_type = self.headers.get("Content-Type", "")
        if content_type.split(";", 1)[0].strip().lower() != "application/json":
            raise ValueError("Envie o corpo com Content-Type: application/json.")

        tamanho = self.headers.get("Content-Length")
        try:
            tamanho_bytes = int(tamanho) if tamanho is not None else -1
        except ValueError as erro:
            raise ValueError("Content-Length inválido.") from erro
        if tamanho_bytes < 0:
            raise ValueError("Content-Length é obrigatório.")
        if tamanho_bytes > MAX_REQUEST_BYTES:
            raise ValueError("O corpo da requisição excede o limite de 1 MiB.")

        try:
            dados = json.loads(self.rfile.read(tamanho_bytes))
        except (UnicodeDecodeError, json.JSONDecodeError) as erro:
            raise ValueError("O corpo deve conter JSON válido em UTF-8.") from erro
        if not isinstance(dados, dict):
            raise ValueError("O corpo JSON deve ser um objeto.")
        return dados

    def _responder(self, status: HTTPStatus, dados: Dict[str, Any]) -> None:
        corpo = json.dumps(dados, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, format: str, *args: Any) -> None:
        LOGGER.info("%s - %s", self.address_string(), format % args)


def criar_servidor(
    host: str = "127.0.0.1",
    porta: int = 8000,
    motor: Optional[Any] = None,
) -> ThreadingHTTPServer:
    if host != "127.0.0.1":
        raise ValueError("Por segurança, o servidor aceita apenas conexões locais.")
    SylpfAPIHandler.motor = motor if motor is not None else carregar_motor()
    return ThreadingHTTPServer((host, porta), SylpfAPIHandler)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        porta = int(os.environ.get("SYLPF_PORT", "8000"))
        servidor = criar_servidor(porta=porta)
    except (OSError, ValueError, RuntimeError) as erro:
        LOGGER.error("Não foi possível iniciar o servidor: %s", erro)
        raise SystemExit(1) from erro

    LOGGER.info("API SYLPF disponível em http://127.0.0.1:%s", porta)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        LOGGER.info("Encerrando servidor SYLPF.")
    finally:
        servidor.server_close()


if __name__ == "__main__":
    main()
