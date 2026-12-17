"""Backend Linux de câmera, áudio, imagens e fala da SYLPF.

Requer opencv-python-headless, sounddevice e um backend ALSA/PulseAudio.
Capturas só começam quando um método explícito é chamado.
"""

from __future__ import annotations

import math
import shutil
import subprocess
import threading
import time
import wave
from pathlib import Path
from typing import Any


def _sounddevice():
    try:
        import sounddevice as sd
    except ImportError as exc:
        raise RuntimeError(
            "Áudio indisponível. Instale as dependências com "
            "`python -m pip install -r requirements-sylpf-linux.txt` e "
            "`sudo apt install libportaudio2`."
        ) from exc
    return sd


def _cv2():
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError(
            "Visão indisponível. Instale as dependências com "
            "`python -m pip install -r requirements-sylpf-linux.txt`."
        ) from exc
    return cv2


class SylpfLinuxMedia:
    """API compatível com a fachada SylpfNativeMedia usada pelo servidor."""

    SAMPLE_RATE = 44_100
    CHANNELS = 1
    MAX_UTTERANCE_SECONDS = 30

    def __init__(self) -> None:
        self._stream: Any = None
        self._wave: wave.Wave_write | None = None
        self._recording_path: str | None = None
        self._record_lock = threading.RLock()

    @staticmethod
    def listar_microfones() -> list[str]:
        sd = _sounddevice()
        try:
            devices = sd.query_devices()
        except Exception as exc:
            raise RuntimeError(f"Não foi possível consultar dispositivos de áudio: {exc}") from exc
        return [
            f"{index}: {device['name']}"
            for index, device in enumerate(devices)
            if int(device.get("max_input_channels", 0)) > 0
        ]

    def iniciar_gravacao(
        self, caminho_saida: str, dispositivo: int = 0,
        taxa_amostragem: int = SAMPLE_RATE, canais: int = CHANNELS,
    ) -> None:
        if not 8_000 <= taxa_amostragem <= 192_000 or not 1 <= canais <= 2:
            raise ValueError("Taxa ou quantidade de canais de áudio inválida.")
        destino = Path(caminho_saida).expanduser().resolve()
        destino.parent.mkdir(parents=True, exist_ok=True)
        with self._record_lock:
            if self._stream is not None:
                raise RuntimeError("Já existe uma gravação de áudio em andamento.")
            sd = _sounddevice()
            arquivo = wave.open(str(destino), "wb")
            arquivo.setnchannels(canais)
            arquivo.setsampwidth(2)
            arquivo.setframerate(taxa_amostragem)

            def receber(indata, frames, timing, status):
                del frames, timing
                if status:
                    # O callback não deve lançar exceções para o PortAudio.
                    pass
                with self._record_lock:
                    if self._wave is not None:
                        self._wave.writeframesraw(indata.tobytes())

            stream = None
            try:
                self._wave = arquivo
                self._recording_path = str(destino)
                stream = sd.InputStream(
                    samplerate=taxa_amostragem, channels=canais, dtype="int16",
                    device=dispositivo, callback=receber,
                )
                stream.start()
                self._stream = stream
            except Exception as exc:
                self._stream = None
                self._wave = None
                self._recording_path = None
                if stream is not None:
                    try:
                        stream.close()
                    except Exception:
                        pass
                arquivo.close()
                raise RuntimeError(f"Não foi possível iniciar o microfone: {exc}") from exc

    def parar_gravacao(self) -> str:
        with self._record_lock:
            if self._stream is None or self._wave is None or self._recording_path is None:
                raise RuntimeError("Não há gravação de áudio em andamento.")
            stream, arquivo, caminho = self._stream, self._wave, self._recording_path
            self._stream = self._wave = self._recording_path = None
        # stop/close pode aguardar o callback; não segure o lock que ele usa.
        try:
            try:
                stream.stop()
            finally:
                stream.close()
        finally:
            arquivo.close()
            return caminho

    def gravar_ate_silencio(
        self, caminho_saida: str, limiar_db: float = -40.0,
        silencio_segundos: float = 1.5, duracao_maxima: float = MAX_UTTERANCE_SECONDS,
    ) -> str:
        if not -100.0 <= limiar_db <= 0.0:
            raise ValueError("O limiar de silêncio deve estar entre -100 e 0 dB.")
        if not 0 < silencio_segundos <= duracao_maxima <= self.MAX_UTTERANCE_SECONDS:
            raise ValueError("Durações inválidas; o limite máximo é 30 segundos.")
        sd = _sounddevice()
        destino = Path(caminho_saida).expanduser().resolve()
        destino.parent.mkdir(parents=True, exist_ok=True)
        chunks: list[bytes] = []
        silent_for = 0.0
        saw_speech = False
        started = time.monotonic()
        chunk_seconds = 0.1
        try:
            while time.monotonic() - started < duracao_maxima:
                samples = sd.rec(
                    int(self.SAMPLE_RATE * chunk_seconds), samplerate=self.SAMPLE_RATE,
                    channels=1, dtype="int16",
                )
                sd.wait()
                raw = samples.tobytes()
                chunks.append(raw)
                rms = math.sqrt(sum(sample * sample for sample in samples[:, 0]) / max(1, len(samples)))
                db = 20.0 * math.log10((rms / 32768.0) + 1e-12)
                if db >= limiar_db:
                    saw_speech = True
                    silent_for = 0.0
                elif saw_speech:
                    silent_for += chunk_seconds
                    if silent_for >= silencio_segundos:
                        break
        except Exception as exc:
            raise RuntimeError(f"Falha ao gravar fala pelo microfone: {exc}") from exc
        if not chunks:
            raise RuntimeError("O microfone não retornou áudio.")
        with wave.open(str(destino), "wb") as arquivo:
            arquivo.setnchannels(1)
            arquivo.setsampwidth(2)
            arquivo.setframerate(self.SAMPLE_RATE)
            arquivo.writeframes(b"".join(chunks))
        return str(destino)

    @staticmethod
    def capturar_com_sensorial(
        caminho_saida: str, dispositivo: int = 0,
        largura: int = 1280, altura: int = 720,
    ) -> str:
        cv2 = _cv2()
        destino = Path(caminho_saida).expanduser().resolve()
        destino.parent.mkdir(parents=True, exist_ok=True)
        captura = cv2.VideoCapture(dispositivo, cv2.CAP_V4L2)
        try:
            if not captura.isOpened():
                raise RuntimeError(f"Não foi possível abrir a câmera {dispositivo}.")
            captura.set(cv2.CAP_PROP_FRAME_WIDTH, largura)
            captura.set(cv2.CAP_PROP_FRAME_HEIGHT, altura)
            ok, quadro = captura.read()
            if not ok or quadro is None:
                raise RuntimeError("A câmera abriu, mas não forneceu um quadro.")
            if not cv2.imwrite(str(destino), quadro):
                raise RuntimeError(f"Não foi possível salvar a captura em {destino}.")
        finally:
            captura.release()
        return str(destino)

    @staticmethod
    def capturar_sequencia(
        diretorio_saida: str, duracao_segundos: float = 5.0,
        fps: int = 5, dispositivo: int = 0,
    ) -> int:
        if not 0.1 <= float(duracao_segundos) <= 30.0 or not 1 <= fps <= 10:
            raise ValueError("Duração deve ser 0,1–30 s e a taxa 1–10 fps.")
        cv2 = _cv2()
        pasta = Path(diretorio_saida).expanduser().resolve()
        pasta.mkdir(parents=True, exist_ok=True)
        captura = cv2.VideoCapture(dispositivo, cv2.CAP_V4L2)
        quantidade = 0
        proximo = time.monotonic()
        fim = proximo + float(duracao_segundos)
        try:
            if not captura.isOpened():
                raise RuntimeError(f"Não foi possível abrir a câmera {dispositivo}.")
            while time.monotonic() < fim:
                ok, quadro = captura.read()
                if ok and quadro is not None:
                    nome = pasta / f"quadro_{quantidade:05d}.jpg"
                    if cv2.imwrite(str(nome), quadro):
                        quantidade += 1
                proximo += 1.0 / fps
                time.sleep(max(0.0, min(proximo - time.monotonic(), fim - time.monotonic())))
        finally:
            captura.release()
        if quantidade == 0:
            raise RuntimeError("A câmera não forneceu quadros durante a sequência.")
        return quantidade

    @staticmethod
    def falar_com_sensorial(texto: str) -> None:
        if not isinstance(texto, str) or not texto.strip() or len(texto) > 1000:
            raise ValueError("O texto de fala precisa ter de 1 a 1000 caracteres.")
        engine = shutil.which("espeak-ng") or shutil.which("espeak")
        if not engine:
            raise RuntimeError("Instale o sintetizador de voz com `sudo apt install espeak-ng`.")
        try:
            subprocess.run([engine, texto.strip()], check=True, timeout=60)
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError(f"Não foi possível sintetizar a fala: {exc}") from exc

    @staticmethod
    def informacao_imagem(caminho: str) -> dict[str, int | str]:
        cv2 = _cv2()
        destino = Path(caminho).expanduser().resolve()
        imagem = cv2.imread(str(destino), cv2.IMREAD_UNCHANGED)
        if imagem is None:
            raise ValueError(f"Não foi possível abrir a imagem: {destino}")
        altura, largura = imagem.shape[:2]
        canais = 1 if imagem.ndim == 2 else int(imagem.shape[2])
        return {"largura": largura, "altura": altura, "canais": canais, "caminho": str(destino)}

    @staticmethod
    def redimensionar_imagem(caminho_entrada: str, caminho_saida: str, largura: int, altura: int) -> str:
        if largura <= 0 or altura <= 0 or largura > 16_384 or altura > 16_384:
            raise ValueError("Dimensões inválidas para redimensionamento.")
        cv2 = _cv2()
        imagem = cv2.imread(str(Path(caminho_entrada).expanduser().resolve()), cv2.IMREAD_UNCHANGED)
        if imagem is None:
            raise ValueError("Não foi possível abrir a imagem de entrada.")
        destino = Path(caminho_saida).expanduser().resolve()
        destino.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(destino), cv2.resize(imagem, (largura, altura))):
            raise RuntimeError("Não foi possível salvar a imagem redimensionada.")
        return str(destino)

    @staticmethod
    def converter_para_cinza(caminho_entrada: str, caminho_saida: str) -> str:
        cv2 = _cv2()
        imagem = cv2.imread(str(Path(caminho_entrada).expanduser().resolve()), cv2.IMREAD_UNCHANGED)
        if imagem is None:
            raise ValueError("Não foi possível abrir a imagem de entrada.")
        if imagem.ndim == 3:
            codigo = cv2.COLOR_BGRA2GRAY if imagem.shape[2] == 4 else cv2.COLOR_BGR2GRAY
            imagem = cv2.cvtColor(imagem, codigo)
        destino = Path(caminho_saida).expanduser().resolve()
        destino.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(destino), imagem):
            raise RuntimeError("Não foi possível salvar a imagem em tons de cinza.")
        return str(destino)

    @staticmethod
    def ajustar_brilho_contraste(
        caminho_entrada: str, caminho_saida: str, contraste: float = 1.0, brilho: int = 0,
    ) -> str:
        if not 0 <= contraste <= 3 or not -100 <= brilho <= 100:
            raise ValueError("Contraste ou brilho fora do intervalo permitido.")
        cv2 = _cv2()
        imagem = cv2.imread(str(Path(caminho_entrada).expanduser().resolve()), cv2.IMREAD_UNCHANGED)
        if imagem is None:
            raise ValueError("Não foi possível abrir a imagem de entrada.")
        destino = Path(caminho_saida).expanduser().resolve()
        destino.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(destino), cv2.convertScaleAbs(imagem, alpha=contraste, beta=brilho)):
            raise RuntimeError("Não foi possível salvar a imagem processada.")
        return str(destino)

    @staticmethod
    def desfocar(caminho_entrada: str, caminho_saida: str, tamanho_kernel: int = 9) -> str:
        if tamanho_kernel < 3 or tamanho_kernel > 101 or tamanho_kernel % 2 == 0:
            raise ValueError("O kernel deve ser ímpar e estar entre 3 e 101.")
        cv2 = _cv2()
        imagem = cv2.imread(str(Path(caminho_entrada).expanduser().resolve()), cv2.IMREAD_UNCHANGED)
        if imagem is None:
            raise ValueError("Não foi possível abrir a imagem de entrada.")
        destino = Path(caminho_saida).expanduser().resolve()
        destino.parent.mkdir(parents=True, exist_ok=True)
        if not cv2.imwrite(str(destino), cv2.GaussianBlur(imagem, (tamanho_kernel, tamanho_kernel), 0)):
            raise RuntimeError("Não foi possível salvar a imagem desfocada.")
        return str(destino)

    def encerrar(self) -> None:
        with self._record_lock:
            if self._stream is not None:
                self.parar_gravacao()
