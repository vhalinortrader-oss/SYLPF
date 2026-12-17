"""Persistência atômica e backups para a memória da rede Sylpf."""

import json
import os
import shutil
import time
from dataclasses import asdict
from datetime import datetime
from typing import Any


def salvar(self: Any, criar_backup: bool = True) -> None:
    """Salva o modelo e a memória sem expor arquivos parcialmente gravados."""
    import torch

    self.dir.mkdir(parents=True, exist_ok=True)
    caminho_modelo = self.dir / "modelo.pt"
    caminho_memoria = self.dir / "memoria.json"
    tmp_modelo = self.dir / "modelo.pt.tmp"
    tmp_memoria = self.dir / "memoria.json.tmp"

    if criar_backup:
        if caminho_modelo.exists():
            shutil.copy2(caminho_modelo, self.dir / "modelo.pt.bak")
        if caminho_memoria.exists():
            shutil.copy2(caminho_memoria, self.dir / "memoria.json.bak")

    checkpoint = {
        "versao": "1.0",
        "timestamp": time.time(),
        "config_rede": {
            "vocab": len(self.vocab),
            "emb": self.rede.emb.embedding_dim,
            "hidden": self.rede.gru.hidden_size,
            "layers": self.rede.gru.num_layers,
        },
        "vocab": {
            "idx_para_char": self.vocab.idx_para_char,
            "char_para_idx": self.vocab.char_para_idx,
        },
        "modelo": self.rede.state_dict(),
        "otimizador": self.otimizador.state_dict(),
    }
    torch.save(checkpoint, tmp_modelo)
    os.replace(tmp_modelo, caminho_modelo)

    dados_json = {
        "versao": "1.0",
        "salvo_em": datetime.now().isoformat(),
        "contador": self.contador,
        "estado": asdict(self.estado),
        "vocab_idx_para_char": self.vocab.idx_para_char,
        "memoria": [asdict(episodio) for episodio in self.memoria],
    }
    with open(tmp_memoria, "w", encoding="utf-8") as arquivo:
        json.dump(dados_json, arquivo, ensure_ascii=False, indent=2)
    os.replace(tmp_memoria, caminho_memoria)


__all__ = ["salvar"]
