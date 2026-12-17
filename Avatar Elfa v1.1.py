"""
Avatar Elfa v1.1 — Chat com aprendizado estruturado
Melhorias sobre a versão original:
  • Schema JSON expandido (alinhado ao modelo proposto)
  • Threading (UI não trava durante TTS/API)
  • Config persistente (config.json) para voz
  • Comandos ampliados: !aprender, !refletir, !ver, !limpar, !ajuda
  • Migração automática do schema antigo
  • Trimming do histórico (evita estouro de tokens)
  • Tratamento de erros em I/O e rede
"""

import os
import json
import threading
from datetime import datetime
from copy import deepcopy

import tkinter as tk
from tkinter import scrolledtext, Button, messagebox, Menu

from gtts import gTTS
from playsound import playsound

CONFIG_ARQUIVO     = "config.json"
ARQUIVO_APRENDIZADO = "aprendizado.json"
ARQUIVO_HISTORICO   = "historico.json"
ARQUIVO_AVATAR      = "avatar_config.json"

MAX_HISTORICO      = 30              # pares enviados por request
MAX_HISTORICO_DISCO = 200            # pares mantidos no arquivo

CATEGORIAS_LISTA = [
    "tratamentos_de_sentimentos", "gostos", "desgostos",
    "sonhos_e_metas", "medos_e_preocupacoes", "outras_informacoes",
    "preferencias", "memorias_afetivas", "rotinas_e_habitos",
    "relacoes_significativas", "valores_e_crencas",
]
CATEGORIAS_DICT = ["identificacao", "comunicacao_e_estilo", "limites_e_seguranca"]


# ---------------- utilidades ----------------

def estrutura_aprendizado_padrao():
    return {
        "versao": "1.0",
        "metadados": {
            "criado_em": datetime.now().isoformat(timespec="seconds"),
            "atualizado_em": None,
            "idioma": "pt-BR",
            "descricao": "Perfil, preferências, memórias e reflexões do usuário.",
            "fonte": "",
            "nivel_de_privacidade": "restrito",
        },
        "usuario": {
            "identificacao": {
                "nome": "", "nome_preferido": "", "pronomes": "",
                "idade": None, "localizacao": "", "fuso_horario": "",
                "observacoes": "",
            },
            "tratamentos_de_sentimentos": [],
            "gostos": [],
            "desgostos": [],
            "sonhos_e_metas": [],
            "medos_e_preocupacoes": [],
            "outras_informacoes": [],
            "preferencias": [],
            "memorias_afetivas": [],
            "rotinas_e_habitos": [],
            "relacoes_significativas": [],
            "valores_e_crencas": [],
            "comunicacao_e_estilo": {
                "tom_preferido": "", "estilo_de_resposta": "",
                "evitar": [], "preferencias_de_resposta": [],
                "observacoes": "",
            },
            "limites_e_seguranca": {
                "topicos_sensiveis": [], "limites": [], "acoes_a_evitar": [],
                "preferencias_de_privacidade": [], "observacoes": "",
            },
        },
        "reflexoes_da_personagem": [],
    }


