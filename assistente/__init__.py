"""Alias do pacote legado ``assistente`` para os módulos do programa.

Os fontes foram organizados em dois lugares:

* raiz do projeto (módulos de interface e motor);
* ``rede_neural/`` (componentes de rede neural, aprendizado e sentidos).

Este pacote resolve os submódulos ``assistente.<modulo>`` procurando nos
dois diretórios, sem duplicar código, e coloca ``rede_neural/`` no
``sys.path`` para que os imports diretos continuem funcionando.
"""

from __future__ import annotations

import sys
from pathlib import Path

_RAIZ = Path(__file__).resolve().parent.parent
_REDE_NEURAL = _RAIZ / "rede_neural"

# Localizador de submódulos: primeiro a raiz, depois a rede neural.
__path__ = [str(_RAIZ)]
if _REDE_NEURAL.is_dir():
    __path__.append(str(_REDE_NEURAL))
    if str(_REDE_NEURAL) not in sys.path:
        sys.path.append(str(_REDE_NEURAL))


def __getattr__(nome: str):
    """API lazy legada: `from assistente import verificar_aprendizado_avancado`."""
    if nome == "verificar_aprendizado_avancado":
        from assistente.aprendizado_avancado import verificar_configuracao
        return verificar_configuracao
    raise AttributeError(f"módulo 'assistente' não possui '{nome}'")
