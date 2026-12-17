"""Migração do schema antigo de aprendizado para o formato atual."""


def aplicar_migracoes(usuario):
    """Ajusta chaves legadas no dicionário do usuário, no lugar."""
    if not isinstance(usuario, dict):
        return usuario

    migracoes = {"medos_e_preocupações": "medos_e_preocupacoes"}
    for antigo, novo in migracoes.items():
        if antigo not in usuario:
            continue
        valor = usuario.pop(antigo)
        if novo not in usuario:
            usuario[novo] = valor
            continue
        destino = usuario[novo]
        if isinstance(destino, list) and isinstance(valor, list):
            for item in valor:
                if item not in destino:
                    destino.append(item)
        elif isinstance(destino, dict) and isinstance(valor, dict):
            for chave, item in valor.items():
                destino.setdefault(chave, item)

    nome = usuario.get("nome")
    identificacao = usuario.get("identificacao")
    if isinstance(nome, str) and nome and isinstance(identificacao, dict):
        if not identificacao.get("nome"):
            identificacao["nome"] = nome
        del usuario["nome"]

    return usuario
