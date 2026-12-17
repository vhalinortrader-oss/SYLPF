"""Monta o pacote distribuível da SYLPF em ``dist/SYLPF-Setup``.

Uso:
    python montar_programa.py          # gera a pasta dist/SYLPF-Setup
    python montar_programa.py --zip    # também gera dist/SYLPF-Setup.zip

O pacote contém somente os arquivos necessários para instalar e executar o
programa, mais o instalador. A memória do usuário nunca é incluída.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import zipfile
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent
SAIDA = BASE / "dist" / "SYLPF-Setup"

# Mantido em sincronia com a lista $files de instalador_sylpf.ps1.
ARQUIVOS = [
    "sylpf.ai.py",
    "sylph.py",
    "sylph.bat",
    "sylpf_server.py",
    "sylpf_web.py",
    "sylpf_pesquisa_web.py",
    "sylpf_paths.py",
    "sylpf_native.py",
    "sylpf_linux_media.py",
    "sylpf_seguranca.py",
    "sylpf_defcom.py",
    "sylpf_config.json",
    "interact.py",
    "ia_sylpf.py",
    "effects_integracao_sylpf.py",
    "requirements-sylpf.txt",
    "requirements-sylpf.lock",
    "requirements-sylpf-media.txt",
    "instalador_sylpf.ps1",
    "Desinstalar_SYLPF.ps1",
    "Desinstalar_SYLPF.bat",
    "Instalar_SYLPF.bat",
    "LEIA-ME-INSTALACAO.md",
]

DIRETORIOS = ["effects", "model", "avatar", "rede_neural"]
DIRETORIO_NATIVE = BASE / "native" / "dist"


def copiar(origem: Path, destino: Path) -> None:
    destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(origem, destino)


def montar(destino: Path = SAIDA) -> list[str]:
    """Copia o conjunto mínimo do programa para ``destino``."""
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)

    erros = []
    for nome in ARQUIVOS:
        origem = BASE / nome
        if not origem.is_file():
            erros.append(f"arquivo ausente na origem: {nome}")
            continue
        copiar(origem, destino / nome)

    ignorar = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache")
    # model/ pode conter memórias e dados pessoais em JSON; nunca entram no pacote.
    ignorar_dados = shutil.ignore_patterns(
        "__pycache__", "*.pyc", ".pytest_cache", "*.json", "*.bak"
    )

    for nome in DIRETORIOS:
        origem = BASE / nome
        if origem.is_dir():
            regra = ignorar_dados if nome == "model" else ignorar
            shutil.copytree(origem, destino / nome, ignore=regra)
        else:
            erros.append(f"diretório ausente na origem: {nome}")

    if DIRETORIO_NATIVE.is_dir():
        shutil.copytree(DIRETORIO_NATIVE, destino / "native" / "dist",
                        ignore=ignorar)

    manifesto = [
        "SYLPF — pacote de instalação",
        f"Gerado em: {datetime.now().isoformat(timespec='seconds')}",
        f"Arquivos copiados: {len(ARQUIVOS)} + diretórios {', '.join(DIRETORIOS)}",
        "",
        "Para instalar: execute Instalar_SYLPF.bat (duplo clique).",
        "Memória e dados pessoais NÃO fazem parte deste pacote.",
    ]
    (destino / "MANIFESTO.txt").write_text("\n".join(manifesto), encoding="utf-8")
    return erros


def zipar(pasta: Path) -> Path:
    destino_zip = pasta.parent / f"{pasta.name}.zip"
    with zipfile.ZipFile(destino_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for arquivo in sorted(pasta.rglob("*")):
            if arquivo.is_file():
                zf.write(arquivo, arquivo.relative_to(pasta.parent))
    return destino_zip


def main() -> int:
    parser = argparse.ArgumentParser(description="Monta o pacote distribuível SYLPF")
    parser.add_argument("--zip", action="store_true", help="gera também o .zip")
    parser.add_argument("--saida", type=Path, default=SAIDA, help="pasta de saída")
    args = parser.parse_args()

    erros = montar(args.saida)
    if erros:
        for erro in erros:
            print(f"ERRO: {erro}", file=sys.stderr)
        return 1

    total = sum(1 for p in args.saida.rglob("*") if p.is_file())
    print(f"Pacote montado em: {args.saida} ({total} arquivos)")
    if args.zip:
        print(f"Zip gerado em: {zipar(args.saida)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
