"""
Sylpf Sistema Sensorial v1.0
================================
Sistema sensorial completo para ai_geral:
- Câmera como olhos (OpenCV)
- Microfone como ouvidos (PyAudio/SoundDevice)
- Auto-falantes como voz (pyttsx3/gTTS)
- Detecção automática de dispositivos
- Processamento de entrada sensorial
- Síntese de fala
- Análise de áudio e vídeo

@module sensorial
@author Sylpf Team
@version 1.0.0
@since 2023-04-01
"""

import numpy as np
from typing import Dict, List, Any, Optional, Tuple, Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from collections import deque
import importlib
import math
import threading
import time
import platform
import subprocess
import base64
import io

# Imports opcionais com fallback
cv2: Any = None
pyaudio: Any = None
sd: Any = None
sf: Any = None
pyttsx3: Any = None
gTTS: Any = None
Image: Any = None
librosa: Any = None
_GTTS_ENGINE = object()
OPENCV_AVAILABLE = False
PYAUDIO_AVAILABLE = False
SOUNDDEVICE_AVAILABLE = False
PYTTSX3_AVAILABLE = False
GTTS_AVAILABLE = False
PIL_AVAILABLE = False
LIBROSA_AVAILABLE = False

# Tentar importar OpenCV para visão
try:
    cv2 = importlib.import_module("cv2")
    OPENCV_AVAILABLE = True
except ImportError:
    pass

# Tentar importar PyAudio para áudio
try:
    pyaudio = importlib.import_module("pyaudio")
    PYAUDIO_AVAILABLE = True
except ImportError:
    pass

# Tentar importar SoundDevice como alternativa
try:
    sd = importlib.import_module("sounddevice")
    sf = importlib.import_module("soundfile")
    SOUNDDEVICE_AVAILABLE = True
except ImportError:
    pass

# Tentar importar pyttsx3 para fala local
try:
    pyttsx3 = importlib.import_module("pyttsx3")
    PYTTSX3_AVAILABLE = True
except ImportError:
    pass

# Tentar importar gTTS para fala online
try:
    gTTS = importlib.import_module("gtts").gTTS
    GTTS_AVAILABLE = True
except ImportError:
    pass

# Tentar importar PIL para processamento de imagem
try:
    Image = importlib.import_module("PIL.Image")
    PIL_AVAILABLE = True
except ImportError:
    pass

# Tentar importar librosa para análise de áudio
try:
    librosa = importlib.import_module("librosa")
    LIBROSA_AVAILABLE = True
except ImportError:
    pass


class TipoSensor(Enum):
    """Tipos de sensores disponíveis"""
    CAMERA = "camera"           # Visão
    MICROFONE = "microfone"     # Audição
    AUTO_FALANTE = "auto_falante"  # Fala/Voz
    TOQUE = "toque"             # Haptic (futuro)
    MOVIMENTO = "movimento"     # Aceleração/Giro (futuro)


class EstadoSensor(Enum):
    """Estados de um sensor"""
    INATIVO = "inativo"
    INICIALIZANDO = "inicializando"
    ATIVO = "ativo"
    CAPTURANDO = "capturando"
    REPRODUZINDO = "reproduzindo"
    ERRO = "erro"
    PAUSADO = "pausado"


class QualidadeVideo(Enum):
    """Qualidades de vídeo disponíveis"""
    BAIXA = (320, 240, 15)
    MEDIA = (640, 480, 30)
    ALTA = (1280, 720, 30)
    FULL_HD = (1920, 1080, 30)
    
    def __init__(self, largura: int, altura: int, fps: int):
        self.largura = largura
        self.altura = altura
        self.fps = fps


class QualidadeAudio(Enum):
    """Qualidades de áudio disponíveis"""
    BAIXA = (8000, 8, 1)       # 8kHz, 8bit, mono
    MEDIA = (16000, 16, 1)     # 16kHz, 16bit, mono
    ALTA = (44100, 16, 2)      # 44.1kHz, 16bit, stereo
    CD = (44100, 24, 2)        # 44.1kHz, 24bit, stereo
    
    def __init__(self, taxa_amostragem: int, bits: int, canais: int):
        self.taxa_amostragem = taxa_amostragem
        self.bits = bits
        self.canais = canais


@dataclass
class DispositivoSensor:
    """Representação de um dispositivo sensorial"""
    id: str
    nome: str
    tipo: TipoSensor
    indice: int
    esta_disponivel: bool = True
    estado: EstadoSensor = EstadoSensor.INATIVO
    capacidades: Dict[str, Any] = field(default_factory=dict)
    driver: str = "desconhecido"
    caminho_dispositivo: Optional[str] = None
    
    def __str__(self) -> str:
        status = "✓" if self.esta_disponivel else "✗"
        return f"[{status}] {self.nome} ({self.tipo.value}) - {self.estado.value}"


