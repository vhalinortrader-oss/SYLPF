def _gerar(
    self,
    contexto: str,
    max_len: int = 200,
    top_k: int = 25,
    top_p: float = 0.9,
    penalidade_repeticao: float = 1.15,
    temperatura_base: Optional[float] = None,
) -> str:
    """
    Gera uma resposta caractere a caractere a partir do contexto fornecido,
    utilizando amostragem Nucleus (Top-P) + Top-K, penalidade contra repetição
    e controle dinâmico de temperatura baseado na excitação do estado afetivo.
    """
    self.rede.eval()
    device = next(self.rede.parameters()).device

    # Tokens que encerram a geração imediatamente
    tokens_parada = {SEP, "<EOS>", "<PAD>"}
    unk_idx = self.vocab.char_para_idx.get("<UNK>", 0)

    with torch.no_grad():
        ids = self.vocab.codificar(contexto)
        if not ids:
            ids = [unk_idx]

        # Trunca o contexto inicial se for muito longo para preservar o estado oculto
        if len(ids) > 256:
            ids = ids[-256:]

        x = torch.tensor([ids], dtype=torch.long, device=device)
        logits, h = self.rede(x)

        saida: List[str] = []
        tokens_gerados: List[int] = []

        # Temperatura modulada pela excitação (quanto mais excitada, mais criativa/espontânea)
        excitacao = getattr(self.estado, "excitacao", 0.5)
        temp = temperatura_base if temperatura_base is not None else (0.65 + 0.55 * excitacao)
        temp = max(0.1, float(temp))

        cur_logits = logits[0, -1].clone()

        for passo in range(max_len):
            # 1. Penalidade de repetição (evita loops como "aaaaaaa" ou "oi oi oi oi")
            if penalidade_repeticao > 1.0 and tokens_gerados:
                # Olha apenas os últimos 24 tokens para não punir letras comuns no texto inteiro
                janela_recente = set(tokens_gerados[-24:])
                for token_id in janela_recente:
                    if cur_logits[token_id] > 0:
                        cur_logits[token_id] /= penalidade_repeticao
                    else:
                        cur_logits[token_id] *= penalidade_repeticao

            # Evita gerar <UNK> ou <PAD> no meio da resposta
            if 0 <= unk_idx < cur_logits.size(0):
                cur_logits[unk_idx] = -float("Inf")

            # 2. Aplica temperatura
            scaled_logits = cur_logits / temp

            # 3. Filtragem Top-K (mantém apenas os K caracteres mais prováveis)
            if top_k is not None and top_k > 0:
                k = min(top_k, scaled_logits.size(-1))
                valores_top, _ = torch.topk(scaled_logits, k)
                limite_k = valores_top[-1]
                scaled_logits[scaled_logits < limite_k] = -float("Inf")

            # 4. Filtragem Nucleus / Top-P (mantém o menor grupo que soma probabilidade >= top_p)
            if top_p is not None and 0.0 < top_p < 1.0:
                logits_ordenados, indices_ordenados = torch.sort(scaled_logits, descending=True)
                probs_ordenadas = F.softmax(logits_ordenados, dim=-1)
                probs_acumuladas = torch.cumsum(probs_ordenadas, dim=-1)

                # Remove tokens que ultrapassam o limite top_p (mantendo sempre pelo menos o 1º token)
                indices_para_remover = probs_acumuladas > top_p
                indices_para_remover[1:] = indices_para_remover[:-1].clone()
                indices_para_remover[0] = False

                scaled_logits[indices_ordenados[indices_para_remover]] = -float("Inf")

            # 5. Amostragem probabilística
            probs = F.softmax(scaled_logits, dim=-1)
            if torch.isnan(probs).any() or probs.sum() <= 0:
                nxt = int(torch.argmax(cur_logits).item())
            else:
                nxt = int(torch.multinomial(probs, 1).item())

            ch = self.vocab.idx_para_char[nxt] if 0 <= nxt < len(self.vocab.idx_para_char) else "?"

            # Verifica condição de parada
            if ch in tokens_parada:
                break

            saida.append(ch)
            tokens_gerados.append(nxt)

            # 6. Detector de loop de emergência (se repetir o mesmo caractere 5x seguidas, encerra)
            if len(saida) >= 5 and len(set(saida[-5:])) == 1:
                saida = saida[:-3]
                break

            # Avança um passo na GRU reaproveitando o estado oculto h
            cur = torch.tensor([[nxt]], dtype=torch.long, device=device)
            logits, h = self.rede(cur, h)
            cur_logits = logits[0, -1].clone()

    self.rede.train()
    texto_final = "".join(saida).strip()

    # Limpeza leve de espaços múltiplos gerados acidentalmente
    texto_final = " ".join(texto_final.split())
    return texto_final or "..."
