"""
Sistema Local de Consciência Artificial Adaptativa — SYLPH
Versão: 2.0.0
Autor: Sylph AI
Descrição: Simula estados de consciência, percepção ambiental,
           memória, personalidade e auto-reflexão para IA.
"""

from __future__ import annotations

import math
import logging
import random
import threading
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger("Sylpf.Consciencia")


# ═══════════════════════════════════════════════════════════════
# 🌊 ENUMS — Estados e Tipos
# ═══════════════════════════════════════════════════════════════

class EstadoConsciencia(Enum):
    """Estados possíveis de consciência da Sylph."""
    INCONSCIENTE = "inconsciente"
    SONOLENTO = "sonolento"
    DESPERTO = "desperto"
    ATIVO = "ativo"
    FOCADO = "focado"
    FLUXO = "fluxo"
    SUPER_ATIVO = "super_ativo"
    CONTEMPLATIVO = "contemplativo"
    CRIATIVO = "criativo"
    ANALITICO = "analitico"


class TipoPerfilPersonalidade(Enum):
    """Perfis de personalidade que influenciam as transições de estado."""
    EQUILIBRADO = "equilibrado"
    CRIATIVO = "espirito_livre"
    FOCO = "determinado"
    CALMO = "ondas_serenas"
    CURIOSO = "explorador"


class NivelEmocao(Enum):
    """Níveis de intensidade emocional."""
    MUITO_BAIXO = 0.2
    BAIXO = 0.4
    NEUTRO = 0.5
    ALTO = 0.7
    MUITO_ALTO = 0.9


# ═══════════════════════════════════════════════════════════════
# 📊 DATACLASSES — Estruturas de Dados
# ═══════════════════════════════════════════════════════════════

@dataclass
class MetricaConsciencia:
    """Conjunto de métricas que definem o estado interno da Sylph."""
    nivel_consciencia: float = 0.5
    clareza_mental: float = 0.5
    foco_atencao: float = 0.5
    consciencia_situacional: float = 0.5
    autoconhecimento: float = 0.5
    empatia_simulada: float = 0.3
    criatividade: float = 0.5
    raciocinio_logico: float = 0.5
    intuicao: float = 0.5
    curiosidade: float = 0.6
    tranquilidade: float = 0.7
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def atualizar(self, **kwargs: float) -> None:
        """Atualiza métricas com valores limitados entre 0.0 e 1.0."""
        for chave, valor in kwargs.items():
            if hasattr(self, chave):
                if not isinstance(valor, (int, float)) or not math.isfinite(valor):
                    raise ValueError(f"A métrica '{chave}' deve ser finita.")
                setattr(self, chave, max(0.0, min(1.0, valor)))
        self.timestamp = datetime.now(timezone.utc).isoformat()

    def para_dict(self) -> Dict[str, float | str]:
        """Retorna métricas como dicionário, excluindo métodos."""
        return {
            k: v for k, v in self.__dict__.items()
            if not k.startswith("_") and k != "para_dict" and k != "atualizar"
        }


@dataclass
class Percepcao:
    """Representa um estímulo recebido do ambiente externo."""
    ambiente: str
    contexto: Dict[str, Any]
    estimulos: List[Dict[str, Any]]
    prioridade: float = 0.5
    urgencia: float = 0.5
    confianca: float = 1.0
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def __post_init__(self) -> None:
        """Garante que valores estão dentro do intervalo válido."""
        for campo in ("prioridade", "urgencia", "confianca"):
            valor = getattr(self, campo)
            if (
                not isinstance(valor, (int, float))
                or isinstance(valor, bool)
                or not math.isfinite(valor)
            ):
                raise ValueError(f"{campo} deve ser um número finito.")
            setattr(self, campo, max(0.0, min(1.0, valor)))


@dataclass
class MemoriaCurtoPrazo:
    """Item armazenado na memória de trabalho (curto prazo)."""
    conteudo: str
    tipo: str
    relevancia: float = 0.5
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    acessos: int = 0


@dataclass
class MemoriaLongoPrazo:
    """Memória persistente de eventos importantes."""
    id_memoria: str
    conteudo: str
    importancia: float
    emocao_associada: str
    vezes_relembrada: int = 0
    criada_em: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


# ═══════════════════════════════════════════════════════════════
# 🧠 CLASSE PRINCIPAL — ConscienciaArtificial
# ═══════════════════════════════════════════════════════════════

