"""Integração opcional com as bibliotecas de mídia .NET da SYLPF."""

from __future__ import annotations

import os
import struct
import sys
import threading
from pathlib import Path
from typing import Any


_BASE_DIR = Path(__file__).resolve().parent
_ASSEMBLY_DIR = _BASE_DIR / "native" / "dist"
_NATIVE_DLL_DIR = _ASSEMBLY_DIR / "runtimes" / "win-x64" / "native"
_LOAD_LOCK = threading.Lock()
_MEDIA_TYPES: dict[str, Any] | None = None
_DLL_DIRECTORY: Any = None


def _carregar_tipos() -> dict[str, Any]:
    global _DLL_DIRECTORY, _MEDIA_TYPES
    if _MEDIA_TYPES is not None:
        return _MEDIA_TYPES

    with _LOAD_LOCK:
        if _MEDIA_TYPES is not None:
            return _MEDIA_TYPES
        if sys.platform != "win32" or struct.calcsize("P") != 8:
            raise OSError("As bibliotecas de mídia da SYLPF exigem Windows x64.")

        assemblies = (
            "Sylpf.Audio.dll",
            "Sylpf.Vision.dll",
            "Sylpf.Effects.dll",
            "Sylpf.Video.dll",
        )
        ausentes = [name for name in assemblies if not (_ASSEMBLY_DIR / name).is_file()]
        if not _NATIVE_DLL_DIR.is_dir():
            ausentes.append("runtimes\\win-x64\\native")
        if ausentes:
            raise FileNotFoundError(
                "Bibliotecas .NET ausentes em "
                f"'{_ASSEMBLY_DIR}'. Compile-as com native\\build_media.ps1. "
                f"Ausentes: {', '.join(ausentes)}"
            )
        _DLL_DIRECTORY = os.add_dll_directory(str(_NATIVE_DLL_DIR))

        try:
            from pythonnet import load

            load("coreclr")
            import clr
        except (ImportError, RuntimeError) as error:
            raise RuntimeError(
                "Não foi possível iniciar o .NET no Python. Instale as "
                "dependências de requirements-sylpf-media.txt e o runtime .NET 10."
            ) from error

        for assembly_path in sorted(_ASSEMBLY_DIR.glob("*.dll")):
            if not assembly_path.name.startswith("Sylpf."):
                clr.AddReference(str(assembly_path))
        for assembly in assemblies:
            clr.AddReference(str(_ASSEMBLY_DIR / assembly))

        from Sylpf.Audio import MicrophoneRecorder
        from Sylpf.Effects import ImageEffects
        from Sylpf.Sensory import (
            AudioSensor,
            Direction,
            MotionCommand,
            NullMotionController,
            Sensorial,
            SerialMotionController,
            VisionSensor,
            WindowsSpeech,
        )
        from Sylpf.Video import WebcamCapture
        from Sylpf.Vision import ImageProcessor

        _MEDIA_TYPES = {
            "MicrophoneRecorder": MicrophoneRecorder,
            "WebcamCapture": WebcamCapture,
            "ImageProcessor": ImageProcessor,
            "ImageEffects": ImageEffects,
            "Sensorial": Sensorial,
            "VisionSensor": VisionSensor,
            "AudioSensor": AudioSensor,
            "WindowsSpeech": WindowsSpeech,
            "SerialMotionController": SerialMotionController,
            "NullMotionController": NullMotionController,
            "Direction": Direction,
            "MotionCommand": MotionCommand,
        }
        return _MEDIA_TYPES


