"""
Avatar Elfa — Chat com aprendizado estruturado (v1.2)
=====================================================
Continuação da v1.1, preservando estrutura e adicionando:

  • Motor neural local e aprendizado por exemplos
  • Exportar conversa como Markdown (!exportar)
  • Persistência de geometria da janela entre sessões
  • Indicador de digitação animado (não estático)
  • Confirmação para comandos destrutivos (!limpar)
  • Idioma TTS configurável
  • Arquivos de áudio temporários isolados e limpos automaticamente
  • Validação do JSON antes de gravar
"""

import os
import json
import time
import threading
from datetime import datetime
from copy import deepcopy

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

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
ARQUIVO_AVATAR      = "avatar_config.json"

MAX_MENSAGENS_ARQUIVO = 200    # pares mantidos em disco

IDIOMAS_TTS = {
    "Português (BR)": "pt-br",
    "Português (PT)": "pt",
    "Inglês": "en",
    "Espanhol": "es",
    "Francês": "fr",
}

# Heurística de custo (USD por 1M tokens: input, output). Atualize conforme sua conta.


CHARS_POR_TOKEN = 4  # heurística ~4 chars/token para pt-br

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


# ---------------- schema ----------------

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
            "ultima_reflexao_em": None,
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


CATEGORIAS_LISTA = [
    "tratamentos_de_sentimentos", "gostos", "desgostos",
    "sonhos_e_metas", "medos_e_preocupacoes", "outras_informacoes",
    "preferencias", "memorias_afetivas", "rotinas_e_habitos",
    "relacoes_significativas", "valores_e_crencas",
]
CATEGORIAS_DICT = ["identificacao", "comunicacao_e_estilo", "limites_e_seguranca"]


# ---------------- utilidades ----------------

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
        payload = json.dumps(dados, ensure_ascii=False, indent=2)
        json.loads(payload)  # valida antes de gravar
    except (TypeError, ValueError) as e:
        print(f"[erro] Estrutura inválida para {caminho}: {e}")
        return False
    try:
        with open(caminho, "w", encoding="utf-8") as f:
            f.write(payload)
        return True
    except OSError as e:
        print(f"[erro] Falha ao salvar {caminho}: {e}")
        return False


def parse_valor(texto):
    try:
        return json.loads(texto)
    except (json.JSONDecodeError, TypeError):
        return texto


def formatar_timestamp(iso):
    try:
        return datetime.fromisoformat(iso).strftime("%H:%M")
    except (ValueError, TypeError):
        return ""


# ---------------- personagem ----------------

