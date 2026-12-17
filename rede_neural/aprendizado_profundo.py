"""Treinamento opcional de MLP (sem dependência do fluxo de chat)."""
import copy
import importlib
import json
import math
import pickle
import random
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from collections import deque
import hashlib

# Optional imports with fallbacks
torch = None
nn = None
optim = None
try:
    import torch
    import torch.nn as nn
    import torch.optim as optim
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False

tf: Any = None
keras: Any = None
Sequential = None
Input = None
Flatten = None
Dense = None
Dropout = None
BatchNormalization = None
EarlyStopping = None
try:
    tf = importlib.import_module("tensorflow")
    keras = importlib.import_module("tensorflow.keras")
    keras_models = importlib.import_module("tensorflow.keras.models")
    keras_layers = importlib.import_module("tensorflow.keras.layers")
    keras_callbacks = importlib.import_module("tensorflow.keras.callbacks")
    Sequential = keras_models.Sequential
    BatchNormalization = keras_layers.BatchNormalization
    Dense = keras_layers.Dense
    Dropout = keras_layers.Dropout
    Flatten = keras_layers.Flatten
    Input = keras_layers.Input
    EarlyStopping = keras_callbacks.EarlyStopping
    TF_AVAILABLE = True
except ImportError:
    TF_AVAILABLE = False

optuna: Any = None
try:
    optuna = importlib.import_module("optuna")
    OPTUNA_AVAILABLE = True
except ImportError:
    OPTUNA_AVAILABLE = False


class ArquiteturaDeepLearning(Enum):
    """Arquiteturas catalogadas; apenas MLP está implementada."""
    MLP = "mlp"                           # Multi-Layer Perceptron
    CNN = "cnn"                           # Convolutional Neural Network
    RNN = "rnn"                           # Recurrent Neural Network
    LSTM = "lstm"                         # Long Short-Term Memory
    GRU = "gru"                           # Gated Recurrent Unit
    TRANSFORMER = "transformer"           # Transformer
    AUTOENCODER = "autoencoder"           # Autoencoder
    VAE = "vae"                           # Variational Autoencoder
    GAN = "gan"                           # Generative Adversarial Network
    RESNET = "resnet"                     # Residual Network
    DENSENET = "densenet"                 # Dense Network
    MOBILENET = "mobilenet"               # Mobile Network
    BERT = "bert"                         # Bidirectional Encoder Representations
    GPT = "gpt"                           # Generative Pre-trained Transformer
    CUSTOM = "custom"                     # Custom architecture


class TipoOtimizacao(Enum):
    """Tipos de otimização"""
    SGD = "sgd"
    ADAM = "adam"
    ADAMW = "adamw"
    RMSPROP = "rmsprop"
    ADAGRAD = "adagrad"
    NADAM = "nadam"
    LION = "lion"


class LRScheduler(Enum):
    """Learning rate schedulers"""
    CONSTANT = "constant"
    STEP = "step"
    EXPONENTIAL = "exponential"
    COSINE = "cosine"
    PLATEAU = "plateau"
    CYCLICAL = "cyclical"
    WARMUP = "warmup"


@dataclass
class ConfigDeepLearning:
    """Configuração para aprendizado profundo"""
    arquitetura: ArquiteturaDeepLearning
    input_shape: Tuple[int, ...]
    output_shape: Tuple[int, ...]
    num_camadas: int = 5
    unidades_por_camada: List[int] = field(default_factory=lambda: [512, 256, 128, 64, 32])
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
    """Resultado de treinamento deep learning"""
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
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class ModeloPreTreinado:
    """Modelo pré-treinado para transfer learning"""
    nome: str
    arquitetura: str
    camadas_congeladas: int
    camadas_treinaveis: int
    dataset_origem: str
    accuracy_origem: float
    caminho_pesos: Optional[str] = None


