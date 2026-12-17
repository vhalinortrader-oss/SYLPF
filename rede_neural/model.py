import torch
import torch.nn as nn
import torch.nn.functional as F

class _RedeSylpf(nn.Module):
    def __init__(self, vocab, emb=64, hidden=128, layers=2, dropout=0.2, pad_idx=0, amarrar_pesos=False):
        super().__init__()
        self.vocab_size = vocab
        self.hidden_size = hidden
        self.num_layers = layers
        self.pad_idx = pad_idx

        # Embedding com suporte a índice de padding (não atualiza gradientes no <PAD>)
        self.emb = nn.Embedding(vocab, emb, padding_idx=pad_idx)
        self.drop_emb = nn.Dropout(dropout)

        # GRU (aplica dropout interno apenas se layers > 1)
        self.gru = nn.GRU(
            input_size=emb,
            hidden_size=hidden,
            num_layers=layers,
            batch_first=True,
            dropout=dropout if layers > 1 else 0.0
        )

        # Normalização e Dropout antes da projeção final
        self.norm = nn.LayerNorm(hidden)
        self.drop_out = nn.Dropout(dropout)
        
        # Cabeça de saída
        self.cabeca = nn.Linear(hidden, vocab)

        # Weight Tying: compartilha pesos entre embedding e saída (exige emb == hidden)
        if amarrar_pesos:
            if emb != hidden:
                raise ValueError("Para usar 'amarrar_pesos=True', emb e hidden devem ter o mesmo tamanho.")
            self.cabeca.weight = self.emb.weight

        self._inicializar_pesos()

    def _inicializar_pesos(self):
        """Inicialização ortogonal para GRU e Xavier para camadas lineares (evita explosão/desaparecimento de gradiente)."""
        nn.init.normal_(self.emb.weight, mean=0.0, std=0.02)
        if self.pad_idx is not None:
            with torch.no_grad():
                self.emb.weight[self.pad_idx].fill_(0)

        for name, param in self.gru.named_parameters():
            if "weight_ih" in name:
                nn.init.xavier_uniform_(param.data)
            elif "weight_hh" in name:
                nn.init.orthogonal_(param.data)
            elif "bias" in name:
                param.data.fill_(0)

        nn.init.xavier_uniform_(self.cabeca.weight)
        if self.cabeca.bias is not None:
            self.cabeca.bias.data.fill_(0)

    def forward(self, x, h=None):
        e = self.drop_emb(self.emb(x))
        o, h = self.gru(e, h)
        o = self.drop_out(self.norm(o))
        logits = self.cabeca(o)
        return logits, h

    def iniciar_estado_oculto(self, batch_size, device=None):
        """Cria um estado oculto inicial zerado no dispositivo correto."""
        if device is None:
            device = next(self.parameters()).device
        return torch.zeros(self.num_layers, batch_size, self.hidden_size, device=device)

    @torch.no_grad()
    def gerar(self, idx_iniciais, max_novos_tokens=100, temperatura=0.8, top_k=None, eos_idx=None):
        """
        Gera texto autoregressivamente a partir de uma sequência inicial de tokens.
        Suporta temperatura (criatividade) e Top-K sampling (evita palavras sem sentido).
        """
        self.eval()
        idx = idx_iniciais
        h = None

        for _ in range(max_novos_tokens):
            # Na primeira iteração passa toda a sequência; nas seguintes, apenas o último token gerado
            entrada = idx if h is None else idx[:, -1:]
            logits, h = self(entrada, h)
            logits = logits[:, -1, :] / max(temperatura, 1e-5)

            if top_k is not None:
                v, _ = torch.topk(logits, min(top_k, logits.size(-1)))
                logits[logits < v[:, [-1]]] = -float("Inf")

            probs = F.softmax(logits, dim=-1)
            proximo_token = torch.multinomial(probs, num_samples=1)
            idx = torch.cat((idx, proximo_token), dim=1)

            if eos_idx is not None and (proximo_token == eos_idx).all():
                break

        return idx

    def salvar_checkpoint(self, caminho, otimizador=None, epoca=0, loss=None):
        """Salva os pesos e hiperparâmetros da rede para recarregamento fácil."""
        checkpoint = {
            "config": {
                "vocab": self.vocab_size,
                "emb": self.emb.embedding_dim,
                "hidden": self.hidden_size,
                "layers": self.num_layers,
                "pad_idx": self.pad_idx,
            },
            "state_dict": self.state_dict(),
            "epoca": epoca,
            "loss": loss,
        }
        if otimizador is not None:
            checkpoint["optimizer_state_dict"] = otimizador.state_dict()
        torch.save(checkpoint, caminho)

    @classmethod
    def carregar_checkpoint(cls, caminho, device="cpu"):
        """Instancia a rede diretamente de um arquivo salvo."""
        checkpoint = torch.load(caminho, map_location=device)
        cfg = checkpoint["config"]
        modelo = cls(
            vocab=cfg["vocab"],
            emb=cfg["emb"],
            hidden=cfg["hidden"],
            layers=cfg["layers"],
            pad_idx=cfg["pad_idx"]
        )
        modelo.load_state_dict(checkpoint["state_dict"])
        modelo.to(device)
        return modelo, checkpoint
