"""Aprendizado evolutivo seguro para a política de resposta da SYLPF.

Adapta a ideia de avaliação histórica, gerações, linhagem e memória evolutiva
para uma assistente conversacional. A política não altera pesos de modelos nem
executa código serializado; só usa feedback explícito do usuário.
"""

from __future__ import annotations

import time
from collections import deque
from pathlib import Path
from typing import Any

from sylpf_seguranca import ler_json as ler_json_seguro
from sylpf_seguranca import salvar_json as salvar_json_seguro


class EvolucaoAprendizadoSylpf:
    """Registra desempenho e adapta cautela após feedback explícito negativo."""

    ARQUIVO = "sylpf_evolucao_aprendizado.json"
    LIMITE_HISTORICO = 1000
    JANELA_ADAPTACAO = 5
    LIMITE_ADAPTACOES = 3

    def __init__(self, diretorio: str | Path) -> None:
        self.caminho = Path(diretorio) / self.ARQUIVO
        self.geracao = 0
        self.ancestral_id: str | None = None
        self.cautela = 0
        self.total_feedback = 0
        self.historico: deque[dict[str, Any]] = deque(maxlen=self.LIMITE_HISTORICO)
        self.eventos: deque[dict[str, Any]] = deque(maxlen=200)
        self._carregar()

    def _carregar(self) -> None:
        if not self.caminho.exists():
            return
        try:
            dados = ler_json_seguro(self.caminho)
            if not isinstance(dados, dict) or dados.get("versao") != 1:
                return
            self.geracao = max(0, int(dados.get("geracao", 0)))
            ancestral = dados.get("ancestral_id")
            self.ancestral_id = ancestral if isinstance(ancestral, str) else None
            self.cautela = max(0, min(self.LIMITE_ADAPTACOES, int(dados.get("cautela", 0))))
            self.total_feedback = max(0, int(dados.get("total_feedback", 0)))
            historico = dados.get("historico", [])
            eventos = dados.get("eventos", [])
            if isinstance(historico, list):
                self.historico.extend(item for item in historico if isinstance(item, dict))
            if isinstance(eventos, list):
                self.eventos.extend(item for item in eventos if isinstance(item, dict))
        except (OSError, ValueError, TypeError):
            # Um arquivo evolutivo inválido não impede a inicialização da IA.
            return

    def _salvar(self) -> None:
        salvar_json_seguro(self.caminho, {
            "versao": 1,
            "geracao": self.geracao,
            "ancestral_id": self.ancestral_id,
            "cautela": self.cautela,
            "total_feedback": self.total_feedback,
            "historico": list(self.historico),
            "eventos": list(self.eventos),
        })

    def registrar_feedback(self, recompensa: float, intencao: str = "geral") -> None:
        """Registra uma avaliação explícita; sentimento inferido não altera política."""
        if isinstance(recompensa, bool) or not isinstance(recompensa, (int, float)):
            raise ValueError("A recompensa precisa ser numérica.")
        if recompensa != recompensa or recompensa in (float("inf"), float("-inf")):
            raise ValueError("A recompensa precisa ser finita.")

        item = {
            "ts": time.time(),
            "recompensa": max(-1.0, min(1.0, float(recompensa))),
            "intencao": str(intencao)[:80],
            "geracao": self.geracao,
        }
        self.historico.append(item)
        self.total_feedback += 1
        if self.total_feedback % self.JANELA_ADAPTACAO == 0:
            self._avaliar_adaptacao()
        self._salvar()

    def _avaliar_adaptacao(self) -> None:
        recentes = list(self.historico)[-self.JANELA_ADAPTACAO:]
        if len(recentes) < self.JANELA_ADAPTACAO:
            return
        negativos = sum(item["recompensa"] < 0 for item in recentes)
        if negativos < 3 or self.cautela >= self.LIMITE_ADAPTACOES:
            return

        anterior = self.geracao
        ancestral = f"politica-{anterior}"
        self.cautela += 1
        self.geracao += 1
        self.ancestral_id = ancestral
        self.eventos.append({
            "tipo": "adaptacao_por_feedback",
            "geracao": self.geracao,
            "ancestral_id": ancestral,
            "motivo": "feedback explícito negativo em pelo menos 3 das últimas 5 avaliações",
            "ts": time.time(),
        })

    def orientacao_resposta(self) -> str:
        if self.cautela == 0:
            return ""
        return (
            "Ajuste evolutivo baseado em avaliações explícitas: verifique ambiguidades, "
            "separe fatos de suposições e indique incerteza quando existir. "
            "Nível de cautela: " + str(self.cautela) + "."
        )

    def get_status(self) -> dict[str, Any]:
        avaliacoes = list(self.historico)
        media = (
            sum(item["recompensa"] for item in avaliacoes) / len(avaliacoes)
            if avaliacoes else 0.0
        )
        por_intencao: dict[str, list[float]] = {}
        for item in avaliacoes:
            chave = str(item.get("intencao", "geral"))
            por_intencao.setdefault(chave, []).append(float(item.get("recompensa", 0.0)))
        return {
            "geracao": self.geracao,
            "ancestral_id": self.ancestral_id,
            "cautela": self.cautela,
            "avaliacoes_registradas": len(avaliacoes),
            "recompensa_media": round(media, 4),
            "desempenho_por_intencao": {
                chave: {
                    "avaliacoes": len(valores),
                    "recompensa_media": round(sum(valores) / len(valores), 4),
                }
                for chave, valores in por_intencao.items()
            },
            "adaptacoes": len(self.eventos),
        }