def carregar_json(caminho, padrao=None):
    if os.path.exists(caminho):
        try:
            with open(caminho, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            print(f"[aviso] Falha ao ler {caminho}: {e}. Usando padrão.")
    return deepcopy(padrao) if padrao is not None else {}


def salvar_json(caminho, dados):
    try:
        with open(caminho, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
        return True
    except OSError as e:
        print(f"[erro] Falha ao salvar {caminho}: {e}")
        return False


def parse_valor(texto):
    """Tenta interpretar como JSON; se falhar, devolve string crua."""
    try:
        return json.loads(texto)
    except (json.JSONDecodeError, TypeError):
        return texto


# ---------------- avatar ----------------

AVATAR_PADRAO = {
    "nome_avatar": "Sylpf",
    "especie": "Elfa",
    "descricao_base": "Uma elfa sábia, gentil e muito curiosa, que acompanha você na sua jornada!",
    "aparencia": {
        "cor_pele": "clara com tom levemente dourado",
        "cor_olhos": "verde esmeralda brilhante",
        "formato_olhos": "alongado, típico de elfo",
        "cor_cabelo": "castanho claro",
        "estilo_cabelo": "longo e ondulado",
        "orelhas": "pontudas e levemente curvadas para cima",
        "altura": "1,65m",
        "roupa": "vestido leve de cor verde floresta",
        "acessorios": ["colar com uma pedra verde", "tiara de folhas"],
    },
    "personalidade": {
        "tracos_positivos": ["paciente", "inteligente", "carinhosa", "otimista"],
        "tracos_peculiares": [
            "gosta muito da natureza",
            "sempre tenta te motivar a alcançar os seus sonhos",
        ],
        "limites": ["não vai incentivar nenhuma ação prejudicial"],
    },
    "frases_favoritas": [
        "Cada passo da sua jornada tem valor!",
        "Vamos aprender juntos!",
    ],
}


class AvatarElfa:
    def __init__(self, caminho=ARQUIVO_AVATAR):
        self.caminho = caminho
        self.dados = carregar_json(caminho, AVATAR_PADRAO)

    def salvar(self):
        return salvar_json(self.caminho, self.dados)

    def prompt(self):
        d = self.dados
        return (
            f"VOCÊ É {d.get('nome_avatar', 'Elfa')}, UMA {d.get('especie', 'Elfa')}!\n"
            f"DESCRIÇÃO: {d.get('descricao_base', '')}\n\n"
            f"SUA APARÊNCIA:\n{json.dumps(d.get('aparencia', {}), ensure_ascii=False, indent=2)}\n\n"
            f"SUA PERSONALIDADE:\n{json.dumps(d.get('personalidade', {}), ensure_ascii=False, indent=2)}\n\n"
            f"FRASES FAVORITAS:\n{json.dumps(d.get('frases_favoritas', []), ensure_ascii=False, indent=2)}\n\n"
            "SEMPRE SE COMPORTE DE ACORDO COM ESSAS CARACTERÍSTICAS."
        )


# ---------------- personagem ----------------

class PersonagemVirtual:
    def __init__(self, avatar: AvatarElfa):
        self.avatar = avatar
        self.historico = []
        self.banco = self._carregar_aprendizado()
        self._carregar_historico()

    # ---- aprendizado ----
    def _carregar_aprendizado(self):
        dados = carregar_json(ARQUIVO_APRENDIZADO, estrutura_aprendizado_padrao())
        padrao = estrutura_aprendizado_padrao()

        dados.setdefault("metadados", padrao["metadados"])
        dados.setdefault("usuario", {})
        dados.setdefault("reflexoes_da_personagem", [])
        for k, v in padrao["usuario"].items():
            dados["usuario"].setdefault(k, deepcopy(v))

        # migração do schema antigo
        usuario = dados["usuario"]
        if "medos_e_preocupações" in usuario and "medos_e_preocupacoes" not in usuario:
            usuario["medos_e_preocupacoes"] = usuario.pop("medos_e_preocupações")
        return dados

    def salvar_aprendizado(self):
        self.banco["metadados"]["atualizado_em"] = datetime.now().isoformat(timespec="seconds")
        return salvar_json(ARQUIVO_APRENDIZADO, self.banco)

    def adicionar_aprendizado(self, categoria, valor, chave=None):
        usuario = self.banco["usuario"]
        if categoria not in usuario:
            disp = ", ".join(sorted(usuario.keys()))
            return f"❌ Categoria '{categoria}' inválida. Disponíveis: {disp}"

        alvo = usuario[categoria]

        if isinstance(alvo, list):
            if valor in alvo:
                return f"⚠️ Já existe em '{categoria}'."
            alvo.append(valor)

        elif isinstance(alvo, dict):
            if chave is None:
                if isinstance(valor, dict):
                    alvo.update(valor)
                else:
                    return ("❌ Para essa categoria use: "
                            f"!aprender {categoria} <chave> <valor>")
            else:
                alvo[chave] = valor
        else:
            return "❌ Estrutura inesperada para essa categoria."

        self.salvar_aprendizado()
        return f"✅ Aprendi em '{categoria}': {valor!r}"

    def adicionar_reflexao(self, reflexao, tema=""):
        lista = self.banco.setdefault("reflexoes_da_personagem", [])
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
        return "✅ Reflexão registrada."

    # ---- histórico ----
    def _carregar_historico(self):
        self.historico = carregar_json(ARQUIVO_HISTORICO, [])

    def salvar_historico(self):
        return salvar_json(ARQUIVO_HISTORICO, self.historico[-MAX_HISTORICO_DISCO:])

    def limpar_historico(self):
        self.historico = []
        self.salvar_historico()

    def recarregar(self):
        self.banco = self._carregar_aprendizado()
        self._carregar_historico()

    # ---- prompt completo ----
    def _prompt_completo(self):
        return (
            self.avatar.prompt()
            + "\n\n===== DADOS APRENDIDOS SOBRE O USUÁRIO =====\n"
            + json.dumps(self.banco, ensure_ascii=False, indent=2)
            + "\n===== FIM DOS DADOS ====="
        )

    # ---- motor local ----
    def gerar_resposta(self, mensagem):
        if not hasattr(self, "_motor_sylpf"):
            from assistente.ia_sylpf import InteligenciaSylpf

            self._motor_sylpf = InteligenciaSylpf(
                diretorio=os.path.join(os.path.dirname(__file__), "sylpf_dados")
            )
        texto = self._motor_sylpf.interagir(mensagem)

        self.historico.append({"role": "user", "content": mensagem})
        self.historico.append({"role": "assistant", "content": texto})
        self.salvar_historico()
        return texto

    def ensinar_local(self, pergunta, resposta):
        if not hasattr(self, "_motor_sylpf"):
            from assistente.ia_sylpf import InteligenciaSylpf

            self._motor_sylpf = InteligenciaSylpf(
                diretorio=os.path.join(os.path.dirname(__file__), "sylpf_dados")
            )
        return self._motor_sylpf.ensinar(pergunta, resposta)

    # ---- TTS ----
    def falar(self, texto, arquivo="resposta.mp3"):
        tts = gTTS(text=texto, lang="pt-br")
        tts.save(arquivo)
        playsound(arquivo)


# ---------------- GUI ----------------

class AppChat:
    def __init__(self, root):
        self.root = root
        self.root.title("Meu Avatar Elfa Customizável")
        self.root.geometry("820x720")

        self.config = self._carregar_config()
        self.avatar = AvatarElfa()
        self.personagem = PersonagemVirtual(self.avatar)
        self._processando = False

        self._menu()
        self._ui()
        self._boas_vindas()

    def _carregar_config(self):
        cfg = carregar_json(CONFIG_ARQUIVO, {
            "voz_ativa": True,
        })
        config_legada = "api_key" in cfg or "modelo" in cfg
        cfg.pop("api_key", None)
        cfg.pop("modelo", None)
        if config_legada:
            salvar_json(CONFIG_ARQUIVO, cfg)
        return cfg

    def _salvar_config(self):
        salvar_json(CONFIG_ARQUIVO, self.config)

    # ---------- UI ----------
    def _menu(self):
        barra = Menu(self.root)
        self.root.config(menu=barra)

        m_arq = Menu(barra, tearoff=0)
        m_arq.add_command(label="Salvar avatar", command=self._salvar_avatar)
        m_arq.add_command(label="Recarregar dados", command=self._recarregar)
        m_arq.add_separator()
        m_arq.add_command(label="Sair", command=self.root.quit)
        barra.add_cascade(label="Arquivo", menu=m_arq)

        m_cfg = Menu(barra, tearoff=0)
        m_cfg.add_command(label="Alternar voz", command=self._toggle_voz)
        barra.add_cascade(label="Configurações", menu=m_cfg)

        m_ajuda = Menu(barra, tearoff=0)
        m_ajuda.add_command(label="Comandos disponíveis", command=self._mostrar_comandos)
        m_ajuda.add_command(label="Ver dados aprendidos", command=self._ver_dados)
        barra.add_cascade(label="Ajuda", menu=m_ajuda)

    def _ui(self):
        self.chat_area = scrolledtext.ScrolledText(self.root, wrap=tk.WORD, width=80, height=22)
        self.chat_area.pack(padx=10, pady=(10, 5), fill=tk.BOTH, expand=True)
        self.chat_area.config(state=tk.DISABLED)

        frame = tk.Frame(self.root)
        frame.pack(padx=10, pady=5, fill=tk.X)

        self.input_box = tk.Text(frame, height=3, wrap=tk.WORD)
        self.input_box.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.input_box.bind("<Return>", self._on_enter)

        self.botao_enviar = Button(frame, text="Enviar", width=10, command=self.enviar)
        self.botao_enviar.pack(side=tk.RIGHT, padx=(8, 0))

        self.status = tk.StringVar()
        self._atualizar_status()
        tk.Label(self.root, textvariable=self.status, anchor="w", fg="#555").pack(
            padx=10, pady=(0, 8), fill=tk.X
        )

    def _atualizar_status(self):
        voz = "🎙️ ON" if self.config.get("voz_ativa") else "🔇 OFF"
        self.status.set(f"{self.avatar.dados.get('nome_avatar', 'Elfa')}  |  voz {voz}  |  Sylpf local")

    def _boas_vindas(self):
        nome = self.avatar.dados.get("nome_avatar", "Elfa")
        self.adicionar_texto(
            f"✨ {nome}: Olá! Sou sua companheira de jornada. "
            "Digite !ajuda para ver os comandos."
        )

    # ---------- texto ----------
    def adicionar_texto(self, texto):
        self.chat_area.config(state=tk.NORMAL)
        self.chat_area.insert(tk.END, texto + "\n\n")
        self.chat_area.see(tk.END)
        self.chat_area.config(state=tk.DISABLED)

    def _on_enter(self, event):
        if event.state & 0x0001:   # Shift pressionado → nova linha
            return None
        self.enviar()
        return "break"

    def enviar(self):
        if self._processando:
            return
        mensagem = self.input_box.get("1.0", tk.END).strip()
        if not mensagem:
            return
        self.input_box.delete("1.0", tk.END)

        if mensagem.startswith("!"):
            self._executar_comando(mensagem)
            return

        self.adicionar_texto(f"Você: {mensagem}")
        self._processando = True
        self.botao_enviar.config(state=tk.DISABLED)
        threading.Thread(target=self._responder, args=(mensagem,), daemon=True).start()

    def _responder(self, mensagem):
        try:
            texto = self.personagem.gerar_resposta(
                mensagem,
            )
            nome = self.avatar.dados.get("nome_avatar", "Elfa")
            self.root.after(0, lambda: self.adicionar_texto(f"{nome}: {texto}"))
            if self.config.get("voz_ativa"):
                threading.Thread(target=self._falar_seguro, args=(texto,), daemon=True).start()
        except Exception as e:
            erro = str(e)
            self.root.after(0, lambda: self.adicionar_texto(f"Sistema: ⚠️ {erro}"))
        finally:
            self.root.after(0, self._finalizar_envio)

    def _finalizar_envio(self):
        self._processando = False
        self.botao_enviar.config(state=tk.NORMAL)

    def _falar_seguro(self, texto):
        try:
            self.personagem.falar(texto)
        except Exception as e:
            print(f"[TTS] {e}")

    # ---------- comandos ----------
    def _executar_comando(self, mensagem):
        try:
            if mensagem.startswith("!aprender "):
                self._cmd_aprender(mensagem[len("!aprender "):].strip())
            elif mensagem.startswith("!ensinar-local "):
                exemplo = mensagem[len("!ensinar-local "):].strip()
                if "=>" not in exemplo:
                    self.adicionar_texto(
                        "Sistema: Uso: !ensinar-local pergunta => resposta"
                    )
                else:
                    pergunta, resposta = (
                        parte.strip() for parte in exemplo.split("=>", 1)
                    )
                    self.personagem.ensinar_local(pergunta, resposta)
                    self.adicionar_texto(
                        "Sistema: Exemplo adicionado à memória local da Sylpf."
                    )
            elif mensagem.startswith("!refletir "):
                texto = mensagem[len("!refletir "):].strip()
                self.adicionar_texto(f"Sistema: {self.personagem.adicionar_reflexao(texto)}")
            elif mensagem.strip() == "!ver":
                self._ver_dados()
            elif mensagem.strip() == "!limpar":
                self.personagem.limpar_historico()
                self.adicionar_texto("Sistema: 🧹 Histórico limpo.")
            elif mensagem.strip() == "!ajuda":
                self._mostrar_comandos()
            else:
                self.adicionar_texto("Sistema: Comando desconhecido. Use !ajuda.")
        except Exception as e:
            self.adicionar_texto(f"Sistema: ⚠️ Erro no comando: {e}")

    def _cmd_aprender(self, resto):
        partes = resto.split(" ", 1)
        if len(partes) < 2:
            self.adicionar_texto("Sistema: Uso: !aprender <categoria> <valor>")
            return
        categoria, resto_valor = partes[0], partes[1]
        usuario = self.personagem.banco["usuario"]

        if categoria not in usuario:
            self.adicionar_texto("Sistema: ❌ Categoria inválida. Use !ver para listar.")
            return

        if isinstance(usuario[categoria], dict):
            sub = resto_valor.split(" ", 1)
            if len(sub) < 2:
                self.adicionar_texto(
                    f"Sistema: Para '{categoria}' use: "
                    f"!aprender {categoria} <chave> <valor>"
                )
                return
            chave, valor = sub[0], parse_valor(sub[1])
            msg = self.personagem.adicionar_aprendizado(categoria, valor, chave=chave)
        else:
            valor = parse_valor(resto_valor)
            msg = self.personagem.adicionar_aprendizado(categoria, valor)

        self.adicionar_texto(f"Sistema: {msg}")

    # ---------- menus ----------
    def _toggle_voz(self):
        self.config["voz_ativa"] = not self.config.get("voz_ativa", True)
        self._salvar_config()
        self._atualizar_status()

    def _salvar_avatar(self):
        ok = self.avatar.salvar()
        messagebox.showinfo("Avatar", "Salvo com sucesso." if ok else "Falha ao salvar.")

    def _recarregar(self):
        self.avatar.dados = carregar_json(ARQUIVO_AVATAR, AVATAR_PADRAO)
        self.personagem.recarregar()
        self._atualizar_status()
        self.adicionar_texto("Sistema: 🔄 Dados recarregados.")

    def _ver_dados(self):
        janela = tk.Toplevel(self.root)
        janela.title("Dados aprendidos")
        janela.geometry("700x600")
        txt = scrolledtext.ScrolledText(janela, wrap=tk.WORD)
        txt.pack(fill=tk.BOTH, expand=True)
        txt.insert(tk.END, json.dumps(self.personagem.banco, ensure_ascii=False, indent=2))
        txt.config(state=tk.DISABLED)

    def _mostrar_comandos(self):
        texto = (
            "Comandos:\n\n"
            "  !ajuda                                  mostra esta ajuda\n"
            "  !aprender <categoria> <valor>           adiciona item (string ou JSON)\n"
            "  !aprender <categoria> <chave> <valor>   para categorias-objeto\n"
            "  !ensinar-local pergunta => resposta     ensina a Sylpf\n"
            "  !refletir <texto>                       registra reflexão\n"
            "  !ver                                    abre janela com dados\n"
            "  !limpar                                 limpa histórico\n\n"
            "Categorias-lista:  " + ", ".join(CATEGORIAS_LISTA) + "\n"
            "Categorias-objeto: " + ", ".join(CATEGORIAS_DICT)
        )
        messagebox.showinfo("Comandos", texto)


if __name__ == "__main__":
    root = tk.Tk()
    AppChat(root)
    root.mainloop()