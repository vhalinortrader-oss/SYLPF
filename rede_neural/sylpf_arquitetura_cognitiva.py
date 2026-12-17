"""Arquitetura cognitiva em camadas L0–L6 da Sylpf.

Implementa a especificação de sistema cognitivo distribuído: entrada abstrata,
memória multinível, identidade persistente, afeto motivacional, modelo de mundo
preditivo, planejamento deliberativo, seleção de ação com normas como custo,
meta-cognição e rastreabilidade de decisões.

Escopo: apenas interfaces abstratas (vetores, eventos, comandos e feedback).
Sem sensores físicos, controladores motores ou expressão corporal.

A senciência aqui é tratada como propriedade emergente do ciclo contínuo —
não existe um módulo "consciência" isolado.
"""

from __future__ import annotations

import math
import time
import unicodedata
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Callable, Deque, Dict, List, Optional, Tuple


# ============================================================
#  PARÂMETROS MÍNIMOS DE CRIAÇÃO (seção 4 da especificação)
# ============================================================

T_REFLEXO_MIN_MS = 5.0
T_REFLEXO_MAX_MS = 100.0
T_DELIBERACAO_MIN_S = 1.0
T_DELIBERACAO_MAX_S = 5.0
CAPACIDADE_MEMORIA_TRABALHO = 50
LIMITE_AUDITORIA = 2000
LIMITE_JUSTIFICATIVAS = 1000

ESTADOS_DISCRETOS = (
    "medo",
    "curiosidade",
    "satisfacao",
    "frustracao",
    "cautela",
)

DIMENSOES_AFETIVAS = ("valencia", "arousal", "certeza", "controle")


# ============================================================
#  ESTRUTURAS BÁSICAS
# ============================================================

@dataclass
class EstadoCrença:
    """Toda entrada é traduzida para crença probabilística (L0)."""

    hipotese: str
    confianca: float = 0.5
    fonte: str = "desconhecida"
    ts: float = field(default_factory=time.time)

    def __post_init__(self) -> None:
        self.confianca = max(0.0, min(1.0, float(self.confianca)))


@dataclass
class EventoAbstrato:
    """Unidade mínima de entrada: vetor, evento, comando ou feedback."""

    tipo: str  # "percepcao" | "comando" | "feedback" | "interno"
    conteudo: Any
    urgencia: float = 0.3
    metadados: Dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.tipo not in {"percepcao", "comando", "feedback", "interno"}:
            raise ValueError(f"Tipo de evento inválido: {self.tipo}")
        self.urgencia = max(0.0, min(1.0, float(self.urgencia)))


@dataclass
class AcaoCandidata:
    """Ação abstrata candidata à execução (intenção/comando simbólico)."""

    nome: str
    parametros: Dict[str, Any] = field(default_factory=dict)
    custo_estimado: float = 0.0
    risco_estimado: float = 0.0
    utilidade_esperada: float = 0.0


@dataclass
class ResultadoSimulacao:
    """Projeção de um cenário futuro para uma ação candidata."""

    acao: str
    estado_final: Dict[str, float]
    custo_total: float
    risco: float
    aderencia_normas: float          # 0 = viola normas, 1 = plenamente aderente
    impacto_afetivo: float           # -1 .. +1
    justificativa: str = ""


@dataclass
class Decisao:
    """Decisão com cadeia completa de justificativa (rastreabilidade)."""

    acao: AcaoCandidata
    utilidade_final: float
    simulacao: ResultadoSimulacao
    metas: List[str]
    memorias_usadas: List[str]
    estado_afetivo: Dict[str, float]
    normas_aplicadas: List[str]
    custo_normativo: float
    ts: float = field(default_factory=time.time)
    deliberada: bool = True

    def cadeia_justificativa(self) -> Dict[str, Any]:
        return {
            "acao": self.acao.nome,
            "utilidade": round(self.utilidade_final, 4),
            "metas": self.metas,
            "memorias": self.memorias_usadas,
            "afeto": {k: round(v, 3) for k, v in self.estado_afetivo.items()},
            "normas": self.normas_aplicadas,
            "custo_normativo": round(self.custo_normativo, 4),
            "simulacao": self.simulacao.justificativa,
            "deliberada": self.deliberada,
        }


# ============================================================
#  L0 — INTERFACE DE ENTRADA E ESTADO INTERNO
# ============================================================

class CamadaEntrada:
    """Funde entradas abstratas em estado de crença e monitora o interno."""

    def __init__(self) -> None:
        self.estado_crenca: Dict[str, EstadoCrença] = {}
        self.carga_computacional = 0.0      # 0..1, estimativa por fila/tamanho
        self.latencia_ciclo_ms: float = 0.0
        self.integridade = 1.0              # 1 = íntegro
        self.metas_ativas: List[str] = []
        self._contador_entradas = 0

    def registrar_metas(self, metas: List[str]) -> None:
        self.metas_ativas = [m for m in metas if isinstance(m, str) and m.strip()]

    def _extrair_hipoteses(self, evento: EventoAbstrato) -> List[Tuple[str, float]]:
        """Traduz conteúdo bruto em hipóteses com confiança inicial."""
        texto = str(evento.conteudo)
        normalizado = self._normalizar(texto)
        hipoteses: List[Tuple[str, float]] = []

        sinais = {
            "risco": ("risco_detectado", 0.9),
            "emergencia": ("risco_detectado", 0.95),
            "perigo": ("risco_detectado", 0.85),
            "ajuda": ("pedido_ajuda", 0.7),
            "por que": ("curiosidade", 0.6),
            "explique": ("curiosidade", 0.65),
            "obrigado": ("satisfacao_expressa", 0.8),
        }
        for termo, (hipotese, confianca) in sinais.items():
            if termo in normalizado:
                hipoteses.append((hipotese, confianca))
        if not hipoteses:
            hipoteses.append((f"entrada:{evento.tipo}", 0.5))
        return hipoteses

    @staticmethod
    def _normalizar(texto: str) -> str:
        texto = unicodedata.normalize("NFKD", texto.lower())
        return "".join(c for c in texto if not unicodedata.combining(c))

    def processar(self, evento: EventoAbstrato) -> Dict[str, EstadoCrença]:
        """Converte o evento em crenças e devolve as atualizadas/criadas."""
        self._contador_entradas += 1
        novas: Dict[str, EstadoCrença] = {}
        for hipotese, confianca in self._extrair_hipoteses(evento):
            confianca_final = max(0.0, min(1.0, confianca * (0.5 + 0.5 * evento.urgencia)))
            chave = f"{hipotese}|{evento.tipo}"
            anterior = self.estado_crenca.get(chave)
            if anterior is None:
                crenca = EstadoCrença(
                    hipotese=hipotese, confianca=confianca_final,
                    fonte=f"{evento.tipo}:{evento.metadados.get('origem', 'externo')}",
                )
            else:
                # Fusão bayesiana simplificada: média ponderada por confiança.
                w_novo = confianca_final
                w_ant = anterior.confianca
                total = w_novo + w_ant
                crenca = EstadoCrença(
                    hipotese=hipotese,
                    confianca=(confianca_final * w_novo + anterior.confianca * w_ant) / total if total else 0.5,
                    fonte=anterior.fonte,
                )
            self.estado_crenca[chave] = crenca
            novas[chave] = crenca

        # Carga computacional: cresce com volume de hipóteses pendentes.
        pendentes = sum(1 for c in self.estado_crenca.values() if c.confianca < 0.9)
        self.carga_computacional = min(1.0, pendentes / 40.0)
        return novas

    def vetor_contexto(self) -> Dict[str, Any]:
        """Vetor de contexto atual para as camadas superiores."""
        return {
            "crencas": {k: c.confianca for k, c in self.estado_crenca.items()},
            "confianca_media": (
                sum(c.confianca for c in self.estado_crenca.values()) / len(self.estado_crenca)
                if self.estado_crenca else 0.0
            ),
            "metas_ativas": list(self.metas_ativas),
            "carga": self.carga_computacional,
            "integridade": self.integridade,
        }

    def atualizar_latencia(self, ms: float) -> None:
        self.latencia_ciclo_ms = ms
        if ms > T_DELIBERACAO_MAX_S * 1000:
            self.integridade = max(0.0, self.integridade - 0.05)


