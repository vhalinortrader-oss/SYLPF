"""Personagem: memória, prompt, resposta da API e voz."""

import json
import os
from datetime import datetime

from assistente.aprendizado import completar_com_padrao, estrutura_aprendizado_padrao
from assistente.armazenamento import carregar_json, salvar_json
from assistente.caminhos import (
    ARQUIVO_APRENDIZADO,
    ARQUIVO_HISTORICO,
    MAX_HISTORICO_DISCO,
    RAIZ,
)
from assistente.arquitetura_organica import ArquiteturaOrganica
from assistente.ficha import descrever_avatar
from assistente.processamento_linguagem import ProcessamentoLinguagem

try:
    from gtts import gTTS
except ImportError:
    gTTS = None

try:
    from playsound import playsound
except ImportError:
    playsound = None

class PersonagemVirtual:
    def __init__(self, avatar_config, persona_prompt=None):
        self.avatar = avatar_config
        self.persona_extra = persona_prompt or ""
        self.processador_linguagem = ProcessamentoLinguagem()
        self.arquitetura_organica = None
        self.configurar_arquitetura_organica(
            avatar_config.get("arquitetura_cognitiva", {})
        )
        self.historico_conversa = []
        self.banco_aprendizado = self._carregar_aprendizado()
        self._carregar_historico_conversa()
        self._motor_sylpf = None

    def configurar_arquitetura_organica(self, config):
        config = config if isinstance(config, dict) else {}
        self.arquitetura_organica = None
        if config.get("ativa", False):
            quantidade_neuronios = config.get("neuronios_iniciais", 256)
            if (
                not isinstance(quantidade_neuronios, int)
                or isinstance(quantidade_neuronios, bool)
                or quantidade_neuronios < 1
            ):
                raise ValueError(
                    "'arquitetura_cognitiva.neuronios_iniciais' deve ser "
                    "um inteiro positivo."
                )
            self.arquitetura_organica = ArquiteturaOrganica(
                num_neuronios_inicial=quantidade_neuronios
            )

    def _carregar_aprendizado(self):
        dados = carregar_json(ARQUIVO_APRENDIZADO, estrutura_aprendizado_padrao())
        return completar_com_padrao(dados)

    def salvar_aprendizado(self):
        self.banco_aprendizado["metadados"]["atualizado_em"] = (
            datetime.now().isoformat(timespec="seconds")
        )
        return salvar_json(ARQUIVO_APRENDIZADO, self.banco_aprendizado)

    def adicionar_aprendizado(self, categoria, valor, chave=None):
        usuario = self.banco_aprendizado["usuario"]
        if categoria not in usuario:
            return f"Categoria '{categoria}' inválida."
        alvo = usuario[categoria]

        if isinstance(alvo, list):
            if valor in alvo:
                return f"Já existe em '{categoria}'."
            alvo.append(valor)
        elif isinstance(alvo, dict):
            if chave is None:
                if isinstance(valor, dict):
                    alvo.update(valor)
                else:
                    return (
                        f"Para '{categoria}' use: "
                        f"!aprender {categoria} <chave> <valor>"
                    )
            else:
                alvo[chave] = valor
        else:
            return "Estrutura inesperada para essa categoria."

        self.salvar_aprendizado()
        return f"Aprendi em '{categoria}': {valor!r}"

    def adicionar_reflexao(self, reflexao, tema=""):
        lista = self.banco_aprendizado.setdefault("reflexoes_da_personagem", [])
        lista.append({
            "id": f"r{len(lista) + 1}",
            "data": datetime.now().isoformat(timespec="seconds"),
            "tema": tema,
            "reflexao": reflexao,
            "aprendizados": [],
            "proximos_passos": [],
            "tags": [],
            "observacoes": "",
        })
        self.salvar_aprendizado()
        return "Reflexão registrada."

    def _carregar_historico_conversa(self):
        dados = carregar_json(ARQUIVO_HISTORICO, [])
        self.historico_conversa = dados if isinstance(dados, list) else []

    def salvar_historico_conversa(self):
        return salvar_json(
            ARQUIVO_HISTORICO,
            self.historico_conversa[-MAX_HISTORICO_DISCO:],
        )

    def limpar_historico(self):
        self.historico_conversa = []
        if ARQUIVO_HISTORICO.exists():
            try:
                os.remove(ARQUIVO_HISTORICO)
            except OSError:
                pass

    def recarregar(self):
        self.banco_aprendizado = self._carregar_aprendizado()
        self._carregar_historico_conversa()

    def _prompt_sistema(self):
        base = descrever_avatar(self.avatar) + "\n"
        if self.persona_extra:
            base += f"\nINSTRUÇÕES ADICIONAIS:\n{self.persona_extra}\n"

        base += (
            "\n===== DADOS APRENDIDOS SOBRE O USUÁRIO "
            "(use com naturalidade) =====\n"
            + json.dumps(self.banco_aprendizado, ensure_ascii=False, indent=2)
            + "\n===== FIM DOS DADOS =====\n"
            "Quando o usuário contar algo novo sobre ele, você pode sugerir "
            "usar o comando !aprender ou !refletir para registrar."
        )
        return base

    def analisar_mensagem(self, texto):
        analise = self.processador_linguagem.analisar_mensagem(texto)
        if self.arquitetura_organica is None:
            return analise

        valencia = analise["sentimento"]["sentimento"]
        processamento = self.arquitetura_organica.processar_entrada_sensorial({
            "tipo": "cognitivo",
            "intensidade": abs(valencia),
            "valencia": valencia,
        })
        if not processamento.get("sucesso"):
            raise RuntimeError(
                "A arquitetura orgânica não conseguiu processar a mensagem."
            )

        analise["arquitetura_organica"] = {
            "area_processada": processamento["area_processada"],
            "neuronios_ativados": processamento["neuronios_ativados"],
            "sinal_afetivo_simulado": processamento["resposta_emocional"],
        }
        return analise

    def obter_motor_sylpf(self):
        if self._motor_sylpf is None:
            from assistente.ia_sylpf import InteligenciaSylpf

            self._motor_sylpf = InteligenciaSylpf(
                diretorio=str(RAIZ / "sylpf_dados"),
                prompt_sistema=self._prompt_sistema(),
            )
        return self._motor_sylpf

    def gerar_resposta(self, mensagem_usuario):
        motor = self.obter_motor_sylpf()
        motor.prompt_sistema = self._prompt_sistema()
        texto = motor.interagir(mensagem_usuario)

        ts = datetime.now().isoformat(timespec="seconds")
        self.historico_conversa.append(
            {"role": "user", "content": mensagem_usuario, "ts": ts}
        )
        self.historico_conversa.append(
            {"role": "assistant", "content": texto, "ts": ts}
        )
        self.salvar_historico_conversa()
        return texto

    def ensinar_local(self, pergunta, resposta):
        self.obter_motor_sylpf().ensinar(pergunta, resposta)

    def falar_resposta(self, texto):
        if gTTS is None or playsound is None:
            return
        try:
            arquivo_audio = "resposta.mp3"
            gTTS(text=texto, lang="pt-br").save(arquivo_audio)
            playsound(arquivo_audio)
        except Exception as e:
            print(f"[TTS] {e}")
