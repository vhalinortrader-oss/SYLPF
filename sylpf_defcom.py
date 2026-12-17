"""DefCom: verificações defensivas locais e limitadas para a Sylpf."""

from __future__ import annotations

import shutil
import socket
import subprocess
from typing import Any


FERRAMENTAS_DEFENSIVAS = {
    "nmap": "inventário de portas, limitado neste módulo a 127.0.0.1",
    "lynis": "auditoria de configuração Linux; apenas detectado, não executado",
    "clamscan": "verificação antimalware; apenas detectado, não executado",
    "fail2ban-client": "estado de bloqueio de tentativas no Linux; apenas detectado",
}


def _distros_wsl() -> list[str]:
    wsl = shutil.which("wsl.exe") or shutil.which("wsl")
    if not wsl:
        return []
    try:
        resultado = subprocess.run(
            [wsl, "--list", "--quiet"], capture_output=True, timeout=4, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if resultado.returncode != 0:
        return []
    bruto = resultado.stdout
    codificacao = "utf-16le" if b"\x00" in bruto[:80] else "utf-8"
    texto = bruto.decode(codificacao, errors="replace").replace("\x00", "")
    return [linha.strip() for linha in texto.splitlines() if linha.strip()]


def _ferramentas_kali_wsl(distro: str | None) -> set[str]:
    if not distro:
        return set()
    wsl = shutil.which("wsl.exe") or shutil.which("wsl")
    if not wsl:
        return set()
    verificacao = (
        'for t in nmap lynis clamscan fail2ban-client; '
        'do command -v "$t" >/dev/null 2>&1 && echo "$t"; done'
    )
    try:
        resultado = subprocess.run(
            [wsl, "-d", distro, "--", "sh", "-lc", verificacao],
            capture_output=True, timeout=8, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return set()
    bruto = resultado.stdout
    codificacao = "utf-16le" if b"\x00" in bruto[:80] else "utf-8"
    texto = bruto.decode(codificacao, errors="replace").replace("\x00", "")
    return set(texto.split()) & set(FERRAMENTAS_DEFENSIVAS)


def _porta_local_aberta(porta: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", porta), timeout=0.5):
            return True
    except OSError:
        return False


def _enderecos_escutando(porta: int) -> list[str]:
    netstat = shutil.which("netstat")
    if not netstat:
        return []
    try:
        resultado = subprocess.run(
            [netstat, "-ano"], capture_output=True, text=True,
            timeout=3, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    encontrados: list[str] = []
    for linha in resultado.stdout.splitlines():
        if "LISTENING" not in linha.upper():
            continue
        partes = linha.split()
        if len(partes) < 4:
            continue
        endereco = partes[1]
        if endereco.rsplit(":", 1)[-1] == str(porta):
            encontrados.append(endereco)
    return sorted(set(encontrados))


def verificar_defesas(porta_sylpf: int = 8000, porta_ollama: int = 11434) -> dict[str, Any]:
    distros = _distros_wsl()
    kali = next((nome for nome in distros if "kali" in nome.lower()), None)
    ferramentas_kali = _ferramentas_kali_wsl(kali)
    ferramentas = {
        nome: {
            "disponivel": shutil.which(nome) is not None or nome in ferramentas_kali,
            "localizado_no_kali_wsl": nome in ferramentas_kali,
            "uso": descricao,
        }
        for nome, descricao in FERRAMENTAS_DEFENSIVAS.items()
    }
    listeners = {
        str(porta): _enderecos_escutando(porta)
        for porta in (porta_sylpf, porta_ollama)
    }
    avisos = []
    for porta, enderecos in listeners.items():
        if any(
            endereco.rsplit(":", 1)[0].strip("[]") in {"0.0.0.0", "::", "*"}
            for endereco in enderecos
        ):
            avisos.append(f"A porta {porta} parece aceitar conexões de outras interfaces.")

    return {
        "escopo": "Somente esta máquina; nenhuma rede externa foi varrida.",
        "sylpf_local_ativa": _porta_local_aberta(porta_sylpf),
        "ollama_local_ativa": _porta_local_aberta(porta_ollama),
        "listeners_detectados": listeners,
        "ferramentas_kali_disponiveis": ferramentas,
        "distros_wsl": distros,
        "kali_linux_no_wsl": any("kali" in nome.lower() for nome in distros),
        "avisos": avisos,
        "scan_local_disponivel": ferramentas["nmap"]["disponivel"],
    }


def verificar_portas_locais() -> dict[str, Any]:
    """Executa Nmap apenas no loopback e apenas nas portas da própria SYLPF/Ollama."""
    executavel = shutil.which("nmap")
    if not executavel:
        return {"executado": False, "error": "Nmap não está instalado ou não está no PATH."}
    comando = [executavel, "-sT", "-Pn", "-p", "8000,11434", "127.0.0.1"]
    try:
        resultado = subprocess.run(
            comando, capture_output=True, text=True, timeout=20, check=False,
        )
    except subprocess.TimeoutExpired:
        return {"executado": False, "error": "A verificação local excedeu 20 segundos."}
    except OSError as erro:
        return {"executado": False, "error": str(erro)}
    saida = resultado.stdout[-8000:]
    return {
        "executado": resultado.returncode == 0,
        "alvo_fixo": "127.0.0.1",
        "portas": [8000, 11434],
        "codigo_saida": resultado.returncode,
        "relatorio": saida or resultado.stderr[-2000:],
    }
