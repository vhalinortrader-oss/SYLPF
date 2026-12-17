"""Utilitário de diagnóstico da SYLPF: ``python sylph.py doctor``."""

from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


def _mac_microphone_status() -> tuple[str, str]:
    """Consulta o TCC sem solicitar acesso ao microfone."""
    swift = shutil.which("swift")
    if not swift:
        return "unknown", "Swift não está instalado; estado de privacidade não consultado."

    source = r'''
import AVFoundation
switch AVCaptureDevice.authorizationStatus(for: .audio) {
case .authorized: print("authorized")
case .denied: print("denied")
case .restricted: print("restricted")
case .notDetermined: print("not_determined")
@unknown default: print("unknown")
}
'''
    try:
        result = subprocess.run(
            [swift, "-e", source], capture_output=True, text=True, timeout=20, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return "unknown", f"Não foi possível consultar o estado de privacidade: {exc}"
    if result.returncode != 0:
        detail = result.stderr.strip().splitlines()[-1:] or ["erro do Swift"]
        return "unknown", detail[0]

    status = result.stdout.strip().lower()
    explanations = {
        "authorized": "A permissão de microfone foi concedida.",
        "denied": "A permissão foi negada; habilite Microfone nos Ajustes do Sistema.",
        "restricted": "O macOS restringe o acesso ao microfone neste dispositivo/conta.",
        "not_determined": "A permissão ainda não foi solicitada; a consulta não exibiu prompt.",
    }
    return (status if status in explanations else "unknown",
            explanations.get(status, "O macOS retornou um estado de permissão desconhecido."))


def microphone_diagnostic(system: str | None = None) -> dict[str, Any]:
    """Retorna diagnóstico sem abrir o microfone nem solicitar permissão."""
    current = (system or platform.system()).lower()
    if current == "darwin":
        status, detail = _mac_microphone_status()
        return {"status": status, "detail": detail, "permission_prompted": False}

    if current == "windows":
        return {
            "status": "not_checked",
            "detail": "Este diagnóstico não abre o microfone; valide os dispositivos pelo app SYLPF.",
            "permission_prompted": False,
        }
    if current == "linux":
        try:
            import sounddevice as sd
            devices = sd.query_devices()
            inputs = [device for device in devices if int(device.get("max_input_channels", 0)) > 0]
            if inputs:
                return {
                    "status": "available",
                    "detail": f"{len(inputs)} dispositivo(s) de entrada encontrado(s); captura não iniciada.",
                    "permission_prompted": False,
                }
            return {
                "status": "no_device",
                "detail": "PortAudio iniciou, mas não encontrou microfone de entrada.",
                "permission_prompted": False,
            }
        except ImportError:
            status, detail = "missing_dependency", "sounddevice não está instalado no ambiente Python."
        except Exception as exc:
            status, detail = "audio_backend_error", f"PortAudio não consultou os dispositivos: {exc}"
        return {"status": status, "detail": detail, "permission_prompted": False}

    return {"status": "unsupported", "detail": f"Sistema não reconhecido: {current}",
            "permission_prompted": False}


def camera_diagnostic() -> dict[str, Any]:
    if platform.system().lower() != "linux":
        return {"status": "not_checked", "detail": "Inventário V4L2 disponível somente no Linux."}
    devices = sorted(Path("/dev").glob("video[0-9]*"))
    usable = [str(device) for device in devices if device.exists() and os.access(device, os.R_OK | os.W_OK)]
    if usable:
        return {"status": "available", "devices": usable}
    if devices:
        return {"status": "permission_denied", "devices": [str(device) for device in devices],
                "detail": "Dispositivo encontrado sem acesso de leitura/escrita para este usuário."}
    return {"status": "no_device", "devices": [], "detail": "Nenhum /dev/videoN encontrado."}


def doctor() -> int:
    report = {
        "program": "SYLPF",
        "platform": f"{platform.system()} {platform.release()}",
        "python": platform.python_version(),
        "microphone": microphone_diagnostic(),
        "camera": camera_diagnostic(),
        "speech_engine": shutil.which("espeak-ng") or shutil.which("espeak"),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if report["microphone"]["status"] in {"missing_dependency", "audio_backend_error"} else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sylph", description="Ferramentas locais da SYLPF")
    parser.add_argument("command", choices=("doctor",), help="executar diagnóstico local")
    args = parser.parse_args(argv)
    if args.command == "doctor":
        return doctor()
    return 2


if __name__ == "__main__":
    sys.exit(main())
