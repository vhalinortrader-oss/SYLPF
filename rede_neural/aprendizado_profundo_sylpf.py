"""Treinamento opcional de MLP para a Sylpf."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import math
import pickle
import random
import re
import time
import unicodedata
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    TORCH_AVAILABLE = True
except ImportError:
    torch = None
    nn = None
    optim = None
    TORCH_AVAILABLE = False

try:
    import optuna
    OPTUNA_AVAILABLE = True
except ImportError:
    optuna = None
    OPTUNA_AVAILABLE = False

try:
    import tensorflow as tf
    TF_AVAILABLE = True
except ImportError:
    tf = None
    TF_AVAILABLE = False


class ArquiteturaDeepLearning(Enum):
    MLP = "mlp"
    CNN = "cnn"
    RNN = "rnn"
    LSTM = "lstm"
    GRU = "gru"
    TRANSFORMER = "transformer"
    AUTOENCODER = "autoencoder"
    VAE = "vae"
    GAN = "gan"
    RESNET = "resnet"
    DENSENET = "densenet"
    MOBILENET = "mobilenet"
    BERT = "bert"
    GPT = "gpt"
    CUSTOM = "custom"


class TipoOtimizacao(Enum):
    SGD = "sgd"
    ADAM = "adam"
    ADAMW = "adamw"
    RMSPROP = "rmsprop"
    ADAGRAD = "adagrad"
    NADAM = "nadam"
    LION = "lion"


class LRScheduler(Enum):
    CONSTANT = "constant"
    STEP = "step"
    EXPONENTIAL = "exponential"
    COSINE = "cosine"
    PLATEAU = "plateau"
    CYCLICAL = "cyclical"
    WARMUP = "warmup"


@dataclass
class ConfigDeepLearning:
    arquitetura: ArquiteturaDeepLearning
    input_shape: Tuple[int, ...]
    output_shape: Tuple[int, ...]
    num_camadas: int = 5
    unidades_por_camada: List[int] = field(
        default_factory=lambda: [512, 256, 128, 64, 32]
    )
    dropout_rate: float = 0.3
    learning_rate: float = 0.001
    batch_size: int = 32
    epochs: int = 100
    otimizador: TipoOtimizacao = TipoOtimizacao.ADAM
    lr_scheduler: LRScheduler = LRScheduler.PLATEAU
    early_stopping_patience: int = 10
    use_batch_norm: bool = True
    use_dropout: bool = True
    l1_reg: float = 0.0
    l2_reg: float = 0.001
    custom_params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ResultadoTreinamento:
    model_id: str
    arquitetura: str
    final_loss: float
    final_val_loss: Optional[float]
    best_epoch: int
    accuracy: Optional[float]
    f1_score: Optional[float]
    precision: Optional[float]
    recall: Optional[float]
    tempo_treinamento_segundos: float
    history: Dict[str, List[float]]
    hiperparametros: Dict[str, Any]
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


@dataclass
class ModeloPreTreinado:
    nome: str
    arquitetura: str
    camadas_congeladas: int
    camadas_treinaveis: int
    dataset_origem: str
    accuracy_origem: float
    caminho_pesos: Optional[str] = None


class AprendizadoProfundo:
    """Sistema opcional de aprendizado profundo com MLP PyTorch."""

    def __init__(self, device: str = "auto", diretorio: Optional[str] = None):
        self.device = self._detectar_device(device)
        self.modelos: Dict[str, Any] = {}
        self.historico_treinamentos: deque = deque(maxlen=100)
        self.modelos_pre_treinados: Dict[str, ModeloPreTreinado] = {}
        self.diretorio = Path(diretorio) if diretorio else Path("dados")
        self.diretorio.mkdir(parents=True, exist_ok=True)
        self._init_modelos_pre_treinados()

    def _detectar_device(self, device: str) -> str:
        if device == "auto":
            if TORCH_AVAILABLE and torch.cuda.is_available():
                return "cuda"
            if TF_AVAILABLE and tf is not None:
                try:
                    if tf.config.list_physical_devices("GPU"):
                        return "gpu"
                except Exception:
                    pass
            return "cpu"
        return device

    def _init_modelos_pre_treinados(self) -> None:
        self.modelos_pre_treinados = {
            "resnet50": ModeloPreTreinado(
                "ResNet50", "CNN", 100, 50, "ImageNet", 0.92
            ),
            "vgg16": ModeloPreTreinado(
                "VGG16", "CNN", 15, 34, "ImageNet", 0.90
            ),
            "bert_base": ModeloPreTreinado(
                "BERT-Base", "Transformer", 10, 12, "BooksCorpus", 0.88
            ),
        }

    @staticmethod
    def _validar_configuracao(config: ConfigDeepLearning) -> None:
        if not isinstance(config, ConfigDeepLearning):
            raise TypeError("config deve ser ConfigDeepLearning.")
        if not isinstance(config.arquitetura, ArquiteturaDeepLearning):
            raise TypeError("arquitetura inválida.")
        if config.arquitetura is not ArquiteturaDeepLearning.MLP:
            raise NotImplementedError("Somente MLP está implementada.")
        for nome, forma in (
            ("input_shape", config.input_shape),
            ("output_shape", config.output_shape),
        ):
            if not forma or any(
                not isinstance(item, int) or item < 1 for item in forma
            ):
                raise ValueError(f"{nome} deve conter dimensões positivas.")
        if not config.unidades_por_camada or any(
            not isinstance(item, int) or item < 1
            for item in config.unidades_por_camada
        ):
            raise ValueError("unidades_por_camada inválida.")
        if not math.isfinite(config.learning_rate) or config.learning_rate <= 0:
            raise ValueError("learning_rate deve ser positivo.")
        if not 0 <= config.dropout_rate < 1:
            raise ValueError("dropout_rate inválido.")
        if not isinstance(config.batch_size, int) or config.batch_size < 1:
            raise ValueError("batch_size inválido.")
        if not isinstance(config.epochs, int) or config.epochs < 1:
            raise ValueError("epochs inválido.")

    def criar_modelo(self, config: ConfigDeepLearning) -> str:
        self._validar_configuracao(config)
        if not TORCH_AVAILABLE:
            raise RuntimeError("PyTorch não está disponível.")

        camadas: List[Any] = [nn.Flatten()]
        entrada = math.prod(config.input_shape)
        for unidades in config.unidades_por_camada:
            camadas.append(nn.Linear(entrada, unidades))
            if config.use_batch_norm:
                camadas.append(nn.BatchNorm1d(unidades))
            camadas.append(nn.ReLU())
            if config.use_dropout:
                camadas.append(nn.Dropout(config.dropout_rate))
            entrada = unidades
        camadas.append(nn.Linear(entrada, math.prod(config.output_shape)))
        modelo = nn.Sequential(*camadas)

        chave = f"{config.arquitetura.value}-{datetime.now(timezone.utc)}"
        model_id = abs(hash(chave)) % (10 ** 12)
        model_id = f"{model_id:012d}"
        self.modelos[model_id] = {
            "model": modelo,
            "config": config,
            "framework": "pytorch",
        }
        return model_id

    def transfer_learning(
        self,
        modelo_base_id: str,
        novo_output_shape: Tuple[int, ...],
        camadas_congeladas: Optional[int] = None,
        learning_rate_fine_tune: float = 0.0001,
    ) -> str:
        if modelo_base_id not in self.modelos_pre_treinados:
            raise ValueError(f"Modelo {modelo_base_id} não encontrado.")
        raise NotImplementedError(
            "Transfer learning requer pesos pré-treinados locais; "
            "este catálogo possui apenas metadados."
        )

    def fine_tuning(
        self,
        modelo_id: str,
        X_train: Any,
        y_train: Any,
        X_val: Optional[Any] = None,
        y_val: Optional[Any] = None,
        epochs: int = 50,
        learning_rate: Optional[float] = None,
    ) -> ResultadoTreinamento:
        if modelo_id not in self.modelos:
            raise ValueError(f"Modelo {modelo_id} não encontrado.")
        if (X_val is None) != (y_val is None):
            raise ValueError("X_val e y_val devem ser fornecidos juntos.")
        if not TORCH_AVAILABLE:
            raise RuntimeError("PyTorch não está disponível.")

        inicio = time.time()
        info = self.modelos[modelo_id]
        config = info["config"]
        modelo = info["model"]
        taxa = learning_rate if learning_rate is not None else config.learning_rate
        if not math.isfinite(taxa) or taxa <= 0:
            raise ValueError("learning_rate deve ser positivo.")

        x = torch.as_tensor(X_train, dtype=torch.float32)
        y = torch.as_tensor(y_train, dtype=torch.float32)
        if tuple(x.shape) == config.input_shape:
            x = x.unsqueeze(0)
        if x.ndim != len(config.input_shape) + 1:
            raise ValueError("Formato de entrada incompatível.")

        tamanho_saida = math.prod(config.output_shape)
        y = y.reshape(x.shape[0], tamanho_saida)
        if x.shape[0] != y.shape[0]:
            raise ValueError("X_train e y_train têm quantidades diferentes.")

        device = torch.device("cuda" if self.device == "cuda" else "cpu")
        modelo.to(device)
        x = x.to(device)
        y = y.to(device)

        otimizadores = {
            TipoOtimizacao.SGD: optim.SGD,
            TipoOtimizacao.ADAM: optim.Adam,
            TipoOtimizacao.ADAMW: optim.AdamW,
            TipoOtimizacao.RMSPROP: optim.RMSprop,
            TipoOtimizacao.ADAGRAD: optim.Adagrad,
            TipoOtimizacao.NADAM: getattr(optim, "NAdam", None),
        }
        classe_otimizador = otimizadores.get(config.otimizador)
        if classe_otimizador is None:
            raise NotImplementedError(
                f"Otimizador {config.otimizador.value} não disponível."
            )
        otimizador = classe_otimizador(
            modelo.parameters(), lr=taxa, weight_decay=config.l2_reg
        )

        x_val = y_val_tensor = None
        if X_val is not None:
            x_val = torch.as_tensor(X_val, dtype=torch.float32).to(device)
            y_val_tensor = torch.as_tensor(y_val, dtype=torch.float32).to(device)
            y_val_tensor = y_val_tensor.reshape(x_val.shape[0], tamanho_saida)

        historico = {"loss": []}
        if x_val is not None:
            historico["val_loss"] = []

        melhor_estado = None
        melhor_loss = float("inf")
        melhor_epoca = 0
        sem_melhoria = 0
        batch_size = min(config.batch_size, x.shape[0])

        for epoca in range(epochs):
            modelo.train()
            perdas = []
            indices = torch.randperm(x.shape[0], device=device)
            for inicio_lote in range(0, x.shape[0], batch_size):
                lote = indices[inicio_lote:inicio_lote + batch_size]
                otimizador.zero_grad()
                predicoes = modelo(x[lote])
                loss = nn.functional.mse_loss(predicoes, y[lote])
                if config.l1_reg:
                    loss = loss + config.l1_reg * sum(
                        parametro.abs().sum()
                        for parametro in modelo.parameters()
                    )
                loss.backward()
                otimizador.step()
                perdas.append(loss.item())
            loss_treino = sum(perdas) / len(perdas)
            historico["loss"].append(loss_treino)

            loss_monitorada = loss_treino
            if x_val is not None:
                modelo.eval()
                with torch.no_grad():
                    loss_validacao = nn.functional.mse_loss(
                        modelo(x_val), y_val_tensor
                    ).item()
                historico["val_loss"].append(loss_validacao)
                loss_monitorada = loss_validacao

            if loss_monitorada < melhor_loss:
                melhor_loss = loss_monitorada
                melhor_epoca = epoca
                melhor_estado = copy.deepcopy(modelo.state_dict())
                sem_melhoria = 0
            else:
                sem_melhoria += 1
            if (
                config.early_stopping_patience > 0
                and sem_melhoria >= config.early_stopping_patience
            ):
                break

        if melhor_estado is not None:
            modelo.load_state_dict(melhor_estado)

        modelo.eval()
        with torch.no_grad():
            loss_final = nn.functional.mse_loss(modelo(x), y).item()
            loss_val = (
                nn.functional.mse_loss(modelo(x_val), y_val_tensor).item()
                if x_val is not None
                else None
            )

        resultado = ResultadoTreinamento(
            model_id=modelo_id,
            arquitetura=config.arquitetura.value,
            final_loss=loss_final,
            final_val_loss=loss_val,
            best_epoch=melhor_epoca,
            accuracy=None,
            f1_score=None,
            precision=None,
            recall=None,
            tempo_treinamento_segundos=time.time() - inicio,
            history=historico,
            hiperparametros={
                "epochs": len(historico["loss"]),
                "learning_rate": taxa,
                "batch_size": batch_size,
                "otimizador": config.otimizador.value,
            },
        )
        self.historico_treinamentos.append(resultado)
        return resultado

    def otimizacao_hiperparametros(
        self,
        config_base: ConfigDeepLearning,
        X_train: Any,
        y_train: Any,
        X_val: Any,
        y_val: Any,
        n_trials: int = 20,
    ) -> Dict[str, Any]:
        if not OPTUNA_AVAILABLE:
            return {"erro": "Optuna não disponível", "melhores_params": {}}
        self._validar_configuracao(config_base)

        def objetivo(trial: Any) -> float:
            config = copy.deepcopy(config_base)
            config.learning_rate = trial.suggest_float(
                "learning_rate", 1e-5, 1e-1, log=True
            )
            config.batch_size = trial.suggest_categorical(
                "batch_size", [8, 16, 32, 64, 128]
            )
            config.dropout_rate = trial.suggest_float("dropout", 0.1, 0.5)
            model_id = self.criar_modelo(config)
            try:
                resultado = self.fine_tuning(
                    model_id,
                    X_train,
                    y_train,
                    X_val,
                    y_val,
                    epochs=config_base.epochs,
                )
                return resultado.final_val_loss or resultado.final_loss
            finally:
                self.modelos.pop(model_id, None)

        estudo = optuna.create_study(direction="minimize")
        estudo.optimize(objetivo, n_trials=n_trials)
        return {
            "melhores_params": estudo.best_params,
            "melhor_score": estudo.best_value,
            "n_trials": len(estudo.trials),
        }

    def criar_lr_scheduler(
        self,
        otimizador: Any,
        scheduler_type: LRScheduler,
        **kwargs: Any,
    ) -> Any:
        if not TORCH_AVAILABLE:
            raise RuntimeError("PyTorch não está disponível.")
        if scheduler_type == LRScheduler.STEP:
            return optim.lr_scheduler.StepLR(
                otimizador,
                step_size=kwargs.get("step_size", 30),
                gamma=kwargs.get("gamma", 0.1),
            )
        if scheduler_type == LRScheduler.COSINE:
            return optim.lr_scheduler.CosineAnnealingLR(
                otimizador, T_max=kwargs.get("T_max", 100)
            )
        if scheduler_type == LRScheduler.PLATEAU:
            return optim.lr_scheduler.ReduceLROnPlateau(
                otimizador,
                mode="min",
                factor=kwargs.get("factor", 0.1),
                patience=kwargs.get("patience", 10),
            )
        if scheduler_type == LRScheduler.EXPONENTIAL:
            return optim.lr_scheduler.ExponentialLR(
                otimizador, gamma=kwargs.get("gamma", 0.95)
            )
        if scheduler_type == LRScheduler.CONSTANT:
            return None
        raise NotImplementedError(
            f"Scheduler {scheduler_type.value} ainda não implementado."
        )

    def data_augmentation(
        self,
        data: Any,
        tecnicas: Optional[List[str]] = None,
    ) -> Any:
        tecnicas = tecnicas or ["noise", "scale", "shift"]
        resultado = []
        for item in data:
            resultado.append(item)
            for tecnica in tecnicas:
                if tecnica == "noise":
                    resultado.append(item + random.gauss(0, 0.01))
                elif tecnica == "scale":
                    resultado.append(item * random.uniform(0.95, 1.05))
                elif tecnica == "shift":
                    resultado.append(item + random.uniform(-0.1, 0.1))
        return resultado

    def feature_extraction_profunda(
        self,
        modelo_id: str,
        dados: Any,
        camada_extracao: Optional[str] = None,
    ) -> Any:
        if modelo_id not in self.modelos:
            raise ValueError(f"Modelo {modelo_id} não encontrado.")
        raise NotImplementedError(
            "Extração de features ainda não implementada para esta camada."
        )

    def salvar_modelo(self, modelo_id: str, caminho: str) -> None:
        if modelo_id not in self.modelos:
            raise ValueError(f"Modelo {modelo_id} não encontrado.")
        base = Path(caminho)
        base.parent.mkdir(parents=True, exist_ok=True)
        info = self.modelos[modelo_id]
        metadata = {
            "model_id": modelo_id,
            "config": {
                "arquitetura": info["config"].arquitetura.value,
                "input_shape": info["config"].input_shape,
                "output_shape": info["config"].output_shape,
            },
            "framework": info["framework"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        Path(f"{caminho}_metadata.json").write_text(
            json.dumps(metadata, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        with open(f"{caminho}_model.pkl", "wb") as arquivo:
            pickle.dump(info, arquivo)

    def carregar_modelo(self, caminho: str) -> str:
        with open(f"{caminho}_metadata.json", "r", encoding="utf-8") as arquivo:
            metadata = json.load(arquivo)
        with open(f"{caminho}_model.pkl", "rb") as arquivo:
            info = pickle.load(arquivo)
        model_id = metadata["model_id"]
        self.modelos[model_id] = info
        return model_id

    def get_status(self) -> Dict[str, Any]:
        return {
            "device": self.device,
            "modelos_criados": len(self.modelos),
            "treinamentos_realizados": len(self.historico_treinamentos),
            "modelos_pre_treinados_disponiveis": list(
                self.modelos_pre_treinados.keys()
            ),
            "frameworks_disponiveis": {
                "pytorch": TORCH_AVAILABLE,
                "tensorflow": TF_AVAILABLE,
                "optuna": OPTUNA_AVAILABLE,
            },
            "ultimo_treinamento": (
                self.historico_treinamentos[-1].timestamp
                if self.historico_treinamentos
                else None
            ),
        }


class RedeNeuralIntencoes:
    """MLP local para classificar a intenção de mensagens em português.

    Esta rede classifica intenções para ajudar o módulo de consciência. Ela
    não gera texto nem representa consciência humana. Os pesos são persistidos
    usando a proteção local da SYLPF quando disponível.
    """

    INTENCOES = (
        "saudacao", "acolhimento", "ansiedade", "pedido_pratico", "decisao",
        "falta_contexto", "humor", "risco", "despedida",
    )
    DIMENSOES = 512
    LIMIAR_CONFIANCA = 0.34
    FRASES_BASE = {
        "saudacao": [
            "oi", "olá, tudo bem", "bom dia", "boa tarde", "boa noite",
            "voltei para conversar", "oi Sylpf", "como vai",
        ],
        "acolhimento": [
            "estou triste", "isso está me deixando para baixo", "estou me sentindo sozinho",
            "tive um dia difícil", "estou magoado", "não estou bem", "estou preocupado",
        ],
        "ansiedade": [
            "estou ansioso", "estou com medo do que vai acontecer", "não consigo relaxar",
            "estou muito nervoso", "minha cabeça não para", "estou preocupado com isso",
        ],
        "pedido_pratico": [
            "me ajuda com uma tarefa", "como faço isso", "preciso de um passo a passo",
            "pode organizar estas informações", "quero resolver um problema prático",
            "me explique como funciona", "preciso de ajuda com meu trabalho",
        ],
        "decisao": [
            "preciso tomar uma decisão", "qual opção devo escolher", "me ajude a comparar alternativas",
            "estou em dúvida sobre o que fazer", "quais são os prós e contras",
            "não sei qual caminho seguir", "quero pensar nos riscos dessa escolha",
        ],
        "falta_contexto": [
            "não sei explicar direito", "pode me ajudar a entender", "tenho uma dúvida mas não sei formular",
            "isso pode significar várias coisas", "não sei por onde começar", "preciso organizar minhas ideias",
        ],
        "humor": [
            "me conta algo engraçado", "quero ouvir uma piada", "vamos conversar de forma leve",
            "isso foi divertido", "me faça rir", "quero uma conversa descontraída",
        ],
        "risco": [
            "estou em risco", "estou em perigo agora", "alguém está me ameaçando",
            "preciso de ajuda urgente", "estou com medo pela minha segurança",
            "há uma emergência", "posso me machucar agora",
        ],
        "despedida": [
            "tchau", "até logo", "vou encerrar por hoje", "até a próxima conversa",
            "obrigado, até mais", "preciso ir agora", "boa noite e até depois",
        ],
    }

    def __init__(self, diretorio: str | Path):
        self.caminho = Path(diretorio) / "sylpf_rede_intencoes.json"
        self.disponivel = TORCH_AVAILABLE
        self.modelo = None
        self.device = torch.device("cpu") if TORCH_AVAILABLE else None
        self._treinamentos = 0
        self._ultima_perda: Optional[float] = None
        self._exemplos_supervisionados: list[tuple[str, str]] = []
        self._arquitetura = "indisponível"
        if not self.disponivel:
            return
        try:
            from rede_neural.neural import SylphNeuralNetwork

            self.modelo = SylphNeuralNetwork(
                input_dim=self.DIMENSOES,
                num_classes=len(self.INTENCOES),
                hidden_dim=96,
                num_res_blocks=1,
                num_heads=4,
                dropout=0.05,
            ).to(self.device)
            self._arquitetura = "SYLPF residual 512 → 96 → 48 → 9"
        except (ImportError, RuntimeError, TypeError, ValueError):
            # Mantém compatibilidade com ambientes que só possuem o MLP legado.
            self.modelo = nn.Sequential(
                nn.Linear(self.DIMENSOES, 96),
                nn.ReLU(),
                nn.Linear(96, 48),
                nn.ReLU(),
                nn.Linear(48, len(self.INTENCOES)),
            ).to(self.device)
            self._arquitetura = "MLP legado 512 → 96 → 48 → 9"
        if not self._carregar():
            self._treinar_base()
            self._salvar()

    @staticmethod
    def _normalizar(texto: str) -> str:
        texto = unicodedata.normalize("NFKD", texto.lower())
        return "".join(c for c in texto if not unicodedata.combining(c))

    def _vetorizar(self, texto: str):
        tokens = re.findall(r"[a-z0-9]+", self._normalizar(texto))
        features = [0.0] * self.DIMENSOES
        termos = tokens + [f"{a}_{b}" for a, b in zip(tokens, tokens[1:])]
        for termo in termos:
            digest = hashlib.blake2s(termo.encode("utf-8"), digest_size=4).digest()
            indice = int.from_bytes(digest, "little") % self.DIMENSOES
            features[indice] += 1.0
        norma = math.sqrt(sum(valor * valor for valor in features)) or 1.0
        return [valor / norma for valor in features]

    def _treinar_base(self) -> None:
        torch.manual_seed(2026)
        textos, classes = [], []
        for indice, intencao in enumerate(self.INTENCOES):
            for frase in self.FRASES_BASE[intencao]:
                textos.append(self._vetorizar(frase))
                classes.append(indice)
        x = torch.tensor(textos, dtype=torch.float32, device=self.device)
        y = torch.tensor(classes, dtype=torch.long, device=self.device)
        otimizador = optim.AdamW(self.modelo.parameters(), lr=0.008, weight_decay=0.01)
        self.modelo.train()
        for _ in range(90):
            otimizador.zero_grad()
            logits = self.modelo(x)
            perda = nn.functional.cross_entropy(logits, y)
            perda.backward()
            otimizador.step()
        self.modelo.eval()
        self._treinamentos = 1
        self._ultima_perda = float(perda.detach().cpu().item())

    def _carregar(self) -> bool:
        if not self.caminho.is_file():
            return False
        try:
            from sylpf_seguranca import ler_json

            dados = ler_json(self.caminho)
            if not isinstance(dados, dict):
                return False
            if dados.get("versao") != 1 or dados.get("intencoes") != list(self.INTENCOES):
                return False
            if not isinstance(dados.get("pesos"), dict):
                return False
            if isinstance(dados.get("exemplos_supervisionados"), list):
                for item in dados["exemplos_supervisionados"][-1000:]:
                    if (
                        isinstance(item, dict)
                        and isinstance(item.get("texto"), str)
                        and item["texto"].strip()
                        and item.get("intencao") in self.INTENCOES
                    ):
                        self._exemplos_supervisionados.append(
                            (item["texto"], item["intencao"])
                        )
            estado = {
                nome: torch.tensor(pesos, dtype=torch.float32)
                for nome, pesos in dados["pesos"].items()
            }
            incompatibilidade = self.modelo.load_state_dict(estado, strict=False)
            if incompatibilidade.unexpected_keys or any(
                not chave.startswith(("res_blocks.", "attention."))
                for chave in incompatibilidade.missing_keys
            ):
                return False
            self._treinamentos = int(dados.get("treinamentos", 1))
            self._ultima_perda = dados.get("ultima_perda")
            self.modelo.eval()
            return True
        except (OSError, ValueError, KeyError, TypeError, RuntimeError):
            return False

    def _salvar(self) -> None:
        from sylpf_seguranca import salvar_json

        salvar_json(self.caminho, {
            "versao": 1,
            "intencoes": list(self.INTENCOES),
            "pesos": {
                nome: tensor.detach().cpu().tolist()
                for nome, tensor in self.modelo.state_dict().items()
            },
            "exemplos_supervisionados": [
                {"texto": texto, "intencao": intencao}
                for texto, intencao in self._exemplos_supervisionados[-1000:]
            ],
            "treinamentos": self._treinamentos,
            "ultima_perda": self._ultima_perda,
        })

    def prever(self, texto: str) -> Dict[str, Any]:
        if not isinstance(texto, str) or not texto.strip() or not self.disponivel:
            return {"intencao": "conversa_geral", "confianca": 0.0, "disponivel": self.disponivel}
        self.modelo.eval()
        with torch.inference_mode():
            entrada = torch.tensor([self._vetorizar(texto)], dtype=torch.float32, device=self.device)
            probabilidades = torch.softmax(self.modelo(entrada), dim=-1)[0]
            confianca, indice = torch.max(probabilidades, dim=0)
        confianca = float(confianca.cpu().item())
        intencao = self.INTENCOES[int(indice.cpu().item())]
        if confianca < self.LIMIAR_CONFIANCA:
            intencao = "conversa_geral"
        return {"intencao": intencao, "confianca": round(confianca, 4), "disponivel": True}

    def treinar_exemplo(self, texto: str, intencao: str) -> Dict[str, Any]:
        """Aprende um rótulo confirmado explicitamente pelo usuário."""
        return self.treinar_exemplos([(texto, intencao)])

    def treinar_exemplos(self, exemplos: list[tuple[str, str]]) -> Dict[str, Any]:
        """Treina uma única vez com um lote de rótulos confirmados pelo usuário."""
        if not self.disponivel:
            raise RuntimeError("PyTorch não está disponível nesta instalação.")
        if not isinstance(exemplos, list) or not 1 <= len(exemplos) <= 100:
            raise ValueError("Informe de 1 a 100 exemplos supervisionados.")
        textos, alvos = [], []
        novos_exemplos = []
        for texto, intencao in exemplos:
            if not isinstance(texto, str) or not texto.strip():
                raise ValueError("A mensagem de treino não pode estar vazia.")
            if intencao not in self.INTENCOES:
                raise ValueError(f"Intenção inválida; use: {', '.join(self.INTENCOES)}.")
            textos.append(self._vetorizar(texto))
            alvos.append(self.INTENCOES.index(intencao))
            novos_exemplos.append((texto.strip(), intencao))
        conhecidos = set(self._exemplos_supervisionados)
        exemplos_novos_set = set(novos_exemplos)
        historico_anterior = [
            exemplo for exemplo in self._exemplos_supervisionados[-256:]
            if exemplo not in exemplos_novos_set
        ]
        for texto_antigo, intencao_antiga in historico_anterior:
            textos.append(self._vetorizar(texto_antigo))
            alvos.append(self.INTENCOES.index(intencao_antiga))
        for texto_novo, intencao_nova in novos_exemplos:
            for _ in range(2):
                textos.append(self._vetorizar(texto_novo))
                alvos.append(self.INTENCOES.index(intencao_nova))
            if (texto_novo, intencao_nova) not in conhecidos:
                self._exemplos_supervisionados.append((texto_novo, intencao_nova))
                conhecidos.add((texto_novo, intencao_nova))
        self._exemplos_supervisionados = self._exemplos_supervisionados[-1000:]
        self.modelo.train()
        otimizador = optim.AdamW(self.modelo.parameters(), lr=0.0007, weight_decay=0.01)
        x = torch.tensor(textos, dtype=torch.float32, device=self.device)
        y = torch.tensor(alvos, dtype=torch.long, device=self.device)
        for _ in range(8):
            otimizador.zero_grad()
            perda = nn.functional.cross_entropy(self.modelo(x), y)
            perda.backward()
            nn.utils.clip_grad_norm_(self.modelo.parameters(), max_norm=1.0)
            otimizador.step()
        self.modelo.eval()
        self._treinamentos += 1
        self._ultima_perda = float(perda.detach().cpu().item())
        self._salvar()
        return {
            "exemplos_treinados": len(exemplos),
            "treinamentos": self._treinamentos,
            "perda": round(self._ultima_perda, 4),
        }

    def get_status(self) -> Dict[str, Any]:
        return {
            "disponivel": self.disponivel,
            "arquitetura": self._arquitetura,
            "device": str(self.device) if self.device else None,
            "intencoes": list(self.INTENCOES),
            "treinamentos": self._treinamentos,
            "exemplos_supervisionados": len(self._exemplos_supervisionados),
            "ultima_perda": self._ultima_perda,
            "memoria_local": str(self.caminho),
        }