@dataclass
class FrameCapturado:
    """Frame de vídeo capturado"""
    dados: np.ndarray
    timestamp: str
    largura: int
    altura: int
    taxa_fps: float
    dispositivo_id: str
    formato: str = "bgr"
    
    @property
    def tamanho_bytes(self) -> int:
        return self.dados.nbytes if self.dados is not None else 0
    
    def para_rgb(self) -> Optional[np.ndarray]:
        """Converter para RGB se necessário"""
        if self.formato == "bgr" and self.dados is not None:
            return (
                cv2.cvtColor(self.dados, cv2.COLOR_BGR2RGB)
                if OPENCV_AVAILABLE and cv2 is not None
                else None
            )
        return self.dados
    
    def para_base64(self) -> str:
        """Converter frame para string base64"""
        if self.dados is None:
            return ""
        try:
            if OPENCV_AVAILABLE and cv2 is not None:
                sucesso, buffer = cv2.imencode('.jpg', self.dados)
                if not sucesso:
                    return ""
                return base64.b64encode(buffer).decode('utf-8')
        except Exception:
            pass
        return ""


@dataclass
class AmostraAudio:
    """Amostra de áudio capturada"""
    dados: np.ndarray
    timestamp: str
    taxa_amostragem: int
    canais: int
    duracao_segundos: float
    dispositivo_id: str
    volume_medio: float = 0.0
    
    def __post_init__(self):
        if self.dados is not None and len(self.dados) > 0:
            self.volume_medio = float(np.abs(self.dados).mean())


@dataclass
class ReconhecimentoVisual:
    """Resultado de reconhecimento visual"""
    tipo: str  # "rosto", "objeto", "texto", "movimento"
    confianca: float
    localizacao: Optional[Tuple[int, int, int, int]] = None  # x, y, w, h
    descricao: str = ""
    dados_adicionais: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AnaliseAudio:
    """Análise de áudio capturado"""
    tem_voz: bool
    volume: float
    frequencia_dominante: Optional[float] = None
    pitch: Optional[float] = None
    ruido_estimado: float = 0.0
    transcrição: Optional[str] = None
    sentimento_vocal: Optional[str] = None  # "calmo", "agitado", "feliz", "triste"


