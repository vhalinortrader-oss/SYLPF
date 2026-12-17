"""Pesquisa web sob demanda para a Sylpf.

Envia apenas a consulta do usuário ao provedor (DuckDuckGo HTML) e devolve
título, link e resumo. Não envia histórico da conversa, cookies nem
identificadores de sessão.

Uso rápido:
    >>> from pesquisa import pesquisar
    >>> pesquisar("clima em São Paulo", limite=3)

Uso avançado:
    >>> from pesquisa import PesquisadorWeb
    >>> p = PesquisadorWeb(regiao="br-pt", busca_segura=True, max_resultados=8)
    >>> for r in p.pesquisar("notícias de tecnologia", limite=5):
    ...     print(r.titulo, r.url)
"""

from __future__ import annotations

import logging
import time
from dataclasses import asdict, dataclass
from html import unescape
from html.parser import HTMLParser
from typing import Iterable
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse
from urllib.request import Request, urlopen

__all__ = [
    "ErroPesquisa",
    "PesquisadorWeb",
    "ResultadoBusca",
    "pesquisar",
]

logger = logging.getLogger(__name__)

_DDG_HTML = "https://html.duckduckgo.com/html/"
_DDG_HOSTS = {"duckduckgo.com", "www.duckduckgo.com", "html.duckduckgo.com"}
_UA_PADRAO = "SYLPF-local-assistant/1.1 (+pesquisa sob demanda; sem histórico)"
_TAMANHO_MAXIMO_HTML = 1_500_000


class ErroPesquisa(RuntimeError):
    """Erro controlado ao executar uma pesquisa web."""


@dataclass
class ResultadoBusca:
    """Um resultado individual de pesquisa."""

    titulo: str
    url: str
    resumo: str = ""
    url_exibida: str = ""
    posicao: int = 0

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def _limpar_texto(partes: Iterable[str]) -> str:
    return " ".join(" ".join(partes).split())


def _normalizar_url(url: str) -> str:
    """Normaliza a URL para chave de deduplicação (host lower, sem barra final)."""
    try:
        p = urlparse(url)
    except ValueError:
        return url
    if not p.scheme or not p.netloc:
        return url
    caminho = p.path.rstrip("/") or "/"
    return urlunparse((p.scheme, p.netloc.lower(), caminho, p.params, p.query, ""))


def _resolver_destino(href: str) -> str:
    """Extrai o destino real, desfazendo redirecionamento uddg do DuckDuckGo."""
    if not href:
        return ""
    href = unescape(href.strip())
    if href.startswith("//"):
        href = "https:" + href
    try:
        p = urlparse(href)
    except ValueError:
        return href

    host = (p.hostname or "").lower()
    if (host in _DDG_HOSTS or (not host and p.path.startswith("/l/"))) and p.path.startswith("/l/"):
        destino = parse_qs(p.query).get("uddg", [""])[0]
        if destino:
            return destino
    return href


def _eh_url_anuncio(url: str) -> bool:
    """Descarta redirecionadores de anúncio do DuckDuckGo (y.js)."""
    try:
        p = urlparse(url)
    except ValueError:
        return False
    host = (p.hostname or "").lower()
    return host.endswith("duckduckgo.com") and p.path.startswith("/y.js")


