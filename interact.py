"""Ciclo de interação da Sylpf."""

from __future__ import annotations

import time
import sys
import logging
from typing import Optional

from rede_neural.Sentiment_inference import inferir_recompensa

logger = logging.getLogger("Sylpf")


def _resolver_episodio(sylpf):
    """Localiza a classe Episodio do motor, seja ele real ou um duplo de teste."""
    candidatos = []
    modulo_nome = getattr(sylpf.__class__, "__module__", "")
    if modulo_nome:
        candidatos.append(sys.modules.get(modulo_nome))
    candidatos.append(sys.modules.get("sylpf_ai"))
    candidatos.append(sys.modules.get("ia_sylpf"))
    if sylpf.memoria:
        candidatos.insert(0, sys.modules.get(type(sylpf.memoria[0]).__module__))
    for modulo in candidatos:
        if modulo is not None and hasattr(modulo, "Episodio"):
            return modulo.Episodio
    for modulo in list(sys.modules.values()):
        if modulo is not None and hasattr(modulo, "Episodio"):
            return modulo.Episodio
    raise RuntimeError("Não foi possível localizar a classe Episodio do motor.")


def interagir(
    sylpf,
    mensagem: str,
    recompensa: Optional[float] = None,
    usar_contexto: bool = True,
    salvar_automatico: bool = True,
    on_token=None,
) -> str:
    if not isinstance(mensagem, str) or not mensagem.strip():
        raise ValueError("A mensagem não pode estar vazia.")
    mensagem = mensagem.strip()

    agora = time.time()
    sylpf.estado.decair(max(0.0, agora - sylpf.estado.ultima_interacao))

    contexto = mensagem
    if usar_contexto:
        memoria_curta = getattr(sylpf, "memoria_curto_prazo", None) or []
        recentes = memoria_curta[-8:]
        contexto_anterior = "\n".join(
            f"Usuário: {item['entrada']}\nSylpf: {item['resposta']}"
            for item in recentes
            if isinstance(item, dict)
            and isinstance(item.get("entrada"), str)
            and isinstance(item.get("resposta"), str)
        )
        if contexto_anterior:
            contexto = contexto_anterior + "\nUsuário: " + mensagem

    recompensa_calculada = (
        inferir_recompensa(mensagem)
        if recompensa is None
        else float(recompensa)
    )
    intencao_feedback = "geral"
    sylpf.estado.reforcar(recompensa_calculada)

    if hasattr(sylpf, "consciencia") and sylpf.consciencia is not None:
        texto_mensagem = mensagem.lower()
        previsao = (
            sylpf.rede_neural.prever(mensagem)
            if getattr(sylpf, "rede_neural", None) is not None
            else {"intencao": "conversa_geral", "confianca": 0.0}
        )
        intencao = previsao["intencao"]
        intencao_feedback = str(intencao)
        urgente = any(
            termo in texto_mensagem
            for termo in ("urgente", "agora", "emergência", "emergencia")
        ) or intencao == "risco"
        analitico = any(
            termo in texto_mensagem
            for termo in ("analise", "análise", "lógica", "logica", "calcule")
        ) or intencao in {"pedido_pratico", "decisao"}
        criativo = any(
            termo in texto_mensagem
            for termo in ("crie", "imagine", "história", "historia", "ideia")
        )
        prioridade = 0.90 if urgente else (0.75 if analitico else 0.55)
        urgencia = 0.95 if urgente else (0.55 if intencao in {"ansiedade", "acolhimento"} else 0.30)
        sylpf.processar_consciencia(
            mensagem,
            contexto={
                "recompensa": recompensa_calculada,
                "intencao_classificada": intencao,
                "confianca_classificacao": previsao["confianca"],
            },
            prioridade=prioridade,
            urgencia=urgencia,
            confianca=previsao["confianca"],
        )
        if analitico:
            from rede_neural.consciencia_artificial_sylpf import EstadoConsciencia
            sylpf.consciencia.atualizar_estado(
                EstadoConsciencia.ANALITICO,
                "Pergunta exige raciocínio lógico",
            )
        elif criativo:
            from rede_neural.consciencia_artificial_sylpf import EstadoConsciencia
            sylpf.consciencia.atualizar_estado(
                EstadoConsciencia.CRIATIVO,
                "Pergunta exige geração criativa",
            )
        sylpf.consciencia.definir_foco(
            mensagem[:80],
            intencao=intencao,
        )

    organica = getattr(sylpf, "arquitetura_organica", None)
    if organica is not None:
        try:
            organica.processar_texto(
                mensagem,
                recompensa=recompensa_calculada,
                intencao=intencao_feedback,
            )
        except Exception:
            logger.warning("Arquitetura orgânica falhou.", exc_info=True)

    cognicao = getattr(sylpf, "cognicao", None)
    if cognicao is not None:
        try:
            from rede_neural.sylpf_arquitetura_cognitiva import EventoAbstrato
            texto_urg = mensagem.lower()
            urgencia_cognitiva = 0.95 if any(
                t in texto_urg for t in ("urgente", "agora", "emergência", "emergencia")
            ) else 0.4
            cognicao.ciclo(EventoAbstrato(
                tipo="percepcao",
                conteudo=mensagem,
                urgencia=urgencia_cognitiva,
            ))
            cognicao.feedback(recompensa_calculada)
        except Exception:
            logger.warning("Ciclo da arquitetura cognitiva falhou.", exc_info=True)

    if on_token is not None and hasattr(sylpf, "_gerar_stream"):
        resposta = sylpf._gerar_stream(contexto, on_token)
    else:
        resposta = sylpf._gerar(contexto)

    if hasattr(sylpf, "memoria_curto_prazo"):
        sylpf.memoria_curto_prazo.append(
            {
                "entrada": mensagem,
                "resposta": resposta,
                "recompensa": recompensa_calculada,
                "ts": agora,
            }
        )
        sylpf.memoria_curto_prazo = sylpf.memoria_curto_prazo[-100:]

    Episodio = _resolver_episodio(sylpf)
    sylpf.memoria.append(
        Episodio(
            entrada=mensagem,
            resposta=resposta,
            recompensa=recompensa_calculada,
            ts=agora,
        )
    )
    sylpf.memoria = sylpf.memoria[-sylpf.max_memoria:]
    sylpf.contador += 1

    aprendizado = getattr(sylpf, "aprendizado", None)
    if recompensa is not None and aprendizado is not None:
        aprendizado.append(
            {
                "tipo": "feedback",
                "entrada": mensagem,
                "resposta": resposta,
                "recompensa": recompensa_calculada,
                "ts": agora,
            }
        )
        evolucao = getattr(sylpf, "evolucao_aprendizado", None)
        if evolucao is not None:
            try:
                evolucao.registrar_feedback(recompensa_calculada, intencao_feedback)
            except Exception:
                logger.warning("Não foi possível persistir o feedback evolutivo.", exc_info=True)

    if salvar_automatico:
        sylpf.salvar()
        salvar_estruturas = getattr(sylpf, "salvar_estruturas_persistentes", None)
        if callable(salvar_estruturas):
            salvar_estruturas()

    return resposta
