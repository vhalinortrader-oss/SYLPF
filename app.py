import os
import json
import threading
from datetime import datetime
from copy import deepcopy

from PersonagemVirtual import get_config as avatar_padrao
from rede_neural.aprender import executar_aprender
from migracoe import aplicar_migracoes
from rede_neural.reflexoes import executar_reflexao

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

try:
    from gtts import gTTS
except ImportError:
    gTTS = None

try:
    from playsound import playsound
except ImportError:
    playsound = None

# ---------------- constantes ----------------

CONFIG_ARQUIVO      = "config.json"
ARQUIVO_APRENDIZADO = "aprendizado.json"
ARQUIVO_HISTORICO   = "historico.json"

MAX_HISTORICO_DISCO  = 200   # pares mantidos no arquivo

def nome_do_avatar(avatar):
    if not isinstance(avatar, dict):
        return "Sylpf"
    return avatar.get("nome") or avatar.get("nome_avatar") or "Sylpf"


def descrever_avatar(avatar):
    """Texto do system prompt a partir do avatar_config (nome simples ou ficha completa)."""
    if not isinstance(avatar, dict):
        return ""
    nome = nome_do_avatar(avatar)
    linhas = [
        f"VOCÊ É {nome}, {avatar.get('especie', 'assistente pessoal')}.",
    ]
    if avatar.get("descricao_base"):
        linhas.append(f"DESCRIÇÃO: {avatar['descricao_base']}")
    aparencia = avatar.get("aparencia")
    if aparencia:
        linhas.append(
            "APARÊNCIA: "
            + json.dumps(aparencia, ensure_ascii=False)
        )
    personalidade = avatar.get("personalidade", "")
    if not isinstance(personalidade, str):
        personalidade = json.dumps(personalidade, ensure_ascii=False)
    if personalidade:
        linhas.append(f"PERSONALIDADE: {personalidade}")
    frases = avatar.get("frases_favoritas") or []
    if frases:
        linhas.append(
            "FRASES FAVORITAS: " + json.dumps(frases, ensure_ascii=False)
        )
    return "\n".join(linhas)

CATEGORIAS_LISTA = [
    "tratamentos_de_sentimentos", "gostos", "desgostos",
    "sonhos_e_metas", "medos_e_preocupacoes", "outras_informacoes",
    "preferencias", "memorias_afetivas", "rotinas_e_habitos",
    "relacoes_significativas", "valores_e_crencas",
]
CATEGORIAS_DICT = ["identificacao", "comunicacao_e_estilo", "limites_e_seguranca"]

COLORS = {
    "bg": "#0e1621",
    "sidebar": "#111d2b",
    "panel": "#172436",
    "panel_light": "#1c2b3d",
    "input": "#213247",
    "text": "#edf3f8",
    "muted": "#94a3b4",
    "accent": "#9bbef8",
    "accent_strong": "#79a8ed",
    "user": "#2a3c52",
    "assistant": "#1a4c58",
    "border": "#29384a",
    "danger": "#e56b76",
    "timestamp": "#6c7c8d",
}


# ---------------- utilidades ----------------

