"""Constantes e caminhos dos arquivos do assistente."""

from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent

CONFIG_ARQUIVO = RAIZ / "config.json"
ARQUIVO_APRENDIZADO = RAIZ / "aprendizado.json"
ARQUIVO_HISTORICO = RAIZ / "historico.json"
ARQUIVO_AVATAR = RAIZ / "avatar_config.json"

MAX_HISTORICO = 30
MAX_HISTORICO_DISCO = 200

CATEGORIAS_LISTA = [
    "tratamentos_de_sentimentos", "gostos", "desgostos",
    "sonhos_e_metas", "medos_e_preocupacoes", "outras_informacoes",
    "preferencias", "memorias_afetivas", "rotinas_e_habitos",
    "relacoes_significativas", "valores_e_crencas",
]
CATEGORIAS_DICT = ["identificacao", "comunicacao_e_estilo", "limites_e_seguranca"]

COLORS = {
    "bg": "#0e1621",
    "sidebar": "#111d2b",
    "panel": "#172436",
    "panel_light": "#1c2b3d",
    "input": "#213247",
    "text": "#edf3f8",
    "muted": "#94a3b4",
    "accent": "#9bbef8",
    "accent_strong": "#79a8ed",
    "user": "#2a3c52",
    "assistant": "#1a4c58",
    "border": "#29384a",
    "danger": "#e56b76",
    "timestamp": "#6c7c8d",
}