class SylpfNativeMedia:
    """Fachada Python para captura e processamento local de mídia."""

    def __new__(cls):
        if sys.platform.startswith("linux"):
            from sylpf_linux_media import SylpfLinuxMedia

            return SylpfLinuxMedia()
        return super().__new__(cls)

    def __init__(self) -> None:
        types = _carregar_tipos()
        self._recorder = types["MicrophoneRecorder"]()
        self._webcam = types["WebcamCapture"]
        self._images = types["ImageProcessor"]
        self._effects = types["ImageEffects"]

    @staticmethod
    def listar_microfones() -> list[str]:
        types = _carregar_tipos()
        return [str(device) for device in types["MicrophoneRecorder"].GetDevices()]

    def iniciar_gravacao(
        self,
        caminho_saida: str,
        dispositivo: int = 0,
        taxa_amostragem: int = 44100,
        canais: int = 1,
    ) -> None:
        self._recorder.StartRecording(
            caminho_saida,
            dispositivo,
            taxa_amostragem,
            canais,
        )

    def parar_gravacao(self) -> str:
        return str(self._recorder.StopRecording())

    def capturar_webcam(
        self,
        caminho_saida: str,
        dispositivo: int = 0,
        largura: int = 1280,
        altura: int = 720,
    ) -> str:
        return str(
            self._webcam.CapturePhoto(
                caminho_saida,
                dispositivo,
                largura,
                altura,
            )
        )

    def capturar_com_sensorial(self, caminho_saida: str, dispositivo: int = 0) -> str:
        """Captura um quadro pela fachada unificada Sensorial.Ver."""
        types = _carregar_tipos()
        visao = types["VisionSensor"](dispositivo)
        sentidos = types["Sensorial"](visao, None, None, None)
        try:
            return str(sentidos.Ver(caminho_saida))
        finally:
            sentidos.Dispose()

    def gravar_ate_silencio(self, caminho_saida: str) -> str:
        """Usa Sensorial.Ouvir: grava uma fala e encerra após silêncio ou 30 s."""
        types = _carregar_tipos()
        audicao = types["AudioSensor"]()
        sentidos = types["Sensorial"](None, audicao, None, None)
        try:
            return str(sentidos.Ouvir(caminho_saida))
        finally:
            sentidos.Dispose()

    def capturar_sequencia(
        self,
        diretorio_saida: str,
        duracao_segundos: float = 5.0,
        fps: int = 5,
        dispositivo: int = 0,
    ) -> int:
        if not 0.1 <= float(duracao_segundos) <= 30.0:
            raise ValueError("A sequência deve durar entre 0,1 e 30 segundos.")
        if isinstance(fps, bool) or not 1 <= fps <= 10:
            raise ValueError("A taxa deve estar entre 1 e 10 quadros por segundo.")
        types = _carregar_tipos()
        from System import TimeSpan

        visao = types["VisionSensor"](dispositivo)
        sentidos = types["Sensorial"](visao, None, None, None)
        try:
            return int(sentidos.Ver(TimeSpan.FromSeconds(float(duracao_segundos)), diretorio_saida, fps))
        finally:
            sentidos.Dispose()

    def falar_com_sensorial(self, texto: str) -> None:
        if not isinstance(texto, str) or not texto.strip() or len(texto) > 1000:
            raise ValueError("O texto de fala precisa ter de 1 a 1000 caracteres.")
        types = _carregar_tipos()
        fala = types["WindowsSpeech"]()
        sentidos = types["Sensorial"](None, None, fala, None)
        try:
            sentidos.Falar(texto.strip())
        finally:
            sentidos.Dispose()

    def informacao_imagem(self, caminho: str) -> dict[str, int | str]:
        info = self._images.GetInformation(caminho)
        return {
            "largura": int(info.Width),
            "altura": int(info.Height),
            "canais": int(info.Channels),
            "caminho": str(info.FilePath),
        }

    def redimensionar_imagem(
        self,
        caminho_entrada: str,
        caminho_saida: str,
        largura: int,
        altura: int,
    ) -> str:
        return str(
            self._images.Resize(
                caminho_entrada,
                caminho_saida,
                largura,
                altura,
            )
        )

    def converter_para_cinza(self, caminho_entrada: str, caminho_saida: str) -> str:
        return str(
            self._images.ConvertToGrayscale(caminho_entrada, caminho_saida)
        )

    def ajustar_brilho_contraste(
        self,
        caminho_entrada: str,
        caminho_saida: str,
        contraste: float = 1.0,
        brilho: int = 0,
    ) -> str:
        return str(
            self._effects.AdjustBrightnessAndContrast(
                caminho_entrada,
                caminho_saida,
                contraste,
                brilho,
            )
        )

    def desfocar(
        self,
        caminho_entrada: str,
        caminho_saida: str,
        tamanho_kernel: int = 9,
    ) -> str:
        return str(
            self._effects.Blur(
                caminho_entrada,
                caminho_saida,
                tamanho_kernel,
            )
        )

    def encerrar(self) -> None:
        self._recorder.Dispose()