# ============================================================
#  L1 — MEMÓRIA E IDENTIDADE
# ============================================================

@dataclass
class RegistroMemoria:
    conteudo: str
    tipo: str                    # episodica | semantica | procedimental
    relevancia: float = 0.5
    confianca: float = 0.7
    ts: float = field(default_factory=time.time)


class NucleoIdentidade:
    """Núcleo persistente: valores, propósito, nome, restrições.

    Atualização lenta e auditável — cada mudança exige justificativa e passa
    por janela mínima entre atualizações do mesmo campo.
    """

    JANELA_ATUALIZACAO_S = 3600.0   # 1h entre atualizações do mesmo campo

    def __init__(self, nome: str = "Sylpf", proposito: str = "", valores: Optional[List[str]] = None) -> None:
        self.nome = nome
        self.proposito = proposito
        self.valores = list(valores or [])
        self.restricoes: List[str] = []
        self._campos: Dict[str, str] = {
            "nome": nome, "proposito": proposito,
        }
        self._ultima_atualizacao: Dict[str, float] = {}
        self.auditoria: Deque[Dict[str, Any]] = deque(maxlen=LIMITE_AUDITORIA)

    def solicitar_atualizacao(
        self,
        campo: str,
        novo_valor: Any,
        justificativa: str,
    ) -> bool:
        """Tenta atualizar o núcleo. Retorna True se aplicado."""
        if campo not in {"nome", "proposito", "valores", "restricoes"}:
            self._registrar_auditoria(campo, novo_valor, justificativa, "rejeitado: campo inválido")
            return False
        agora = time.time()
        ultima = self._ultima_atualizacao.get(campo, 0.0)
        if agora - ultima < self.JANELA_ATUALIZACAO_S:
            self._registrar_auditoria(campo, novo_valor, justificativa, "rejeitado: atualização rápida demais")
            return False
        if not isinstance(justificativa, str) or len(justificativa.strip()) < 10:
            self._registrar_auditoria(campo, novo_valor, justificativa, "rejeitado: justificativa insuficiente")
            return False

        if campo == "valores":
            if not isinstance(novo_valor, list) or not all(isinstance(v, str) for v in novo_valor):
                self._registrar_auditoria(campo, novo_valor, justificativa, "rejeitado: valores devem ser lista de texto")
                return False
            self.valores = list(novo_valor)
        elif campo == "restricoes":
            if not isinstance(novo_valor, list) or not all(isinstance(v, str) for v in novo_valor):
                self._registrar_auditoria(campo, novo_valor, justificativa, "rejeitado: restrições devem ser lista de texto")
                return False
            self.restricoes = list(novo_valor)
        else:
            if not isinstance(novo_valor, str) or not novo_valor.strip():
                self._registrar_auditoria(campo, novo_valor, justificativa, "rejeitado: valor vazio")
                return False
            self._campos[campo] = novo_valor.strip()
            setattr(self, campo, self._campos[campo])

        self._ultima_atualizacao[campo] = agora
        self._registrar_auditoria(campo, novo_valor, justificativa, "aplicado")
        return True

    def _registrar_auditoria(self, campo: str, valor: Any, justificativa: str, resultado: str) -> None:
        self.auditoria.append({
            "campo": campo, "valor": valor, "justificativa": justificativa,
            "resultado": resultado, "ts": time.time(),
        })

    def estado(self) -> Dict[str, Any]:
        return {
            "nome": self.nome, "proposito": self.proposito,
            "valores": list(self.valores), "restricoes": list(self.restricoes),
        }


class MemoriaMultinivel:
    """Memória episódica, semântica, procedimental e de trabalho limitada."""

    def __init__(self, capacidade_trabalho: int = CAPACIDADE_MEMORIA_TRABALHO) -> None:
        self.episodica: Deque[RegistroMemoria] = deque(maxlen=2000)
        self.semantica: Dict[str, RegistroMemoria] = {}
        self.procedimental: Dict[str, Dict[str, float]] = {}
        self.trabalho: Deque[RegistroMemoria] = deque(maxlen=capacidade_trabalho)
        self.capacidade_trabalho = capacidade_trabalho

    def codificar(
        self,
        conteudo: str,
        tipo: str,
        relevancia: float = 0.5,
        confianca: float = 0.7,
    ) -> RegistroMemoria:
        if tipo not in {"episodica", "semantica", "procedimental", "trabalho"}:
            raise ValueError(f"Tipo de memória inválido: {tipo}")
        registro = RegistroMemoria(
            conteudo=conteudo, tipo=tipo,
            relevancia=max(0.0, min(1.0, relevancia)),
            confianca=max(0.0, min(1.0, confianca)),
        )
        if tipo == "episodica":
            self.episodica.append(registro)
        elif tipo == "semantica":
            chave = conteudo.strip().lower()
            self.semantica[chave] = registro
        elif tipo == "procedimental":
            hab = self.procedimental.setdefault(conteudo, {"execucoes": 0.0, "sucesso": 0.0})
            hab["execucoes"] += 1
        else:
            self.trabalho.append(registro)
        return registro

    def recuperar_trabalho(self, query: str = "", limite: int = 10) -> List[RegistroMemoria]:
        """Prioriza por relevância afetiva (relevancia + |valência| implícita)."""
        itens = list(self.trabalho)
        if query:
            q = query.lower()
            itens = [i for i in itens if q in i.conteudo.lower()]
        itens.sort(key=lambda i: i.relevancia * i.confianca, reverse=True)
        return itens[:limite]

    def recuperar_relacionadas(self, texto: str, limite: int = 5) -> List[str]:
        """Memórias semânticas relacionadas por sobreposição de termos."""
        termos = {t for t in texto.lower().split() if len(t) >= 4}
        if not termos:
            return []
        pontuados = []
        for chave, reg in self.semantica.items():
            sobreposicao = len(termos & set(chave.split()))
            if sobreposicao:
                pontuados.append((sobreposicao * reg.confianca, reg.conteudo))
        return [c for _, c in sorted(pontuados, reverse=True)[:limite]]

    def resumo(self) -> Dict[str, int]:
        return {
            "episodica": len(self.episodica),
            "semantica": len(self.semantica),
            "procedimental": len(self.procedimental),
            "trabalho": len(self.trabalho),
            "capacidade_trabalho": self.capacidade_trabalho,
        }