class PersonagemVirtual:
    def __init__(self, avatar, persona_prompt=""):
        self.avatar = avatar
        self.persona_extra = persona_prompt
        self.historico_conversa = []
        self.banco_aprendizado = self._carregar_aprendizado()
        self._carregar_historico_conversa()

    # ---- aprendizado ----
    def _carregar_aprendizado(self):
        dados = carregar_json(ARQUIVO_APRENDIZADO, estrutura_aprendizado_padrao())
        padrao = estrutura_aprendizado_padrao()

        dados.setdefault("metadados", padrao["metadados"])
        dados.setdefault("usuario", {})
        dados.setdefault("reflexoes_da_personagem", [])
        for k, v in padrao["usuario"].items():
            dados["usuario"].setdefault(k, deepcopy(v))
        for k, v in padrao["metadados"].items():
            dados["metadados"].setdefault(k, v)

        # migração do schema antigo
        usuario = dados["usuario"]
        if "medos_e_preocupações" in usuario and "medos_e_preocupacoes" not in usuario:
            usuario["medos_e_preocupacoes"] = usuario.pop("medos_e_preocupações")
        if isinstance(usuario.get("nome"), str) and usuario["nome"]:
            ident = usuario.setdefault("identificacao", {})
            if not ident.get("nome"):
                ident["nome"] = usuario["nome"]
            del usuario["nome"]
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
                    return (f"Para '{categoria}' use: "
                            f"!aprender {categoria} <chave> <valor>")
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
        self.banco_aprendizado["metadados"]["ultima_reflexao_em"] = (
            datetime.now().isoformat(timespec="seconds")
        )
        self.salvar_aprendizado()
        return "Reflexão registrada."

    # ---- histórico ----
    def _carregar_historico_conversa(self):
        dados = carregar_json(ARQUIVO_HISTORICO, [])
        self.historico_conversa = dados if isinstance(dados, list) else []

    def salvar_historico_conversa(self):
        return salvar_json(
            ARQUIVO_HISTORICO,
            self.historico_conversa[-MAX_MENSAGENS_ARQUIVO:],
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

    # ---- prompt ----
    def _prompt_sistema(self):
        a = self.avatar
        partes = [
            f"VOCÊ É {a.get('nome_avatar', 'Elfa')}, UMA {a.get('especie', 'Elfa')}!",
            f"DESCRIÇÃO: {a.get('descricao_base', '')}",
            f"APARÊNCIA: {json.dumps(a.get('aparencia', {}), ensure_ascii=False)}",
            f"PERSONALIDADE: {json.dumps(a.get('personalidade', {}), ensure_ascii=False)}",
            f"FRASES FAVORITAS: {json.dumps(a.get('frases_favoritas', []), ensure_ascii=False)}",
        ]
        if self.persona_extra:
            partes.append(f"INSTRUÇÕES ADICIONAIS:\n{self.persona_extra}")
        partes.append(
            "\n===== DADOS APRENDIDOS SOBRE O USUÁRIO (use com naturalidade) =====\n"
            + json.dumps(self.banco_aprendizado, ensure_ascii=False, indent=2)
            + "\n===== FIM DOS DADOS =====\n"
            "Quando o usuário contar algo novo sobre ele, você pode sugerir "
            "!aprender ou !refletir para registrar."
        )
        return "\n\n".join(partes)

    def gerar_resposta(self, mensagem_usuario):
        if not hasattr(self, "_motor_sylpf"):
            from assistente.ia_sylpf import InteligenciaSylpf

            self._motor_sylpf = InteligenciaSylpf(
                diretorio=os.path.join(os.path.dirname(__file__), "sylpf_dados")
            )
        texto = self._motor_sylpf.interagir(mensagem_usuario)
        ts = datetime.now().isoformat(timespec="seconds")
        self.historico_conversa.append({"role": "user", "content": mensagem_usuario, "ts": ts})
        self.historico_conversa.append({"role": "assistant", "content": texto, "ts": ts})
        self.salvar_historico_conversa()
        return texto

    def ensinar_local(self, pergunta, resposta):
        if not hasattr(self, "_motor_sylpf"):
            from assistente.ia_sylpf import InteligenciaSylpf

            self._motor_sylpf = InteligenciaSylpf(
                diretorio=os.path.join(os.path.dirname(__file__), "sylpf_dados")
            )
        self._motor_sylpf.ensinar(pergunta, resposta)

    # ---- TTS ----
    def falar_resposta(self, texto, idioma="pt-br"):
        if gTTS is None or playsound is None:
            return
        arquivo = f"_tts_{os.getpid()}_{int(time.time() * 1000)}.mp3"
        try:
            gTTS(text=texto, lang=idioma).save(arquivo)
            playsound(arquivo)
        except Exception as e:
            print(f"[TTS] {e}")
        finally:
            try:
                os.remove(arquivo)
            except OSError:
                pass


# ---------------- chat rolável ----------------

class ScrollableChat(ttk.Frame):
    def __init__(self, parent, nome_avatar="Elfa"):
        super().__init__(parent)
        self.nome_avatar = nome_avatar
        self._bubbles = []
        self._typing_frame = None
        self._typing_label = None
        self._typing_dots = 0
        self._typing_after = None

        self.canvas = tk.Canvas(self, bg="#0e1621",
                                highlightthickness=0, borderwidth=0)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical",
                                       command=self.canvas.yview)
        self.content = tk.Frame(self.canvas, bg="#0e1621")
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
        wrap = max(280, event.width - 200)
        for lbl in self._bubbles:
            if lbl.winfo_exists():
                lbl.configure(wraplength=wrap)

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def scroll_to_bottom(self):
        self.after(20, lambda: self.canvas.yview_moveto(1.0))

    def add_message(self, role, text, ts=None):
        row = tk.Frame(self.content, bg="#0e1621")
        row.pack(fill="x", padx=34, pady=(12, 2))

        is_user = role == "user"
        cor = "#2a3c52" if is_user else "#1a4c58"
        bubble = tk.Frame(row, bg=cor, padx=16, pady=12)
        bubble.pack(side="right" if is_user else "left",
                    anchor="e" if is_user else "w")

        tk.Label(
            bubble, text="Você" if is_user else self.nome_avatar,
            bg=cor, fg="#94a3b4" if is_user else "#9bbef8",
            font=("Segoe UI", 9, "bold"), anchor="w",
        ).pack(fill="x", pady=(0, 5))

        lbl = tk.Label(
            bubble, text=text, bg=cor, fg="#edf3f8",
            font=("Segoe UI", 11), justify="left", anchor="w",
            wraplength=max(280, self.canvas.winfo_width() - 200),
        )
        lbl.pack(fill="x")
        self._bubbles.append(lbl)

        if ts:
            tk.Label(
                bubble, text=formatar_timestamp(ts),
                bg=cor, fg="#6c7c8d",
                font=("Segoe UI", 8), anchor="e",
            ).pack(fill="x", pady=(6, 0))

        self.scroll_to_bottom()

    def add_system_message(self, text):
        tk.Label(
            self.content, text=text, bg="#0e1621", fg="#94a3b4",
            font=("Segoe UI", 9), pady=8, wraplength=800,
        ).pack(padx=34)
        self.scroll_to_bottom()

    # ---- typing animado ----
    def start_typing(self):
        self.stop_typing()
        frame = tk.Frame(self.content, bg="#0e1621")
        frame.pack(fill="x", padx=34, pady=(12, 2))
        self._typing_label = tk.Label(
            frame, text=f"{self.nome_avatar} está digitando",
            bg="#1a4c58", fg="#94a3b4",
            font=("Segoe UI", 10, "italic"), padx=16, pady=10,
        )
        self._typing_label.pack(side="left")
        self._typing_frame = frame
        self._typing_dots = 0
        self._animate_typing()
        self.scroll_to_bottom()

    def _animate_typing(self):
        if self._typing_label is None or not self._typing_label.winfo_exists():
            return
        self._typing_dots = (self._typing_dots + 1) % 4
        dots = "." * self._typing_dots
        self._typing_label.configure(
            text=f"{self.nome_avatar} está digitando{dots}"
        )
        self._typing_after = self.after(400, self._animate_typing)

    def stop_typing(self):
        if self._typing_after is not None:
            try:
                self.after_cancel(self._typing_after)
            except tk.TclError:
                pass
            self._typing_after = None
        if self._typing_frame is not None:
            try:
                self._typing_frame.destroy()
            except tk.TclError:
                pass
        self._typing_frame = None
        self._typing_label = None

    def clear(self):
        self.stop_typing()
        self._bubbles.clear()
        for child in self.content.winfo_children():
            child.destroy()


