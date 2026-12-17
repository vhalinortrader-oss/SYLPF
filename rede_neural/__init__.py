"""Rede neural e subsistemas cognitivos da SYLPF.

Este pacote reúne os componentes de inteligência artificial do programa:
classificador de intenções (PyTorch), aprendizado profundo, evolução de
aprendizado, consciência artificial, arquitetura cognitiva L0–L6, sentidos e
integrações de modelos/efeitos.

``montar_rede_neural(motor)`` instancia todos os subsistemas disponíveis e
devolve um dicionário ``nome -> componente`` para o motor assumir.
"""

from __future__ import annotations

import logging
from typing import Any, Dict

logger = logging.getLogger("sylpf.rede_neural")


def montar_rede_neural(motor: Any) -> Dict[str, Any]:
    """Instancia a rede neural completa e devolve os componentes do motor.

    Cada subsistema é opcional: falhas de importação ou configuração viram
    ``None`` + warning, nunca derrubam a inicialização do motor.
    """
    componentes: Dict[str, Any] = {
        "aprendizado_profundo": None,
        "rede_neural": None,
        "consciencia": None,
        "integracao_modelos": None,
        "integracao_effects": None,
        "cognicao": None,
        "arquitetura_organica": None,
    }
    config = getattr(motor, "config", {}) or {}
    memoria_dir = motor.memoria_dir
    recursos = motor.diretorio_recursos

    try:
        from effects_integracao_sylpf import IntegracaoEffectsSylpf
        componentes["integracao_effects"] = IntegracaoEffectsSylpf(
            diretorio_effects=str(recursos / "effects")
        )
        componentes["integracao_effects"].salvar_manifesto(
            str(motor.dir / "sylpf_effects_manifest.json")
        )
    except Exception as erro:
        logger.warning("Integração de efeitos indisponível: %s", erro)

    try:
        from .model_integracao_sylpf import IntegracaoModelosSylpf
        componentes["integracao_modelos"] = IntegracaoModelosSylpf(
            diretorio_modelos=str(recursos / "model")
        )
        componentes["integracao_modelos"].salvar_manifesto(
            str(motor.dir / "sylpf_model_manifest.json")
        )
    except Exception as erro:
        logger.warning("Integração de modelos indisponível: %s", erro)

    consciencia_config = config.get("consciencia_artificial", {})
    if consciencia_config.get("habilitada", True):
        try:
            from .consciencia_artificial_sylpf import (
                ConscienciaArtificial,
                TipoPerfilPersonalidade,
            )
            identidade = config.get("identidade", {})
            componentes["consciencia"] = ConscienciaArtificial(
                nome=identidade.get("nome", "Sylpf"),
                nivel_inicial=consciencia_config.get("nivel_inicial", 0.5),
                perfil=TipoPerfilPersonalidade(
                    consciencia_config.get("perfil", "equilibrado")
                ),
            )
        except (ImportError, TypeError, ValueError) as erro:
            logger.warning("Consciência artificial indisponível: %s", erro)

    cognicao_config = config.get("arquitetura_cognitiva", {})
    if cognicao_config.get("habilitada", True):
        try:
            from .sylpf_arquitetura_cognitiva import ArquiteturaCognitiva
            identidade = config.get("identidade", {})
            personalidade = config.get("personalidade", {})
            componentes["cognicao"] = ArquiteturaCognitiva(
                nome=str(identidade.get("nome", "Sylpf")),
                proposito=str(identidade.get("proposito", "")),
                valores=[
                    str(v) for v in personalidade.get("valores", [])
                    if isinstance(v, str)
                ],
            )
        except Exception as erro:
            logger.warning("Arquitetura cognitiva indisponível: %s", erro)

    organica_config = config.get("arquitetura_organica", {})
    if organica_config.get("habilitada", True):
        try:
            from .arquitetura_organica import ArquiteturaOrganica
            componentes["arquitetura_organica"] = ArquiteturaOrganica(
                num_neuronios_inicial=int(organica_config.get("neuronios", 2000)),
                num_sinapses_iniciais=int(organica_config.get("sinapses", 4000)),
            )
            componentes["arquitetura_organica"].iniciar_ciclo_autonomo(
                intervalo_segundos=float(organica_config.get("intervalo_ciclo", 2.0))
            )
        except Exception as erro:
            logger.warning("Arquitetura orgânica indisponível: %s", erro)

    try:
        from .aprendizado_profundo_sylpf import (
            AprendizadoProfundo,
            RedeNeuralIntencoes,
        )
        componentes["aprendizado_profundo"] = AprendizadoProfundo(
            device="auto",
            diretorio=str(memoria_dir),
        )
        componentes["rede_neural"] = RedeNeuralIntencoes(diretorio=memoria_dir)
    except Exception as erro:
        logger.warning("Aprendizado profundo indisponível: %s", erro)

    return componentes


__all__ = ["montar_rede_neural"]