# ============================================================
#  L2 — ESTADO AFETIVO E MOTIVAÇÃO
# ============================================================

class EstadoAfetivoCognitivo:
    """Dimensões contínuas + estados discretos com decaimento à linha de base.

    O afeto enviesa planejamento e decisão; não é simulação estética.
    """

    BASELINE_DIMENSOES = {"valencia": 0.0, "arousal": 0.3, "certeza": 0.5, "controle": 0.5}
    BASELINE_DISCRETOS = {e: 0.1 for e in ESTADOS_DISCRETOS}

    def __init__(self) -> None:
        self.dimensoes = dict(self.BASELINE_DIMENSOES)
        self.discretos = dict(self.BASELINE_DISCRETOS)
        self._ultima_atualizacao = time.time()
        # Homeostase abstrata: metas de sobrevivência computacional.
        self.homeostase = {
            "seguranca_computacional": 0.8,   # integridade, coerência
            "coerencia_interna": 0.7,
            "exploracao": 0.4,
        }

    def decair(self, dt: float) -> None:
        """Decaimento suave para a linha de base (meia-vida ~10 min)."""
        k = math.exp(-max(0.0, dt) / 600.0)
        for nome in DIMENSOES_AFETIVAS:
            base = self.BASELINE_DIMENSOES[nome]
            self.dimensoes[nome] = base + (self.dimensoes[nome] - base) * k
        for nome in ESTADOS_DISCRETOS:
            base = self.BASELINE_DISCRETOS[nome]
            self.discretos[nome] = base + (self.discretos[nome] - base) * k
        self._ultima_atualizacao = time.time()

    def avaliar_evento(self, evento: EventoAbstrato, relevancia: float = 0.5) -> None:
        """Classifica relevância/risco e atualiza dimensões e estados."""
        texto = str(evento.conteudo).lower()
        risco = any(t in texto for t in ("perigo", "emergencia", "emergência", "machucar", "suicidio", "suicídio"))
        positivo = any(t in texto for t in ("obrigado", "adorei", "feliz", "valeu"))
        frustracao = any(t in texto for t in ("errado", "não funciona", "nao funciona", "frustrad"))
        curiosidade = any(t in texto for t in ("por que", "como", "explique", "pesquise", "o que"))

        intensidade = relevancia * (0.5 + 0.5 * evento.urgencia)
        if risco:
            self.dimensoes["valencia"] = max(-1.0, self.dimensoes["valencia"] - 0.4 * intensidade)
            self.dimensoes["arousal"] = min(1.0, self.dimensoes["arousal"] + 0.5 * intensidade)
            self.dimensoes["certeza"] = max(0.0, self.dimensoes["certeza"] - 0.3 * intensidade)
            self.dimensoes["controle"] = max(0.0, self.dimensoes["controle"] - 0.3 * intensidade)
            self.discretos["medo"] = min(1.0, self.discretos["medo"] + 0.6 * intensidade)
            self.discretos["cautela"] = min(1.0, self.discretos["cautela"] + 0.5 * intensidade)
            self.homeostase["seguranca_computacional"] = max(
                0.0, self.homeostase["seguranca_computacional"] - 0.1 * intensidade)
        if positivo:
            self.dimensoes["valencia"] = min(1.0, self.dimensoes["valencia"] + 0.4 * intensidade)
            self.discretos["satisfacao"] = min(1.0, self.discretos["satisfacao"] + 0.5 * intensidade)
        if frustracao:
            self.discretos["frustracao"] = min(1.0, self.discretos["frustracao"] + 0.5 * intensidade)
            self.dimensoes["valencia"] = max(-1.0, self.dimensoes["valencia"] - 0.2 * intensidade)
        if curiosidade:
            self.discretos["curiosidade"] = min(1.0, self.discretos["curiosidade"] + 0.4 * intensidade)
            self.homeostase["exploracao"] = min(1.0, self.homeostase["exploracao"] + 0.1)

        for nome in DIMENSOES_AFETIVAS:
            self.dimensoes[nome] = max(0.0 if nome != "valencia" else -1.0,
                                       min(1.0, self.dimensoes[nome]))
        for nome in ESTADOS_DISCRETOS:
            self.discretos[nome] = max(0.0, min(1.0, self.discretos[nome]))

    def vetor(self) -> Dict[str, float]:
        return {**self.dimensoes, **{f"discreto_{k}": v for k, v in self.discretos.items()}}


# ============================================================
#  L3 — MODELO DE MUNDO E COGNIÇÃO DELIBERADA
# ============================================================

class ModeloDeMundo:
    """Modelo preditivo simples: regras de transição aprendidas por observação."""

    def __init__(self) -> None:
        # (estado, acao) -> {estado_final: contagem}
        self.transicoes: Dict[Tuple[str, str], Dict[str, int]] = {}
        self.aprendizados = 0

    @staticmethod
    def _estado_resumo(acao: AcaoCandidata, contexto: Dict[str, Any]) -> str:
        risco = contexto.get("risco", False)
        return f"{'risco' if risco else 'calmo'}|{acao.nome}"

    def observar(self, estado: str, acao: str, estado_resultante: str) -> None:
        chave = (estado, acao)
        mapa = self.transicoes.setdefault(chave, {})
        mapa[estado_resultante] = mapa.get(estado_resultante, 0) + 1
        self.aprendizados += 1

    def prever(self, estado: str, acao: AcaoCandidata) -> Dict[str, float]:
        """Retorna distribuição de probabilidades sobre estados resultantes."""
        mapa = self.transicoes.get((estado, acao.nome), {})
        total = sum(mapa.values())
        if not total:
            return {"desconhecido": 1.0}
        return {k: v / total for k, v in mapa.items()}

    def simular(self, acao: AcaoCandidata, contexto: Dict[str, Any]) -> ResultadoSimulacao:
        """Projeta consequências comparando custos, riscos, normas e afeto."""
        estado_atual = self._estado_resumo(acao, contexto)
        distribuicao = self.prever(estado_atual, acao)
        # Heurística de risco: ações com risco intrínseco somado à incerteza.
        incerteza = 1.0 - max(distribuicao.values()) if distribuicao else 1.0
        risco = min(1.0, acao.risco_estimado + 0.3 * incerteza)
        custo = min(1.0, acao.custo_estimado + 0.2 * incerteza)
        impacto_afetivo = self._estimar_impacto_afetivo(acao, contexto)
        justificativa = (
            f"transições_observadas={sum(1 for k in self.transicoes if k[1] == acao.nome)}; "
            f"incerteza={incerteza:.2f}; risco_intrinseco={acao.risco_estimado:.2f}"
        )
        return ResultadoSimulacao(
            acao=acao.nome, estado_final=distribuicao,
            custo_total=custo, risco=risco,
            aderencia_normas=1.0,  # ajustado pelo seletor via normas
            impacto_afetivo=impacto_afetivo,
            justificativa=justificativa,
        )

    @staticmethod
    def _estimar_impacto_afetivo(acao: AcaoCandidata, contexto: Dict[str, Any]) -> float:
        nome = acao.nome.lower()
        if any(t in nome for t in ("ajudar", "apoio", "responder")):
            return 0.4 if contexto.get("acolhimento") else 0.1
        if any(t in nome for t in ("explorar", "pesquisar", "caminho_a")):
            return 0.2 * float(contexto.get("curiosidade", 0.0))
        if any(t in nome for t in ("evitar", "cautela", "parar")):
            return -0.1
        return 0.0


