"""Análise local e leve de feedback textual."""

import re


def inferir_recompensa(texto: str) -> float:
    if not isinstance(texto, str):
        return 0.0

    texto = texto.lower().strip()
    if not texto:
        return 0.0

    positivas = (
        r"\b(perfeito|excelente|ótimo|otimo|bom|adorei|amei|"
        r"obrigad[oa]|valeu|acertou|correto|isso|gosto)\b"
    )
    negativas = (
        r"\b(péssimo|pessimo|ruim|odeio|detesto|errado|incorreto|"
        r"não ajudou|nao ajudou|não gostei|nao gostei|parar)\b"
    )

    positivas_encontradas = re.findall(positivas, texto)
    negativas_encontradas = re.findall(negativas, texto)
    recompensa = 0.45 * len(positivas_encontradas) - 0.65 * len(negativas_encontradas)
    return max(-1.0, min(1.0, recompensa))


def _inferir_recompensa(texto: str) -> float:
    return inferir_recompensa(texto)
