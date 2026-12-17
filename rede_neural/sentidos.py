"""Camada de sentidos locais da SYLPF: ouvido (áudio) e olho (imagem).

Captura nativa é opcional e começa somente por chamada explícita. A captura
visual fornece uma fotografia e metadados; ela não faz reconhecimento de
objetos. A transcrição de fala continua sendo feita localmente pelo navegador.
"""

from __future__ import annotations

import atexit
import importlib.util
import shutil
import sys
import time
import threading
from pathlib import Path
from typing import Any


class SentidosSylpf:
    """Fachada para os sentidos auditivo e visual locais da SYLPF."""

    def __init__(self, diretorio_dados: str | Path):
        self.diretorio = Path(diretorio_dados).resolve() / "capturas"
        self.diretorio.mkdir(parents=True, exist_ok=True)
        self._media: Any = None
        self._gravando = False
        self._arquivo_audio: Path | None = None
        self._lock = threading.RLock()
        atexit.register(self.encerrar)

    def _obter_media(self):
        if self._media is None:
            from sylpf_native import SylpfNativeMedia

            self._media = SylpfNativeMedia()
        return self._media

    def get_status(self) -> dict[str, Any]:
        raiz = Path(__file__).resolve().parents[1]
        distrib = raiz / "native" / "dist"
        nativos_prontos = all(
            (distrib / nome).is_file()
            for nome in (
                "Sylpf.Audio.dll", "Sylpf.Video.dll",
                "Sylpf.Vision.dll", "Sylpf.Effects.dll",
            )
        ) and (distrib / "runtimes" / "win-x64" / "native").is_dir()
        if sys.platform.startswith("linux"):
            visao_pronta = importlib.util.find_spec("cv2") is not None
            audio_pronto = importlib.util.find_spec("sounddevice") is not None
            fala_pronta = shutil.which("espeak-ng") is not None or shutil.which("espeak") is not None
        elif sys.platform == "win32":
            visao_pronta = audio_pronto = fala_pronta = nativos_prontos
        else:
            visao_pronta = audio_pronto = fala_pronta = False
        return {
            "ouvidos": {
                "componente": "MicrophoneRecorder" if sys.platform == "win32" else "sounddevice/PortAudio",
                "captura_nativa_disponivel": audio_pronto,
                "ditado_local_implementado_na_interface": True,
                "gravar_fala_ate_silencio": audio_pronto,
                "gravando": self._gravando,
            },
            "olhos": {
                "componente": "WebcamCapture" if sys.platform == "win32" else "OpenCV/V4L2",
                "captura_nativa_disponivel": visao_pronta,
                "capturar_sequencia": visao_pronta,
                "interpretacao_semantica_de_imagem": False,
            },
            "fala_nativa": fala_pronta,
            "movimento": {"configurado": False, "ativacao_automatica": False},
            "capturas_locais": str(self.diretorio),
            "captura_automatica": False,
        }

    def iniciar_ouvidos(self, dispositivo: int = 0) -> dict[str, Any]:
        if isinstance(dispositivo, bool) or not isinstance(dispositivo, int) or dispositivo < 0:
            raise ValueError("O dispositivo de áudio deve ser um índice inteiro não negativo.")
        with self._lock:
            if self._gravando:
                raise RuntimeError("Os ouvidos da SYLPF já estão capturando áudio.")
            arquivo = self.diretorio / f"ouvidos_{time.time_ns()}.wav"
            self._obter_media().iniciar_gravacao(str(arquivo), dispositivo=dispositivo)
            self._arquivo_audio = arquivo
            self._gravando = True
            return {"gravando": True, "arquivo": str(arquivo)}

    def parar_ouvidos(self) -> dict[str, Any]:
        with self._lock:
            if not self._gravando or self._arquivo_audio is None:
                raise RuntimeError("Os ouvidos da SYLPF não estão capturando áudio.")
            arquivo = Path(self._obter_media().parar_gravacao())
            self._gravando = False
            self._arquivo_audio = None
            return {
                "gravando": False,
                "arquivo": str(arquivo),
                "bytes": arquivo.stat().st_size,
                "transcricao": "Use o ditado local do navegador para enviar a fala à conversa.",
            }

    def gravar_fala(self) -> dict[str, Any]:
        """Captura uma fala e para após silêncio, com limite de 30 segundos."""
        with self._lock:
            if self._gravando:
                raise RuntimeError("Encerre a gravação contínua antes de iniciar uma fala.")
            arquivo = self.diretorio / f"fala_{time.time_ns()}.wav"
            self._obter_media().gravar_ate_silencio(str(arquivo))
            return {
                "arquivo": str(arquivo),
                "bytes": arquivo.stat().st_size,
                "transcricao": "Áudio gravado localmente; use o ditado local do navegador para transcrevê-lo.",
            }

    def abrir_olhos(self, dispositivo: int = 0) -> dict[str, Any]:
        if isinstance(dispositivo, bool) or not isinstance(dispositivo, int) or dispositivo < 0:
            raise ValueError("O dispositivo de vídeo deve ser um índice inteiro não negativo.")
        with self._lock:
            arquivo = self.diretorio / f"olhos_{time.time_ns()}.jpg"
            media = self._obter_media()
            media.capturar_com_sensorial(str(arquivo), dispositivo=dispositivo)
            info = media.informacao_imagem(str(arquivo))
            return {
                "arquivo": str(arquivo),
                "largura": info["largura"],
                "altura": info["altura"],
                "canais": info["canais"],
                "interpretada": False,
                "detalhe": "Foto capturada localmente; reconhecimento visual ainda não está conectado.",
            }

    def capturar_sequencia(
        self, duracao_segundos: float = 5.0, fps: int = 5, dispositivo: int = 0
    ) -> dict[str, Any]:
        if isinstance(dispositivo, bool) or not isinstance(dispositivo, int) or dispositivo < 0:
            raise ValueError("O dispositivo de vídeo deve ser um índice inteiro não negativo.")
        pasta = self.diretorio / f"sequencia_{time.time_ns()}"
        with self._lock:
            quantidade = self._obter_media().capturar_sequencia(
                str(pasta), duracao_segundos, fps, dispositivo
            )
        return {
            "diretorio": str(pasta),
            "quadros": quantidade,
            "fps": fps,
            "duracao_segundos": float(duracao_segundos),
            "interpretada": False,
        }

    def falar(self, texto: str) -> dict[str, Any]:
        if not isinstance(texto, str) or not texto.strip() or len(texto) > 1000:
            raise ValueError("O texto para fala precisa ter de 1 a 1000 caracteres.")
        with self._lock:
            self._obter_media().falar_com_sensorial(texto)
        return {"falado": True, "caracteres": len(texto.strip())}

    def encerrar(self) -> None:
        with self._lock:
            if self._media is not None:
                try:
                    if self._gravando:
                        self._media.parar_gravacao()
                except Exception:
                    pass
                self._gravando = False
                self._arquivo_audio = None
                try:
                    self._media.encerrar()
                except Exception:
                    pass
                self._media = None
