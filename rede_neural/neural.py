"""Componentes neurais reutilizáveis da SYLPF.

O classificador principal recebe vetores de intenção com 512 dimensões. A rede
mantém as camadas históricas 0, 2 e 4 para carregar pesos já existentes e
acrescenta blocos residuais com comporta inicialmente neutra. Entradas em forma
de sequência também podem usar autoatenção com máscara de padding.

PyTorch é opcional para que o restante da aplicação continue abrindo sem ele.
"""

from __future__ import annotations

try:
    import torch
    from torch import nn
    TORCH_AVAILABLE = True
except ImportError:
    torch = None
    nn = None
    TORCH_AVAILABLE = False


if TORCH_AVAILABLE:
    class ResidualBlock(nn.Module):
        """Bloco residual pré-normalizado; começa como identidade."""

        def __init__(self, dim: int, dropout: float = 0.1, expansion: int = 2):
            super().__init__()
            if dim < 1 or expansion < 1:
                raise ValueError("dim e expansion precisam ser positivos.")
            if not 0.0 <= dropout < 1.0:
                raise ValueError("dropout precisa estar entre 0 e 1.")
            self.norm = nn.LayerNorm(dim)
            self.linear1 = nn.Linear(dim, dim * expansion)
            self.linear2 = nn.Linear(dim * expansion, dim)
            self.activation = nn.GELU()
            self.dropout = nn.Dropout(dropout)
            # Permite aproveitar pesos antigos sem alterar a saída na migração.
            self.gate = nn.Parameter(torch.zeros(()))

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            residual = x
            x = self.norm(x)
            x = self.linear1(x)
            x = self.activation(x)
            x = self.dropout(x)
            x = self.linear2(x)
            x = self.dropout(x)
            return residual + self.gate.tanh() * x


    class SelfAttentionBlock(nn.Module):
        """Autoatenção multicabeça para tensores batch × sequência × dimensão."""

        def __init__(self, dim: int, num_heads: int = 4, dropout: float = 0.1):
            super().__init__()
            if dim < 1 or num_heads < 1 or dim % num_heads:
                raise ValueError("dim precisa ser positivo e divisível por num_heads.")
            if not 0.0 <= dropout < 1.0:
                raise ValueError("dropout precisa estar entre 0 e 1.")
            self.num_heads = num_heads
            self.head_dim = dim // num_heads
            self.scale = self.head_dim ** -0.5
            self.norm = nn.LayerNorm(dim)
            self.qkv = nn.Linear(dim, dim * 3)
            self.proj = nn.Linear(dim, dim)
            self.dropout = nn.Dropout(dropout)
            self.gate = nn.Parameter(torch.zeros(()))

        def forward(
            self,
            x: torch.Tensor,
            attention_mask: torch.Tensor | None = None,
        ) -> torch.Tensor:
            if x.ndim != 3:
                raise ValueError("A atenção espera um tensor 3D (batch, sequência, dimensão).")
            batch, length, dim = x.shape
            if length < 1:
                raise ValueError("A sequência não pode estar vazia.")
            normalized = self.norm(x)
            qkv = self.qkv(normalized).reshape(
                batch, length, 3, self.num_heads, self.head_dim
            )
            q, k, v = qkv.permute(2, 0, 3, 1, 4).unbind(0)
            scores = (q @ k.transpose(-2, -1)) * self.scale
            if attention_mask is not None:
                if attention_mask.shape != (batch, length):
                    raise ValueError("attention_mask precisa ter formato (batch, sequência).")
                validos = attention_mask.to(device=x.device, dtype=torch.bool)
                scores = scores.masked_fill(~validos[:, None, None, :], torch.finfo(scores.dtype).min)
            pesos = self.dropout(torch.softmax(scores, dim=-1))
            contexto = (pesos @ v).transpose(1, 2).reshape(batch, length, dim)
            return x + self.gate.tanh() * self.dropout(self.proj(contexto))


    class SylphNeuralNetwork(nn.Module):
        """Classificador residual para vetores ou sequências de características.

        As camadas com nomes 0, 2 e 4 preservam compatibilidade com os pesos do
        classificador legado da SYLPF. Para vetores, uma máscara de atenção não
        é necessária; sequências podem ser fornecidas como tensor 3D.
        """

        def __init__(
            self,
            input_dim: int,
            num_classes: int = 10,
            hidden_dim: int = 96,
            num_res_blocks: int = 1,
            num_heads: int = 4,
            dropout: float = 0.1,
        ):
            super().__init__()
            if min(input_dim, num_classes, hidden_dim) < 1 or num_res_blocks < 0:
                raise ValueError("As dimensões precisam ser positivas e os blocos não negativos.")
            if num_heads < 1 or hidden_dim % num_heads:
                raise ValueError("hidden_dim precisa ser divisível por num_heads.")
            if not 0.0 <= dropout < 1.0:
                raise ValueError("dropout precisa estar entre 0 e 1.")
            self.input_dim = input_dim
            self.num_classes = num_classes
            self.hidden_dim = hidden_dim
            self.add_module("0", nn.Linear(input_dim, hidden_dim))
            self.add_module("1", nn.ReLU())
            self.res_blocks = nn.ModuleList(
                ResidualBlock(hidden_dim, dropout) for _ in range(num_res_blocks)
            )
            self.attention = SelfAttentionBlock(hidden_dim, num_heads, dropout)
            self.add_module("2", nn.Linear(hidden_dim, 48))
            self.add_module("3", nn.ReLU())
            self.add_module("4", nn.Linear(48, num_classes))
            self.apply(self._inicializar)

        @staticmethod
        def _inicializar(modulo: nn.Module) -> None:
            if isinstance(modulo, nn.Linear):
                nn.init.xavier_uniform_(modulo.weight)
                if modulo.bias is not None:
                    nn.init.zeros_(modulo.bias)
            elif isinstance(modulo, nn.LayerNorm):
                nn.init.ones_(modulo.weight)
                nn.init.zeros_(modulo.bias)

        def forward(
            self,
            x: torch.Tensor,
            attention_mask: torch.Tensor | None = None,
        ) -> torch.Tensor:
            if not isinstance(x, torch.Tensor) or x.ndim not in (2, 3):
                raise ValueError("A entrada precisa ser um tensor 2D ou 3D.")
            if x.shape[-1] != self.input_dim:
                raise ValueError(f"A última dimensão precisa ser {self.input_dim}.")
            x = self._modules["1"](self._modules["0"](x))
            for bloco in self.res_blocks:
                x = bloco(x)
            if x.ndim == 3:
                x = self.attention(x, attention_mask)
                if attention_mask is None:
                    x = x.mean(dim=1)
                else:
                    mascara = attention_mask.to(device=x.device, dtype=x.dtype).unsqueeze(-1)
                    x = (x * mascara).sum(dim=1) / mascara.sum(dim=1).clamp_min(1.0)
            x = self._modules["3"](self._modules["2"](x))
            return self._modules["4"](x)

        def predict_proba(self, x: torch.Tensor) -> torch.Tensor:
            """Retorna probabilidades sem calcular gradientes."""
            self.eval()
            with torch.inference_mode():
                return torch.softmax(self(x), dim=-1)


    SylpfNeuralNetwork = SylphNeuralNetwork
    SYLPFNeuralNetwork = SylphNeuralNetwork
else:
    class _PyTorchRequired:
        def __init__(self, *args, **kwargs):
            raise ImportError("Instale PyTorch para usar os componentes neurais da SYLPF.")

    ResidualBlock = _PyTorchRequired
    SelfAttentionBlock = _PyTorchRequired
    SylphNeuralNetwork = _PyTorchRequired
    SylpfNeuralNetwork = _PyTorchRequired
    SYLPFNeuralNetwork = _PyTorchRequired


__all__ = [
    "TORCH_AVAILABLE",
    "ResidualBlock",
    "SelfAttentionBlock",
    "SylphNeuralNetwork",
    "SylpfNeuralNetwork",
    "SYLPFNeuralNetwork",
]
