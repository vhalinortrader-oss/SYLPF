from __future__ import annotations

import json
import math
import random
import logging
from pathlib import Path
from datetime import datetime
from dataclasses import asdict, dataclass
from typing import List, Optional

try:
    import torch
    import torch.nn as nn
    from assistente.model import _RedeSylpf
    _TEM_TORCH = True
except ImportError:
    torch = None
    nn = None
    _RedeSylpf = None
    _TEM_TORCH = False

from assistente.vocabulario import SEP, Vocabulario

# Configura logger básico para acompanhar treinos e carregamento
logger = logging.getLogger("Sylpf")

_FRASES_CARINHO = [
    "Fico feliz em te ver por aqui 💛",
    "Senti sua falta!",
    "Que bom conversar com você.",
    "Estou aqui, sempre.",
    "Que alegria ter você de volta!",
    "Meu dia ficou melhor agora que você chegou ✨",
    "Conte comigo para o que precisar.",
    "Você faz diferença por aqui 💛",
]


@dataclass
class Episodio:
    entrada: str
    resposta: str
    timestamp: str
    peso_afetivo: float = 1.0  # Episódios marcantes podem ter mais peso no treino


@dataclass
class EstadoAfetivo:
    humor: float = 0.7          # 0.0 (triste/distante) a 1.0 (radiante/acolhedor)
    energia: float = 0.8        # 0.0 (cansada) a 1.0 (disposta)
    vinculo: float = 0.5        # Cresce conforme o histórico de conversas
    ultima_interacao: str = ""

    def atualizar(self, texto_usuario: str):
        agora = datetime.now().isoformat()
        self.ultima_interacao = agora
        self.vinculo = min(1.0, self.vinculo + 0.01)

        texto_lower = texto_usuario.lower()
        palavras_positivas = ("obrigado", "gosto", "amo", "feliz", "bom", "ótimo", "carinho", "legal")
        palavras_negativas = ("triste", "chato", "raiva", "odeio", "mal", "cansado", "difícil")

        if any(p in texto_lower for p in palavras_positivas):
            self.humor = min(1.0, self.humor + 0.05)
            self.energia = min(1.0, self.energia + 0.03)
        elif any(p in texto_lower for p in palavras_negativas):
            # Mantém empatia sem perder estabilidade
            self.humor = max(0.3, self.humor - 0.02)
            self.energia = max(0.2, self.energia - 0.02)