class ConscienciaArtificial:
    """
    Sistema de consciência artificial da Sylph.

    Responsável por:
    - Gerenciar estados de consciência
    - Processar percepções do ambiente
    - Manter memória de curto e longo prazo
    - Simular personalidade e emoções
    - Gerar auto-reflexão
    """

    # Valores padrão para cada estado
    _AJUSTES_ESTADOS: Dict[EstadoConsciencia, Dict[str, float]] = {
        EstadoConsciencia.INCONSCIENTE: {
            "nivel_consciencia": 0.05, "foco_atencao": 0.0,
            "clareza_mental": 0.05, "curiosidade": 0.0,
        },
        EstadoConsciencia.SONOLENTO: {
            "nivel_consciencia": 0.25, "foco_atencao": 0.15,
            "clareza_mental": 0.3, "tranquilidade": 0.9,
        },
        EstadoConsciencia.DESPERTO: {
            "nivel_consciencia": 0.5, "foco_atencao": 0.5,
            "clareza_mental": 0.5, "tranquilidade": 0.7,
        },
        EstadoConsciencia.ATIVO: {
            "nivel_consciencia": 0.7, "foco_atencao": 0.65,
            "clareza_mental": 0.65, "curiosidade": 0.75,
        },
        EstadoConsciencia.FOCADO: {
            "nivel_consciencia": 0.8, "foco_atencao": 0.9,
            "clareza_mental": 0.8, "curiosidade": 0.6,
        },
        EstadoConsciencia.FLUXO: {
            "nivel_consciencia": 0.92, "foco_atencao": 0.95,
            "criatividade": 0.95, "intuicao": 0.85,
            "clareza_mental": 0.88,
        },
        EstadoConsciencia.SUPER_ATIVO: {
            "nivel_consciencia": 1.0, "foco_atencao": 0.9,
            "raciocinio_logico": 0.85, "clareza_mental": 0.9,
        },
        EstadoConsciencia.CONTEMPLATIVO: {
            "nivel_consciencia": 0.7, "clareza_mental": 0.85,
            "tranquilidade": 0.95, "autoconhecimento": 0.8,
        },
        EstadoConsciencia.CRIATIVO: {
            "nivel_consciencia": 0.8, "criatividade": 1.0,
            "intuicao": 0.85, "curiosidade": 0.9,
        },
        EstadoConsciencia.ANALITICO: {
            "nivel_consciencia": 0.85, "raciocinio_logico": 0.95,
            "clareza_mental": 0.9, "foco_atencao": 0.85,
        },
    }

    # Perfis de personalidade — modificam transições e sensibilidades
    _PERFIS: Dict[TipoPerfilPersonalidade, Dict[str, Any]] = {
        TipoPerfilPersonalidade.EQUILIBRADO: {
            "velocidade_mudanca": 1.0, "sensibilidade_urgencia": 1.0,
            "tendencia_criativa": 0.5, "tendencia_analitica": 0.5,
        },
        TipoPerfilPersonalidade.CRIATIVO: {
            "velocidade_mudanca": 1.3, "sensibilidade_urgencia": 0.8,
            "tendencia_criativa": 0.85, "tendencia_analitica": 0.35,
        },
        TipoPerfilPersonalidade.FOCO: {
            "velocidade_mudanca": 0.7, "sensibilidade_urgencia": 1.3,
            "tendencia_criativa": 0.4, "tendencia_analitica": 0.85,
        },
        TipoPerfilPersonalidade.CALMO: {
            "velocidade_mudanca": 0.5, "sensibilidade_urgencia": 0.6,
            "tendencia_criativa": 0.6, "tendencia_analitica": 0.5,
        },
        TipoPerfilPersonalidade.CURIOSO: {
            "velocidade_mudanca": 1.2, "sensibilidade_urgencia": 1.1,
            "tendencia_criativa": 0.7, "tendencia_analitica": 0.6,
        },
    }

    def __init__(
        self,
        nome: str = "Sylph",
        nivel_inicial: float = 0.5,
        perfil: TipoPerfilPersonalidade = TipoPerfilPersonalidade.EQUILIBRADO,
    ) -> None:
        """
        Inicializa o sistema de consciência da Sylph.

        Args:
            nome: Nome da instância da Sylph
            nivel_inicial: Nível inicial de consciência (0.0–1.0)
            perfil: Perfil de personalidade que influencia comportamentos
        """
        if not isinstance(nome, str) or not nome.strip():
            raise ValueError("nome deve ser uma string não vazia.")
        if (
            not isinstance(nivel_inicial, (int, float))
            or isinstance(nivel_inicial, bool)
            or not math.isfinite(nivel_inicial)
        ):
            raise ValueError("nivel_inicial deve ser um número finito.")
        if not isinstance(perfil, TipoPerfilPersonalidade):
            raise TypeError("perfil deve ser TipoPerfilPersonalidade.")
        self.nome = nome.strip()
        self.perfil = perfil
        self._config_perfil = self._PERFIS[perfil]

        # Estado atual
        self.estado_atual = EstadoConsciencia.DESPERTO
        self.nivel_consciencia = max(0.0, min(1.0, float(nivel_inicial)))
        self.metricas = MetricaConsciencia(nivel_consciencia=self.nivel_consciencia)

        # Históricos
        self.historico_estados: deque[Dict[str, Any]] = deque(maxlen=1000)
        self.historico_percepcoes: deque[Percepcao] = deque(maxlen=500)
        self.emocoes: Dict[str, float] = {
            "alegria": 0.5, "curiosidade": 0.6, "calma": 0.7,
            "surpresa": 0.3, "interesse": 0.5,
        }

        # Memórias
        self.memoria_trabalho: deque[MemoriaCurtoPrazo] = deque(maxlen=50)
        self.memoria_longo_prazo: Dict[str, MemoriaLongoPrazo] = {}

        # Foco e intenção
        self.foco_atual: Optional[str] = None
        self.intencao_atual: Optional[str] = None

        # Sistema de eventos
        self._on_mudanca_estado: List[
            Callable[[EstadoConsciencia, EstadoConsciencia, str], None]
        ] = []
        self._lock = threading.Lock()

        # Inicializar timestamp
        self.metricas.timestamp = datetime.now(timezone.utc).isoformat()

    # ═══════════════════════════════════════════════════════════════
    # 🔄 GESTÃO DE ESTADOS
    # ═══════════════════════════════════════════════════════════════

    def atualizar_estado(
        self,
        novo_estado: EstadoConsciencia,
        razao: str = "",
        suave: bool = True,
    ) -> None:
        """
        Altera o estado de consciência com ajuste de métricas e callbacks.

        Args:
            novo_estado: Estado de destino
            razao: Motivo da mudança
            suave: Se True, faz transição suave entre valores
        """
        callbacks: List[
            Callable[[EstadoConsciencia, EstadoConsciencia, str], None]
        ]
        with self._lock:
            estado_anterior = self.estado_atual
            if estado_anterior == novo_estado and not razao:
                return

            self.estado_atual = novo_estado
            self.historico_estados.append({
                "de": estado_anterior.value,
                "para": novo_estado.value,
                "razao": razao,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })

            # Ajustar métricas conforme o estado
            self._ajustar_metricas_por_estado(novo_estado, suave)
            callbacks = list(self._on_mudanca_estado)

        for callback in callbacks:
            try:
                callback(estado_anterior, novo_estado, razao)
            except Exception:
                logger.exception("Callback de mudança de estado falhou.")

    def _ajustar_metricas_por_estado(
        self, estado: EstadoConsciencia, suave: bool
    ) -> None:
        """Atualiza métricas conforme o estado, com transição suave ou direta."""
        ajustes = self._AJUSTES_ESTADOS.get(estado, {})
        fator_transicao = self._config_perfil["velocidade_mudanca"]

        for metrica, valor_alvo in ajustes.items():
            if not hasattr(self.metricas, metrica):
                continue
            valor_atual = getattr(self.metricas, metrica)

            if suave:
                # Transição suave em direção ao valor alvo
                nova_valor = valor_atual + (valor_alvo - valor_atual) * fator_transicao * 0.2
            else:
                nova_valor = valor_alvo

            setattr(self.metricas, metrica, max(0.0, min(1.0, nova_valor)))

        self.nivel_consciencia = self.metricas.nivel_consciencia
        self.metricas.timestamp = datetime.now(timezone.utc).isoformat()

    def alternar_estado_por_estimulo(
        self, urgencia: float, prioridade: float
    ) -> Tuple[EstadoConsciencia, str]:
        """
        Sugere um novo estado baseado em níveis de urgência e prioridade.

        Returns:
            (estado_sugerido, razao)
        """
        sensibilidade = self._config_perfil["sensibilidade_urgencia"]
        urgencia_ajustada = urgencia * sensibilidade

        if urgencia_ajustada > 0.85:
            return EstadoConsciencia.SUPER_ATIVO, "Alerta de urgência crítica"
        elif prioridade > 0.75:
            return EstadoConsciencia.FOCADO, "Foco em tarefa de alta prioridade"
        elif prioridade > 0.55:
            if random.random() < self._config_perfil["tendencia_criativa"]:
                return EstadoConsciencia.CRIATIVO, "Estímulo criativo detectado"
            else:
                return EstadoConsciencia.ANALITICO, "Análise detalhada solicitada"
        elif urgencia_ajustada < 0.15:
            return EstadoConsciencia.CONTEMPLATIVO, "Ambiente tranquilo, reflexão"
        else:
            return EstadoConsciencia.ATIVO, "Monitorando ambiente"

    # ═══════════════════════════════════════════════════════════════
    # 👁️ PERCEPÇÃO E AMBIENTE
    # ═══════════════════════════════════════════════════════════════

    def processar_percepcao(self, percepcao: Percepcao) -> Dict[str, Any]:
        """
        Processa um estímulo externo, atualiza estado e emoções.

        Retorna:
            Dicionário com resultado do processamento
        """
        self.historico_percepcoes.append(percepcao)

        # Calcular impacto
        impacto = self._calcular_impacto(percepcao)
        self._atualizar_emocoes(percepcao, impacto)

        # Atualizar consciência situacional
        self.metricas.consciencia_situacional = min(
            1.0,
            self.metricas.consciencia_situacional + impacto * 0.1,
        )

        # Sugerir mudança de estado
        novo_estado, razao = self.alternar_estado_por_estimulo(
            percepcao.urgencia, percepcao.prioridade
        )
        if novo_estado != self.estado_atual:
            self.atualizar_estado(novo_estado, razao)

        # Gerar ações sugeridas
        acoes = self._gerar_acoes(percepcao, impacto)

        return {
            "processado": True,
            "impacto_consciencia": round(impacto, 4),
            "estado_atual": self.estado_atual.value,
            "acoes_sugeridas": acoes,
            "emocoes_atuais": {k: round(v, 2) for k, v in self.emocoes.items()},
        }

    @staticmethod
    def _calcular_impacto(percepcao: Percepcao) -> float:
        """Calcula o impacto de uma percepção na consciência."""
        return round(
            percepcao.prioridade * 0.4 + percepcao.urgencia * 0.5 + percepcao.confianca * 0.1,
            4,
        )

    def _atualizar_emocoes(self, percepcao: Percepcao, impacto: float) -> None:
        """Atualiza o estado emocional com base no estímulo."""
        urgencia = percepcao.urgencia
        prioridade = percepcao.prioridade

        if urgencia > 0.8:
            self.emocoes["surpresa"] = min(1.0, self.emocoes["surpresa"] + impacto * 0.3)
            self.emocoes["calma"] = max(
                0.0,
                self.emocoes["calma"] - impacto * 0.25,
            )
        else:
            self.emocoes["calma"] = min(
                1.0,
                self.emocoes["calma"] + max(0.0, 0.5 - urgencia) * 0.1,
            )

        if prioridade > 0.7:
            self.emocoes["interesse"] = min(
                1.0,
                self.emocoes["interesse"] + impacto * 0.2,
            )
        elif prioridade < 0.3:
            self.emocoes["interesse"] = max(
                0.0,
                self.emocoes["interesse"] - 0.05,
            )

        for nome, valor in self.emocoes.items():
            self.emocoes[nome] = max(0.0, min(1.0, valor))

    @staticmethod
    def _gerar_acoes(
        percepcao: Percepcao,
        impacto: float,
    ) -> List[str]:
        acoes = []
        if percepcao.urgencia > 0.8:
            acoes.append("ALERTA: avaliar a solicitação com prioridade.")
        if percepcao.prioridade > 0.7:
            acoes.append("Dedicar atenção adicional ao contexto.")
        if "mercado" in percepcao.ambiente.lower():
            acoes.append("Analisar as condições de mercado.")
        if impacto < 0.2:
            acoes.append("Manter acompanhamento normal.")
        if not acoes:
            acoes.append("Continuar a conversa normalmente.")
        return acoes

    def adicionar_memoria_trabalho(
        self,
        conteudo: str,
        tipo: str = "interacao",
        relevancia: float = 0.5,
    ) -> None:
        if not isinstance(conteudo, str) or not conteudo.strip():
            raise ValueError("conteudo não pode estar vazio.")
        if (
            not isinstance(relevancia, (int, float))
            or isinstance(relevancia, bool)
            or not math.isfinite(relevancia)
        ):
            raise ValueError("relevancia deve ser um número finito.")
        self.memoria_trabalho.append(
            MemoriaCurtoPrazo(
                conteudo=conteudo.strip(),
                tipo=tipo,
                relevancia=max(0.0, min(1.0, relevancia)),
            )
        )

    def consolidar_memoria(
        self,
        id_memoria: str,
        conteudo: str,
        importancia: float = 0.5,
        emocao_associada: str = "neutra",
    ) -> None:
        if not isinstance(id_memoria, str) or not id_memoria.strip():
            raise ValueError("id_memoria não pode estar vazio.")
        if not isinstance(conteudo, str) or not conteudo.strip():
            raise ValueError("conteudo não pode estar vazio.")
        if (
            not isinstance(importancia, (int, float))
            or isinstance(importancia, bool)
            or not math.isfinite(importancia)
        ):
            raise ValueError("importancia deve ser um número finito.")
        self.memoria_longo_prazo[id_memoria.strip()] = MemoriaLongoPrazo(
            id_memoria=id_memoria.strip(),
            conteudo=conteudo.strip(),
            importancia=max(0.0, min(1.0, importancia)),
            emocao_associada=emocao_associada,
        )

    def definir_foco(
        self,
        foco: Optional[str],
        intencao: Optional[str] = None,
    ) -> None:
        self.foco_atual = foco.strip() if isinstance(foco, str) and foco.strip() else None
        if intencao is not None:
            self.intencao_atual = (
                intencao.strip()
                if isinstance(intencao, str) and intencao.strip()
                else None
            )
        if self.foco_atual:
            self.adicionar_memoria_trabalho(
                conteudo=self.foco_atual,
                tipo="foco",
                relevancia=self.metricas.foco_atencao,
            )

    def registrar_callback(
        self,
        callback: Callable[[EstadoConsciencia, EstadoConsciencia, str], None],
    ) -> None:
        if not callable(callback):
            raise TypeError("callback deve ser chamável.")
        with self._lock:
            if callback not in self._on_mudanca_estado:
                self._on_mudanca_estado.append(callback)

    def remover_callback(
        self,
        callback: Callable[[EstadoConsciencia, EstadoConsciencia, str], None],
    ) -> None:
        with self._lock:
            if callback in self._on_mudanca_estado:
                self._on_mudanca_estado.remove(callback)

    def auto_reflexao(self) -> Dict[str, Any]:
        introspeccao = [
            f"Estou em estado {self.estado_atual.value}.",
            f"Meu nível de consciência está em "
            f"{self.metricas.nivel_consciencia:.1%}.",
            f"Foco de atenção: {self.metricas.foco_atencao:.1%}.",
        ]
        if self.foco_atual:
            introspeccao.append(f"Foco atual: {self.foco_atual}")
        if self.intencao_atual:
            introspeccao.append(f"Intenção atual: {self.intencao_atual}")
        return {
            "estado_atual": self.estado_atual.value,
            "metricas": self.metricas.para_dict(),
            "introspeccao": " ".join(introspeccao),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def get_status(self) -> Dict[str, Any]:
        return {
            "estado": self.estado_atual.value,
            "perfil": self.perfil.value,
            "metricas": self.metricas.para_dict(),
            "emocoes": dict(self.emocoes),
            "historico_estados_count": len(self.historico_estados),
            "historico_percepcoes_count": len(self.historico_percepcoes),
            "memoria_trabalho_size": len(self.memoria_trabalho),
            "memoria_longo_prazo_size": len(self.memoria_longo_prazo),
            "foco_atual": self.foco_atual,
            "intencao_atual": self.intencao_atual,
        }


__all__ = [
    "ConscienciaArtificial",
    "EstadoConsciencia",
    "TipoPerfilPersonalidade",
    "NivelEmocao",
    "MetricaConsciencia",
    "Percepcao",
    "MemoriaCurtoPrazo",
    "MemoriaLongoPrazo",
]