class AprendizadoProfundo:
    """
    Sistema de aprendizado profundo avançado.
    """
    
    def __init__(self, device: str = "auto"):
        self.device = self._detectar_device(device)
        self.modelos: Dict[str, Any] = {}
        self.historico_treinamentos: deque = deque(maxlen=100)
        self.modelos_pre_treinados: Dict[str, ModeloPreTreinado] = {}
        self._init_modelos_pre_treinados()
    
    def _detectar_device(self, device: str) -> str:
        """Detectar melhor device para treinamento"""
        if device == "auto":
            if TORCH_AVAILABLE and torch is not None and torch.cuda.is_available():
                return "cuda"
            elif (
                TF_AVAILABLE
                and tf is not None
                and len(tf.config.list_physical_devices("GPU")) > 0
            ):
                return "gpu"
            else:
                return "cpu"
        return device
    
    def _init_modelos_pre_treinados(self):
        """Inicializar catálogo de modelos pré-treinados"""
        self.modelos_pre_treinados = {
            "resnet50": ModeloPreTreinado(
                nome="ResNet50",
                arquitetura="CNN",
                camadas_congeladas=100,
                camadas_treinaveis=50,
                dataset_origem="ImageNet",
                accuracy_origem=0.92
            ),
            "vgg16": ModeloPreTreinado(
                nome="VGG16",
                arquitetura="CNN",
                camadas_congeladas=15,
                camadas_treinaveis=34,
                dataset_origem="ImageNet",
                accuracy_origem=0.90
            ),
            "bert_base": ModeloPreTreinado(
                nome="BERT-Base",
                arquitetura="Transformer",
                camadas_congeladas=10,
                camadas_treinaveis=12,
                dataset_origem="BooksCorpus",
                accuracy_origem=0.88
            )
        }
    
    def criar_modelo(self, config: ConfigDeepLearning) -> str:
        """Criar modelo de deep learning"""
        self._validar_configuracao(config)
        if config.arquitetura is not ArquiteturaDeepLearning.MLP:
            raise NotImplementedError(
                f"A arquitetura '{config.arquitetura.value}' ainda não foi "
                "implementada; somente MLP está disponível."
            )

        model_id = hashlib.md5(f"{config.arquitetura.value}{datetime.now(timezone.utc)}".encode()).hexdigest()[:12]
        
        if TORCH_AVAILABLE and nn is not None:
            model = self._criar_modelo_pytorch(config)
            framework = "pytorch"
        elif TF_AVAILABLE and Sequential is not None:
            model = self._criar_modelo_keras(config)
            framework = "keras"
        else:
            raise RuntimeError("Nenhum framework deep learning disponível")
        
        self.modelos[model_id] = {
            'model': model,
            'config': config,
            'framework': framework
        }
        
        return model_id
    
    @staticmethod
    def _validar_configuracao(config: ConfigDeepLearning) -> None:
        if not isinstance(config, ConfigDeepLearning):
            raise TypeError("config deve ser uma instância de ConfigDeepLearning.")
        if not isinstance(config.arquitetura, ArquiteturaDeepLearning):
            raise TypeError("arquitetura deve ser uma instância de ArquiteturaDeepLearning.")
        if not config.input_shape or any(
            not isinstance(dim, int) or isinstance(dim, bool) or dim < 1
            for dim in config.input_shape
        ):
            raise ValueError("input_shape deve conter dimensões positivas.")
        if not config.output_shape or any(
            not isinstance(dim, int) or isinstance(dim, bool) or dim < 1
            for dim in config.output_shape
        ):
            raise ValueError("output_shape deve conter dimensões positivas.")
        if not config.unidades_por_camada or any(
            not isinstance(unidade, int)
            or isinstance(unidade, bool)
            or unidade < 1
            for unidade in config.unidades_por_camada
        ):
            raise ValueError("unidades_por_camada deve conter inteiros positivos.")
        if not isinstance(config.otimizador, TipoOtimizacao):
            raise TypeError("otimizador deve ser uma instância de TipoOtimizacao.")
        if not math.isfinite(config.learning_rate) or config.learning_rate <= 0:
            raise ValueError("learning_rate deve ser positivo.")
        if (
            not isinstance(config.batch_size, int)
            or isinstance(config.batch_size, bool)
            or config.batch_size < 1
        ):
            raise ValueError("batch_size deve ser positivo.")
        if (
            not isinstance(config.epochs, int)
            or isinstance(config.epochs, bool)
            or config.epochs < 1
        ):
            raise ValueError("epochs deve ser positivo.")
        if not 0 <= config.dropout_rate < 1:
            raise ValueError("dropout_rate deve estar no intervalo [0, 1).")
        if (
            not isinstance(config.early_stopping_patience, int)
            or isinstance(config.early_stopping_patience, bool)
            or config.early_stopping_patience < 0
        ):
            raise ValueError("early_stopping_patience não pode ser negativo.")
        if (
            not math.isfinite(config.l1_reg)
            or not math.isfinite(config.l2_reg)
            or config.l1_reg < 0
            or config.l2_reg < 0
        ):
            raise ValueError("l1_reg e l2_reg devem ser valores finitos não negativos.")
    
    def _criar_modelo_pytorch(self, config: ConfigDeepLearning) -> Any:
        """Criar modelo PyTorch"""
        if not TORCH_AVAILABLE or nn is None:
            raise RuntimeError("PyTorch não está disponível.")

        layers = []
        layers.append(nn.Flatten())
        input_size = math.prod(config.input_shape)
        
        # Hidden layers
        prev_size = input_size
        for units in config.unidades_por_camada:
            layers.append(nn.Linear(prev_size, units))
            
            if config.use_batch_norm:
                layers.append(nn.BatchNorm1d(units))
            
            layers.append(nn.ReLU())
            
            if config.use_dropout:
                layers.append(nn.Dropout(config.dropout_rate))
            
            prev_size = units
        
        # Output layer
        output_size = math.prod(config.output_shape)
        layers.append(nn.Linear(prev_size, output_size))
        
        return nn.Sequential(*layers)
    
    def _criar_modelo_keras(self, config: ConfigDeepLearning) -> Any:
        """Criar modelo Keras"""
        if not (
            TF_AVAILABLE
            and keras is not None
            and Sequential is not None
            and Input is not None
            and Flatten is not None
            and Dense is not None
            and BatchNormalization is not None
            and Dropout is not None
        ):
            raise RuntimeError("TensorFlow/Keras não está disponível.")

        model = Sequential([Input(shape=config.input_shape), Flatten()])
        regularizer = (
            keras.regularizers.L1L2(l1=config.l1_reg, l2=config.l2_reg)
            if config.l1_reg or config.l2_reg
            else None
        )
        model.add(Dense(
            config.unidades_por_camada[0],
            activation="relu",
            kernel_regularizer=regularizer,
        ))
        
        if config.use_batch_norm:
            model.add(BatchNormalization())
        
        # Hidden layers
        for units in config.unidades_por_camada[1:]:
            model.add(Dense(
                units, activation='relu', kernel_regularizer=regularizer
            ))
            
            if config.use_batch_norm:
                model.add(BatchNormalization())
            
            if config.use_dropout:
                model.add(Dropout(config.dropout_rate))
        
        # Output layer
        output_size = math.prod(config.output_shape)
        model.add(Dense(
            output_size, activation='linear', kernel_regularizer=regularizer
        ))
        
        optimizer_classes = {
            TipoOtimizacao.ADAM: keras.optimizers.Adam,
            TipoOtimizacao.ADAMW: getattr(keras.optimizers, "AdamW", None),
            TipoOtimizacao.SGD: keras.optimizers.SGD,
            TipoOtimizacao.RMSPROP: keras.optimizers.RMSprop,
            TipoOtimizacao.ADAGRAD: keras.optimizers.Adagrad,
            TipoOtimizacao.NADAM: getattr(keras.optimizers, "Nadam", None),
        }
        optimizer_class = optimizer_classes.get(config.otimizador)
        if optimizer_class is None:
            raise NotImplementedError(
                f"O otimizador '{config.otimizador.value}' não está disponível no Keras."
            )
        
        model.compile(
            optimizer=optimizer_class(learning_rate=config.learning_rate),
            loss='mse',
            metrics=['mae']
        )
        
        return model
    
    def transfer_learning(
        self,
        modelo_base_id: str,
        novo_output_shape: Tuple[int, ...],
        camadas_congeladas: Optional[int] = None,
        learning_rate_fine_tune: float = 0.0001
    ) -> str:
        """Aplicar transfer learning"""
        if modelo_base_id not in self.modelos_pre_treinados:
            raise ValueError(f"Modelo {modelo_base_id} não encontrado")
        raise NotImplementedError(
            f"Transfer learning para '{modelo_base_id}' com saída "
            f"{novo_output_shape}, camadas_congeladas={camadas_congeladas}, e "
            f"learning_rate={learning_rate_fine_tune} não está disponível: "
            "o catálogo contém apenas metadados, sem pesos pré-treinados."
        )
    
    def fine_tuning(
        self,
        modelo_id: str,
        X_train: Any,
        y_train: Any,
        X_val: Optional[Any] = None,
        y_val: Optional[Any] = None,
        epochs: int = 50,
        learning_rate: Optional[float] = None
    ) -> ResultadoTreinamento:
        """Treinar a MLP por MSE; métricas de classificação não se aplicam."""
        if modelo_id not in self.modelos:
            raise ValueError(f"Modelo {modelo_id} não encontrado")

        model_info = self.modelos[modelo_id]
        if "config" not in model_info or "framework" not in model_info:
            raise ValueError("O identificador não corresponde a um modelo MLP treinável.")
        config = model_info["config"]
        self._validar_configuracao(config)
        if config.arquitetura is not ArquiteturaDeepLearning.MLP:
            raise NotImplementedError("Somente modelos MLP podem ser treinados.")
        if not isinstance(epochs, int) or isinstance(epochs, bool) or epochs < 1:
            raise ValueError("epochs deve ser positivo.")
        if (X_val is None) != (y_val is None):
            raise ValueError("X_val e y_val devem ser fornecidos juntos.")

        rate = learning_rate if learning_rate is not None else config.learning_rate
        if not math.isfinite(rate) or rate <= 0:
            raise ValueError("learning_rate deve ser positivo.")

        inicio = datetime.now(timezone.utc)
        if model_info["framework"] == "pytorch":
            result = self._treinar_pytorch(
                modelo_id, model_info, X_train, y_train, X_val, y_val, epochs, rate
            )
        elif model_info["framework"] == "keras":
            result = self._treinar_keras(
                modelo_id, model_info, X_train, y_train, X_val, y_val, epochs, rate
            )
        else:
            raise ValueError(f"Framework de modelo não suportado: {model_info['framework']}")

        result.tempo_treinamento_segundos = (
            datetime.now(timezone.utc) - inicio
        ).total_seconds()
        self.historico_treinamentos.append(result)
        return result

    @staticmethod
    def _normalizar_tensores_pytorch(
        dados: Any,
        rotulos: Any,
        input_shape: Tuple[int, ...],
        output_shape: Tuple[int, ...],
    ) -> Tuple[Any, Any]:
        if torch is None:
            raise RuntimeError("PyTorch não está disponível.")

        x = torch.as_tensor(dados, dtype=torch.float32)
        if tuple(x.shape) == input_shape:
            x = x.unsqueeze(0)
        elif x.ndim != len(input_shape) + 1 or tuple(x.shape[1:]) != input_shape:
            raise ValueError(
                f"X deve ter formato (amostras, {input_shape}) ou {input_shape}; "
                f"recebido {tuple(x.shape)}."
            )
        if x.shape[0] == 0:
            raise ValueError("Os dados de treino não podem estar vazios.")

        y = torch.as_tensor(rotulos, dtype=torch.float32)
        output_size = math.prod(output_shape)
        if y.ndim == 0:
            y = y.reshape(1)
        if y.shape[0] != x.shape[0] and y.numel() == x.shape[0] * output_size:
            y = y.reshape(x.shape[0], output_size)
        if y.numel() != x.shape[0] * output_size:
            raise ValueError(
                f"y deve conter {x.shape[0] * output_size} valores para as "
                f"amostras e saída configuradas; recebido {y.numel()}."
            )
        return x, y.reshape(x.shape[0], output_size)

    def _treinar_pytorch(
        self,
        modelo_id: str,
        model_info: Dict[str, Any],
        X_train: Any,
        y_train: Any,
        X_val: Optional[Any],
        y_val: Optional[Any],
        epochs: int,
        learning_rate: float,
    ) -> ResultadoTreinamento:
        if not (TORCH_AVAILABLE and torch is not None and nn is not None and optim is not None):
            raise RuntimeError("PyTorch não está disponível.")

        config = model_info["config"]
        model = model_info["model"]
        if not isinstance(model, nn.Module):
            raise TypeError("O modelo registrado não é uma instância PyTorch treinável.")

        x_train, targets = self._normalizar_tensores_pytorch(
            X_train, y_train, config.input_shape, config.output_shape
        )
        x_val = val_targets = None
        if X_val is not None and y_val is not None:
            x_val, val_targets = self._normalizar_tensores_pytorch(
                X_val, y_val, config.input_shape, config.output_shape
            )

        device_name = "cuda" if self.device == "gpu" else self.device
        device = torch.device(device_name)
        model.to(device)
        x_train = x_train.to(device)
        targets = targets.to(device)
        if x_val is not None and val_targets is not None:
            x_val = x_val.to(device)
            val_targets = val_targets.to(device)

        optimizer_classes = {
            TipoOtimizacao.SGD: optim.SGD,
            TipoOtimizacao.ADAM: optim.Adam,
            TipoOtimizacao.ADAMW: optim.AdamW,
            TipoOtimizacao.RMSPROP: optim.RMSprop,
            TipoOtimizacao.ADAGRAD: optim.Adagrad,
            TipoOtimizacao.NADAM: getattr(optim, "NAdam", None),
        }
        optimizer_class = optimizer_classes.get(config.otimizador)
        if optimizer_class is None:
            raise NotImplementedError(
                f"O otimizador '{config.otimizador.value}' não está implementado no PyTorch."
            )
        optimizer = optimizer_class(
            model.parameters(), lr=learning_rate, weight_decay=config.l2_reg
        )

        torch_nn = nn

        def loss_for(predictions: Any, expected: Any) -> Any:
            loss = torch_nn.functional.mse_loss(predictions, expected)
            if config.l1_reg:
                penalty = sum(parameter.abs().sum() for parameter in model.parameters())
                loss = loss + config.l1_reg * penalty
            return loss

        sample_count = x_train.shape[0]
        if config.use_batch_norm and sample_count == 1:
            raise ValueError("Batch normalization exige ao menos duas amostras de treino.")
        batch_size = min(config.batch_size, sample_count)
        if config.use_batch_norm:
            batch_size = max(batch_size, 2)

        train_losses: List[float] = []
        val_losses: List[float] = []
        best_state = None
        best_epoch = 0
        best_loss = float("inf")
        epochs_without_improvement = 0

        for epoch in range(epochs):
            model.train()
            order = torch.randperm(sample_count, device=device)
            batches = [
                order[start:start + batch_size]
                for start in range(0, sample_count, batch_size)
            ]
            if (
                config.use_batch_norm
                and len(batches) > 1
                and len(batches[-1]) == 1
            ):
                batches[-2] = torch.cat((batches[-2], batches[-1]))
                batches.pop()

            total_loss = 0.0
            for indices in batches:
                optimizer.zero_grad()
                predictions = model(x_train[indices])
                loss = loss_for(predictions, targets[indices])
                loss.backward()
                optimizer.step()
                total_loss += loss.item() * len(indices)
            train_loss = total_loss / sample_count
            train_losses.append(train_loss)

            validation_loss = None
            if x_val is not None and val_targets is not None:
                model.eval()
                with torch.no_grad():
                    validation_loss = loss_for(model(x_val), val_targets).item()
                val_losses.append(validation_loss)

            monitored_loss = validation_loss if validation_loss is not None else train_loss
            if monitored_loss < best_loss:
                best_loss = monitored_loss
                best_epoch = epoch
                best_state = copy.deepcopy(model.state_dict())
                epochs_without_improvement = 0
            else:
                epochs_without_improvement += 1

            if (
                validation_loss is not None
                and config.early_stopping_patience > 0
                and epochs_without_improvement >= config.early_stopping_patience
            ):
                break

        if best_state is not None:
            model.load_state_dict(best_state)
        model.eval()
        with torch.no_grad():
            final_train_loss = loss_for(model(x_train), targets).item()
            final_val_loss = (
                loss_for(model(x_val), val_targets).item()
                if x_val is not None and val_targets is not None
                else None
            )
        model_info["model"] = model
        history = {"loss": train_losses}
        if val_losses:
            history["val_loss"] = val_losses

        return ResultadoTreinamento(
            model_id=modelo_id,
            arquitetura=config.arquitetura.value,
            final_loss=final_train_loss,
            final_val_loss=final_val_loss,
            best_epoch=best_epoch,
            accuracy=None,
            f1_score=None,
            precision=None,
            recall=None,
            tempo_treinamento_segundos=0.0,
            history=history,
            hiperparametros={
                "epochs": len(train_losses),
                "learning_rate": learning_rate,
                "batch_size": batch_size,
                "otimizador": config.otimizador.value,
            },
        )

    def _treinar_keras(
        self,
        modelo_id: str,
        model_info: Dict[str, Any],
        X_train: Any,
        y_train: Any,
        X_val: Optional[Any],
        y_val: Optional[Any],
        epochs: int,
        learning_rate: float,
    ) -> ResultadoTreinamento:
        if not (TF_AVAILABLE and tf is not None and keras is not None):
            raise RuntimeError("TensorFlow/Keras não está disponível.")

        config = model_info["config"]
        model = model_info["model"]
        x_train = tf.convert_to_tensor(X_train, dtype=tf.float32)
        if tuple(x_train.shape) == config.input_shape:
            x_train = tf.expand_dims(x_train, axis=0)
        elif (
            x_train.shape.rank != len(config.input_shape) + 1
            or tuple(x_train.shape[1:]) != config.input_shape
        ):
            raise ValueError(
                f"X_train deve ter formato (amostras, {config.input_shape}); "
                f"recebido {tuple(x_train.shape)}."
            )
        if int(tf.shape(x_train)[0].numpy()) == 0:
            raise ValueError("Os dados de treino não podem estar vazios.")
        y_train = tf.convert_to_tensor(y_train, dtype=tf.float32)
        expected_train_values = (
            int(tf.shape(x_train)[0].numpy()) * math.prod(config.output_shape)
        )
        if int(tf.size(y_train).numpy()) != expected_train_values:
            raise ValueError(
                f"y_train deve conter {expected_train_values} valores; "
                f"recebido {int(tf.size(y_train).numpy())}."
            )
        y_train = tf.reshape(
            y_train, (tf.shape(x_train)[0], math.prod(config.output_shape))
        )

        validation_data = None
        if X_val is not None and y_val is not None:
            x_val = tf.convert_to_tensor(X_val, dtype=tf.float32)
            if tuple(x_val.shape) == config.input_shape:
                x_val = tf.expand_dims(x_val, axis=0)
            elif (
                x_val.shape.rank != len(config.input_shape) + 1
                or tuple(x_val.shape[1:]) != config.input_shape
            ):
                raise ValueError(
                    f"X_val deve ter formato (amostras, {config.input_shape}); "
                    f"recebido {tuple(x_val.shape)}."
                )
            if int(tf.shape(x_val)[0].numpy()) == 0:
                raise ValueError("Os dados de validação não podem estar vazios.")
            y_val = tf.convert_to_tensor(y_val, dtype=tf.float32)
            expected_val_values = (
                int(tf.shape(x_val)[0].numpy()) * math.prod(config.output_shape)
            )
            if int(tf.size(y_val).numpy()) != expected_val_values:
                raise ValueError(
                    f"y_val deve conter {expected_val_values} valores; "
                    f"recebido {int(tf.size(y_val).numpy())}."
                )
            y_val = tf.reshape(
                y_val, (tf.shape(x_val)[0], math.prod(config.output_shape))
            )
            validation_data = (x_val, y_val)

        optimizer_classes = {
            TipoOtimizacao.ADAM: keras.optimizers.Adam,
            TipoOtimizacao.ADAMW: getattr(keras.optimizers, "AdamW", None),
            TipoOtimizacao.SGD: keras.optimizers.SGD,
            TipoOtimizacao.RMSPROP: keras.optimizers.RMSprop,
            TipoOtimizacao.ADAGRAD: keras.optimizers.Adagrad,
            TipoOtimizacao.NADAM: getattr(keras.optimizers, "Nadam", None),
        }
        optimizer_class = optimizer_classes.get(config.otimizador)
        if optimizer_class is None:
            raise NotImplementedError(
                f"O otimizador '{config.otimizador.value}' não está implementado no Keras."
            )
        model.compile(
            optimizer=optimizer_class(learning_rate=learning_rate),
            loss="mse",
            metrics=["mae"],
        )

        callbacks = []
        if (
            validation_data is not None
            and config.early_stopping_patience > 0
            and EarlyStopping is not None
        ):
            callbacks.append(EarlyStopping(
                monitor="val_loss",
                patience=config.early_stopping_patience,
                restore_best_weights=True,
            ))
        fit_result = model.fit(
            x_train,
            y_train,
            validation_data=validation_data,
            epochs=epochs,
            batch_size=config.batch_size,
            callbacks=callbacks,
            verbose=0,
        )
        train_losses = [float(value) for value in fit_result.history["loss"]]
        val_losses = [
            float(value) for value in fit_result.history.get("val_loss", [])
        ]
        monitored_losses = val_losses or train_losses
        best_epoch = min(
            range(len(monitored_losses)), key=monitored_losses.__getitem__
        )
        final_train_loss = float(model.evaluate(x_train, y_train, verbose=0)[0])
        final_val_loss = (
            float(model.evaluate(validation_data[0], validation_data[1], verbose=0)[0])
            if validation_data is not None
            else None
        )
        history = {"loss": train_losses}
        if val_losses:
            history["val_loss"] = val_losses
        model_info["model"] = model
        return ResultadoTreinamento(
            model_id=modelo_id,
            arquitetura=config.arquitetura.value,
            final_loss=final_train_loss,
            final_val_loss=final_val_loss,
            best_epoch=best_epoch,
            accuracy=None,
            f1_score=None,
            precision=None,
            recall=None,
            tempo_treinamento_segundos=0.0,
            history=history,
            hiperparametros={
                "epochs": len(train_losses),
                "learning_rate": learning_rate,
                "batch_size": config.batch_size,
                "otimizador": config.otimizador.value,
            },
        )

    
    def otimizacao_hiperparametros(
        self,
        config_base: ConfigDeepLearning,
        X_train: Any,
        y_train: Any,
        X_val: Any,
        y_val: Any,
        n_trials: int = 100
    ) -> Dict[str, Any]:
        """Otimizar hiperparâmetros com Optuna"""
        if not OPTUNA_AVAILABLE or optuna is None:
            return {'erro': 'Optuna não disponível', 'melhores_params': {}}

        self._validar_configuracao(config_base)
        if config_base.arquitetura is not ArquiteturaDeepLearning.MLP:
            raise NotImplementedError("A otimização está disponível somente para MLP.")
        if not isinstance(n_trials, int) or isinstance(n_trials, bool) or n_trials < 1:
            raise ValueError("n_trials deve ser positivo.")

        def objective(trial):
            lr = trial.suggest_float('learning_rate', 1e-5, 1e-1, log=True)
            batch_size = trial.suggest_categorical('batch_size', [8, 16, 32, 64, 128])
            dropout = trial.suggest_float('dropout', 0.1, 0.5)

            trial_config = ConfigDeepLearning(
                **{
                    **config_base.__dict__,
                    "learning_rate": lr,
                    "batch_size": batch_size,
                    "dropout_rate": dropout,
                }
            )
            model_id = self.criar_modelo(trial_config)
            try:
                result = self.fine_tuning(
                    model_id, X_train, y_train, X_val, y_val,
                    epochs=config_base.epochs,
                )
                return (
                    result.final_val_loss
                    if result.final_val_loss is not None
                    else result.final_loss
                )
            finally:
                self.modelos.pop(model_id, None)

        study = optuna.create_study(direction='minimize')
        study.optimize(objective, n_trials=n_trials)
        
        return {
            'melhores_params': study.best_params,
            'melhor_score': study.best_value,
            'n_trials': len(study.trials),
            'optimization_history': [t.value for t in study.trials]
        }
    
    def criar_lr_scheduler(
        self,
        otimizador: Any,
        scheduler_type: LRScheduler,
        **kwargs
    ) -> Any:
        """Criar learning rate scheduler"""
        if not TORCH_AVAILABLE or optim is None:
            raise RuntimeError("PyTorch não está disponível para criar schedulers.")
        
        if scheduler_type == LRScheduler.STEP:
            return optim.lr_scheduler.StepLR(
                otimizador,
                step_size=kwargs.get('step_size', 30),
                gamma=kwargs.get('gamma', 0.1)
            )
        elif scheduler_type == LRScheduler.COSINE:
            return optim.lr_scheduler.CosineAnnealingLR(
                otimizador,
                T_max=kwargs.get('T_max', 100)
            )
        elif scheduler_type == LRScheduler.PLATEAU:
            return optim.lr_scheduler.ReduceLROnPlateau(
                otimizador,
                mode='min',
                factor=kwargs.get('factor', 0.1),
                patience=kwargs.get('patience', 10)
            )
        elif scheduler_type == LRScheduler.EXPONENTIAL:
            return optim.lr_scheduler.ExponentialLR(
                otimizador,
                gamma=kwargs.get('gamma', 0.95)
            )
        
        if scheduler_type is LRScheduler.CONSTANT:
            return None
        raise NotImplementedError(
            f"O scheduler '{scheduler_type.value}' ainda não foi implementado."
        )
    
    def data_augmentation(
        self,
        data: Any,
        tecnicas: Optional[List[str]] = None
    ) -> Any:
        """Aplicar data augmentation"""
        if tecnicas is None:
            tecnicas = ['noise', 'scale', 'shift']
        
        augmented_data = []
        
        for item in data:
            augmented_data.append(item)  # Original
            
            for tecnica in tecnicas:
                if tecnica == 'noise':
                    # Adicionar ruído gaussiano
                    noise = random.gauss(0, 0.01)
                    augmented_data.append(item + noise)
                elif tecnica == 'scale':
                    # Scaling
                    scale = random.uniform(0.95, 1.05)
                    augmented_data.append(item * scale)
                elif tecnica == 'shift':
                    # Shifting
                    shift = random.uniform(-0.1, 0.1)
                    augmented_data.append(item + shift)
        
        return augmented_data
    
    def feature_extraction_profunda(
        self,
        modelo_id: str,
        dados: Any,
        camada_extracao: Optional[str] = None
    ) -> Any:
        """Extrair features de camadas profundas"""
        if modelo_id not in self.modelos:
            raise ValueError(f"Modelo {modelo_id} não encontrado")
        
        raise NotImplementedError(
            f"A extração de features do modelo '{modelo_id}' na camada "
            f"'{camada_extracao or 'penultimate'}' ainda não está implementada "
            f"para dados do tipo {type(dados).__name__}."
        )
    
    def salvar_modelo(self, modelo_id: str, caminho: str):
        """Salvar modelo treinado"""
        if modelo_id not in self.modelos:
            raise ValueError(f"Modelo {modelo_id} não encontrado")
        
        info = self.modelos[modelo_id]
        
        # Salvar config e metadata
        metadata = {
            'model_id': modelo_id,
            'config': {
                'arquitetura': info['config'].arquitetura.value,
                'input_shape': info['config'].input_shape,
                'output_shape': info['config'].output_shape
            },
            'framework': info['framework'],
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
        
        with open(f"{caminho}_metadata.json", 'w') as f:
            json.dump(metadata, f, indent=2)
        
        # Salvar modelo (simulação)
        with open(f"{caminho}_model.pkl", 'wb') as f:
            pickle.dump(info, f)
    
    def carregar_modelo(self, caminho: str) -> str:
        """Carregar modelo salvo"""
        with open(f"{caminho}_metadata.json", 'r') as f:
            metadata = json.load(f)
        
        with open(f"{caminho}_model.pkl", 'rb') as f:
            modelo_info = pickle.load(f)
        
        model_id = metadata['model_id']
        self.modelos[model_id] = modelo_info
        
        return model_id
    
    def get_status(self) -> Dict[str, Any]:
        """Obter status do sistema de aprendizado profundo"""
        return {
            'device': self.device,
            'modelos_criados': len(self.modelos),
            'treinamentos_realizados': len(self.historico_treinamentos),
            'modelos_pre_treinados_disponiveis': list(self.modelos_pre_treinados.keys()),
            'frameworks_disponiveis': {
                'pytorch': TORCH_AVAILABLE,
                'tensorflow': TF_AVAILABLE,
                'optuna': OPTUNA_AVAILABLE
            },
            'ultimo_treinamento': self.historico_treinamentos[-1].timestamp if self.historico_treinamentos else None
        }