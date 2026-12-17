# ═══════════════════════════════════════════════════════════════════
#  MÓDULO DE TREINO EM MINI-LOTES  (versão 1.0)
#  Substitui o método _treinar_lote + adiciona 4 helpers internos.
# ═══════════════════════════════════════════════════════════════════

def _treinar_lote(
    self,
    n: int = 8,
    epocas: int = 1,
    apenas_resposta: bool = True,
    max_len: int = 256,
    temperatura_amostragem: float = 1.0,
    label_smoothing: float = 0.0,
    clip_grad: float = 1.0,
    usar_amp: bool = False,
    verbose: bool = False,
) -> float:
    """
    Treina a rede em mini-lotes vetorizados com ponderação por recompensa.

    Parâmetros:
        n: Tamanho do lote (episódios amostrados por época).
        epocas: Quantas passagens fazer sobre os lotes amostrados.
        apenas_resposta: Se True, calcula perda apenas nos tokens após o SEP.
        max_len: Limite máximo de tokens por sequência.
        temperatura_amostragem:
            < 1.0 → foca nos episódios mais recompensados (guloso)
            = 1.0 → padrão
            > 1.0 → amostragem mais uniforme (exploratória)
        label_smoothing: Suavização da cross-entropy (0.0 = desativado).
        clip_grad: Norma máxima de gradiente (0 = desativa clipping).
        usar_amp: Se True e CUDA disponível, usa mixed precision (FP16).
        verbose: Se True, imprime estatísticas ao final.

    Retorna:
        Perda média sobre os passos válidos.

    Efeito colateral:
        Popula `self.ultimas_estatisticas` (dict) com métricas da chamada.
    """
    # ---- Estado inicial (compatível com chamadas antigas) ----
    stats = {
        "perda_media": 0.0,
        "perda_minima": float("inf"),
        "acuracia": 0.0,
        "tokens_validos": 0,
        "passos": 0,
        "descartados": 0,
    }

    if len(self.memoria) < 2:
        self.ultimas_estatisticas = stats
        return 0.0

    self.rede.train()
    device = next(self.rede.parameters()).device
    pad_idx  = self.vocab.char_para_idx.get("<PAD>", 0)
    sep_idx  = self.vocab.char_para_idx.get(SEP)
    eos_idx  = self.vocab.char_para_idx.get("<EOS>")

    # ---- Amostragem ponderada estável ----
    pesos_amostragem = self._calcular_pesos_amostragem(temperatura_amostragem)
    k = min(n, len(self.memoria))

    # ---- AMP: cria scaler sob demanda ----
    amp_ativo = bool(usar_amp) and device.type == "cuda"
    if amp_ativo and (not hasattr(self, "_amp_scaler") or self._amp_scaler is None):
        self._amp_scaler = self._criar_grad_scaler()

    perdas_validas = []
    acertos_total  = 0
    tokens_total   = 0

    for _ in range(max(1, epocas)):
        amostras = random.choices(self.memoria, weights=pesos_amostragem, k=k)

        seq_x, seq_y, pesos_lote = self._preparar_lote(
            amostras, sep_idx, eos_idx, apenas_resposta, max_len
        )
        if not seq_x:
            stats["descartados"] += 1
            continue

        # Padding dinâmico até a maior frase DESTE lote
        tam = max(len(s) for s in seq_x)
        x_batch = [s + [pad_idx] * (tam - len(s)) for s in seq_x]
        y_batch = [s + [-100]    * (tam - len(s)) for s in seq_y]

        tx = torch.tensor(x_batch, dtype=torch.long,    device=device)
        ty = torch.tensor(y_batch, dtype=torch.long,    device=device)
        tp = torch.tensor(pesos_lote, dtype=torch.float32, device=device)

        self.otimizador.zero_grad(set_to_none=True)

        try:
            if amp_ativo:
                with self._autocast_ctx(device):
                    logits, _ = self.rede(tx)
                    perda = self._calcular_perda(logits, ty, tp, label_smoothing)
                if perda is None:
                    stats["descartados"] += 1
                    continue
                self._amp_scaler.scale(perda).backward()
                self._amp_scaler.unscale_(self.otimizador)
                if clip_grad > 0:
                    torch.nn.utils.clip_grad_norm_(self.rede.parameters(), clip_grad)
                self._amp_scaler.step(self.otimizador)
                self._amp_scaler.update()
            else:
                logits, _ = self.rede(tx)
                perda = self._calcular_perda(logits, ty, tp, label_smoothing)
                if perda is None:
                    stats["descartados"] += 1
                    continue
                perda.backward()
                if clip_grad > 0:
                    torch.nn.utils.clip_grad_norm_(self.rede.parameters(), clip_grad)
                self.otimizador.step()
        except RuntimeError as e:
            # Falha (ex.: OOM) → libera cache e segue para o próximo lote
            if "out of memory" in str(e).lower() and hasattr(torch.cuda, "empty_cache"):
                torch.cuda.empty_cache()
            stats["descartados"] += 1
            continue

        # ---- Métricas ----
        valor = float(perda.detach().item())
        perdas_validas.append(valor)
        stats["passos"] += 1

        with torch.no_grad():
            mascara = (ty != -100)
            preds   = logits.argmax(dim=-1)
            acertos_total += int(((preds == ty) & mascara).sum().item())
            tokens_total  += int(mascara.sum().item())

    # ---- Agregação final ----
    if stats["passos"] == 0:
        self.ultimas_estatisticas = stats
        return 0.0

    stats["perda_media"]  = sum(perdas_validas) / stats["passos"]
    stats["perda_minima"] = min(perdas_validas)
    stats["acuracia"]     = acertos_total / max(1, tokens_total)
    stats["tokens_validos"] = tokens_total
    self.ultimas_estatisticas = stats

    if verbose:
        print(
            f"[treino] perda={stats['perda_media']:.4f} "
            f"acc={stats['acuracia']*100:.1f}% "
            f"tokens={stats['tokens_validos']} "
            f"passos={stats['passos']} "
            f"descartados={stats['descartados']}"
        )

    return stats["perda_media"]


