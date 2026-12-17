"""Proteção da memória local e das conversas armazenadas pela SYLPF."""

from __future__ import annotations

import ctypes
import json
import os
import tempfile
import time
from ctypes import wintypes
from pathlib import Path
from typing import Any


_MAGIC = b"SYLPF-DPAPI-1\n"
_CRYPTPROTECT_UI_FORBIDDEN = 0x1


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def protecao_disponivel() -> bool:
    """A proteção DPAPI é ativada por padrão no Windows, para o usuário atual."""
    configuracao = os.environ.get("SYLPF_ENCRYPT_MEMORY", "").strip().lower()
    if configuracao in {"0", "false", "nao", "não", "off"}:
        return False
    return os.name == "nt"


def _dpapi(dados: bytes, descriptografar: bool = False) -> bytes:
    if os.name != "nt":
        raise OSError("A criptografia de arquivos SYLPF requer Windows DPAPI.")
    buffer = ctypes.create_string_buffer(dados)
    entrada = _DataBlob(
        len(dados), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte))
    )
    saida = _DataBlob()
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    if descriptografar:
        funcao = crypt32.CryptUnprotectData
        funcao.argtypes = [
            ctypes.POINTER(_DataBlob), ctypes.POINTER(wintypes.LPWSTR),
            ctypes.POINTER(_DataBlob), ctypes.c_void_p, ctypes.c_void_p,
            wintypes.DWORD, ctypes.POINTER(_DataBlob),
        ]
        ok = funcao(
            ctypes.byref(entrada), None, None, None, None,
            _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(saida),
        )
    else:
        funcao = crypt32.CryptProtectData
        funcao.argtypes = [
            ctypes.POINTER(_DataBlob), wintypes.LPCWSTR,
            ctypes.POINTER(_DataBlob), ctypes.c_void_p, ctypes.c_void_p,
            wintypes.DWORD, ctypes.POINTER(_DataBlob),
        ]
        ok = funcao(
            ctypes.byref(entrada), "SYLPF local memory", None, None, None,
            _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(saida),
        )
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(saida.pbData, saida.cbData)
    finally:
        kernel32.LocalFree.argtypes = [ctypes.c_void_p]
        kernel32.LocalFree(saida.pbData)


def serializar_seguro(valor: Any) -> bytes:
    dados = json.dumps(valor, ensure_ascii=False, indent=2).encode("utf-8")
    if protecao_disponivel():
        return _MAGIC + _dpapi(dados)
    return dados


def ler_json(caminho: str | Path) -> Any:
    bruto = Path(caminho).read_bytes()
    if bruto.startswith(_MAGIC):
        bruto = _dpapi(bruto[len(_MAGIC):], descriptografar=True)
    return json.loads(bruto.decode("utf-8"))


def arquivo_protegido(caminho: str | Path) -> bool:
    try:
        with Path(caminho).open("rb") as arquivo:
            return arquivo.read(len(_MAGIC)) == _MAGIC
    except OSError:
        return False


def proteger_arquivo_existente(caminho: str | Path) -> bool:
    """Migra um JSON legado para DPAPI sem alterar seu conteúdo lógico."""
    destino = Path(caminho)
    if not protecao_disponivel() or not destino.is_file() or arquivo_protegido(destino):
        return False
    valor = ler_json(destino)
    salvar_json(destino, valor)
    return True


def substituir_arquivo_seguro(origem: str | Path, destino: str | Path) -> None:
    """Substitui um arquivo atomicamente e repete bloqueios transitórios."""
    origem_path, destino_path = Path(origem), Path(destino)
    for tentativa in range(8):
        try:
            os.replace(origem_path, destino_path)
            return
        except PermissionError:
            if tentativa == 7:
                raise
            time.sleep(0.1 * (tentativa + 1))


def salvar_json(caminho: str | Path, valor: Any) -> None:
    """Grava atomicamente; no Windows, protege os bytes com DPAPI do usuário."""
    destino = Path(caminho)
    destino.parent.mkdir(parents=True, exist_ok=True)
    dados = serializar_seguro(valor)
    temporario: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=destino.parent, prefix=destino.name + ".",
            suffix=".tmp", delete=False,
        ) as arquivo:
            temporario = arquivo.name
            arquivo.write(dados)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        substituir_arquivo_seguro(temporario, destino)
    finally:
        if temporario and os.path.exists(temporario):
            os.unlink(temporario)


def status_seguranca(diretorio_dados: str | Path) -> dict[str, Any]:
    pasta = Path(diretorio_dados).resolve()
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        protegido = serializar_seguro({"verificacao": "SYLPF"}).startswith(_MAGIC)
        motivo = "Criptografia DPAPI vinculada à conta Windows atual." if protegido else (
            "DPAPI não disponível; arquivos JSON permanecem legíveis nesta plataforma."
        )
    except OSError as erro:
        protegido = False
        motivo = f"Não foi possível verificar a proteção local: {erro}"
    return {
        "protecao_ativa": protegido,
        "mecanismo": "Windows DPAPI (usuário atual)" if protegido else "sem criptografia em repouso",
        "memoria_local": str(pasta),
        "observacao": motivo,
    }
