import json
from collections import Counter

SEP = "<SEP>"

class Vocabulario:
    def __init__(self, tokens_especiais=None):
        if tokens_especiais is None:
            tokens_especiais = ["<PAD>", "<UNK>", "<SOS>", "<EOS>", SEP]
            
        self.tokens_especiais = tokens_especiais
        self.idx_para_char = list(tokens_especiais)
        self.char_para_idx = {c: i for i, c in enumerate(self.idx_para_char)}
        self.contagem = Counter()

    def adicionar(self, s):
        for c in s:
            self.contagem[c] += 1
            if c not in self.char_para_idx:
                self.char_para_idx[c] = len(self.idx_para_char)
                self.idx_para_char.append(c)

    def adicionar_textos(self, lista_textos):
        """Adiciona múltiplos textos de uma vez."""
        for texto in lista_textos:
            self.adicionar(texto)

    def filtrar_por_frequencia(self, min_freq=2):
        """Remove caracteres raros (com frequência menor que min_freq) e reconstrói os índices."""
        novos_chars = list(self.tokens_especiais)
        for char, freq in self.contagem.items():
            if freq >= min_freq and char not in self.tokens_especiais:
                novos_chars.append(char)
                
        self.idx_para_char = novos_chars
        self.char_para_idx = {c: i for i, c in enumerate(self.idx_para_char)}

    def codificar(self, s, adicionar_sos_eos=False, tamanho_max=None):
        """Converte texto em lista de IDs, com suporte opcional a SOS/EOS e padding."""
        unk_id = self.char_para_idx.get("<UNK>", 0)
        ids = [self.char_para_idx.get(c, unk_id) for c in s]

        if adicionar_sos_eos:
            sos_id = self.char_para_idx.get("<SOS>")
            eos_id = self.char_para_idx.get("<EOS>")
            if sos_id is not None:
                ids = [sos_id] + ids
            if eos_id is not None:
                ids = ids + [eos_id]

        if tamanho_max is not None:
            pad_id = self.char_para_idx.get("<PAD>", 0)
            if len(ids) > tamanho_max:
                ids = ids[:tamanho_max]
            else:
                ids += [pad_id] * (tamanho_max - len(ids))

        return ids

    def decodificar(self, ids, ignorar_especiais=True):
        """Converte lista de IDs de volta para texto."""
        resultado = []
        for i in ids:
            if 0 <= i < len(self.idx_para_char):
                token = self.idx_para_char[i]
                if ignorar_especiais and token in self.tokens_especiais:
                    continue
                resultado.append(token)
            else:
                resultado.append("?")
        return "".join(resultado)

    def salvar(self, caminho_arquivo):
        """Salva o vocabulário treinado em um arquivo JSON."""
        dados = {
            "tokens_especiais": self.tokens_especiais,
            "idx_para_char": self.idx_para_char,
            "contagem": dict(self.contagem)
        }
        with open(caminho_arquivo, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)

    @classmethod
    def carregar(cls, caminho_arquivo):
        """Carrega um vocabulário previamente salvo de um arquivo JSON."""
        with open(caminho_arquivo, "r", encoding="utf-8") as f:
            dados = json.load(f)
        
        vocab = cls(tokens_especiais=dados["tokens_especiais"])
        vocab.idx_para_char = dados["idx_para_char"]
        vocab.char_para_idx = {c: i for i, c in enumerate(vocab.idx_para_char)}
        vocab.contagem = Counter(dados.get("contagem", {}))
        return vocab

    def __len__(self):
        return len(self.idx_para_char)

    def __contains__(self, char):
        return char in self.char_para_idx

    def __repr__(self):
        return f"<Vocabulario tamanho={len(self)}>"