class _ParserResultados(HTMLParser):
    """Extrai título, URL exibida e resumo da página HTML do DuckDuckGo."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.itens: list[ResultadoBusca] = []
        self._modo: str | None = None
        self._tag_modo: str | None = None
        self._buffer: list[str] = []
        self._href = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self._modo is not None:
            # Ignora tags aninhadas (ex.: <b> dentro do título/resumo).
            return

        attr = dict(attrs)
        classes = (attr.get("class") or "").split()

        if tag == "a" and "result__a" in classes:
            self._modo = "titulo"
            self._tag_modo = "a"
            self._href = attr.get("href") or ""
            self._buffer = []
        elif tag == "a" and "result__url" in classes:
            self._modo = "url_exibida"
            self._tag_modo = "a"
            self._buffer = []
        elif "result__snippet" in classes and tag in {"a", "div"}:
            self._modo = "resumo"
            self._tag_modo = tag
            self._buffer = []

    def handle_data(self, data: str) -> None:
        if self._modo:
            self._buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        if self._modo is None or tag != self._tag_modo:
            return

        texto = _limpar_texto(self._buffer)

        if self._modo == "titulo" and texto:
            url = _resolver_destino(self._href)
            if url and not _eh_url_anuncio(url):
                self.itens.append(
                    ResultadoBusca(titulo=texto, url=url, posicao=len(self.itens) + 1)
                )
        elif self._modo == "url_exibida" and self.itens and not self.itens[-1].url_exibida:
            self.itens[-1].url_exibida = texto
        elif self._modo == "resumo" and self.itens and not self.itens[-1].resumo:
            self.itens[-1].resumo = texto

        self._modo = None
        self._tag_modo = None
        self._buffer = []


class PesquisadorWeb:
    """Cliente reutilizável de pesquisa no DuckDuckGo HTML."""

    def __init__(
        self,
        *,
        timeout: float = 12.0,
        max_resultados: int = 10,
        tentativas: int = 2,
        backoff: float = 0.8,
        user_agent: str = _UA_PADRAO,
        regiao: str | None = None,
        busca_segura: bool = True,
        aceitar_idioma: str = "pt-BR,pt;q=0.9,en;q=0.5",
    ) -> None:
        if timeout <= 0:
            raise ValueError("timeout deve ser positivo.")
        if max_resultados < 1:
            raise ValueError("max_resultados deve ser ≥ 1.")
        if tentativas < 0:
            raise ValueError("tentativas deve ser ≥ 0.")

        self.timeout = float(timeout)
        self.max_resultados = int(max_resultados)
        self.tentativas = int(tentativas)
        self.backoff = max(0.0, float(backoff))
        self.user_agent = (user_agent or _UA_PADRAO).strip()
        self.regiao = regiao
        self.busca_segura = bool(busca_segura)
        self.aceitar_idioma = aceitar_idioma

    # --------------------------------------------------------------- internos
    def _montar_url(self, consulta: str) -> str:
        params: dict[str, str] = {"q": consulta, "kp": "1" if self.busca_segura else "-1"}
        if self.regiao:
            params["kl"] = self.regiao
        return _DDG_HTML + "?" + urlencode(params)

    def _headers(self) -> dict[str, str]:
        return {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": self.aceitar_idioma,
            "Cache-Control": "no-store",
        }

    def _baixar(self, url: str) -> str:
        ultimo_erro: Exception | None = None
        for n in range(self.tentativas + 1):
            try:
                req = Request(url, headers=self._headers())
                with urlopen(req, timeout=self.timeout) as resp:
                    tipo = resp.headers.get("Content-Type", "")
                    if "html" not in tipo.lower():
                        raise ErroPesquisa(
                            "O provedor devolveu um formato inesperado "
                            f"({tipo or 'sem Content-Type'})."
                        )
                    return resp.read(_TAMANHO_MAXIMO_HTML).decode(
                        "utf-8", errors="replace"
                    )
            except HTTPError as e:
                ultimo_erro = e
                if 500 <= e.code < 600 and n < self.tentativas:
                    time.sleep(self.backoff * (2 ** n))
                    continue
                raise ErroPesquisa(f"A pesquisa web retornou HTTP {e.code}.") from e
            except (URLError, TimeoutError, OSError) as e:
                ultimo_erro = e
                if n < self.tentativas:
                    time.sleep(self.backoff * (2 ** n))
                    continue
                raise ErroPesquisa(
                    "A pesquisa web não está disponível nesta conexão."
                ) from e
        raise ErroPesquisa("Falha inesperada na pesquisa web.") from ultimo_erro

    def _validar_consulta(self, consulta: str) -> str:
        if not isinstance(consulta, str) or not consulta.strip():
            raise ValueError("Informe o que deseja pesquisar.")
        consulta = " ".join(consulta.split())[:300]
        if not consulta:
            raise ValueError("Informe o que deseja pesquisar.")
        return consulta

    def _limitar(self, limite: int | None) -> int:
        if limite is None:
            return self.max_resultados
        if not isinstance(limite, int):
            raise ValueError("limite deve ser inteiro.")
        return max(1, min(limite, self.max_resultados))

    # ------------------------------------------------------------- interface
    def pesquisar(
        self, consulta: str, limite: int | None = None
    ) -> list[ResultadoBusca]:
        """Executa a pesquisa e devolve resultados tipados."""
        consulta = self._validar_consulta(consulta)
        html = self._baixar(self._montar_url(consulta))

        parser = _ParserResultados()
        try:
            parser.feed(html)
            parser.close()
        except Exception as exc:  # HTML malformado não deve derrubar o app
            logger.warning("Falha ao interpretar HTML da busca: %s", exc)

        limite = self._limitar(limite)
        vistos: set[str] = set()
        saida: list[ResultadoBusca] = []
        for item in parser.itens:
            chave = _normalizar_url(item.url)
            if chave in vistos:
                continue
            vistos.add(chave)
            saida.append(item)
            if len(saida) >= limite:
                break

        logger.debug("Pesquisa '%s' retornou %d resultados.", consulta, len(saida))
        return saida


_PADRAO = PesquisadorWeb()


def pesquisar(consulta: str, limite: int = 5) -> list[dict[str, str]]:
    """Função de conveniência com a assinatura antiga.

    Retorna lista de dicionários ``{"titulo", "url", "resumo"}``.
    Envia apenas ``consulta`` ao provedor — nenhum histórico é transmitido.
    """
    return [
        {"titulo": r.titulo, "url": r.url, "resumo": r.resumo}
        for r in _PADRAO.pesquisar(consulta, limite=limite)
    ]


if __name__ == "__main__":  # pragma: no cover - utilitário de linha de comando
    import json
    import sys

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    consulta = " ".join(sys.argv[1:]).strip() or "Sylpf assistente"
    try:
        print(json.dumps(pesquisar(consulta), ensure_ascii=False, indent=2))
    except (ErroPesquisa, ValueError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        sys.exit(1)