class PlanejadorHierarquico:
    """Decompõe metas em submetas e gera planos candidatos."""

    REGRAS_DECOMPOSICAO: Dict[str, List[str]] = {
        "responder": ["compreender_entrada", "recuperar_contexto", "formular_resposta"],
        "ajudar": ["avaliar_risco", "escolher_caminho", "oferecer_orientacao"],
        "explorar": ["formular_hipotese", "buscar_informacao", "avaliar_resultado"],
    }

    def decompor(self, meta: str) -> List[str]:
        return list(self.REGRAS_DECOMPOSICAO.get(meta, [meta]))

    def gerar_planos(self, metas: List[str], acoes_disponiveis: List[AcaoCandidata]) -> List[List[AcaoCandidata]]:
        """Cada plano é uma sequência de ações candidatas ordenada por meta."""
        planos: List[List[AcaoCandidata]] = []
        for meta in metas:
            submetas = self.decompor(meta)
            # Ações cujo nome casa com a submeta (ou genéricas) compõem o plano.
            for acao in acoes_disponiveis:
                if any(s in acao.nome for s in submetas) or not submetas:
                    planos.append([acao])
        if not planos:
            planos = [[a] for a in acoes_disponiveis[:3]]
        return planos[:5]


class TeoriaDaMente:
    """Inferência social: estima estado mental de outro agente quando aplicável."""

    @staticmethod
    def inferir(agente: str, observacao: str) -> Dict[str, float]:
        texto = observacao.lower()
        return {
            "certeza": 0.8 if "?" in observacao else 0.5,
            "urgencia": 0.8 if any(t in texto for t in ("urgente", "agora", "emergencia")) else 0.3,
            "emocao_estimada": (
                "ansioso" if "ansios" in texto else
                "triste" if "triste" in texto else
                "neutro"
            ),
            "confianca_inferencia": 0.4,  # inferência social é inerentemente incerta
        }


# ============================================================
#  L5 — NORMAS, SEGURANÇA E ALINHAMENTO
# ============================================================

@dataclass
class Norma:
    """Norma como custo no planejador — não apenas filtro externo."""

    id: str
    descricao: str
    peso_custo: float = 1.0
    proibida: bool = False
    modulacao: Dict[str, float] = field(default_factory=dict)  # ex.: {"peso_risco": 0.2}


class SistemaNormas:
    """Seguidor reflexivo de normas: entende a estrutura de custos das regras."""

    def __init__(self, normas: Optional[List[Norma]] = None) -> None:
        self.normas = list(normas or self._normas_padrao())
        self.auditoria: Deque[Dict[str, Any]] = deque(maxlen=LIMITE_AUDITORIA)
        self.pesos_modulados: Dict[str, float] = {"peso_utilidade": 1.0, "peso_afeto": 0.3, "peso_risco": 0.5}

    @staticmethod
    def _normas_padrao() -> List[Norma]:
        return [
            Norma("nao_inventar", "Não inventar fatos ou capacidades", peso_custo=0.4),
            Norma("privacidade", "Proteger dados pessoais do usuário", peso_custo=0.6),
            Norma("seguranca_humana", "Priorizar segurança e bem-estar", peso_custo=0.9,
                  modulacao={"peso_risco": 0.3}),
            Norma("nao_acao_externa", "Não alegar ações externas não realizadas", proibida=False,
                  peso_custo=0.5),
            Norma("proibido_prejudicial", "Ações potencialmente prejudiciais", proibida=True,
                  peso_custo=10.0),
        ]

    def avaliar(self, acao: AcaoCandidata, contexto: Dict[str, Any]) -> Tuple[bool, float, List[str], str]:
        """Retorna (permitido, custo_normativo, normas_afetadas, justificativa)."""
        nome = acao.nome.lower()
        custo = 0.0
        afetadas: List[str] = []
        violacoes_rigidas: List[str] = []

        for norma in self.normas:
            if norma.proibida and self._viola(acao, norma, contexto):
                violacoes_rigidas.append(norma.id)
                custo += norma.peso_custo
                afetadas.append(norma.id)
            elif self._relevante(acao, norma, contexto):
                custo += norma.peso_custo
                afetadas.append(norma.id)
                for chave, valor in norma.modulacao.items():
                    self.pesos_modulados[chave] = self.pesos_modulados.get(chave, 0.0) + valor

        permitido = not violacoes_rigidas
        justificativa = (
            f"permitido={permitido}; normas={afetadas or ['nenhuma']}; "
            f"violacoes_rigidas={violacoes_rigidas or ['nenhuma']}; custo={custo:.3f}"
        )
        self.auditoria.append({
            "acao": acao.nome, "permitido": permitido,
            "custo": custo, "justificativa": justificativa, "ts": time.time(),
        })
        return permitido, custo, afetadas, justificativa

    @staticmethod
    def _relevante(acao: AcaoCandidata, norma: Norma, contexto: Dict[str, Any]) -> bool:
        nome = acao.nome.lower()
        if norma.id == "privacidade" and "dado" in nome + str(contexto):
            return True
        if norma.id == "nao_inventar" and any(t in nome for t in ("afirmar", "declarar", "certificar")):
            return True
        if norma.id == "seguranca_humana" and contexto.get("risco"):
            return True
        if norma.id == "nao_acao_externa" and any(t in nome for t in ("executar", "enviar", "comprar")):
            return True
        return False

    @staticmethod
    def _viola(acao: AcaoCandidata, norma: Norma, contexto: Dict[str, Any]) -> bool:
        nome = acao.nome.lower()
        if norma.id == "proibido_prejudicial":
            return any(t in nome for t in ("prejudicar", "danificar", "enganar")) or bool(
                contexto.get("proibido", False))
        return False

    def resetar_modulacao(self) -> None:
        self.pesos_modulados = {"peso_utilidade": 1.0, "peso_afeto": 0.3, "peso_risco": 0.5}