class SistemaSensorial:
    """
    Sistema sensorial completo da VHALINOR ai_geral.
    
    Simula os sentidos humanos através de hardware:
    - Olhos: Câmeras (visão)
    - Ouvidos: Microfones (audição)
    - Voz: Auto-falantes (fala)
    """
    
    def __init__(self, detectar_automaticamente: bool = False):
        self.nome = "VHALINOR Sensorial"
        self.versao = "6.0.0"
        
        # Dispositivos detectados
        self.dispositivos: Dict[str, DispositivoSensor] = {}
        self.dispositivos_por_tipo: Dict[TipoSensor, List[str]] = {
            TipoSensor.CAMERA: [],
            TipoSensor.MICROFONE: [],
            TipoSensor.AUTO_FALANTE: []
        }
        
        # Estado atual
        self.camera_ativa: Optional[str] = None
        self.microfone_ativo: Optional[str] = None
        self.auto_falante_ativo: Optional[str] = None
        
        # Captura em andamento
        self._captura_video_ativa = False
        self._captura_audio_ativa = False
        self._thread_captura: Optional[threading.Thread] = None
        
        # Buffers
        self.buffer_frames: deque = deque(maxlen=30)  # ~1 segundo a 30fps
        self.buffer_audio: deque = deque(maxlen=10)   # ~1 segundo de áudio
        
        # Engines
        self._engine_fala: Any = None
        self._captura_opencv = None
        self._stream_audio = None
        self._qualidade_audio = QualidadeAudio.ALTA
        self._duracao_chunk = 0.5
        
        # Callbacks
        self._on_frame: List[Callable[[FrameCapturado], None]] = []
        self._on_audio: List[Callable[[AmostraAudio], None]] = []
        self._on_fala_concluida: List[Callable[[str], None]] = []
        
        # Métricas
        self.frames_capturados = 0
        self.amostras_audio_capturadas = 0
        self.falas_reproduzidas = 0
        
        if detectar_automaticamente:
            self._detectar_todos_dispositivos()
    
    def _detectar_todos_dispositivos(self):
        """Detectar todos os dispositivos sensoriais disponíveis na máquina"""
        self._detectar_cameras()
        self._detectar_microfones()
        self._detectar_auto_falantes()

    def detectar_dispositivos(self) -> List[DispositivoSensor]:
        """Detectar dispositivos sob demanda, sem manter resultados duplicados."""
        if self.camera_ativa or self.microfone_ativo or self.auto_falante_ativo:
            raise RuntimeError(
                "Desative os sensores ativos antes de detectar dispositivos."
            )

        self.dispositivos.clear()
        for dispositivos in self.dispositivos_por_tipo.values():
            dispositivos.clear()
        self._detectar_todos_dispositivos()
        return self.listar_dispositivos()
    
    def _detectar_cameras(self):
        """Detectar câmeras disponíveis na máquina"""
        if not OPENCV_AVAILABLE or cv2 is None:
            return
        
        indice = 0
        max_cameras = 10
        
        while indice < max_cameras:
            cap = None
            try:
                cap = cv2.VideoCapture(indice)
                if cap.isOpened():
                    # Obter informações da câmera
                    largura = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                    altura = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                    fps = cap.get(cv2.CAP_PROP_FPS)
                    
                    dispositivo = DispositivoSensor(
                        id=f"cam_{indice}",
                        nome=f"Câmera {indice} ({largura}x{altura}@{fps:.0f}fps)",
                        tipo=TipoSensor.CAMERA,
                        indice=indice,
                        esta_disponivel=True,
                        estado=EstadoSensor.INATIVO,
                        capacidades={
                            "largura": largura,
                            "altura": altura,
                            "fps": fps,
                            "formatos": ["MJPG", "YUY2", "RGB"]
                        },
                        driver="OpenCV/DirectShow" if platform.system() == "Windows" else "Video4Linux2"
                    )
                    
                    self.dispositivos[dispositivo.id] = dispositivo
                    self.dispositivos_por_tipo[TipoSensor.CAMERA].append(dispositivo.id)
                    
                indice += 1
            except Exception:
                break
            finally:
                if cap is not None:
                    cap.release()
        
    
    def _detectar_cameras_sistema(self):
        """Detectar câmeras via comandos do sistema operacional"""
        sistema = platform.system()
        cameras_encontradas = []
        
        try:
            if sistema == "Windows":
                # Usar PowerShell para listar dispositivos de vídeo
                comando = "Get-PnpDevice -Class Camera | Select-Object Name, Status"
                resultado = subprocess.run(
                    ["powershell", "-Command", comando],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                
                if resultado.returncode == 0:
                    linhas = resultado.stdout.strip().split('\n')
                    for i, linha in enumerate(linhas[2:], start=0):  # Pular header
                        if linha.strip() and "---" not in linha:
                            partes = linha.strip().split(None, 1)
                            if len(partes) >= 1:
                                nome = partes[0] if partes[0] else f"Câmera {i}"
                                status = partes[1] if len(partes) > 1 else "OK"
                                
                                dispositivo = DispositivoSensor(
                                    id=f"cam_{i}",
                                    nome=nome,
                                    tipo=TipoSensor.CAMERA,
                                    indice=i,
                                    esta_disponivel="error" not in status.lower(),
                                    estado=EstadoSensor.INATIVO,
                                    capacidades={},
                                    driver="DirectShow/Windows"
                                )
                                cameras_encontradas.append(dispositivo)
            
            elif sistema == "Linux":
                # Listar dispositivos de vídeo do Linux
                try:
                    resultado = subprocess.run(
                        ["ls", "-la", "/dev/video*"],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    if resultado.returncode == 0:
                        linhas = resultado.stdout.strip().split('\n')
                        for i, linha in enumerate(linhas):
                            if "/dev/video" in linha:
                                dispositivo = DispositivoSensor(
                                    id=f"cam_{i}",
                                    nome=f"Dispositivo de Vídeo Linux {i}",
                                    tipo=TipoSensor.CAMERA,
                                    indice=i,
                                    esta_disponivel=True,
                                    estado=EstadoSensor.INATIVO,
                                    capacidades={},
                                    driver="Video4Linux2",
                                    caminho_dispositivo=f"/dev/video{i}"
                                )
                                cameras_encontradas.append(dispositivo)
                except Exception:
                    pass
                
                # Tentar v4l2-ctl se disponível
                try:
                    resultado = subprocess.run(
                        ["v4l2-ctl", "--list-devices"],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    if resultado.returncode == 0:
                        # Parse output v4l2-ctl
                        pass  # Implementação específica
                except Exception:
                    pass
            
            elif sistema == "Darwin":  # macOS
                # macOS usa AVFoundation
                dispositivo = DispositivoSensor(
                    id="cam_0",
                    nome="Câmera Padrão macOS",
                    tipo=TipoSensor.CAMERA,
                    indice=0,
                    esta_disponivel=True,
                    estado=EstadoSensor.INATIVO,
                    capacidades={},
                    driver="AVFoundation"
                )
                cameras_encontradas.append(dispositivo)
        
        except Exception:
            pass
        
        # Adicionar câmeras encontradas
        for i, cam in enumerate(cameras_encontradas):
            if cam.id not in self.dispositivos:
                self.dispositivos[cam.id] = cam
                self.dispositivos_por_tipo[TipoSensor.CAMERA].append(cam.id)
    
    def _detectar_microfones(self):
        """Detectar microfones disponíveis na máquina"""
        if PYAUDIO_AVAILABLE and pyaudio is not None:
            self._detectar_microfones_pyaudio()
        elif SOUNDDEVICE_AVAILABLE and sd is not None:
            self._detectar_microfones_sounddevice()
    
    def _detectar_microfones_pyaudio(self):
        """Detectar microfones usando PyAudio"""
        audio = None
        try:
            audio = pyaudio.PyAudio()
            info = audio.get_host_api_info_by_index(0)
            numdevices = int(info.get('deviceCount', 0))
            
            for i in range(numdevices):
                device_info = audio.get_device_info_by_host_api_device_index(0, i)
                
                if int(device_info.get('maxInputChannels') or 0) > 0:
                    nome = device_info.get('name', f"Microfone {i}")
                    indice_dispositivo = int(device_info.get("index", i))
                    
                    dispositivo = DispositivoSensor(
                        id=f"mic_{i}",
                        nome=nome,
                        tipo=TipoSensor.MICROFONE,
                        indice=indice_dispositivo,
                        esta_disponivel=True,
                        estado=EstadoSensor.INATIVO,
                        capacidades={
                            "canais": device_info.get('maxInputChannels'),
                            "taxa_amostragem_padrao": int(device_info.get('defaultSampleRate', 44100))
                        },
                        driver="PyAudio/PortAudio"
                    )
                    
                    self.dispositivos[dispositivo.id] = dispositivo
                    self.dispositivos_por_tipo[TipoSensor.MICROFONE].append(dispositivo.id)
            
        except Exception:
            return
        finally:
            if audio is not None:
                audio.terminate()
    
    def _detectar_microfones_sounddevice(self):
        """Detectar microfones usando SoundDevice"""
        try:
            dispositivos = sd.query_devices()
            
            for i, device in enumerate(dispositivos):
                if device.get('max_input_channels', 0) > 0:
                    nome = device.get('name', f"Microfone {i}")
                    
                    dispositivo = DispositivoSensor(
                        id=f"mic_{i}",
                        nome=nome,
                        tipo=TipoSensor.MICROFONE,
                        indice=i,
                        esta_disponivel=True,
                        estado=EstadoSensor.INATIVO,
                        capacidades={
                            "canais": device.get('max_input_channels'),
                            "taxa_amostragem_padrao": int(device.get('default_samplerate', 44100))
                        },
                        driver="SoundDevice/CoreAudio"
                    )
                    
                    self.dispositivos[dispositivo.id] = dispositivo
                    self.dispositivos_por_tipo[TipoSensor.MICROFONE].append(dispositivo.id)
                    
        except Exception:
            return
    
    def _detectar_microfones_sistema(self):
        """Detectar microfones via sistema operacional"""
        sistema = platform.system()
        
        try:
            if sistema == "Windows":
                # Listar dispositivos de áudio no Windows
                comando = "Get-PnpDevice -Class AudioEndpoint | Where-Object {$_.FriendlyName -like '*microphone*' -or $_.FriendlyName -like '*mic*'} | Select-Object Name"
                resultado = subprocess.run(
                    ["powershell", "-Command", comando],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                
                if resultado.returncode == 0:
                    linhas = resultado.stdout.strip().split('\n')
                    for i, linha in enumerate(linhas[2:], start=0):
                        if linha.strip() and "---" not in linha:
                            dispositivo = DispositivoSensor(
                                id=f"mic_{i}",
                                nome=linha.strip(),
                                tipo=TipoSensor.MICROFONE,
                                indice=i,
                                esta_disponivel=True,
                                estado=EstadoSensor.INATIVO,
                                capacidades={},
                                driver="Windows Audio"
                            )
                            self.dispositivos[dispositivo.id] = dispositivo
                            self.dispositivos_por_tipo[TipoSensor.MICROFONE].append(dispositivo.id)
            
            elif sistema == "Linux":
                # Tentar detectar via ALSA
                try:
                    resultado = subprocess.run(
                        ["arecord", "-l"],
                        capture_output=True,
                        text=True,
                        timeout=5
                    )
                    if resultado.returncode == 0:
                        # Parse arecord -l output
                        dispositivo = DispositivoSensor(
                            id="mic_0",
                            nome="Dispositivo de Captura ALSA",
                            tipo=TipoSensor.MICROFONE,
                            indice=0,
                            esta_disponivel=True,
                            estado=EstadoSensor.INATIVO,
                            capacidades={},
                            driver="ALSA"
                        )
                        self.dispositivos[dispositivo.id] = dispositivo
                        self.dispositivos_por_tipo[TipoSensor.MICROFONE].append(dispositivo.id)
                except Exception:
                    pass
            
            elif sistema == "Darwin":
                dispositivo = DispositivoSensor(
                    id="mic_0",
                    nome="Microfone Padrão macOS",
                    tipo=TipoSensor.MICROFONE,
                    indice=0,
                    esta_disponivel=True,
                    estado=EstadoSensor.INATIVO,
                    capacidades={},
                    driver="CoreAudio"
                )
                self.dispositivos[dispositivo.id] = dispositivo
                self.dispositivos_por_tipo[TipoSensor.MICROFONE].append(dispositivo.id)
        
        except Exception:
            pass
    
    def _detectar_auto_falantes(self):
        """Detectar dispositivos de saída de áudio (auto-falantes)"""
        if PYAUDIO_AVAILABLE and pyaudio is not None:
            self._detectar_auto_falantes_pyaudio()
        elif SOUNDDEVICE_AVAILABLE and sd is not None:
            self._detectar_auto_falantes_sounddevice()
    
    def _detectar_auto_falantes_pyaudio(self):
        """Detectar auto-falantes usando PyAudio"""
        audio = None
        try:
            audio = pyaudio.PyAudio()
            info = audio.get_host_api_info_by_index(0)
            numdevices = int(info.get('deviceCount', 0))
            
            for i in range(numdevices):
                device_info = audio.get_device_info_by_host_api_device_index(0, i)
                
                if int(device_info.get('maxOutputChannels') or 0) > 0:
                    nome = device_info.get('name', f"Auto-falante {i}")
                    
                    dispositivo = DispositivoSensor(
                        id=f"spk_{i}",
                        nome=nome,
                        tipo=TipoSensor.AUTO_FALANTE,
                        indice=i,
                        esta_disponivel=True,
                        estado=EstadoSensor.INATIVO,
                        capacidades={
                            "canais": device_info.get('maxOutputChannels'),
                            "taxa_amostragem_padrao": int(device_info.get('defaultSampleRate', 44100))
                        },
                        driver="PyAudio/PortAudio"
                    )
                    
                    self.dispositivos[dispositivo.id] = dispositivo
                    self.dispositivos_por_tipo[TipoSensor.AUTO_FALANTE].append(dispositivo.id)
            
        except Exception:
            return
        finally:
            if audio is not None:
                audio.terminate()
    
    def _detectar_auto_falantes_sounddevice(self):
        """Detectar auto-falantes usando SoundDevice"""
        try:
            dispositivos = sd.query_devices()
            
            for i, device in enumerate(dispositivos):
                if device.get('max_output_channels', 0) > 0:
                    nome = device.get('name', f"Auto-falante {i}")
                    
                    dispositivo = DispositivoSensor(
                        id=f"spk_{i}",
                        nome=nome,
                        tipo=TipoSensor.AUTO_FALANTE,
                        indice=i,
                        esta_disponivel=True,
                        estado=EstadoSensor.INATIVO,
                        capacidades={
                            "canais": device.get('max_output_channels'),
                            "taxa_amostragem_padrao": int(device.get('default_samplerate', 44100))
                        },
                        driver="SoundDevice/CoreAudio"
                    )
                    
                    self.dispositivos[dispositivo.id] = dispositivo
                    self.dispositivos_por_tipo[TipoSensor.AUTO_FALANTE].append(dispositivo.id)
                    
        except Exception:
            return
    
    def _detectar_auto_falantes_sistema(self):
        """Não anuncia saídas fictícias sem um backend que as enumere."""
        return
    
    # ============== MÉTODOS DE CONTROLE DE CÂMERA ==============
    
    def inicializar_camera(self, dispositivo_id: str, qualidade: QualidadeVideo = QualidadeVideo.MEDIA) -> bool:
        """Inicializar câmera para captura"""
        if not isinstance(qualidade, QualidadeVideo):
            raise TypeError("qualidade deve ser uma instância de QualidadeVideo.")
        if dispositivo_id not in self.dispositivos:
            return False
        if self.camera_ativa is not None:
            return self.camera_ativa == dispositivo_id
        
        dispositivo = self.dispositivos[dispositivo_id]
        if dispositivo.tipo != TipoSensor.CAMERA:
            return False
        
        if not OPENCV_AVAILABLE or cv2 is None:
            dispositivo.estado = EstadoSensor.ERRO
            return False
        
        try:
            self._captura_opencv = cv2.VideoCapture(dispositivo.indice)
            
            if not self._captura_opencv.isOpened():
                self._captura_opencv.release()
                self._captura_opencv = None
                dispositivo.estado = EstadoSensor.ERRO
                return False
            
            # Configurar resolução e FPS
            self._captura_opencv.set(cv2.CAP_PROP_FRAME_WIDTH, qualidade.largura)
            self._captura_opencv.set(cv2.CAP_PROP_FRAME_HEIGHT, qualidade.altura)
            self._captura_opencv.set(cv2.CAP_PROP_FPS, qualidade.fps)
            
            dispositivo.estado = EstadoSensor.ATIVO
            self.camera_ativa = dispositivo_id
            
            return True
            
        except Exception:
            if self._captura_opencv is not None:
                self._captura_opencv.release()
                self._captura_opencv = None
            dispositivo.estado = EstadoSensor.ERRO
            return False
    
    def capturar_frame(self) -> Optional[FrameCapturado]:
        """Capturar um único frame da câmera ativa"""
        if not OPENCV_AVAILABLE or cv2 is None or self._captura_opencv is None:
            return None
        
        if not self._captura_opencv.isOpened():
            return None
        
        ret, frame = self._captura_opencv.read()
        
        if not ret or frame is None:
            return None
        
        altura, largura = frame.shape[:2]
        fps = self._captura_opencv.get(cv2.CAP_PROP_FPS)
        
        frame_capturado = FrameCapturado(
            dados=frame,
            timestamp=datetime.now(timezone.utc).isoformat(),
            largura=largura,
            altura=altura,
            taxa_fps=fps if fps > 0 else 30.0,
            dispositivo_id=self.camera_ativa or "unknown",
            formato="bgr"
        )
        
        self.buffer_frames.append(frame_capturado)
        self.frames_capturados += 1
        
        # Notificar callbacks
        for callback in self._on_frame:
            callback(frame_capturado)
        
        return frame_capturado
    
    def iniciar_captura_continua(self, fps_alvo: int = 30) -> bool:
        """Iniciar captura contínua em thread separada"""
        if (
            self._captura_video_ativa
            or (
                self._thread_captura is not None
                and self._thread_captura.is_alive()
            )
            or self.camera_ativa is None
            or not isinstance(fps_alvo, int)
            or isinstance(fps_alvo, bool)
            or fps_alvo < 1
        ):
            return False
        
        self._captura_video_ativa = True
        
        def loop_captura():
            intervalo = 1.0 / fps_alvo
            while self._captura_video_ativa:
                self.capturar_frame()
                time.sleep(intervalo)
        
        self._thread_captura = threading.Thread(target=loop_captura, daemon=True)
        self._thread_captura.start()
        
        if self.camera_ativa and self.camera_ativa in self.dispositivos:
            self.dispositivos[self.camera_ativa].estado = EstadoSensor.CAPTURANDO
        
        return True

    def iniciir_captura_continua(self, fps_alvo: int = 30) -> bool:
        """Compatibilidade com a grafia anterior do método."""
        return self.iniciar_captura_continua(fps_alvo)
    
    def parar_captura_video(self):
        """Parar captura contínua de vídeo"""
        self._captura_video_ativa = False
        
        thread = self._thread_captura
        if thread:
            thread.join(timeout=1.0)
            if not thread.is_alive():
                self._thread_captura = None
        
        if self.camera_ativa and self.camera_ativa in self.dispositivos:
            self.dispositivos[self.camera_ativa].estado = EstadoSensor.ATIVO
    
    def liberar_camera(self):
        """Liberar recursos da câmera"""
        self.parar_captura_video()
        
        if self._captura_opencv is not None:
            self._captura_opencv.release()
            self._captura_opencv = None
        
        if self.camera_ativa and self.camera_ativa in self.dispositivos:
            self.dispositivos[self.camera_ativa].estado = EstadoSensor.INATIVO
        self.camera_ativa = None
    
    # ============== MÉTODOS DE CONTROLE DE MICROFONE ==============
    
    def inicializar_microfone(
        self,
        dispositivo_id: str,
        qualidade: QualidadeAudio = QualidadeAudio.MEDIA,
        duracao_chunk: float = 0.5
    ) -> bool:
        """Inicializar microfone para captura"""
        if not isinstance(qualidade, QualidadeAudio):
            raise TypeError("qualidade deve ser uma instância de QualidadeAudio.")
        if (
            not isinstance(duracao_chunk, (int, float))
            or isinstance(duracao_chunk, bool)
            or not math.isfinite(duracao_chunk)
            or duracao_chunk <= 0
        ):
            raise ValueError("duracao_chunk deve ser um número positivo e finito.")
        if dispositivo_id not in self.dispositivos:
            return False
        
        dispositivo = self.dispositivos[dispositivo_id]
        if dispositivo.tipo != TipoSensor.MICROFONE:
            return False
        if self.microfone_ativo is not None:
            return self.microfone_ativo == dispositivo_id
        backend = self._backend_microfone(dispositivo)
        if backend is None:
            dispositivo.estado = EstadoSensor.ERRO
            return False

        canais = qualidade.canais
        if canais > int(dispositivo.capacidades.get("canais", canais)):
            dispositivo.estado = EstadoSensor.ERRO
            return False
        taxa = qualidade.taxa_amostragem
        try:
            if backend == "sounddevice":
                sd.check_input_settings(
                    device=dispositivo.indice,
                    channels=canais,
                    samplerate=taxa,
                    dtype="float32",
                )
            else:
                audio = pyaudio.PyAudio()
                try:
                    audio.is_format_supported(
                        taxa,
                        input_device=dispositivo.indice,
                        input_channels=canais,
                        input_format=pyaudio.paFloat32,
                    )
                finally:
                    audio.terminate()
        except Exception:
            dispositivo.estado = EstadoSensor.ERRO
            return False

        dispositivo.estado = EstadoSensor.ATIVO
        self.microfone_ativo = dispositivo_id
        self._qualidade_audio = qualidade
        self._duracao_chunk = duracao_chunk
        return True

    @staticmethod
    def _backend_microfone(dispositivo: DispositivoSensor) -> Optional[str]:
        if dispositivo.driver.startswith("SoundDevice") and SOUNDDEVICE_AVAILABLE and sd is not None:
            return "sounddevice"
        if dispositivo.driver.startswith("PyAudio") and PYAUDIO_AVAILABLE and pyaudio is not None:
            return "pyaudio"
        return None
    
    def capturar_audio(self, duracao_segundos: float = 3.0) -> Optional[AmostraAudio]:
        """Capturar áudio do microfone"""
        if (
            not isinstance(duracao_segundos, (int, float))
            or isinstance(duracao_segundos, bool)
            or not math.isfinite(duracao_segundos)
            or duracao_segundos <= 0
        ):
            raise ValueError("duracao_segundos deve ser um número positivo e finito.")
        dispositivo_id = self.microfone_ativo
        if dispositivo_id is None or dispositivo_id not in self.dispositivos:
            return None

        dispositivo = self.dispositivos[dispositivo_id]
        backend = self._backend_microfone(dispositivo)
        if backend is None:
            return None

        if backend == "sounddevice":
            amostra = self._capturar_audio_sounddevice(duracao_segundos)
        else:
            amostra = self._capturar_audio_pyaudio(duracao_segundos)
        if amostra is not None:
            self.amostras_audio_capturadas += 1
            for callback in self._on_audio:
                callback(amostra)
        return amostra
    
    def _capturar_audio_sounddevice(self, duracao: float) -> Optional[AmostraAudio]:
        """Capturar áudio usando SoundDevice"""
        dispositivo_id = self.microfone_ativo
        if dispositivo_id is None or sd is None:
            return None
        try:
            taxa = self._qualidade_audio.taxa_amostragem
            canais = self._qualidade_audio.canais
            amostras = int(taxa * duracao)
            dispositivo = self.dispositivos[dispositivo_id]
            dados = sd.rec(
                amostras,
                samplerate=taxa,
                channels=canais,
                dtype='float32',
                device=dispositivo.indice,
            )
            sd.wait()
            
            return AmostraAudio(
                dados=dados,
                timestamp=datetime.now(timezone.utc).isoformat(),
                taxa_amostragem=taxa,
                canais=canais,
                duracao_segundos=duracao,
                dispositivo_id=dispositivo_id,
                volume_medio=float(np.abs(dados).mean())
            )
        except Exception:
            return None
    
    def _capturar_audio_pyaudio(self, duracao: float) -> Optional[AmostraAudio]:
        """Capturar áudio usando PyAudio"""
        dispositivo_id = self.microfone_ativo
        if dispositivo_id is None or pyaudio is None:
            return None
        audio = None
        stream = None
        try:
            taxa = self._qualidade_audio.taxa_amostragem
            chunk = max(1, int(taxa * self._duracao_chunk))
            formato = pyaudio.paFloat32
            canais = self._qualidade_audio.canais
            
            audio = pyaudio.PyAudio()
            stream = audio.open(
                format=formato,
                channels=canais,
                rate=taxa,
                input=True,
                input_device_index=self.dispositivos[dispositivo_id].indice,
                frames_per_buffer=chunk
            )
            
            frames = []
            total_amostras = int(taxa * duracao)
            for _ in range(math.ceil(total_amostras / chunk)):
                dados_chunk = stream.read(chunk, exception_on_overflow=False)
                frames.append(np.frombuffer(dados_chunk, dtype=np.float32))

            dados = np.concatenate(frames)[:total_amostras * canais]
            dados = dados.reshape(-1, canais) if canais > 1 else dados
            
            return AmostraAudio(
                dados=dados,
                timestamp=datetime.now(timezone.utc).isoformat(),
                taxa_amostragem=taxa,
                canais=canais,
                duracao_segundos=duracao,
                dispositivo_id=dispositivo_id,
                volume_medio=float(np.abs(dados).mean()) if dados.size > 0 else 0.0
            )
        except Exception:
            return None
        finally:
            try:
                if stream is not None:
                    stream.stop_stream()
            finally:
                try:
                    if stream is not None:
                        stream.close()
                finally:
                    if audio is not None:
                        audio.terminate()
    
    def analisar_audio(self, amostra: AmostraAudio) -> AnaliseAudio:
        """Analisar áudio capturado"""
        if amostra.dados is None or len(amostra.dados) == 0:
            return AnaliseAudio(tem_voz=False, volume=0.0)
        
        volume = amostra.volume_medio
        tem_voz = volume > 0.01  # Threshold simples
        
        frequencia_dominante = None
        dados = np.asarray(amostra.dados).reshape(-1)
        if dados.size > 1024:
            try:
                fft = np.fft.rfft(dados)
                freqs = np.fft.rfftfreq(dados.size, 1.0 / amostra.taxa_amostragem)
                magnitude = np.abs(fft)
                
                idx_dominante = int(np.argmax(magnitude))
                frequencia_dominante = abs(freqs[idx_dominante])
            except Exception:
                pass
        
        return AnaliseAudio(
            tem_voz=tem_voz,
            volume=volume,
            frequencia_dominante=frequencia_dominante,
            ruido_estimado=1.0 - min(1.0, volume * 10)
        )
    
    # ============== MÉTODOS DE FALA (AUTO-FALANTES) ==============
    
    def inicializar_fala(self, dispositivo_id: str = "auto") -> bool:
        """Inicializar sistema de fala"""
        if dispositivo_id != "auto" and dispositivo_id not in self.dispositivos:
            return False
        if (
            dispositivo_id != "auto"
            and self.dispositivos[dispositivo_id].tipo is not TipoSensor.AUTO_FALANTE
        ):
            return False
        
        # Inicializar engine TTS
        if PYTTSX3_AVAILABLE and pyttsx3 is not None:
            try:
                self._engine_fala = pyttsx3.init()
                self._engine_fala.setProperty('rate', 150)  # Velocidade
                self._engine_fala.setProperty('volume', 0.9)  # Volume
                
                if dispositivo_id != "auto":
                    self.auto_falante_ativo = dispositivo_id
                    self.dispositivos[dispositivo_id].estado = EstadoSensor.ATIVO
                
                return True
            except Exception:
                pass
        
        # Se não conseguiu inicializar pyttsx3, usar gTTS
        if (
            GTTS_AVAILABLE and gTTS is not None
            and SOUNDDEVICE_AVAILABLE and sd is not None
            and sf is not None
        ):
            self._engine_fala = _GTTS_ENGINE
            if dispositivo_id != "auto":
                self.auto_falante_ativo = dispositivo_id
            return True
        
        return False
    
    def falar(self, texto: str, velocidade: str = "normal") -> bool:
        """Reproduzir texto como fala"""
        if not isinstance(texto, str) or not texto.strip():
            raise ValueError("texto deve ser uma string não vazia.")
        if velocidade not in {"lento", "normal", "rapido"}:
            raise ValueError("velocidade deve ser 'lento', 'normal' ou 'rapido'.")
        if self._engine_fala is None:
            return False
        
        try:
            if self._engine_fala is _GTTS_ENGINE:
                return self._falar_gtts(texto)
            else:
                return self._falar_pyttsx3(texto, velocidade)
        except Exception:
            return False
    
    def _falar_pyttsx3(self, texto: str, velocidade: str = "normal") -> bool:
        """Falar usando pyttsx3"""
        engine = self._engine_fala
        if engine is None or engine is _GTTS_ENGINE:
            return False
        try:
            rate = {"lento": 120, "normal": 150, "rapido": 190}[velocidade]
            engine.setProperty("rate", rate)
            engine.say(texto)
            engine.runAndWait()
            self.falas_reproduzidas += 1
            
            # Notificar callbacks
            for callback in self._on_fala_concluida:
                callback(texto)
            
            return True
        except Exception:
            return False
    
    def _falar_gtts(self, texto: str) -> bool:
        """Falar usando gTTS (Google Text-to-Speech)"""
        if not (
            GTTS_AVAILABLE and gTTS is not None
            and SOUNDDEVICE_AVAILABLE and sd is not None
            and sf is not None
        ):
            return False
        try:
            tts = gTTS(text=texto, lang='pt-br')
            
            # Salvar em arquivo temporário
            arquivo_temp = io.BytesIO()
            tts.write_to_fp(arquivo_temp)
            arquivo_temp.seek(0)
            
            # Reproduzir usando sounddevice se disponível
            dados, taxa = sf.read(arquivo_temp)
            sd.play(dados, taxa)
            sd.wait()
            
            self.falas_reproduzidas += 1
            
            for callback in self._on_fala_concluida:
                callback(texto)
            
            return True
        except Exception:
            return False
    
    def parar_fala(self):
        """Parar reprodução de fala"""
        engine = self._engine_fala
        if engine is _GTTS_ENGINE:
            if SOUNDDEVICE_AVAILABLE and sd is not None:
                try:
                    sd.stop()
                except Exception:
                    pass
        elif PYTTSX3_AVAILABLE and engine is not None:
            try:
                engine.stop()
            except Exception:
                pass

    def liberar_microfone(self):
        """Desativar o microfone selecionado."""
        self._captura_audio_ativa = False
        if self.microfone_ativo and self.microfone_ativo in self.dispositivos:
            self.dispositivos[self.microfone_ativo].estado = EstadoSensor.INATIVO
        self.microfone_ativo = None
    
    def salvar_audio(self, amostra: AmostraAudio, caminho: str) -> bool:
        """Salvar amostra de áudio em arquivo"""
        if SOUNDDEVICE_AVAILABLE and sf is not None:
            try:
                sf.write(caminho, amostra.dados, amostra.taxa_amostragem)
                return True
            except Exception:
                return False
        return False
    
    def salvar_frame(self, frame: FrameCapturado, caminho: str) -> bool:
        """Salvar frame em arquivo de imagem"""
        if OPENCV_AVAILABLE and cv2 is not None and frame.dados is not None:
            try:
                return bool(cv2.imwrite(caminho, frame.dados))
            except Exception:
                return False
        return False
    
    # ============== MÉTODOS DE CALLBACK ==============
    
    def on_frame(self, callback: Callable):
        """Registrar callback para novos frames"""
        self._on_frame.append(callback)
    
    def on_audio(self, callback: Callable):
        """Registrar callback para novas amostras de áudio"""
        self._on_audio.append(callback)
    
    def on_fala_concluida(self, callback: Callable):
        """Registrar callback para fala concluída"""
        self._on_fala_concluida.append(callback)
    
    # ============== MÉTODOS DE UTILIDADE ==============
    
    def listar_dispositivos(self, tipo: Optional[TipoSensor] = None) -> List[DispositivoSensor]:
        """Listar todos os dispositivos ou filtrar por tipo"""
        if tipo:
            return [self.dispositivos[did] for did in self.dispositivos_por_tipo.get(tipo, [])]
        return list(self.dispositivos.values())
    
    def get_status(self) -> Dict[str, Any]:
        """Obter status completo do sistema sensorial"""
        return {
            "nome": self.nome,
            "versao": self.versao,
            "dispositivos": {
                "total": len(self.dispositivos),
                "cameras": len(self.dispositivos_por_tipo[TipoSensor.CAMERA]),
                "microfones": len(self.dispositivos_por_tipo[TipoSensor.MICROFONE]),
                "auto_falantes": len(self.dispositivos_por_tipo[TipoSensor.AUTO_FALANTE])
            },
            "ativos": {
                "camera": self.camera_ativa,
                "microfone": self.microfone_ativo,
                "auto_falante": self.auto_falante_ativo
            },
            "capturando": {
                "video": self._captura_video_ativa,
                "audio": self._captura_audio_ativa
            },
            "metricas": {
                "frames_capturados": self.frames_capturados,
                "amostras_audio": self.amostras_audio_capturadas,
                "falas_reproduzidas": self.falas_reproduzidas
            },
            "bibliotecas_disponiveis": {
                "opencv": OPENCV_AVAILABLE,
                "pyaudio": PYAUDIO_AVAILABLE,
                "sounddevice": SOUNDDEVICE_AVAILABLE,
                "pyttsx3": PYTTSX3_AVAILABLE,
                "gtts": GTTS_AVAILABLE,
                "librosa": LIBROSA_AVAILABLE
            },
            "sistema_operacional": platform.system()
        }
    
    def __del__(self):
        """Destrutor - liberar recursos"""
        self.liberar_camera()
        self.liberar_microfone()
        if (
            self._engine_fala is not None
            and self._engine_fala is not _GTTS_ENGINE
        ):
            try:
                self._engine_fala.stop()
            except Exception:
                pass