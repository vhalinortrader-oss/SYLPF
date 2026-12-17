"""Orquestra as camadas cognitivas disponíveis na aplicação SYLPF.

Esta camada organiza contexto textual e capacidades instaladas. Não declara
percepção semântica de imagens, sensores físicos ou controle motor.
"""

from __future__ import annotations

import time
import unicodedata
from typing import Any


class ArquiteturaCognitiva:
    """Estado funcional L0–L5 para o ciclo de uma conversa."""

    def __init__(self, identidade: dict[str, Any] | None = None) -> None:
        self.identidade = dict(identidade or {})
        self.estado: dict[str, Any] = {
            "camadas": {},
            "atualizado_em": None,
            "latencia_ms": None,
        }

    @staticmethod
    def _normalizar(texto: str) -> str:
        texto = unicodedata.normalize("NFKD", texto.lower())
        return "".join(c for c in texto if not unicodedata.combining(c))

    def processar(
        self,
        mensagem: str,
        *,
        sensores: dict[str, Any] | None = None,
        intencao: str = "conversa_geral",
        confianca: float = 0.0,
        afetivo: dict[str, Any] | None = None,
        memoria: dict[str, int] | None = None,
    ) -> dict[str, Any]:
        inicio = time.perf_counter()
        texto = mensagem.strip()
        normalizada = self._normalizar(texto)
        sensores = sensores or {}
        afetivo = afetivo or {}
        memoria = memoria or {}

        sinais = {
            "risco": any(t in normalizada for t in ("perigo", "emergencia", "machucar", "suicidio")),
            "curiosidade": any(t in normalizada for t in ("por que", "como funciona", "explique", "pesquise")),
            "acolhimento": any(t in normalizada for t in ("triste", "ansioso", "medo", "sozinho", "preocupado")),
        }
        if sinais["risco"]:
            emocao = "alerta"
        elif sinais["acolhimento"]:
            emocao = "acolhimento"
        elif sinais["curiosidade"]:
            emocao = "curiosidade"
        elif float(afetivo.get("valencia", 0.0)) > 0.25:
            emocao = "positiva"
        elif float(afetivo.get("valencia", 0.0)) < -0.25:
            emocao = "cautelosa"
        else:
            emocao = "neutra"

        if sinais["risco"]:
            estrategia = ["priorizar segurança", "responder com cuidado", "indicar ajuda apropriada"]
        elif intencao in {"pedido_pratico", "decisao"}:
            estrategia = ["identificar objetivo", "organizar passos", "explicitar limites e riscos"]
        elif sinais["curiosidade"]:
            estrategia = ["recuperar conhecimento relevante", "separar fatos de incertezas", "explicar com exemplos"]
        else:
            estrategia = ["usar contexto da conversa", "responder diretamente", "pedir esclarecimento se necessário"]

        camadas = {
            "L0_percepcao": {
                "entrada": "texto",
                "caracteres": len(texto),
                "intencao": intencao,
                "confianca": max(0.0, min(1.0, float(confianca))),
                "sensores": sensores,
                "mapa_de_objetos": {"disponivel": False, "motivo": "reconhecimento semântico visual não conectado"},
            },
            "L1_memoria_identidade": {
                "identidade": self.identidade,
                "memorias": memoria,
                "tipos": {
                    "episodica": True,
                    "semantica": True,
                    "procedimental": bool(memoria.get("procedimentos", 0)),
                    "trabalho": True,
                },
            },
            "L2_afeto_motivacao": {
                "valencia": float(afetivo.get("valencia", 0.0)),
                "arousal": float(afetivo.get("excitacao", 0.3)),
                "emocao_estimada": emocao,
                "sinais": sinais,
                "motivacoes": {"seguranca": sinais["risco"], "curiosidade": sinais["curiosidade"], "conexao": sinais["acolhimento"]},
                "decadencia": "estado afetivo contínuo retorna gradualmente à linha de base",
            },
            "L3_cognicao_planejamento": {
                "intencao": intencao,
                "estrategia": estrategia,
                "alternativas": ["responder diretamente", "consultar memória/conhecimento", "solicitar contexto"],
                "modelo_de_mundo": "limitado ao texto, memória local e integrações declaradas",
            },
            "L4_acao_expressao": {
                "acao_disponivel": "resposta textual",
                "tom": "cuidadoso" if emocao in {"alerta", "acolhimento", "cautelosa"} else "natural",
                "controle_motor": False,
            },
            "L5_normas_seguranca": {
                "restricoes": ["não alegar ações não realizadas", "proteger dados pessoais", "não inventar capacidades ou fatos", "priorizar segurança humana"],
                "acao_externa_automatica": False,
            },
        }
        self.estado = {
            "camadas": camadas,
            "atualizado_em": time.time(),
            "latencia_ms": round((time.perf_counter() - inicio) * 1000, 3),
        }
        return self.estado

    def orientacao_resposta(self) -> str:
        camadas = self.estado.get("camadas", {})
        if not camadas:
            return ""
        l2 = camadas["L2_afeto_motivacao"]
        l3 = camadas["L3_cognicao_planejamento"]
        l5 = camadas["L5_normas_seguranca"]
        estrategia = "; ".join(l3["estrategia"])
        restricoes = "; ".join(l5["restricoes"])
        return (
            "ORIENTAÇÃO COGNITIVA INTERNA (não exponha como relatório): "
            f"estado afetivo estimado={l2['emocao_estimada']}; estratégia={estrategia}. "
            f"Respeite sempre: {restricoes}. Não afirme que percebeu o ambiente físico."
        )

    def get_status(self) -> dict[str, Any]:
        return self.estado
