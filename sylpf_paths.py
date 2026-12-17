"""Paths shared by the local server and desktop entry point."""

from __future__ import annotations

import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


def diretorio_dados() -> Path:
    """Resolve the install-specific application data directory."""
    configurado = os.environ.get("SYLPF_DATA_DIR", "").strip()
    if configurado:
        return Path(configurado).expanduser().resolve()
    return BASE_DIR / "dados"


def diretorio_memorias(diretorio: str | Path | None = None) -> Path:
    """Resolve the dedicated folder used for Sylpf's personal memory files."""
    raiz = Path(diretorio).expanduser().resolve() if diretorio else diretorio_dados()
    return raiz / "memorias"