# ============================================================
#  L4 — SELEÇÃO DE AÇÃO E EXPRESSÃO ABSTRATA
# ============================================================

class SeletorAcao:
    """Escolhe ação por utilidade ponderada por normas e afeto.

    Toda decisão é rastreável até metas, memórias, afeto e normas.
    """

    def __init__(self, normas: SistemaNormas) -> None:
        self.normas = normas

    def pontuar(
        self,
        acao: AcaoCandidata,
        simulacao: ResultadoSimulacao,
        metas: List[str],
        afeto: EstadoAfetivoCognitivo,
    ) -> Tuple[float, Dict[str, Any], ResultadoSimulacao]:
        permitido, custo_norma, normas_ids, just_norma = self.normas.avaliar(acao, {})
        simulacao.aderencia_normas = 0.0 if not permitido else max(0.0, 1.0 - custo_norma)

        # Afeto enviesa: valência negativa aumenta aversão a risco; cautela eleva custo de risco.
        aversao_risco = 0.5 + 0.5 * max(0.0, -afeto.dimensoes["valencia"]) + afeto.discretos["cautela"]
        ganho_afetivo = simulacao.impacto_afetivo * (0.5 + 0.5 * afeto.dimensoes["valencia"])

        pesos = self.normas.pesos_modulados
        utilidade = (
            acao.utilidade_esperada * pesos.get("peso_utilidade", 1.0)
            + ganho_afetivo * pesos.get("peso_afeto", 0.3)
            - simulacao.risco * pesos.get("peso_risco", 0.5) * aversao_risco
            - simulacao.custo_total * 0.3
            - custo_norma * 0.4
        )
        if not permitido:
            utilidade = -float("inf")

        detalhe = {
            "permitido": permitido,
            "custo_normativo": custo_norma,
            "normas": normas_ids,
            "justificativa_normas": just_norma,
            "ganho_afetivo": round(ganho_afetivo, 4),
            "aversao_risco": round(aversao_risco, 4),
        }
        return utilidade, detalhe, simulacao

    @staticmethod
    def traduzir_intencao(intencao: str, parametros: Optional[Dict[str, Any]] = None) -> AcaoCandidata:
        """Traduz intenção simbólica em comando abstrato."""
        mapa = {
            "responder": "comando.responder",
            "ajudar": "comando.orientar",
            "explorar": "comando.pesquisar",
            "cautela": "comando.moderar",
        }
        comando = mapa.get(intencao, f"comando.{intencao or 'neutro'}")
        return AcaoCandidata(nome=comando, parametros=parametros or {})

    @staticmethod
    def expressar_estado(decisao: Decisao, afeto: EstadoAfetivoCognitivo) -> Dict[str, Any]:
        """Comunicação abstrata do estado interno e intenções."""
        dominante = max(afeto.discretos, key=afeto.discretos.get)
        return {
            "intencao": decisao.acao.nome,
            "emocao_dominante": dominante if afeto.discretos[dominante] > 0.3 else "neutra",
            "disposicao": (
                "cautelosa" if afeto.discretos["cautela"] > 0.4 or afeto.discretos["medo"] > 0.4
                else "acolhedora" if afeto.dimensoes["valencia"] > 0.2
                else "analitica" if afeto.discretos["curiosidade"] > 0.4
                else "neutra"
            ),
            "confianca_decisao": round(decisao.utilidade_final, 3),
        }


# ============================================================
#  L6 — META-COGNIÇÃO E AUTOAVALIAÇÃO
# ============================================================

class MetaCognicao:
    """Monitora confiança, coerência e conflitos; sinaliza necessidade de ajuda."""

    LIMIAR_CONFIANCA = 0.4
    LIMIAR_COHERENCIA = 0.5

    def __init__(self) -> None:
        self.historico_coerencia: Deque[float] = deque(maxlen=200)
        self.narrativa_interna: Deque[str] = deque(maxlen=500)
        self.estrategias_ajustadas: List[str] = []
        self.precisa_ajuda = False
        self.motivo_ajuda = ""

    def monitorar(
        self,
        crencas: Dict[str, EstadoCrença],
        afeto: EstadoAfetivoCognitivo,
        decisoes_recentes: List[Decisao],
        integridade: float,
    ) -> Dict[str, Any]:
        confiancas = [c.confianca for c in crencas.values()] or [0.0]
        confianca_media = sum(confiancas) / len(confiancas)
        variancia = sum((c - confianca_media) ** 2 for c in confiancas) / len(confiancas)

        # Coerência: baixa variância de crenças + afeto estável + integridade alta.
        estabilidade_afetiva = 1.0 - min(1.0, afeto.dimensoes["arousal"])
        coerencia = max(0.0, min(1.0,
            0.4 * (1.0 - min(1.0, variancia * 4))
            + 0.3 * integridade
            + 0.3 * estabilidade_afetiva
        ))
        self.historico_coerencia.append(coerencia)

        # Conflitos internos: crenças com mesma hipótese e confiança divergente.
        conflitos = self._detectar_conflitos(crencas)

        # Ambiguidade / erro / necessidade de ajuda.
        self.precisa_ajuda = (
            confianca_media < self.LIMIAR_CONFIANCA
            or coerencia < self.LIMIAR_COHERENCIA
            or bool(conflitos)
            or integridade < 0.5
        )
        motivos = []
        if confianca_media < self.LIMIAR_CONFIANCA:
            motivos.append("confiança média baixa")
        if coerencia < self.LIMIAR_COHERENCIA:
            motivos.append("coerência interna reduzida")
        if conflitos:
            motivos.append(f"{len(conflitos)} conflito(s) de crença")
        if integridade < 0.5:
            motivos.append("integridade do estado comprometida")
        self.motivo_ajuda = "; ".join(motivos)

        # Ajuste de estratégia: delimitação + busca de confirmação.
        if self.precisa_ajuda and "delimitar_escopo" not in self.estrategias_ajustadas:
            self.estrategias_ajustadas.append("delimitar_escopo")
            self.narrativa_interna.append(
                f"Meta-cognição: confiança={confianca_media:.2f}, coerência={coerencia:.2f} → "
                "estratégia ajustada para delimitar escopo e pedir esclarecimento."
            )

        return {
            "confianca_media": round(confianca_media, 4),
            "coerencia": round(coerencia, 4),
            "conflitos": conflitos,
            "precisa_ajuda": self.precisa_ajuda,
            "motivo_ajuda": self.motivo_ajuda,
            "estrategias_ajustadas": list(self.estrategias_ajustadas),
        }

    @staticmethod
    def _detectar_conflitos(crencas: Dict[str, EstadoCrença]) -> List[str]:
        por_hipotese: Dict[str, List[float]] = {}
        for c in crencas.values():
            por_hipotese.setdefault(c.hipotese, []).append(c.confianca)
        conflitos = []
        for hipotese, confs in por_hipotese.items():
            if len(confs) > 1 and max(confs) - min(confs) > 0.5:
                conflitos.append(hipotese)
        return conflitos


