"""Comando !aprender <categoria> [chave] <valor>."""

import json


def _parse_valor(texto):
    try:
        return json.loads(texto)
    except (json.JSONDecodeError, TypeError):
        return texto


def executar_aprender(resto, personagem):
    """Registra um aprendizado e devolve a mensagem para o chat."""
    partes = (resto or "").split(" ", 1)
    if len(partes) < 2 or not partes[0] or not partes[1].strip():
        return "Uso: !aprender <categoria> <valor>"

    categoria, resto_valor = partes[0], partes[1].strip()
    usuario = personagem.banco_aprendizado.get("usuario", {})
    if categoria not in usuario:
        return "Categoria inválida. Use !ajuda para ver as disponíveis."

    if isinstance(usuario[categoria], dict):
        sub = resto_valor.split(" ", 1)
        if len(sub) < 2 or not sub[1].strip():
            return (
                f"Para '{categoria}' use: "
                f"!aprender {categoria} <chave> <valor>"
            )
        chave, valor = sub[0], _parse_valor(sub[1].strip())
        return personagem.adicionar_aprendizado(categoria, valor, chave=chave)

    return personagem.adicionar_aprendizado(categoria, _parse_valor(resto_valor))
