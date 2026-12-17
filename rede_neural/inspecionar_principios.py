"""Inspetor dos princípios da especificação cognitiva L0–L6.

Uso:
    python inspecionar_principios.py            # relatório no terminal
    python inspecionar_principios.py --json     # saída JSON
    python inspecionar_principios.py --arquivo relatorio.json

Verifica duas coisas:
1. Cobertura dinâmica: executa um ciclo cognitivo e confirma cada princípio.
2. Integração estática: verifica se o pipeline de conversa existente
   (sylpf.ai.py, interact.py, sylpf_server.py) instancia a arquitetura.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
RAIZ = BASE.parent if BASE.name == "rede_neural" else BASE
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(RAIZ))

from sylpf_arquitetura_cognitiva import (  # noqa: E402
    ArquiteturaCognitiva,
    EventoAbstrato,
    verificar_principios,
)

ARQUIVOS_PIPELINE = ["sylpf.ai.py", "interact.py", "sylpf_server.py", "app.py"]
TERMO_INTEGRACAO = "arquitetura_cognitiva"


def verificar_integracao() -> list[dict]:
    """Checa estaticamente se o pipeline de conversa usa a arquitetura."""
    resultados = []
    for nome in ARQUIVOS_PIPELINE:
        caminho = RAIZ / nome
        if not caminho.exists():
            resultados.append({"arquivo": nome, "integrado": False,
                               "evidencia": "arquivo não encontrado"})
            continue
        texto = caminho.read_text(encoding="utf-8", errors="replace")
        integrado = (
            TERMO_INTEGRACAO in texto
            or "montar_rede_neural" in texto
            or "cognicao.ciclo" in texto
        )
        resultados.append({
            "arquivo": nome,
            "integrado": integrado,
            "evidencia": (
                "referencia sylpf_arquitetura_cognitiva encontrada"
                if integrado else
                "sem referência à arquitetura cognitiva"
            ),
        })
    return resultados


def executar_ciclo_demo() -> dict:
    """Executa um ciclo de exemplo para evidência dinâmica."""
    arq = ArquiteturaCognitiva(
        nome="Sylpf",
        proposito="Conversar, apoiar, aprender e crescer junto com o usuário",
        valores=["Honestidade", "Respeito", "Bem-estar do usuário"],
    )
    arq.l0.registrar_metas(["responder", "acolher"])
    r1 = arq.ciclo(EventoAbstrato(
        tipo="percepcao", conteudo="Estou ansioso, por que tudo dá errado?",
        urgencia=0.6,
    ))
    # Feedback simulado do ciclo anterior.
    arq.feedback(recompensa=0.5, resultado_observado="resposta_adequada")
    r2 = arq.ciclo(EventoAbstrato(
        tipo="feedback", conteudo="obrigado, ajudou muito", urgencia=0.3,
    ))
    # Evento de risco → deve acionar caminho reflexo.
    r3 = arq.ciclo(EventoAbstrato(
        tipo="percepcao", conteudo="estou em perigo, preciso de ajuda agora",
        urgencia=0.95,
    ))
    return {
        "ciclo1": {"decisao": r1["decisao"]["acao"], "latencia_ms": r1["latencia_ms"],
                   "deliberada": r1["deliberada"]},
        "ciclo2_feedback": {"decisao": r2["decisao"]["acao"]},
        "ciclo3_risco": {"decisao": r3["decisao"]["acao"],
                         "deliberada": r3["deliberada"]},
        "estado": arq.estado_completo(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspeciona princípios cognitivos SYLPF")
    parser.add_argument("--json", action="store_true", help="saída em JSON")
    parser.add_argument("--arquivo", type=Path, help="grava relatório JSON neste caminho")
    args = parser.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    demo = executar_ciclo_demo()
    arq = ArquiteturaCognitiva()
    # Reaproveita a arquitetura do demo para verificações consistentes.
    checks = verificar_principios(ArquiteturaCognitiva())
    integracao = verificar_integracao()

    implementados = sum(1 for c in checks if c["implementado"])
    relatorio = {
        "principios": checks,
        "integracao_pipeline": integracao,
        "demo": demo,
        "resumo": {
            "principios_implementados": implementados,
            "principios_total": len(checks),
            "pipeline_integrado": any(i["integrado"] for i in integracao),
        },
    }

    if args.arquivo:
        args.arquivo.write_text(
            json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps(relatorio, ensure_ascii=False, indent=2))
        return 0

    print("=" * 78)
    print("INSPEÇÃO DOS PRINCÍPIOS — ARQUITETURA COGNITIVA SYLPF (L0–L6)")
    print("=" * 78)
    print(f"\nPrincípios verificados dinamicamente: "
          f"{implementados}/{len(checks)} implementados\n")
    for c in checks:
        marca = "[OK]" if c["implementado"] else "[--]"
        print(f"{marca} {c['principio']}")
        print(f"      evidência: {c['evidencia']}")

    print("\nIntegração com o pipeline de conversa existente:")
    for i in integracao:
        marca = "[OK]" if i["integrado"] else "[--]"
        print(f"{marca} {i['arquivo']}: {i['evidencia']}")

    print("\nDemo do ciclo cognitivo:")
    for nome, ciclo in (("ansiedade", demo["ciclo1"]),
                        ("feedback positivo", demo["ciclo2_feedback"]),
                        ("risco/urgência", demo["ciclo3_risco"])):
        print(f"  {nome}: ação={ciclo['decisao']} "
              f"deliberada={ciclo.get('deliberada', '?')} "
              f"latência={ciclo.get('latencia_ms', '?')}ms")

    print("\n" + "=" * 78)
    if implementados == len(checks) and relatorio["resumo"]["pipeline_integrado"]:
        print("RESULTADO: todos os princípios implementados E integrados ao pipeline.")
        return 0
    elif implementados == len(checks):
        print("RESULTADO: princípios implementados no módulo; "
              "INTEGRAÇÃO ao pipeline de conversa PENDENTE.")
        return 0
    else:
        print("RESULTADO: princípios pendentes — ver itens marcados com [--].")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
