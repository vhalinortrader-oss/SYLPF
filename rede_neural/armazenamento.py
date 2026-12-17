"""Leitura e gravação dos JSON do projeto."""

import json
from copy import deepcopy
from datetime import datetime


def carregar_json(caminho, padrao=None):
    if caminho.exists():
        try:
            with open(caminho, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            print(f"[aviso] Falha ao ler {caminho}: {e}. Usando padrão.")
    return deepcopy(padrao) if padrao is not None else {}


def salvar_json(caminho, dados):
    try:
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
        return True
    except OSError as e:
        print(f"[erro] Falha ao salvar {caminho}: {e}")
        return False


def formatar_timestamp(iso):
    try:
        return datetime.fromisoformat(iso).strftime("%H:%M")
    except (ValueError, TypeError):
        return ""
