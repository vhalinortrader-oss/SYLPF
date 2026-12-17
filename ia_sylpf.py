"""Motor local de conversa da Sylpf — shim de compatibilidade.

O motor canônico é `sylpf.ai.py` (carregado pelo servidor e pelos demais
módulos). Este módulo apenas reexporta seus símbolos para manter válidos os
imports legados ``from assistente.ia_sylpf import InteligenciaSylpf``.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_CANONICO = "sylpf_ai"
_PATH = Path(__file__).resolve().with_name("sylpf.ai.py")

_mod = sys.modules.get(_CANONICO)
if _mod is None:
    _spec = importlib.util.spec_from_file_location(_CANONICO, _PATH)
    if _spec is None or _spec.loader is None:
        raise RuntimeError("Não foi possível carregar o motor canônico sylpf.ai.py.")
    _mod = importlib.util.module_from_spec(_spec)
    sys.modules[_CANONICO] = _mod
    _spec.loader.exec_module(_mod)

InteligenciaSylpf = _mod.InteligenciaSylpf
EstadoAfetivo = _mod.EstadoAfetivo
Episodio = _mod.Episodio
SEP = _mod.SEP
_FRASES_CARINHO = _mod._FRASES_CARINHO
_gerar_modelo_qwen = _mod._gerar_modelo_qwen
_gerar_modelo_openai = _mod._gerar_modelo_openai
_normalizar_texto = _mod.InteligenciaSylpf._normalizar_texto

__all__ = [
    "InteligenciaSylpf",
    "EstadoAfetivo",
    "Episodio",
    "SEP",
    "_FRASES_CARINHO",
    "_gerar_modelo_qwen",
    "_gerar_modelo_openai",
]