# ═══════════════════════════════════════════════════════════════════
#  HELPERS  (adicione na mesma classe, logo após _treinar_lote)
# ═══════════════════════════════════════════════════════════════════

def _calcular_pesos_amostragem(self, temperatura: float = 1.0) -> list[float]:
    """
    Converte recompensas em pesos positivos via softmax estável.

    - Rewards muito negativos NÃO zeram o episódio (piso 1e-4).
    - Temperatura < 1 concentra a amostragem nos melhores episódios.
    - Temperatura > 1 aproxima-se de amostragem uniforme.
    """
    recompensas = [float(getattr(ep, "recompensa", 0.0)) for ep in self.memoria]
    if not recompensas:
        return []

    t = torch.tensor(recompensas, dtype=torch.float32)
    t = t / max(temperatura, 1e-6)
    t = t - t.max()                       # estabilidade numérica (evita overflow)
    pesos = torch.softmax(t, dim=0).tolist()
    return [max(1e-4, p) for p in pesos]


def _truncar_inteligente(self, ids: list[int], max_len: int, sep_idx: int | None) -> list[int]:
    """
    Trunca preservando o SEP e o máximo da resposta.

    Estratégia:
      1. Se cabe → devolve intacto.
      2. Se há SEP e a resposta (SEP + tokens após) cabe → corta apenas
         o INÍCIO do contexto (perde-se menos sinal útil).
      3. Se a resposta sozinha estoura → corta o FIM da resposta
         (mantém SEP + início da resposta + EOS se possível).
      4. Sem SEP → fallback para o final.
    """
    if len(ids) <= max_len:
        return ids

    if sep_idx is None or sep_idx not in ids:
        return ids[-max_len:]

    sep_pos  = ids.index(sep_idx)
    resposta = ids[sep_pos:]              # inclui o próprio SEP

    if len(resposta) >= max_len:
        # Resposta sozinha já excede: preserva SEP + início da resposta
        return resposta[:max_len]

    orcamento_contexto = max_len - len(resposta)
    inicio = max(0, sep_pos - orcamento_contexto)
    return ids[inicio:sep_pos] + resposta


def _preparar_lote(
    self,
    amostras,
    sep_idx: int | None,
    eos_idx: int | None,
    apenas_resposta: bool,
    max_len: int,
):
    """
    Converte uma lista de episódios em (seq_x, seq_y, pesos).

    - Aplica truncamento inteligente.
    - Insere EOS no fim (se existir no vocabulário).
    - Mascara tokens antes do SEP com -100 (ignorados por F.cross_entropy).
    - Peso por episódio na perda = `max(0.05, 1 + recompensa)`.
    """
    seq_x, seq_y, pesos = [], [], []

    for ep in amostras:
        texto = f"{ep.entrada}{SEP}{ep.resposta}"
        ids   = self.vocab.codificar(texto)
        if eos_idx is not None:
            ids.append(eos_idx)

        ids = self._truncar_inteligente(ids, max_len, sep_idx)
        if len(ids) < 2:
            continue

        x = ids[:-1]
        y = list(ids[1:])

        if apenas_resposta and sep_idx is not None and sep_idx in x:
            pos_sep = x.index(sep_idx)
            for i in range(pos_sep):
                y[i] = -100

        seq_x.append(x)
        seq_y.append(y)
        pesos.append(max(0.05, 1.0 + float(getattr(ep, "recompensa", 0.0))))

    return seq_x, seq_y, pesos


def _calcular_perda(self, logits, tensor_y, tensor_pesos, label_smoothing: float):
    """
    Perda por token → média por episódio → média ponderada normalizada.

    A normalização por `soma_pesos` mantém a magnitude do gradiente
    estável independentemente do tamanho do lote e dos pesos.
    """
    perda_tok = F.cross_entropy(
        logits.view(-1, logits.size(-1)),
        tensor_y.view(-1),
        ignore_index=-100,
        reduction="none",
        label_smoothing=label_smoothing,
    ).view(tensor_y.size())

    mascara = (tensor_y != -100).float()
    tok_por_ep = mascara.sum(dim=1).clamp(min=1.0)
    perda_ep   = (perda_tok * mascara).sum(dim=1) / tok_por_ep

    soma_pesos = tensor_pesos.sum().clamp(min=1e-8)
    total      = (perda_ep * tensor_pesos).sum() / soma_pesos

    if torch.isnan(total) or torch.isinf(total):
        return None
    return total


# ---------- Helpers de compatibilidade (AMP em PyTorch novo/antigo) ----------

def _criar_grad_scaler(self):
    """Cria GradScaler com fallback para versões de PyTorch diferentes."""
    try:
        return torch.amp.GradScaler("cuda")          # PyTorch ≥ 2.4
    except (AttributeError, TypeError):
        return torch.cuda.amp.GradScaler()           # PyTorch mais antigo


def _autocast_ctx(self, device):
    """Retorna o contexto de autocast correto para a versão instalada."""
    try:
        return torch.amp.autocast(device_type=device.type)
    except (AttributeError, TypeError):
        return torch.cuda.amp.autocast()