def estrutura_aprendizado_padrao():
    return {
        "versao": "1.0",
        "metadados": {
            "criado_em": datetime.now().isoformat(timespec="seconds"),
            "atualizado_em": None,
            "idioma": "pt-BR",
            "descricao": "Perfil, preferências, memórias e reflexões do usuário.",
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


def formatar_timestamp(iso):
    try:
        return datetime.fromisoformat(iso).strftime("%H:%M")
    except (ValueError, TypeError):
        return ""


# ---------------- personagem ----------------

class PersonagemVirtual:
    def __init__(self, avatar_config, persona_prompt=None):
        self.avatar = avatar_config
        self.persona_extra = persona_prompt or ""
        self.historico_conversa = []
        self.banco_aprendizado = self._carregar_aprendizado()
        self._carregar_historico_conversa()
        self._motor_sylpf = None

    # ---------- aprendizado ----------
    def _carregar_aprendizado(self):
        dados = carregar_json(ARQUIVO_APRENDIZADO, estrutura_aprendizado_padrao())
        padrao = estrutura_aprendizado_padrao()

        dados.setdefault("metadados", padrao["metadados"])
        dados.setdefault("usuario", {})
        dados.setdefault("reflexoes_da_personagem", [])
        for k, v in padrao["usuario"].items():
            dados["usuario"].setdefault(k, deepcopy(v))

        aplicar_migracoes(dados["usuario"])
        return dados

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

    # ---------- histórico ----------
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
        if os.path.exists(ARQUIVO_HISTORICO):
            try:
                os.remove(ARQUIVO_HISTORICO)
            except OSError:
                pass

    def recarregar(self):
        self.banco_aprendizado = self._carregar_aprendizado()
        self._carregar_historico_conversa()

    # ---------- prompt ----------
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

    # ---------- API ----------
    def obter_motor_sylpf(self):
        if self._motor_sylpf is None:
            from ia_sylpf import InteligenciaSylpf

            self._motor_sylpf = InteligenciaSylpf(
                diretorio=os.path.join(os.path.dirname(__file__), "sylpf_dados"),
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

    # ---------- TTS ----------
    def falar_resposta(self, texto):
        if gTTS is None or playsound is None:
            return
        try:
            arquivo_audio = "resposta.mp3"
            gTTS(text=texto, lang="pt-br").save(arquivo_audio)
            playsound(arquivo_audio)
        except Exception as e:
            print(f"[TTS] {e}")


# ---------------- chat rolável ----------------

class ScrollableChat(ttk.Frame):
    def __init__(self, parent, nome_avatar="Luna"):
        super().__init__(parent)
        self.nome_avatar = nome_avatar
        self._bubbles = []

        self.canvas = tk.Canvas(self, bg=COLORS["bg"],
                                highlightthickness=0, borderwidth=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical",
                                       command=self.canvas.yview)
        self.content = tk.Frame(self.canvas, bg=COLORS["bg"])
        self.content.bind(
            "<Configure>",
            lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.window = self.canvas.create_window((0, 0), window=self.content, anchor="nw")
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _on_canvas_resize(self, event):
        self.canvas.itemconfigure(self.window, width=event.width)
        for lbl in self._bubbles:
            if lbl.winfo_exists():
                lbl.configure(wraplength=max(280, event.width - 180))

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def scroll_to_bottom(self):
        self.after(20, lambda: self.canvas.yview_moveto(1.0))

    def add_message(self, role, text, ts=None):
        row = tk.Frame(self.content, bg=COLORS["bg"])
        row.pack(fill="x", padx=34, pady=(12, 2))

        is_user = role == "user"
        bubble_color = COLORS["user"] if is_user else COLORS["assistant"]
        bubble = tk.Frame(row, bg=bubble_color, padx=16, pady=12)
        bubble.pack(side="right" if is_user else "left",
                    anchor="e" if is_user else "w")

        nome = "Você" if is_user else self.nome_avatar
        tk.Label(
            bubble, text=nome, bg=bubble_color,
            fg=COLORS["accent"] if not is_user else COLORS["muted"],
            font=("Segoe UI", 9, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 5))

        lbl = tk.Label(
            bubble, text=text, bg=bubble_color, fg=COLORS["text"],
            font=("Segoe UI", 11), justify="left", anchor="w",
            wraplength=max(280, self.canvas.winfo_width() - 180),
        )
        lbl.pack(fill="x")
        self._bubbles.append(lbl)

        if ts:
            tk.Label(
                bubble, text=formatar_timestamp(ts),
                bg=bubble_color, fg=COLORS["timestamp"],
                font=("Segoe UI", 8), anchor="e",
            ).pack(fill="x", pady=(6, 0))

        self.scroll_to_bottom()
        return lbl

    def add_system_message(self, text):
        tk.Label(
            self.content, text=text, bg=COLORS["bg"], fg=COLORS["muted"],
            font=("Segoe UI", 9), pady=8,
        ).pack()
        self.scroll_to_bottom()

    def add_typing_indicator(self):
        frame = tk.Frame(self.content, bg=COLORS["bg"])
        frame.pack(fill="x", padx=34, pady=(12, 2))
        lbl = tk.Label(
            frame,
            text=f"{self.nome_avatar} está digitando…",
            bg=COLORS["assistant"], fg=COLORS["muted"],
            font=("Segoe UI", 10, "italic"),
            padx=16, pady=10,
        )
        lbl.pack(side="left")
        self.scroll_to_bottom()
        return frame

    def clear(self):
        self._bubbles.clear()
        for child in self.content.winfo_children():
            child.destroy()


# ---------------- app ----------------

class AppChat:
    def __init__(self, root):
        self.root = root
        self.config = self._carregar_config()
        self.avatar = self._carregar_avatar()

        self.personagem = PersonagemVirtual(self.avatar)
        self.sending = False
        self.voice_enabled = tk.BooleanVar(
            value=self.config.get("voz_ativa", True)
        )
        self._typing_frame = None

        self._build_ui()
        self._render_history()

    # ---------- config/avatar ----------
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

    def _carregar_avatar(self):
        return carregar_json("avatar_config.json", avatar_padrao())

    # ---------- UI ----------
    def _build_ui(self):
        self.root.title(f"{nome_do_avatar(self.avatar)} — Assistente Pessoal")
        self.root.geometry("1180x760")
        self.root.minsize(900, 620)
        self.root.configure(bg=COLORS["bg"])

        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(0, weight=1)

        # ---- sidebar ----
        sidebar = tk.Frame(self.root, bg=COLORS["sidebar"], width=270)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)

        brand = tk.Frame(sidebar, bg=COLORS["sidebar"])
        brand.pack(fill="x", padx=24, pady=(26, 24))
        nome = nome_do_avatar(self.avatar)
        tk.Label(
            brand, text=nome[:1].upper(),
            bg=COLORS["accent"], fg=COLORS["bg"],
            font=("Segoe UI", 16, "bold"), width=2, height=1,
        ).pack(side="left", padx=(0, 12))
        tk.Label(
            brand, text=nome, bg=COLORS["sidebar"],
            fg=COLORS["text"], font=("Segoe UI", 18, "bold"),
        ).pack(side="left")

        profile = tk.Frame(sidebar, bg=COLORS["panel"], padx=14, pady=14)
        profile.pack(fill="x", padx=16, pady=(0, 18))
        tk.Label(
            profile, text="●  Online", bg=COLORS["panel"],
            fg="#78d4bd", font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")
        tk.Label(
            profile, text=self.avatar.get("especie", "Assistente"),
            bg=COLORS["panel"], fg=COLORS["text"],
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w", pady=(6, 2))
        tk.Label(
            profile, text="Sylpf • IA local",
            bg=COLORS["panel"], fg=COLORS["muted"], font=("Segoe UI", 9),
        ).pack(anchor="w")

        tk.Label(
            sidebar, text="CONVERSA", bg=COLORS["sidebar"],
            fg=COLORS["muted"], font=("Segoe UI", 8, "bold"),
        ).pack(anchor="w", padx=24, pady=(6, 8))

        active = tk.Frame(sidebar, bg=COLORS["panel_light"], padx=12, pady=11)
        active.pack(fill="x", padx=16)
        tk.Label(
            active, text="Chat atual", bg=COLORS["panel_light"],
            fg=COLORS["text"], font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w")

        self.memory_label = tk.Label(
            sidebar,
            text=f"{len(self.personagem.historico_conversa)} mensagens na memória",
            bg=COLORS["sidebar"], fg=COLORS["muted"], font=("Segoe UI", 9),
        )
        self.memory_label.pack(anchor="w", padx=24, pady=(12, 0))

        bottom = tk.Frame(sidebar, bg=COLORS["sidebar"])
        bottom.pack(side="bottom", fill="x", padx=16, pady=18)

        self._text_button(bottom, "⚙  Configurações", self._open_settings
                          ).pack(fill="x", pady=(0, 6))
        self._text_button(bottom, "📖  Ver dados", self._ver_dados
                          ).pack(fill="x", pady=(0, 6))
        self._text_button(bottom, "📥  Exportar dados", self._exportar_dados
                          ).pack(fill="x", pady=(0, 6))
        self._text_button(bottom, "🔄  Recarregar", self._recarregar
                          ).pack(fill="x", pady=(0, 6))
        self._text_button(bottom, "⌫  Limpar conversa", self._clear_conversation,
                          danger=True).pack(fill="x")

        # ---- main ----
        main = tk.Frame(self.root, bg=COLORS["bg"])
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_rowconfigure(1, weight=1)
        main.grid_columnconfigure(0, weight=1)

        header = tk.Frame(main, bg=COLORS["bg"], height=78)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)
        tk.Label(
            header, text="Conversa", bg=COLORS["bg"],
            fg=COLORS["text"], font=("Segoe UI", 16, "bold"),
        ).place(x=34, y=20)
        tk.Label(
            header, text="Hoje", bg=COLORS["bg"], fg=COLORS["muted"],
            font=("Segoe UI", 9),
        ).place(x=34, y=47)

        self.chat = ScrollableChat(main, nome_avatar=nome)
        self.chat.grid(row=1, column=0, sticky="nsew")

        composer = tk.Frame(main, bg=COLORS["bg"])
        composer.grid(row=2, column=0, sticky="ew", padx=34, pady=(10, 24))

        box = tk.Frame(composer, bg=COLORS["input"], padx=8, pady=8)
        box.pack(fill="x")

        voice = tk.Checkbutton(
            box, text="Voz", variable=self.voice_enabled,
            command=self._toggle_voz,
            bg=COLORS["input"], fg=COLORS["muted"],
            activebackground=COLORS["input"], activeforeground=COLORS["text"],
            selectcolor=COLORS["panel"], font=("Segoe UI", 9), borderwidth=0,
        )
        voice.pack(side="left", padx=(2, 8))

        self.input_box = tk.Text(
            box, bg=COLORS["input"], fg=COLORS["text"],
            insertbackground=COLORS["text"], font=("Segoe UI", 11),
            relief="flat", bd=0, height=2, wrap="word",
        )
        self.input_box.pack(side="left", fill="x", expand=True, padx=(4, 10), ipady=6)
        self.input_box.bind("<Return>", self._on_enter)
        self.input_box.bind("<Shift-Return>", lambda _e: None)

        self.send_button = tk.Button(
            box, text="Enviar", command=self.enviar_mensagem,
            bg=COLORS["accent_strong"], fg=COLORS["bg"],
            activebackground=COLORS["accent"], activeforeground=COLORS["bg"],
            relief="flat", borderwidth=0, font=("Segoe UI", 10, "bold"),
            cursor="hand2", padx=18,
        )
        self.send_button.pack(side="right", ipady=7)

    def _text_button(self, parent, text, command, danger=False):
        return tk.Button(
            parent, text=text, command=command,
            bg=COLORS["sidebar"],
            fg=COLORS["danger"] if danger else COLORS["muted"],
            activebackground=COLORS["panel"],
            activeforeground=COLORS["danger"] if danger else COLORS["text"],
            relief="flat", borderwidth=0, font=("Segoe UI", 9),
            anchor="w", padx=10, pady=9, cursor="hand2",
        )

    def _on_enter(self, event):
        # Shift+Enter → nova linha; Enter → envia
        if event.state & 0x0001:
            return None
        self.enviar_mensagem()
        return "break"

    # ---------- render ----------
    def _render_history(self):
        self.chat.clear()
        if not self.personagem.historico_conversa:
            self.chat.add_system_message("Nova conversa")
            self.chat.add_message("assistant", "Oi! Como você está hoje?")
            return
        for msg in self.personagem.historico_conversa:
            self.chat.add_message(
                msg.get("role", "assistant"),
                msg.get("content", ""),
                msg.get("ts"),
            )

    def _update_memory_label(self):
        self.memory_label.configure(
            text=f"{len(self.personagem.historico_conversa)} mensagens na memória"
        )

    # ---------- ações ----------
    def _clear_conversation(self):
        if not messagebox.askyesno(
            "Limpar conversa", "Deseja apagar todo o histórico desta conversa?"
        ):
            return
        self.personagem.limpar_historico()
        self._render_history()
        self._update_memory_label()

    def _toggle_voz(self):
        self.config["voz_ativa"] = self.voice_enabled.get()
        self._salvar_config()

    def _open_settings(self):
        window = tk.Toplevel(self.root)
        window.title("Configurações")
        window.geometry("460x210")
        window.configure(bg=COLORS["panel"])
        window.resizable(False, False)
        window.transient(self.root)
        window.grab_set()

        tk.Label(
            window,
            text=(
                "A Sylpf usa um motor neural e memória locais. "
                "As conversas não são enviadas a serviços externos.\n\n"
                "Ensine respostas com: !ensinar-local pergunta => resposta"
            ),
            bg=COLORS["panel"], fg=COLORS["muted"], font=("Segoe UI", 9),
            justify="left", wraplength=410,
        ).pack(anchor="w", padx=24, pady=(24, 24))

        def save():
            self._salvar_config()
            window.destroy()

        tk.Button(
            window, text="Fechar", command=save,
            bg=COLORS["accent_strong"], fg=COLORS["bg"],
            relief="flat", font=("Segoe UI", 10, "bold"), padx=18, pady=8,
        ).pack(anchor="e", padx=24)

    def _ver_dados(self):
        window = tk.Toplevel(self.root)
        window.title("Dados aprendidos")
        window.geometry("720x600")
        window.configure(bg=COLORS["panel"])

        txt = tk.Text(
            window, wrap="word", bg=COLORS["input"], fg=COLORS["text"],
            insertbackground=COLORS["text"], font=("Consolas", 10),
        )
        txt.pack(fill="both", expand=True, padx=12, pady=12)
        txt.insert("1.0", json.dumps(self.personagem.banco_aprendizado,
                                     ensure_ascii=False, indent=2))
        txt.config(state="disabled")

    def _exportar_dados(self):
        caminho = filedialog.asksaveasfilename(
            parent=self.root,
            defaultextension=".json",
            initialfile=f"dados_{nome_do_avatar(self.avatar).lower()}.json",
            filetypes=[("JSON", "*.json")],
        )
        if not caminho:
            return
        if salvar_json(caminho, self.personagem.banco_aprendizado):
            messagebox.showinfo("Exportado", f"Dados salvos em:\n{caminho}",
                                parent=self.root)
        else:
            messagebox.showerror("Erro", "Não foi possível exportar.",
                                 parent=self.root)

    def _recarregar(self):
        self.avatar = self._carregar_avatar()
        self.personagem.avatar = self.avatar
        self.personagem.recarregar()
        self._update_memory_label()
        self._render_history()
        self.chat.add_system_message("🔄 Dados recarregados.")

    # ---------- envio ----------
    def enviar_mensagem(self, event=None):
        if self.sending:
            return
        mensagem = self.input_box.get("1.0", "end").strip()
        if not mensagem:
            return
        self.input_box.delete("1.0", "end")

        if mensagem.startswith("!"):
            self._executar_comando(mensagem)
            return

        ts = datetime.now().isoformat(timespec="seconds")
        self.chat.add_message("user", mensagem, ts)
        self.sending = True
        self.send_button.configure(text="Pensando…", state="disabled")
        self.input_box.configure(state="disabled")
        self._typing_frame = self.chat.add_typing_indicator()

        threading.Thread(
            target=self._request_response, args=(mensagem,), daemon=True
        ).start()

    def _request_response(self, mensagem):
        try:
            resposta = self.personagem.gerar_resposta(
                mensagem,
            )
            self.root.after(0, lambda: self._finish_response(resposta))
        except Exception as erro:
            msg = str(erro)
            self.root.after(0, lambda: self._finish_error(msg))

    def _finish_response(self, resposta):
        self._remove_typing()
        ts = datetime.now().isoformat(timespec="seconds")
        self.chat.add_message("assistant", resposta, ts)
        self._restore_input()
        self._update_memory_label()
        if self.voice_enabled.get():
            threading.Thread(
                target=self.personagem.falar_resposta,
                args=(resposta,), daemon=True,
            ).start()

    def _finish_error(self, erro):
        self._remove_typing()
        self.chat.add_system_message(f"Não foi possível responder: {erro}")
        self._restore_input()

    def _remove_typing(self):
        if self._typing_frame is not None:
            try:
                self._typing_frame.destroy()
            except tk.TclError:
                pass
            self._typing_frame = None

    def _restore_input(self):
        self.sending = False
        self.send_button.configure(text="Enviar", state="normal")
        self.input_box.configure(state="normal")
        self.input_box.focus_set()

    # ---------- comandos ----------
    def _executar_comando(self, mensagem):
        try:
            if mensagem.startswith("!aprender "):
                self.chat.add_system_message(
                    executar_aprender(
                        mensagem[len("!aprender "):].strip(),
                        self.personagem,
                    )
                )
            elif mensagem.startswith("!ensinar-local "):
                exemplo = mensagem[len("!ensinar-local "):].strip()
                if "=>" not in exemplo:
                    raise ValueError(
                        "Use: !ensinar-local pergunta => resposta"
                    )
                pergunta, resposta = (
                    parte.strip() for parte in exemplo.split("=>", 1)
                )
                self.personagem.ensinar_local(pergunta, resposta)
                self.chat.add_system_message(
                    "Exemplo ensinado e salvo localmente."
                )
            elif mensagem == "!refletir" or mensagem.startswith("!refletir "):
                texto = mensagem[len("!refletir"):].strip()
                self.chat.add_system_message(
                    executar_reflexao(texto, self.personagem)
                )
            elif mensagem.strip() == "!ver":
                self._ver_dados()
            elif mensagem.strip() == "!limpar":
                self.personagem.limpar_historico()
                self._render_history()
                self._update_memory_label()
                self.chat.add_system_message("Histórico limpo.")
            elif mensagem.strip() == "!ajuda":
                self._mostrar_ajuda()
            else:
                self.chat.add_system_message(
                    "Comando desconhecido. Use !ajuda."
                )
        except Exception as e:
            self.chat.add_system_message(f"Erro no comando: {e}")

    def _mostrar_ajuda(self):
        texto = (
            "Comandos disponíveis:\n"
            "  !ajuda                                esta ajuda\n"
            "  !aprender <categoria> <valor>         adiciona item\n"
            "  !aprender <categoria> <chave> <valor> para categorias-objeto\n"
            "  !ensinar-local pergunta => resposta   ensina uma resposta à Sylpf\n"
            "  !refletir <texto>                     registra reflexão\n"
            "  !ver                                  abre janela com dados\n"
            "  !limpar                               limpa histórico\n\n"
            "Categorias-lista:  " + ", ".join(CATEGORIAS_LISTA) + "\n"
            "Categorias-objeto: " + ", ".join(CATEGORIAS_DICT)
        )
        self.chat.add_system_message(texto)


if __name__ == "__main__":
    janela = tk.Tk()
    app = AppChat(janela)
    janela.mainloop()