# ---------------- app ----------------

class AppChat:
    def __init__(self, root):
        self.root = root
        self.config = self._carregar_config()
        self.avatar = carregar_json(ARQUIVO_AVATAR, deepcopy(AVATAR_PADRAO))

        self.personagem = PersonagemVirtual(self.avatar)
        self.sending = False
        self.voice_enabled = tk.BooleanVar(value=self.config.get("voz_ativa", True))

        self._build_ui()
        self._restaurar_geometria()
        self._render_history()
        self._atualizar_status()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- config ----------
    def _carregar_config(self):
        cfg = carregar_json(CONFIG_ARQUIVO, {
            "voz_ativa": True,
            "idioma_tts": "pt-br",
            "geometria": "1180x760",
        })
        config_legada = "api_key" in cfg or "modelo" in cfg
        cfg.pop("api_key", None)
        cfg.pop("modelo", None)
        if config_legada:
            salvar_json(CONFIG_ARQUIVO, cfg)
        return cfg

    def _salvar_config(self):
        return salvar_json(CONFIG_ARQUIVO, self.config)

    # ---------- UI ----------
    def _build_ui(self):
        nome = self.avatar.get("nome_avatar", "Elfa")
        self.root.title(f"{nome} — Assistente Virtual")
        self.root.minsize(900, 620)
        self.root.configure(bg="#0e1621")
        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(0, weight=1)

        # sidebar
        sidebar = tk.Frame(self.root, bg="#111d2b", width=270)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)

        brand = tk.Frame(sidebar, bg="#111d2b")
        brand.pack(fill="x", padx=24, pady=(26, 24))
        tk.Label(
            brand, text=nome[:1].upper(),
            bg="#9bbef8", fg="#0e1621",
            font=("Segoe UI", 16, "bold"), width=2, height=1,
        ).pack(side="left", padx=(0, 12))
        tk.Label(
            brand, text=nome, bg="#111d2b", fg="#edf3f8",
            font=("Segoe UI", 18, "bold"),
        ).pack(side="left")

        profile = tk.Frame(sidebar, bg="#172436", padx=14, pady=14)
        profile.pack(fill="x", padx=16, pady=(0, 18))
        tk.Label(profile, text="●  Online", bg="#172436", fg="#78d4bd",
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        tk.Label(profile, text=self.avatar.get("especie", "Assistente"),
                 bg="#172436", fg="#edf3f8",
                 font=("Segoe UI", 12, "bold")).pack(anchor="w", pady=(6, 2))
        tk.Label(profile, text=self.avatar.get("descricao_base", ""),
                 bg="#172436", fg="#94a3b4",
                 font=("Segoe UI", 9), wraplength=210,
                 justify="left").pack(anchor="w")

        tk.Label(sidebar, text="CONVERSA", bg="#111d2b", fg="#94a3b4",
                 font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=24, pady=(6, 8))

        tk.Frame(sidebar, bg="#1c2b3d", padx=12, pady=11).pack(fill="x", padx=16)
        tk.Label(sidebar.master.children, text="")  # placeholder para ordem

        self.memory_label = tk.Label(
            sidebar, text="", bg="#111d2b", fg="#94a3b4",
            font=("Segoe UI", 9), justify="left", wraplength=230,
        )
        self.memory_label.pack(anchor="w", padx=24, pady=(12, 0))

        bottom = tk.Frame(sidebar, bg="#111d2b")
        bottom.pack(side="bottom", fill="x", padx=16, pady=18)
        for label, cmd, danger in [
            ("⚙  Configurações", self._open_settings, False),
            ("📖  Ver dados", self._ver_dados, False),
            ("📥  Exportar chat (.md)", self._exportar_chat, False),
            ("💾  Exportar dados (.json)", self._exportar_dados, False),
            ("🔄  Recarregar", self._recarregar, False),
            ("⌫  Limpar conversa", self._clear_conversation, True),
        ]:
            self._text_button(bottom, label, cmd, danger=danger).pack(fill="x", pady=(0, 6))

        # main
        main = tk.Frame(self.root, bg="#0e1621")
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_rowconfigure(1, weight=1)
        main.grid_columnconfigure(0, weight=1)

        header = tk.Frame(main, bg="#0e1621", height=78)
        header.grid(row=0, column=0, sticky="ew")
        header.grid_propagate(False)
        tk.Label(header, text="Conversa", bg="#0e1621", fg="#edf3f8",
                 font=("Segoe UI", 16, "bold")).place(x=34, y=20)
        tk.Label(header, text="Hoje", bg="#0e1621", fg="#94a3b4",
                 font=("Segoe UI", 9)).place(x=34, y=47)

        tk.Label(header, text="Sylpf • IA local", bg="#0e1621", fg="#94a3b4",
                 font=("Segoe UI", 9)).place(relx=1.0, x=-180, y=22)

        self.chat = ScrollableChat(main, nome_avatar=nome)
        self.chat.grid(row=1, column=0, sticky="nsew")

        composer = tk.Frame(main, bg="#0e1621")
        composer.grid(row=2, column=0, sticky="ew", padx=34, pady=(10, 24))

        box = tk.Frame(composer, bg="#213247", padx=8, pady=8)
        box.pack(fill="x")

        voz = tk.Checkbutton(
            box, text="Voz", variable=self.voice_enabled,
            command=self._toggle_voz,
            bg="#213247", fg="#94a3b4",
            activebackground="#213247", activeforeground="#edf3f8",
            selectcolor="#172436", font=("Segoe UI", 9), borderwidth=0,
        )
        voz.pack(side="left", padx=(2, 8))

        self.input_box = tk.Text(
            box, bg="#213247", fg="#edf3f8", insertbackground="#edf3f8",
            font=("Segoe UI", 11), relief="flat", bd=0, height=2, wrap="word",
        )
        self.input_box.pack(side="left", fill="x", expand=True, padx=(4, 10), ipady=6)
        self.input_box.bind("<Return>", self._on_enter)
        self.input_box.bind("<Shift-Return>", lambda _e: None)

        self.send_button = tk.Button(
            box, text="Enviar", command=self.enviar_mensagem,
            bg="#79a8ed", fg="#0e1621",
            activebackground="#9bbef8", activeforeground="#0e1621",
            relief="flat", borderwidth=0, font=("Segoe UI", 10, "bold"),
            cursor="hand2", padx=18,
        )
        self.send_button.pack(side="right", ipady=7)

    def _text_button(self, parent, text, command, danger=False):
        return tk.Button(
            parent, text=text, command=command,
            bg="#111d2b", fg="#e56b76" if danger else "#94a3b4",
            activebackground="#172436",
            activeforeground="#e56b76" if danger else "#edf3f8",
            relief="flat", borderwidth=0, font=("Segoe UI", 9),
            anchor="w", padx=10, pady=9, cursor="hand2",
        )

    def _on_enter(self, event):
        if event.state & 0x0001:  # Shift pressionado
            return None
        self.enviar_mensagem()
        return "break"

    def _restaurar_geometria(self):
        try:
            self.root.geometry(self.config.get("geometria", "1180x760"))
        except tk.TclError:
            self.root.geometry("1180x760")

    def _on_close(self):
        self.config["geometria"] = self.root.geometry()
        self._salvar_config()
        self.root.destroy()

    # ---------- status ----------
    def _atualizar_status(self):
        n_msg = len(self.personagem.historico_conversa)
        self.memory_label.configure(
            text=f"{n_msg} mensagens\nMotor Sylpf e memória locais"
        )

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

    # ---------- ações ----------
    def _clear_conversation(self):
        if not messagebox.askyesno(
            "Limpar conversa", "Apagar todo o histórico desta conversa?"
        ):
            return
        self.personagem.limpar_historico()
        self._render_history()
        self._atualizar_status()

    def _toggle_voz(self):
        self.config["voz_ativa"] = self.voice_enabled.get()
        self._salvar_config()

    def _open_settings(self):
        win = tk.Toplevel(self.root)
        win.title("Configurações")
        win.geometry("480x260")
        win.configure(bg="#172436")
        win.resizable(False, False)
        win.transient(self.root)
        win.grab_set()

        tk.Label(
            win,
            text="A Sylpf usa um motor neural e memória locais.",
            bg="#172436", fg="#edf3f8",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", padx=24, pady=(24, 12))

        tk.Label(win, text="Idioma da voz", bg="#172436", fg="#edf3f8",
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=24, pady=(16, 6))
        nomes_idiomas = list(IDIOMAS_TTS.keys())
        atual = self.config.get("idioma_tts", "pt-br")
        nome_atual = next(
            (n for n, c in IDIOMAS_TTS.items() if c == atual),
            nomes_idiomas[0],
        )
        idioma_var = tk.StringVar(value=nome_atual)
        ttk.Combobox(win, textvariable=idioma_var,
                     values=nomes_idiomas, state="readonly").pack(fill="x", padx=24)

        def save():
            self.config["idioma_tts"] = IDIOMAS_TTS.get(idioma_var.get(), "pt-br")
            self._salvar_config()
            win.destroy()
            self.chat.add_system_message("Configurações salvas.")
            self._atualizar_status()

        tk.Button(win, text="Salvar", command=save,
                  bg="#79a8ed", fg="#0e1621", relief="flat",
                  font=("Segoe UI", 10, "bold"), padx=18, pady=8).pack(
                      anchor="e", padx=24)

    def _ver_dados(self):
        win = tk.Toplevel(self.root)
        win.title("Dados aprendidos")
        win.geometry("720x600")
        win.configure(bg="#172436")
        txt = tk.Text(win, wrap="word", bg="#213247", fg="#edf3f8",
                      insertbackground="#edf3f8", font=("Consolas", 10))
        txt.pack(fill="both", expand=True, padx=12, pady=12)
        txt.insert("1.0", json.dumps(self.personagem.banco_aprendizado,
                                     ensure_ascii=False, indent=2))
        txt.config(state="disabled")

    def _exportar_dados(self):
        caminho = filedialog.asksaveasfilename(
            parent=self.root, defaultextension=".json",
            initialfile="dados_aprendizado.json",
            filetypes=[("JSON", "*.json")],
        )
        if not caminho:
            return
        if salvar_json(caminho, self.personagem.banco_aprendizado):
            self.chat.add_system_message(f"Dados exportados: {caminho}")
        else:
            messagebox.showerror("Erro", "Não foi possível exportar.",
                                 parent=self.root)

    def _exportar_chat(self):
        caminho = filedialog.asksaveasfilename(
            parent=self.root, defaultextension=".md",
            initialfile="conversa.md",
            filetypes=[("Markdown", "*.md")],
        )
        if not caminho:
            return
        nome = self.avatar.get("nome_avatar", "Elfa")
        linhas = [f"# Conversa com {nome}",
                  f"_Exportada em {datetime.now().strftime('%Y-%m-%d %H:%M')}_",
                  "", "---", ""]
        for msg in self.personagem.historico_conversa:
            papel = "Você" if msg.get("role") == "user" else nome
            ts = formatar_timestamp(msg.get("ts", ""))
            linhas.append(f"**{papel}** ({ts}):")
            linhas.append("")
            linhas.append(msg.get("content", ""))
            linhas.append("")
            linhas.append("---")
            linhas.append("")
        try:
            with open(caminho, "w", encoding="utf-8") as f:
                f.write("\n".join(linhas))
            self.chat.add_system_message(f"Chat exportado: {caminho}")
        except OSError as e:
            messagebox.showerror("Erro", str(e), parent=self.root)

    def _recarregar(self):
        self.avatar = carregar_json(ARQUIVO_AVATAR, deepcopy(AVATAR_PADRAO))
        self.personagem.avatar = self.avatar
        self.personagem.recarregar()
        self._render_history()
        self._atualizar_status()
        self.chat.add_system_message("Dados recarregados.")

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
        self.chat.start_typing()

        threading.Thread(
            target=self._request_response, args=(mensagem,), daemon=True
        ).start()

    def _request_response(self, mensagem):
        try:
            resposta = self.personagem.gerar_resposta(
                mensagem,
            )
            self.root.after(0, lambda: self._finish_response(resposta))
        except Exception as e:
            erro = str(e)
            self.root.after(0, lambda: self._finish_error(erro))

    def _finish_response(self, resposta):
        self.chat.stop_typing()
        ts = datetime.now().isoformat(timespec="seconds")
        self.chat.add_message("assistant", resposta, ts)
        self._restore_input()
        self._atualizar_status()
        if self.voice_enabled.get():
            threading.Thread(
                target=self.personagem.falar_resposta,
                args=(resposta, self.config.get("idioma_tts", "pt-br")),
                daemon=True,
            ).start()

    def _finish_error(self, erro):
        self.chat.stop_typing()
        self.chat.add_system_message(f"Não foi possível responder: {erro}")
        self._restore_input()

    def _restore_input(self):
        self.sending = False
        self.send_button.configure(text="Enviar", state="normal")
        self.input_box.configure(state="normal")
        self.input_box.focus_set()

    # ---------- comandos ----------
    def _executar_comando(self, mensagem):
        try:
            if mensagem.startswith("!aprender "):
                self._cmd_aprender(mensagem[len("!aprender "):].strip())
            elif mensagem.startswith("!ensinar-local "):
                exemplo = mensagem[len("!ensinar-local "):].strip()
                if "=>" not in exemplo:
                    self.chat.add_system_message(
                        "Uso: !ensinar-local pergunta => resposta"
                    )
                else:
                    pergunta, resposta = (
                        parte.strip() for parte in exemplo.split("=>", 1)
                    )
                    self.personagem.ensinar_local(pergunta, resposta)
                    self.chat.add_system_message(
                        "Exemplo ensinado e salvo localmente."
                    )
            elif mensagem.startswith("!refletir "):
                texto = mensagem[len("!refletir "):].strip()
                self.chat.add_system_message(
                    self.personagem.adicionar_reflexao(texto)
                )
            elif mensagem.strip() == "!ver":
                self._ver_dados()
            elif mensagem.strip() == "!exportar":
                self._exportar_chat()
            elif mensagem.strip() == "!limpar":
                if messagebox.askyesno("Limpar", "Apagar todo o histórico?"):
                    self.personagem.limpar_historico()
                    self._render_history()
                    self._atualizar_status()
                    self.chat.add_system_message("Histórico limpo.")
            elif mensagem.strip() == "!ajuda":
                self._mostrar_ajuda()
            else:
                self.chat.add_system_message("Comando desconhecido. Use !ajuda.")
        except Exception as e:
            self.chat.add_system_message(f"Erro no comando: {e}")

    def _cmd_aprender(self, resto):
        partes = resto.split(" ", 1)
        if len(partes) < 2:
            self.chat.add_system_message("Uso: !aprender <categoria> <valor>")
            return
        categoria, resto_valor = partes[0], partes[1]
        usuario = self.personagem.banco_aprendizado["usuario"]

        if categoria not in usuario:
            self.chat.add_system_message(
                "Categoria inválida. Use !ajuda para ver as disponíveis."
            )
            return

        if isinstance(usuario[categoria], dict):
            sub = resto_valor.split(" ", 1)
            if len(sub) < 2:
                self.chat.add_system_message(
                    f"Para '{categoria}' use: "
                    f"!aprender {categoria} <chave> <valor>"
                )
                return
            chave, valor = sub[0], parse_valor(sub[1])
            msg = self.personagem.adicionar_aprendizado(
                categoria, valor, chave=chave
            )
        else:
            valor = parse_valor(resto_valor)
            msg = self.personagem.adicionar_aprendizado(categoria, valor)

        self.chat.add_system_message(msg)

    def _mostrar_ajuda(self):
        self.chat.add_system_message(
            "Comandos:\n"
            "  !ajuda                                 esta ajuda\n"
            "  !aprender <categoria> <valor>          adiciona item\n"
            "  !aprender <categoria> <chave> <valor>  categorias-objeto\n"
            "  !ensinar-local pergunta => resposta    ensina a Sylpf\n"
            "  !refletir <texto>                      registra reflexão\n"
            "  !ver                                   abre janela com dados\n"
            "  !exportar                              exporta chat em .md\n"
            "  !limpar                                limpa histórico\n\n"
            "Categorias-lista:  " + ", ".join(CATEGORIAS_LISTA) + "\n"
            "Categorias-objeto: " + ", ".join(CATEGORIAS_DICT)
        )


if __name__ == "__main__":
    janela = tk.Tk()
    app = AppChat(janela)
    janela.mainloop()