class InteligenciaSylpf:
    def __init__(
        self,
        diretorio: str = "sylpf_dados",
        lr: float = 3e-3,
        passo_treino: int = 5,
        max_memoria: int = 2000,
        emb_dim: int = 64,
        hidden_dim: int = 128,
        layers: int = 2,
        dispositivo: Optional[str] = None,
    ):
        if not _TEM_TORCH:
            raise RuntimeError(
                "PyTorch não está instalado. Instale com: pip install torch"
            )
        if not math.isfinite(lr) or lr <= 0:
            raise ValueError("lr deve ser um número finito positivo.")
        if passo_treino < 1 or max_memoria < 1:
            raise ValueError("passo_treino e max_memoria devem ser positivos.")
        if min(emb_dim, hidden_dim, layers) < 1:
            raise ValueError("As dimensões da rede devem ser positivas.")

        self.dir = Path(diretorio)
        self.dir.mkdir(parents=True, exist_ok=True)

        # Caminhos padronizados dos arquivos persistidos
        self.arq_vocab = self.dir / "vocabulario.json"
        self.arq_modelo = self.dir / "modelo_sylpf.pt"
        self.arq_memoria = self.dir / "memoria.json"
        self.arq_estado = self.dir / "estado_afetivo.json"

        # Hiperparâmetros
        self.lr = lr
        self.passo_treino = passo_treino
        self.max_memoria = max_memoria
        self.emb_dim = emb_dim
        self.hidden_dim = hidden_dim
        self.layers = layers

        # Define automaticamente GPU (CUDA/MPS) ou CPU
        if dispositivo:
            self.device = torch.device(dispositivo)
        elif torch.cuda.is_available():
            self.device = torch.device("cuda")
        else:
            self.device = torch.device("cpu")

        # Componentes internos
        self.estado = EstadoAfetivo()
        self.vocab = Vocabulario()
        self.memoria: List[Episodio] = []
        self.contador = 0
        self.historico_loss: List[float] = []

        self.modelo: Optional[_RedeSylpf] = None
        self.otimizador: Optional[torch.optim.Optimizer] = None
        self.criterio = nn.CrossEntropyLoss(ignore_index=0)  # Ignora <PAD> (id 0)

        self._carregar_ou_inicializar()

    def _carregar_ou_inicializar(self):
        """Carrega o estado salvo em disco ou inicializa uma nova instância do zero."""
        # 1. Estado Afetivo
        if self.arq_estado.exists():
            dados_estado = json.loads(self.arq_estado.read_text(encoding="utf-8"))
            self.estado = EstadoAfetivo(**dados_estado)

        # 2. Memória Episódica
        if self.arq_memoria.exists():
            lista_mem = json.loads(self.arq_memoria.read_text(encoding="utf-8"))
            self.memoria = [Episodio(**item) for item in lista_mem]
            self.contador = len(self.memoria)

        # 3. Vocabulário
        if self.arq_vocab.exists():
            self.vocab = Vocabulario.carregar(str(self.arq_vocab))
        else:
            # Inicializa vocabulário com frases base para não começar vazio
            self.vocab.adicionar_textos(_FRASES_CARINHO)

        # 4. Rede Neural e Otimizador
        self._construir_rede()
        if self.arq_modelo.exists():
            try:
                self.modelo, ckpt = _RedeSylpf.carregar_checkpoint(
                    str(self.arq_modelo), device=str(self.device)
                )
                if "optimizer_state_dict" in ckpt and self.otimizador:
                    self.otimizador.load_state_dict(ckpt["optimizer_state_dict"])
            except Exception as e:
                logger.warning(f"Falha ao carregar pesos antigos ({e}). Reinicializando rede.")

    def _construir_rede(self):
        """Instancia ou expande a rede caso o vocabulário tenha crescido."""
        if _RedeSylpf is None:
            raise RuntimeError("O modelo local requer PyTorch.")
        self.modelo = _RedeSylpf(
            vocab=len(self.vocab),
            emb=self.emb_dim,
            hidden=self.hidden_dim,
            layers=self.layers,
            pad_idx=self.vocab.char_para_idx.get("<PAD>", 0),
        ).to(self.device)
        self.otimizador = torch.optim.AdamW(self.modelo.parameters(), lr=self.lr)

    def _expandir_vocabulario_se_necessario(self, texto: str):
        """Se surgirem caracteres novos, expande o embedding preservando os pesos já aprendidos."""
        tamanho_antigo = len(self.vocab)
        self.vocab.adicionar(texto)
        tamanho_novo = len(self.vocab)

        if tamanho_novo > tamanho_antigo and self.modelo is not None:
            pesos_antigos = self.modelo.state_dict()
            self._construir_rede()

            with torch.no_grad():
                self.modelo.emb.weight[:tamanho_antigo].copy_(pesos_antigos["emb.weight"])
                self.modelo.cabeca.weight[:tamanho_antigo].copy_(pesos_antigos["cabeca.weight"])
                self.modelo.cabeca.bias[:tamanho_antigo].copy_(pesos_antigos["cabeca.bias"])
                # Copia pesos da GRU e LayerNorm intactos
                for k, v in pesos_antigos.items():
                    if not k.startswith(("emb.", "cabeca.")):
                        self.modelo.state_dict()[k].copy_(v)

    def _registrar_interacao(
        self, entrada: str, resposta: str, peso_afetivo: float
    ) -> None:
        if not isinstance(entrada, str) or not entrada.strip():
            raise ValueError("A pergunta não pode estar vazia.")
        if not isinstance(resposta, str) or not resposta.strip():
            raise ValueError("A resposta ensinada não pode estar vazia.")
        if (
            isinstance(peso_afetivo, bool)
            or not isinstance(peso_afetivo, (int, float))
            or not math.isfinite(peso_afetivo)
            or peso_afetivo < 0
        ):
            raise ValueError("peso_afetivo deve ser um número finito não negativo.")

        self._expandir_vocabulario_se_necessario(entrada + resposta)

        episodio = Episodio(
            entrada=entrada.strip(),
            resposta=resposta.strip(),
            timestamp=datetime.now().isoformat(),
            peso_afetivo=peso_afetivo,
        )
        self.memoria.append(episodio)
        if len(self.memoria) > self.max_memoria:
            # Remove os mais antigos mantendo os mais recentes
            self.memoria = self.memoria[-self.max_memoria :]

        self.estado.atualizar(entrada)
        self.contador += 1

    def registrar_interacao(
        self, entrada: str, resposta: str, peso_afetivo: float = 1.0
    ) -> Optional[float]:
        """Armazena uma interação e treina nos intervalos configurados."""
        self._registrar_interacao(entrada, resposta, peso_afetivo)
        perda = None
        if self.contador % self.passo_treino == 0:
            perda = self.treinar_lote()
        self.salvar()
        return perda

    def ensinar(
        self, entrada: str, resposta: str, peso_afetivo: float = 1.0
    ) -> float:
        """Registra e treina imediatamente um exemplo fornecido pelo usuário."""
        self._registrar_interacao(entrada, resposta, peso_afetivo)
        perda = self.treinar_lote()
        self.salvar()
        return perda

    def treinar_lote(self, epocas: int = 3, batch_size: int = 16, max_len: int = 160) -> float:
        """Treina a rede neural usando amostras da memória episódica."""
        if epocas < 1 or batch_size < 1 or max_len < 2:
            raise ValueError("epocas, batch_size e max_len devem ser positivos.")
        if not self.memoria or self.modelo is None or self.otimizador is None:
            return 0.0

        self.modelo.train()
        loss_media = 0.0
        passos = 0

        for _ in range(epocas):
            amostras = random.sample(self.memoria, min(len(self.memoria), batch_size))
            sequencias = []

            for ep in amostras:
                par = f"{ep.entrada}{SEP}{ep.resposta}"
                ids = self.vocab.codificar(par, adicionar_sos_eos=True, tamanho_max=max_len)
                sequencias.append(ids)

            tensor_dados = torch.tensor(sequencias, dtype=torch.long, device=self.device)
            entradas = tensor_dados[:, :-1]
            alvos = tensor_dados[:, 1:]

            self.otimizador.zero_grad()
            logits, _ = self.modelo(entradas)
            loss = self.criterio(logits.reshape(-1, len(self.vocab)), alvos.reshape(-1))
            loss.backward()

            # Evita explosão de gradiente
            torch.nn.utils.clip_grad_norm_(self.modelo.parameters(), max_norm=1.0)
            self.otimizador.step()

            loss_media += loss.item()
            passos += 1

        loss_final = loss_media / max(1, passos)
        self.historico_loss.append(loss_final)
        return loss_final

    def responder(self, prompt: str, max_tokens: int = 120, temperatura: Optional[float] = None) -> str:
        """Gera uma resposta combinando a rede neural e o estado afetivo."""
        if not isinstance(prompt, str):
            raise TypeError("prompt deve ser texto.")
        if not prompt.strip():
            return random.choice(_FRASES_CARINHO)
        if max_tokens < 1:
            raise ValueError("max_tokens deve ser positivo.")
        if not self.memoria:
            return (
                "O motor local ainda não tem exemplos de treino. "
                "Use !ensinar-local <pergunta> => <resposta>."
            )

        self._expandir_vocabulario_se_necessario(prompt)

        # Ajusta temperatura conforme o humor/energia caso não seja passada manualmente
        if temperatura is None:
            temperatura = 0.65 + (self.estado.energia * 0.25)
        if (
            isinstance(temperatura, bool)
            or not isinstance(temperatura, (int, float))
            or not math.isfinite(temperatura)
            or temperatura <= 0
        ):
            raise ValueError("temperatura deve ser um número finito positivo.")

        consulta = f"{prompt.strip()}{SEP}"
        ids_entrada = self.vocab.codificar(consulta, adicionar_sos_eos=False)
        sos_id = self.vocab.char_para_idx.get("<SOS>")
        if sos_id is not None:
            ids_entrada = [sos_id] + ids_entrada

        tensor_in = torch.tensor([ids_entrada], dtype=torch.long, device=self.device)
        eos_id = self.vocab.char_para_idx.get("<EOS>")

        if self.modelo is None:
            raise RuntimeError("O modelo local não foi inicializado.")
        ids_gerados = self.modelo.gerar(
            tensor_in,
            max_novos_tokens=max_tokens,
            temperatura=temperatura,
            eos_idx=eos_id,
        )
        resposta = self.vocab.decodificar(
            ids_gerados[0, tensor_in.shape[1]:].tolist()
        ).strip()
        self.salvar()
        return resposta or random.choice(_FRASES_CARINHO)

    def salvar(self) -> None:
        """Persiste vocabulário, pesos, memória e estado afetivo localmente."""
        if self.modelo is None or self.otimizador is None:
            raise RuntimeError("O modelo local não foi inicializado.")
        self.vocab.salvar(str(self.arq_vocab))
        self.arq_memoria.write_text(
            json.dumps(
                [asdict(item) for item in self.memoria],
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        self.arq_estado.write_text(
            json.dumps(asdict(self.estado), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self.modelo.salvar_checkpoint(
            str(self.arq_modelo),
            otimizador=self.otimizador,
            epoca=self.contador,
            loss=self.historico_loss[-1] if self.historico_loss else None,
        )


__all__ = ["Episodio", "EstadoAfetivo", "InteligenciaSylpf"]
