"""Comando !refletir <texto>."""


def executar_reflexao(texto, personagem):
    """Registra uma reflexão e devolve a mensagem para o chat."""
    texto = (texto or "").strip()
    if not texto:
        return "Uso: !refletir <texto>"
    return personagem.adicionar_reflexao(texto)