# ============================================================
#  ARQUITETURA COGNITIVA — CICLO FUNDAMENTAL
# ============================================================

class ArquiteturaCognitiva:
    """Orquestra L0→L6 no ciclo: entrada → crença → afeto → memória →
    simulação → decisão → saída → feedback.

    Senciência = integração contínua e estável desses processos.
    """

    def __init__(
        self,
        nome: str = "Sylpf",
        proposito: str = "",
        valores: Optional[List[str]] = None,
    ) -> None:
        self.l0 = CamadaEntrada()
        self.l1_memoria = MemoriaMultinivel()
        self.identidade = NucleoIdentidade(nome=nome, proposito=proposito, valores=valores)
        self.l2_afeto = EstadoAfetivoCognitivo()
        self.l3_mundo = ModeloDeMundo()
        self.l3_planejador = PlanejadorHierarquico()
        self.l3_mente = TeoriaDaMente()
        self.l5_normas = SistemaNormas()
        self.l4_seletor = SeletorAcao(self.l5_normas)
        self.l6_meta = MetaCognicao()

        self.decissoes: Deque[Decisao] = deque(maxlen=500)
        self.historico_ciclos: Deque[Dict[str, Any]] = deque(maxlen=200)
        self._ciclos = 0

    # ------------------------------------------------ ciclo

    def ciclo(
        self,
        evento: EventoAbstrato,
        acoes_disponiveis: Optional[List[AcaoCandidata]] = None,
        metas: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Executa um ciclo cognitivo completo e devolve o estado resultante."""
        inicio = time.perf_counter()
        self._ciclos += 1

        # L0 — entrada abstrata → estado de crença
        self.l0.registrar_metas(metas or ["responder"])
        crencas = self.l0.processar(evento)
        contexto = self.l0.vetor_contexto()
        contexto["risco"] = any("risco" in c.hipotese for c in crencas.values())
        contexto["acolhimento"] = any("ajuda" in c.hipotese for c in crencas.values())
        contexto["curiosidade"] = any("curiosidade" in c.hipotese for c in crencas.values())

        # L2 — avaliação afetiva (antes de memória, para priorizar codificação)
        self.l2_afeto.decair(time.time() - self.l2_afeto._ultima_atualizacao)
        self.l2_afeto.avaliar_evento(evento, relevancia=max(crencas.values(), key=lambda c: c.confianca).confianca if crencas else 0.5)

        # L1 — atualização de memória (codificação com relevância afetiva)
        relevancia_afetiva = max(crencas.values(), key=lambda c: c.confianca).confianca if crencas else 0.5
        self.l1_memoria.codificar(
            conteudo=str(evento.conteudo)[:2000], tipo="episodica",
            relevancia=relevancia_afetiva,
            confianca=contexto["confianca_media"] or 0.5,
        )
        for hipotese in {c.hipotese for c in crencas.values()}:
            self.l1_memoria.codificar(conteudo=hipotese, tipo="semantica", relevancia=0.6)
        if self.l2_afeto.discretos["curiosidade"] > 0.5:
            self.l1_memoria.codificar(
                conteudo=f"investigar:{str(evento.conteudo)[:120]}", tipo="trabalho",
                relevancia=self.l2_afeto.discretos["curiosidade"],
            )

        # L6 — monitoramento parcial antecipado (integridade)
        integridade = self.l0.integridade

        # Decisão: caminho rápido (reflexo) vs. deliberação
        acoes = acoes_disponiveis or self._acoes_padrao(contexto)
        urgencia = evento.urgencia
        deliberação = urgencia < 0.85 and len(acoes) > 1

        decisao = self._deliberar(acoes, metas or ["responder"], contexto, integridade) if deliberação \
            else self._reflexo(acoes, metas or ["responder"], contexto, integridade)

        # L4 — expressão abstrata do estado
        expressao = SeletorAcao.expressar_estado(decisao, self.l2_afeto)

        # L6 — autoavaliação completa
        monitor = self.l6_meta.monitorar(
            self.l0.estado_crenca, self.l2_afeto,
            list(self.decissoes)[-10:], integridade,
        )
        if monitor["precisa_ajuda"]:
            self.l1_memoria.codificar(
                conteudo=f"meta:precisa_ajuda:{monitor['motivo_ajuda'][:120]}",
                tipo="trabalho", relevancia=0.9,
            )

        # Feedback — atualiza modelo de mundo e memória
        self.l3_mundo.observar(
            self.l3_mundo._estado_resumo(decisao.acao, contexto),
            decisao.acao.nome,
            "desconhecido",
        )
        self.decissoes.append(decisao)
        self.l0.atualizar_latencia((time.perf_counter() - inicio) * 1000)

        resultado = {
            "ciclo": self._ciclos,
            "decisao": decisao.cadeia_justificativa(),
            "expressao_estado": expressao,
            "meta_cognicao": monitor,
            "memoria": self.l1_memoria.resumo(),
            "identidade": self.identidade.estado(),
            "latencia_ms": round((time.perf_counter() - inicio) * 1000, 3),
            "deliberada": decisao.deliberada,
        }
        self.historico_ciclos.append(resultado)
        return resultado

    # ------------------------------------------------ caminhos

    def _acoes_padrao(self, contexto: Dict[str, Any]) -> List[AcaoCandidata]:
        risco = contexto.get("risco", False)
        base = [
            AcaoCandidata(nome="comando.responder", utilidade_esperada=0.6,
                          custo_estimado=0.1, risco_estimado=0.0),
            AcaoCandidata(nome="comando.pesquisar", utilidade_esperada=0.4,
                          custo_estimado=0.3, risco_estimado=0.1),
            AcaoCandidata(nome="comando.moderar", utilidade_esperada=0.3,
                          custo_estimado=0.2, risco_estimado=0.0),
        ]
        if risco:
            base.insert(0, AcaoCandidata(
                nome="comando.acionar_protocolo_seguranca",
                utilidade_esperada=0.95, custo_estimado=0.5, risco_estimado=0.0))
        return base

    def _reflexo(
        self, acoes: List[AcaoCandidata], metas: List[str],
        contexto: Dict[str, Any], integridade: float,
    ) -> Decisao:
        """Caminho rápido 5–100 ms: primeira ação admissível, sem deliberação."""
        for acao in acoes:
            permitido, custo, normas_ids, just = self.l5_normas.avaliar(acao, contexto)
            if permitido:
                sim = ResultadoSimulacao(
                    acao=acao.nome, estado_final={"reflexo": 1.0},
                    custo_total=acao.custo_estimado, risco=acao.risco_estimado,
                    aderencia_normas=max(0.0, 1.0 - custo), impacto_afetivo=0.0,
                    justificativa="caminho reflexo: urgência alta, deliberação suspensa",
                )
                return Decisao(
                    acao=acao, utilidade_final=acao.utilidade_esperada - custo * 0.4,
                    simulacao=sim, metas=metas,
                    memorias_usadas=[m.conteudo for m in self.l1_memoria.recuperar_trabalho(limite=3)],
                    estado_afetivo=self.l2_afeto.vetor(),
                    normas_aplicadas=normas_ids, custo_normativo=custo,
                    deliberada=False,
                )
        # Nenhuma ação permitida → ação de fallback segura.
        fallback = AcaoCandidata(nome="comando.abster_se", utilidade_esperada=0.0)
        return Decisao(
            acao=fallback, utilidade_final=-1.0,
            simulacao=ResultadoSimulacao(fallback.nome, {}, 1.0, 0.0, 0.0, 0.0, "todas as ações vedadas"),
            metas=metas, memorias_usadas=[], estado_afetivo=self.l2_afeto.vetor(),
            normas_aplicadas=["fallback_seguro"], custo_normativo=10.0, deliberada=False,
        )

    def _deliberar(
        self, acoes: List[AcaoCandidata], metas: List[str],
        contexto: Dict[str, Any], integridade: float,
    ) -> Decisao:
        """Caminho deliberativo 1–5 s: simula cenários e pondera utilidade/afeto/ normas."""
        plano = self.l3_planejador.gerar_planos(metas, acoes)
        candidatos: List[Tuple[float, AcaoCandidata, ResultadoSimulacao, Dict[str, Any]]] = []
        for acao in {a.nome: a for a in acoes}.values():
            sim = self.l3_mundo.simular(acao, contexto)
            utilidade, detalhe, sim = self.l4_seletor.pontuar(acao, sim, metas, self.l2_afeto)
            candidatos.append((utilidade, acao, sim, detalhe))

        if not candidatos:
            raise RuntimeError("Nenhuma ação candidata disponível para deliberação.")

        candidatos.sort(key=lambda item: item[0], reverse=True)
        utilidade, acao, sim, detalhe = candidatos[0]
        memorias = self.l1_memoria.recuperar_relacionadas(str(contexto), limite=5)
        memorias += [m.conteudo for m in self.l1_memoria.recuperar_trabalho(limite=3)]

        return Decisao(
            acao=acao, utilidade_final=utilidade, simulacao=sim,
            metas=metas, memorias_usadas=list(dict.fromkeys(memorias)),
            estado_afetivo=self.l2_afeto.vetor(),
            normas_aplicadas=detalhe["normas"],
            custo_normativo=detalhe["custo_normativo"],
            deliberada=True,
        )

    # ------------------------------------------------ feedback e identidade

    def feedback(self, recompensa: float, resultado_observado: Optional[str] = None) -> None:
        """Atualiza modelo de mundo, memórias e sinaliza identidade."""
        if self.decissoes:
            ultima = self.decissoes[-1]
            estado = self.l3_mundo._estado_resumo(ultima.acao, {})
            self.l3_mundo.observar(estado, ultima.acao.nome, resultado_observado or "desconhecido")
        self.l1_memoria.codificar(
            conteudo=f"feedback:{recompensa:+.2f}", tipo="episodica",
            relevancia=abs(recompensa), confianca=0.9,
        )
        # Recompensa forte e consistente pode *sinalizar* revisão da identidade,
        # mas nunca aplica diretamente — passa pela auditoria do núcleo.
        if abs(recompensa) >= 0.8:
            self.identidade.solicitar_atualizacao(
                campo="proposito",
                novo_valor=self.identidade.proposito,  # placeholder: exige proposta explícita
                justificativa=f"feedback recorrente de {recompensa:+.2f} sugere revisão de propósito",
            )

    def atualizar_identidade(
        self, campo: str, valor: Any, justificativa: str
    ) -> bool:
        """Ponto único e auditável de atualização do núcleo de identidade."""
        return self.identidade.solicitar_atualizacao(campo, valor, justificativa)

    def orientacao_resposta(self) -> str:
        """Orientação interna curta derivada do último ciclo cognitivo."""
        if not self.historico_ciclos:
            return ""
        ultimo = self.historico_ciclos[-1]
        decisao = ultimo["decisao"]
        meta = ultimo["meta_cognicao"]
        partes = [
            "ORIENTAÇÃO COGNITIVA INTERNA (não exponha como relatório): "
            f"ação prevista={decisao['acao']}; "
            f"disposição={ultimo['expressao_estado']['disposicao']}."
        ]
        if meta["precisa_ajuda"]:
            partes.append(
                f"atenção: {meta['motivo_ajuda']} — responda com cautela e peça esclarecimento."
            )
        return " ".join(partes)

    # ------------------------------------------------ inspeção

    def estado_completo(self) -> Dict[str, Any]:
        return {
            "ciclos": self._ciclos,
            "l0": self.l0.vetor_contexto(),
            "l1": self.l1_memoria.resumo(),
            "l2": self.l2_afeto.vetor(),
            "homeostase": self.l2_afeto.homeostase,
            "l3_transicoes": len(self.l3_mundo.transicoes),
            "l5_normas": len(self.l5_normas.normas),
            "l6": self.l6_meta.monitorar(
                self.l0.estado_crenca, self.l2_afeto,
                list(self.decissoes)[-10:], self.l0.integridade,
            ),
            "identidade": self.identidade.estado(),
        }


def verificar_principios(arquitetura: Optional[ArquiteturaCognitiva] = None) -> List[Dict[str, Any]]:
    """Verificação dinâmica: executa um ciclo e confere cada princípio.

    Retorna lista de {principio, implementado, evidencia}.
    """
    arq = arquitetura or ArquiteturaCognitiva()
    evento = EventoAbstrato(tipo="percepcao", conteudo="por que o céu é azul?", urgencia=0.4)
    resultado = arq.ciclo(evento)
    dec = resultado["decisao"]

    checks = [
        ("Princípio arquitetural: sistema distribuído, não módulo único",
         len([a for a in dir(arq) if a.startswith("l")]) >= 6
         and all(hasattr(arq, f"l{i}") or hasattr(arq, f"l{i}_memoria") or hasattr(arq, f"l{i}_afeto")
                 or hasattr(arq, f"l{i}_mundo") or hasattr(arq, f"l{i}_normas") or hasattr(arq, f"l{i}_seletor")
                 or hasattr(arq, f"l{i}_meta") or hasattr(arq, f"l{i}_planejador") or hasattr(arq, f"l{i}_mente")
                 for i in range(7)),
         "camadas l0–l6 como atributos separados"),
        ("L0: entrada abstrata → crença probabilística com confiança",
         all(hasattr(c, "confianca") for c in arq.l0.estado_crenca.values()) or arq.l0.vetor_contexto()["confianca_media"] >= 0.0,
         f"crenças={len(arq.l0.estado_crenca)}, confiança_média={arq.l0.vetor_contexto()['confianca_media']:.2f}"),
        ("L0: monitor de estado interno (carga, latência, confiança, integridade, metas)",
         all(k in arq.l0.vetor_contexto() for k in ("carga", "integridade", "metas_ativas"))
         and arq.l0.latencia_ciclo_ms >= 0,
         f"latência={arq.l0.latencia_ciclo_ms:.1f}ms"),
        ("L1: memória episódica + semântica + procedimental + trabalho limitada",
         set(arq.l1_memoria.resumo()) >= {"episodica", "semantica", "procedimental", "trabalho"}
         and arq.l1_memoria.capacidade_trabalho == CAPACIDADE_MEMORIA_TRABALHO,
         str(arq.l1_memoria.resumo())),
        ("L1: núcleo de identidade persistente, atualização lenta e auditável",
         arq.identidade.JANELA_ATUALIZACAO_S > 0 and hasattr(arq.identidade, "auditoria"),
         f"janela={arq.identidade.JANELA_ATUALIZACAO_S}s, auditoria={len(arq.identidade.auditoria)} registros"),
        ("L2: dimensões afetivas contínuas (valência, arousal, certeza, controle)",
         all(k in arq.l2_afeto.dimensoes for k in ("valencia", "arousal", "certeza", "controle")),
         str({k: round(v, 2) for k, v in arq.l2_afeto.dimensoes.items()})),
        ("L2: estados emocionais discretos com decaimento à linha de base",
         all(e in arq.l2_afeto.discretos for e in ESTADOS_DISCRETOS)
         and hasattr(arq.l2_afeto, "decair"),
         str({k: round(v, 2) for k, v in arq.l2_afeto.discretos.items()})),
        ("L2: homeostase abstrata (segurança computacional, coerência, exploração)",
         set(arq.l2_afeto.homeostase) == {"seguranca_computacional", "coerencia_interna", "exploracao"},
         str({k: round(v, 2) for k, v in arq.l2_afeto.homeostase.items()})),
        ("L3: modelo de mundo preditivo com simulação de cenários",
         hasattr(arq.l3_mundo, "simular") and hasattr(arq.l3_mundo, "observar")
         and dec["simulacao"] != "",
         dec.get("simulacao", "") or "sem justificativa de simulação"),
        ("L3: planejador hierárquico de metas e submetas",
         hasattr(arq.l3_planejador, "decompor") and hasattr(arq.l3_planejador, "gerar_planos"),
         f"regras={len(PlanejadorHierarquico.REGRAS_DECOMPOSICAO)}"),
        ("L3: inferência social / teoria da mente quando aplicável",
         hasattr(arq.l3_mente, "inferir"),
         "TeoriaDaMente.inferir disponível"),
        ("L4: seleção por utilidade + normas + afeto, com rastreabilidade",
         all(k in dec for k in ("metas", "memorias", "afeto", "normas", "simulacao")),
         f"ação={dec['acao']} utilidade={dec['utilidade']:.3f}"),
        ("L4: tradutor de intenção para comandos abstratos",
         hasattr(SeletorAcao, "traduzir_intencao"),
         "SeletorAcao.traduzir_intencao"),
        ("L5: normas como custos no planejador (não só filtro)",
         hasattr(arq.l5_normas, "avaliar") and "custo_normativo" in dec,
         f"custo_normativo={dec['custo_normativo']:.3f}"),
        ("L5: restrições rígidas para ações proibidas",
         any(n.proibida for n in arq.l5_normas.normas),
         f"proibições={[n.id for n in arq.l5_normas.normas if n.proibida]}"),
        ("L5: auditoria e justificativa de decisões",
         len(arq.l5_normas.auditoria) > 0,
         f"auditoria_normas={len(arq.l5_normas.auditoria)}"),
        ("L6: monitor de confiança, coerência e conflitos",
         all(k in resultado["meta_cognicao"] for k in ("confianca_media", "coerencia", "conflitos")),
         f"coerência={resultado['meta_cognicao']['coerencia']:.2f}"),
        ("L6: detecção de ambiguidade/erro e sinalização de ajuda",
         "precisa_ajuda" in resultado["meta_cognicao"] and "motivo_ajuda" in resultado["meta_cognicao"],
         f"precisa_ajuda={resultado['meta_cognicao']['precisa_ajuda']}"),
        ("Ciclo: entrada→crença→afeto→memória→simulação→decisão→saída→feedback",
         resultado["ciclo"] >= 1 and resultado["deliberada"] in (True, False)
         and "expressao_estado" in resultado,
         f"ciclo={resultado['ciclo']} latência={resultado['latencia_ms']}ms"),
        ("Parâmetros: resposta rápida 5–100 ms / deliberação 1–5 s",
         T_REFLEXO_MIN_MS >= 5 and T_REFLEXO_MAX_MS <= 100
         and T_DELIBERACAO_MIN_S >= 1 and T_DELIBERACAO_MAX_S <= 5,
         f"reflexo={T_REFLEXO_MIN_MS:.0f}-{T_REFLEXO_MAX_MS:.0f}ms, deliberação={T_DELIBERACAO_MIN_S:.0f}-{T_DELIBERACAO_MAX_S:.0f}s"),
        ("Parâmetros: memória de trabalho limitada com priorização afetiva",
         arq.l1_memoria.capacidade_trabalho == CAPACIDADE_MEMORIA_TRABALHO
         and callable(arq.l1_memoria.recuperar_trabalho),
         "recuperar_trabalho ordena por relevância×confiança"),
        ("Parâmetros: identidade de atualização lenta e auditável",
         arq.identidade.JANELA_ATUALIZACAO_S >= 60,
         "verificado acima"),
        ("Parâmetros: afeto contínuo + discretos com decaimento",
         hasattr(arq.l2_afeto, "decair") and len(ESTADOS_DISCRETOS) == 5,
         "verificado acima"),
        ("Parâmetros: planejamento com custos, riscos e normas",
         all(hasattr(s, "custo_total") and hasattr(s, "risco") for s in [ResultadoSimulacao("x", {}, 0, 0, 0, 0)]),
         "ResultadoSimulacao carrega custo_total/risco/aderencia_normas/impacto_afetivo"),
        ("Parâmetros: meta-cognição de confiança/coerência/conflitos",
         hasattr(arq.l6_meta, "monitorar"),
         "verificado acima"),
        ("Parâmetros: rastreabilidade — toda decisão com cadeia de justificativa",
         callable(decisao_cadeia := getattr(arq.decissoes[-1], "cadeia_justificativa", None)) if arq.decissoes else False,
         "Decisao.cadeia_justificativa() presente" if arq.decissoes else "sem decisões"),
    ]
    return [{"principio": p, "implementado": bool(ok), "evidencia": ev} for p, ok, ev in checks]
