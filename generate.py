"""Geração autoregressiva de texto para a rede local da Sylpf."""

import math
from typing import Any

import torch
import torch.nn.functional as F


def _gerar(self: Any, contexto: str, max_len: int = 200) -> str:
    """Gera texto a partir do contexto já codificado pelo vocabulário da rede."""
    if not isinstance(contexto, str):
        raise TypeError("contexto deve ser texto.")
    if max_len < 1:
        raise ValueError("max_len deve ser positivo.")

    estava_treinando = self.rede.training
    dispositivo = next(self.rede.parameters()).device
    self.rede.eval()
    try:
        with torch.no_grad():
            ids = self.vocab.codificar(contexto) or [0]
            x = torch.tensor([ids], dtype=torch.long, device=dispositivo)
            logits, estado_oculto = self.rede(x)
            logits_atuais = logits[0, -1]

            temperatura = 0.7 + 0.6 * self.estado.excitacao
            if not math.isfinite(temperatura) or temperatura <= 0:
                raise ValueError("A temperatura de geração deve ser positiva.")

            saida = []
            separador_id = self.vocab.char_para_idx.get("\x00")
            for _ in range(max_len):
                probabilidades = F.softmax(logits_atuais / temperatura, dim=-1)
                proximo = int(torch.multinomial(probabilidades, 1).item())
                caractere = self.vocab.idx_para_char[proximo]
                if proximo == separador_id:
                    break
                saida.append(caractere)
                if len(saida) > 4 and saida[-2:] == ["\n", "\n"]:
                    break

                entrada = torch.tensor(
                    [[proximo]],
                    dtype=torch.long,
                    device=dispositivo,
                )
                logits, estado_oculto = self.rede(entrada, estado_oculto)
                logits_atuais = logits[0, -1]
    finally:
        self.rede.train(estava_treinando)

    return "".join(saida).strip() or "..."


__all__ = ["_gerar"]
