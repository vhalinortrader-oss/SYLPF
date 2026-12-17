"""Janela do chat."""

import json
import os
import threading
from datetime import datetime
from typing import TYPE_CHECKING, Optional

import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from assistente.aprendizado import executar_aprender, executar_reflexao, texto_ajuda
from assistente.armazenamento import carregar_json, formatar_timestamp, salvar_json
from assistente.automacao import (
    Acao,
    TipoAcao,
    TipoAutomacao,
)
from assistente.avatar_visual import AvatarSylpf, EstadoAvatar
from assistente.caminhos import (
    ARQUIVO_AVATAR,
    COLORS,
    CONFIG_ARQUIVO,
)
from assistente.ficha import completar_config_avatar, get_config, nome_do_avatar
from assistente.orquestrador import InteligenciaSylpf

if TYPE_CHECKING:
    from .Sistema_Sensorial import SistemaSensorial


class ScrollableChat(ttk.Frame):
    def __init__(self, parent, nome_avatar="Sylpf"):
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

        self.personagem = InteligenciaSylpf(self.avatar)
        self.automacao = self.personagem.automacao
        self.avatar_visual = None
        self.sistema_sensorial: Optional["SistemaSensorial"] = None
        self.janela_sensores = None
        self.sending = False
        self._local_model_lock = threading.Lock()
        self.voice_enabled = tk.BooleanVar(
            value=self.config.get("voz_ativa", True)
        )
        self._typing_frame = None

        self._build_ui()
        self._render_history()
        self.root.protocol("WM_DELETE_WINDOW", self._fechar_aplicativo)

    def _fechar_aplicativo(self):
        self.personagem.fechar()
        if self.janela_sensores is not None:
            try:
                self.janela_sensores.destroy()
            except tk.TclError:
                pass
        self.root.destroy()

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
        return completar_config_avatar(carregar_json(ARQUIVO_AVATAR, get_config()))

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
        self.avatar_visual = AvatarSylpf(
            profile, self.personagem, tamanho=94, compact=True
        )
        profile_info = tk.Frame(profile, bg=COLORS["panel"])
        profile_info.pack(side="left", fill="x", expand=True, padx=(12, 0))
        tk.Label(
            profile_info, text="●  Online", bg=COLORS["panel"],
            fg="#78d4bd", font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")
        tk.Label(
            profile_info, text=self.avatar.get("especie", "Assistente"),
            bg=COLORS["panel"], fg=COLORS["text"],
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w", pady=(6, 2))
        tk.Label(
            profile_info, text="Sylpf • IA local",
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
        self._text_button(bottom, "⚡  Automações", self._abrir_automacoes
                          ).pack(fill="x", pady=(0, 6))
        self._text_button(bottom, "◉  Sensores", self._abrir_sensores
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

    def _abrir_sensores(self):
        if self.janela_sensores is not None:
            try:
                if self.janela_sensores.winfo_exists():
                    self.janela_sensores.lift()
                    return
            except tk.TclError:
                self.janela_sensores = None

        try:
            self.sistema_sensorial = self.personagem.obter_sistema_sensorial()
        except ImportError as erro:
            messagebox.showerror(
                "Sistema sensorial indisponível",
                f"Não foi possível carregar o módulo: {erro}",
                parent=self.root,
            )
            return

        window = tk.Toplevel(self.root)
        self.janela_sensores = window
        window.title("Sistema sensorial")
        window.geometry("660x650")
        window.minsize(600, 580)
        window.configure(bg=COLORS["panel"])
        window.transient(self.root)

        tk.Label(
            window,
            text="Sensores do dispositivo",
            bg=COLORS["panel"],
            fg=COLORS["text"],
            font=("Segoe UI", 15, "bold"),
        ).pack(anchor="w", padx=22, pady=(20, 6))
        tk.Label(
            window,
            text=(
                "A detecção só começa quando você clicar. Áudio e imagens "
                "são capturados apenas por ação manual, ficam locais e não "
                "são enviados ao chat. O áudio é medido, não transcrito; "
                "imagens são exibidas, não reconhecidas pela IA."
            ),
            bg=COLORS["panel"],
            fg=COLORS["muted"],
            font=("Segoe UI", 9),
            justify="left",
            wraplength=610,
        ).pack(anchor="w", padx=22, pady=(0, 14))

        tk.Button(
            window,
            text="Detectar dispositivos",
            command=self._detectar_sensores,
            bg=COLORS["accent_strong"],
            fg=COLORS["bg"],
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            padx=14,
            pady=8,
        ).pack(anchor="w", padx=22, pady=(0, 12))

        self._sensor_opcoes = {"camera": {}, "microfone": {}}
        self.sensor_camera_var = tk.StringVar()
        self.sensor_microfone_var = tk.StringVar()
        self.sensor_status_var = tk.StringVar(
            value="Nenhum dispositivo detectado."
        )

        camera_frame = tk.LabelFrame(
            window,
            text="Câmera",
            bg=COLORS["panel"],
            fg=COLORS["text"],
            padx=12,
            pady=10,
        )
        camera_frame.pack(fill="x", padx=22, pady=6)
        self.sensor_camera_combo = ttk.Combobox(
            camera_frame,
            textvariable=self.sensor_camera_var,
            state="readonly",
        )
        self.sensor_camera_combo.pack(fill="x", pady=(0, 8))
        camera_buttons = tk.Frame(camera_frame, bg=COLORS["panel"])
        camera_buttons.pack(anchor="w")
        tk.Button(
            camera_buttons,
            text="Ativar",
            command=self._ativar_camera_sensor,
            padx=10,
        ).pack(side="left", padx=(0, 6))
        tk.Button(
            camera_buttons,
            text="Capturar imagem",
            command=self._capturar_imagem_sensor,
            padx=10,
        ).pack(side="left", padx=6)
        tk.Button(
            camera_buttons,
            text="Desativar",
            command=self._liberar_camera_sensor,
            padx=10,
        ).pack(side="left", padx=6)
        self.sensor_imagem_label = tk.Label(
            camera_frame,
            text="A imagem capturada aparecerá aqui.",
            bg=COLORS["input"],
            fg=COLORS["muted"],
            height=8,
        )
        self.sensor_imagem_label.pack(fill="x", pady=(10, 0))

        microfone_frame = tk.LabelFrame(
            window,
            text="Microfone",
            bg=COLORS["panel"],
            fg=COLORS["text"],
            padx=12,
            pady=10,
        )
        microfone_frame.pack(fill="x", padx=22, pady=6)
        self.sensor_microfone_combo = ttk.Combobox(
            microfone_frame,
            textvariable=self.sensor_microfone_var,
            state="readonly",
        )
        self.sensor_microfone_combo.pack(fill="x", pady=(0, 8))
        microfone_buttons = tk.Frame(microfone_frame, bg=COLORS["panel"])
        microfone_buttons.pack(anchor="w")
        tk.Button(
            microfone_buttons,
            text="Ativar",
            command=self._ativar_microfone_sensor,
            padx=10,
        ).pack(side="left", padx=(0, 6))
        self.sensor_audio_button = tk.Button(
            microfone_buttons,
            text="Medir áudio (3 s)",
            command=self._capturar_audio_sensor,
            padx=10,
        )
        self.sensor_audio_button.pack(side="left", padx=6)
        tk.Button(
            microfone_buttons,
            text="Desativar",
            command=self._liberar_microfone_sensor,
            padx=10,
        ).pack(side="left", padx=6)

        tk.Label(
            window,
            textvariable=self.sensor_status_var,
            bg=COLORS["panel"],
            fg=COLORS["muted"],
            font=("Segoe UI", 9),
            justify="left",
            wraplength=610,
        ).pack(anchor="w", padx=22, pady=12)
        window.protocol(
            "WM_DELETE_WINDOW",
            lambda: self._fechar_janela_sensores(window),
        )

    def _obter_sistema_sensorial(self) -> "SistemaSensorial":
        if self.sistema_sensorial is None:
            raise RuntimeError("O painel sensorial ainda não foi inicializado.")
        return self.sistema_sensorial

    def _detectar_sensores(self):
        sensor = self._obter_sistema_sensorial()
        try:
            dispositivos = sensor.detectar_dispositivos()
        except RuntimeError as erro:
            messagebox.showerror(
                "Não foi possível detectar",
                str(erro),
                parent=self.root,
            )
            return

        self._sensor_opcoes = {"camera": {}, "microfone": {}}
        for dispositivo in dispositivos:
            tipo = dispositivo.tipo.value
            if tipo not in self._sensor_opcoes:
                continue
            rotulo = f"{dispositivo.id} — {dispositivo.nome}"
            self._sensor_opcoes[tipo][rotulo] = dispositivo.id

        self.sensor_camera_combo["values"] = tuple(
            self._sensor_opcoes["camera"]
        )
        self.sensor_microfone_combo["values"] = tuple(
            self._sensor_opcoes["microfone"]
        )
        self.sensor_camera_var.set(
            next(iter(self._sensor_opcoes["camera"]), "")
        )
        self.sensor_microfone_var.set(
            next(iter(self._sensor_opcoes["microfone"]), "")
        )

        bibliotecas = sensor.get_status()["bibliotecas_disponiveis"]
        self.sensor_status_var.set(
            f"{len(self._sensor_opcoes['camera'])} câmera(s), "
            f"{len(self._sensor_opcoes['microfone'])} microfone(s) detectado(s). "
            f"OpenCV: {'disponível' if bibliotecas['opencv'] else 'ausente'}; "
            f"backend de áudio: "
            f"{'disponível' if bibliotecas['sounddevice'] or bibliotecas['pyaudio'] else 'ausente'}."
        )

    def _ativar_camera_sensor(self):
        sensor = self._obter_sistema_sensorial()
        rotulo = self.sensor_camera_var.get()
        dispositivo_id = self._sensor_opcoes["camera"].get(rotulo)
        if not dispositivo_id:
            messagebox.showinfo(
                "Câmera",
                "Detecte e selecione uma câmera primeiro.",
                parent=self.root,
            )
            return
        if not sensor.inicializar_camera(dispositivo_id):
            messagebox.showerror(
                "Câmera indisponível",
                "Não foi possível ativar a câmera. Verifique a permissão "
                "do sistema e se o OpenCV está instalado.",
                parent=self.root,
            )
            return
        self.sensor_status_var.set("Câmera ativada. Ela só será lida ao capturar uma imagem.")

    def _capturar_imagem_sensor(self):
        sensor = self._obter_sistema_sensorial()
        frame = sensor.capturar_frame()
        if frame is None:
            messagebox.showerror(
                "Captura indisponível",
                "Ative uma câmera e confirme que o OpenCV está instalado.",
                parent=self.root,
            )
            return
        imagem_rgb = frame.para_rgb()
        if imagem_rgb is None:
            messagebox.showerror(
                "Imagem indisponível",
                "Não foi possível converter o quadro capturado.",
                parent=self.root,
            )
            return
        try:
            from PIL import Image, ImageTk
        except ImportError as erro:
            messagebox.showerror(
                "Prévia indisponível",
                f"A biblioteca Pillow não está disponível: {erro}",
                parent=self.root,
            )
            return

        imagem = Image.fromarray(imagem_rgb)
        imagem.thumbnail((560, 190))
        self._sensor_imagem = ImageTk.PhotoImage(imagem)
        self.sensor_imagem_label.configure(
            image=self._sensor_imagem,
            text="",
            height=0,
        )
        self.sensor_status_var.set(
            f"Imagem capturada ({frame.largura}×{frame.altura}); exibida localmente."
        )

    def _liberar_camera_sensor(self):
        self._obter_sistema_sensorial().liberar_camera()
        self.sensor_imagem_label.configure(
            image="",
            text="A imagem capturada aparecerá aqui.",
            height=8,
        )
        self._sensor_imagem = None
        self.sensor_status_var.set("Câmera desativada.")

    def _ativar_microfone_sensor(self):
        sensor = self._obter_sistema_sensorial()
        rotulo = self.sensor_microfone_var.get()
        dispositivo_id = self._sensor_opcoes["microfone"].get(rotulo)
        if not dispositivo_id:
            messagebox.showinfo(
                "Microfone",
                "Detecte e selecione um microfone primeiro.",
                parent=self.root,
            )
            return
        if not sensor.inicializar_microfone(dispositivo_id):
            messagebox.showerror(
                "Microfone indisponível",
                "Não foi possível ativar o microfone. Verifique a permissão "
                "do sistema e instale PyAudio ou SoundDevice.",
                parent=self.root,
            )
            return
        self.sensor_status_var.set(
            "Microfone selecionado. A captura só começa ao clicar em "
            "'Medir áudio (3 s)'."
        )

    def _capturar_audio_sensor(self):
        sensor = self._obter_sistema_sensorial()
        if not sensor.microfone_ativo:
            messagebox.showinfo(
                "Microfone",
                "Ative um microfone antes da captura.",
                parent=self.root,
            )
            return
        if not messagebox.askyesno(
            "Capturar áudio",
            "Capturar 3 segundos de áudio? A amostra será usada apenas para "
            "medir o volume, sem transcrição, salvamento ou envio ao chat.",
            parent=self.root,
        ):
            return

        self.sensor_audio_button.configure(state="disabled")
        threading.Thread(
            target=self._processar_captura_audio_sensor,
            daemon=True,
        ).start()

    def _processar_captura_audio_sensor(self):
        erro = False
        try:
            sensor = self._obter_sistema_sensorial()
            amostra = sensor.capturar_audio(3.0)
            if amostra is None:
                raise RuntimeError(
                    "A captura falhou. Verifique o dispositivo e as permissões."
                )
            analise = sensor.analisar_audio(amostra)
            resultado = (
                f"Captura concluída. Volume médio: {analise.volume:.3f}. "
                f"Possível voz: {'sim' if analise.tem_voz else 'não'} "
                "(estimativa local; sem transcrição)."
            )
        except Exception as excecao:
            erro = True
            resultado = f"Falha ao capturar áudio: {excecao}"
        self.root.after(
            0,
            lambda: self._finalizar_captura_audio_sensor(resultado, erro),
        )

    def _finalizar_captura_audio_sensor(self, resultado, erro):
        if self.janela_sensores is None:
            return
        try:
            if not self.janela_sensores.winfo_exists():
                return
            self.sensor_audio_button.configure(state="normal")
        except tk.TclError:
            return
        self.sensor_status_var.set(resultado)
        if erro:
            messagebox.showerror(
                "Captura de áudio",
                resultado,
                parent=self.janela_sensores,
            )

    def _liberar_microfone_sensor(self):
        self._obter_sistema_sensorial().liberar_microfone()
        self.sensor_status_var.set("Microfone desativado.")

    def _fechar_janela_sensores(self, window):
        sensor = self.sistema_sensorial
        if sensor is not None:
            sensor.liberar_camera()
            sensor.liberar_microfone()
        self._sensor_imagem = None
        self.janela_sensores = None
        window.destroy()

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

    def _abrir_automacoes(self):
        window = tk.Toplevel(self.root)
        window.title("Automações locais")
        window.geometry("620x580")
        window.configure(bg=COLORS["panel"])
        window.transient(self.root)
        window.grab_set()

        tk.Label(
            window,
            text="Tarefas manuais",
            bg=COLORS["panel"], fg=COLORS["text"],
            font=("Segoe UI", 15, "bold"),
        ).pack(anchor="w", padx=24, pady=(20, 6))
        tk.Label(
            window,
            text=(
                "As tarefas ficam na memória até fechar o programa e só rodam "
                "quando você clicar. Esta integração permite apenas notificações "
                "internas; shell, arquivos, rede, trading e agendamento ficam bloqueados."
            ),
            bg=COLORS["panel"], fg=COLORS["muted"],
            font=("Segoe UI", 9), wraplength=560, justify="left",
        ).pack(anchor="w", padx=24, pady=(0, 16))

        tk.Label(
            window, text="Nome da tarefa",
            bg=COLORS["panel"], fg=COLORS["text"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", padx=24)
        nome_entry = tk.Entry(
            window, bg=COLORS["input"], fg=COLORS["text"],
            insertbackground=COLORS["text"], relief="flat",
        )
        nome_entry.pack(fill="x", padx=24, pady=(5, 12), ipady=7)

        tk.Label(
            window, text="Mensagem da notificação",
            bg=COLORS["panel"], fg=COLORS["text"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w", padx=24)
        mensagem_text = tk.Text(
            window, height=3, wrap="word",
            bg=COLORS["input"], fg=COLORS["text"],
            insertbackground=COLORS["text"], relief="flat",
        )
        mensagem_text.pack(fill="x", padx=24, pady=(5, 12))

        tarefas_list = tk.Listbox(
            window, bg=COLORS["input"], fg=COLORS["text"],
            selectbackground=COLORS["accent_strong"],
            relief="flat", height=8,
        )
        tarefas_list.pack(fill="both", expand=True, padx=24, pady=(0, 12))
        task_ids = []

        def atualizar_lista():
            tarefas_list.delete(0, "end")
            task_ids.clear()
            for tarefa in self.automacao.listar_tarefas():
                task_ids.append(tarefa.id)
                tarefas_list.insert(
                    "end", f"{tarefa.nome} — {tarefa.estado.value}"
                )

        def criar_tarefa():
            nome = nome_entry.get().strip()
            mensagem = mensagem_text.get("1.0", "end").strip()
            if not nome or not mensagem:
                messagebox.showwarning(
                    "Campos obrigatórios",
                    "Informe o nome e a mensagem da tarefa.",
                    parent=window,
                )
                return

            acao = Acao(
                tipo=TipoAcao.ENVIAR_NOTIFICACAO,
                parametros={"titulo": nome, "mensagem": mensagem},
            )
            self.automacao.criar_tarefa(
                nome=nome,
                descricao="Notificação local acionada manualmente.",
                tipo=TipoAutomacao.TAREFA_UNICA,
                acoes=[acao],
            )
            nome_entry.delete(0, "end")
            mensagem_text.delete("1.0", "end")
            atualizar_lista()

        def executar_tarefa():
            selecao = tarefas_list.curselection()
            if not selecao:
                messagebox.showinfo(
                    "Selecione uma tarefa",
                    "Escolha uma tarefa da lista para executar.",
                    parent=window,
                )
                return

            resultado = self.automacao.executar_tarefa(task_ids[selecao[0]])
            atualizar_lista()
            if not resultado.get("sucesso"):
                messagebox.showerror(
                    "Falha na automação",
                    resultado.get("erro", "Não foi possível executar a tarefa."),
                    parent=window,
                )
                return

            notificacao = resultado["resultados"][0]
            messagebox.showinfo(
                notificacao["titulo"],
                notificacao["mensagem"],
                parent=window,
            )

        botoes = tk.Frame(window, bg=COLORS["panel"])
        botoes.pack(fill="x", padx=24, pady=(0, 20))
        tk.Button(
            botoes, text="Criar tarefa", command=criar_tarefa,
            bg=COLORS["accent_strong"], fg=COLORS["bg"],
            relief="flat", font=("Segoe UI", 10, "bold"), padx=14, pady=8,
        ).pack(side="left")
        tk.Button(
            botoes, text="Executar selecionada", command=executar_tarefa,
            bg=COLORS["panel_light"], fg=COLORS["text"],
            relief="flat", font=("Segoe UI", 10), padx=14, pady=8,
        ).pack(side="right")

        atualizar_lista()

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
        self.personagem.configurar_arquitetura_organica(
            self.avatar.get("arquitetura_cognitiva", {})
        )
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
        self.avatar_visual.set_estado(EstadoAvatar.PENSANDO)
        self.send_button.configure(text="Pensando…", state="disabled")
        self.input_box.configure(state="disabled")
        self._typing_frame = self.chat.add_typing_indicator()

        threading.Thread(
            target=self._request_response, args=(mensagem,), daemon=True
        ).start()

    def _request_response(self, mensagem):
        try:
            with self._local_model_lock:
                resposta = self.personagem.gerar_resposta(mensagem)
            self.root.after(0, lambda: self._finish_response(resposta))
        except Exception as erro:
            msg = str(erro)
            self.root.after(0, lambda: self._finish_error(msg))

    def _finish_response(self, resposta):
        self._remove_typing()
        self.avatar_visual.falar(resposta, 2)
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
        self.avatar_visual.set_estado(EstadoAvatar.NORMAL)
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
            if mensagem == "!local" or mensagem.startswith("!local "):
                pergunta = mensagem[len("!local"):].strip()
                if not pergunta:
                    self.chat.add_system_message("Uso: !local <pergunta>")
                else:
                    self.chat.add_system_message(
                        "Consultando o modelo de linguagem local..."
                    )
                    threading.Thread(
                        target=self._responder_local,
                        args=(pergunta,),
                        daemon=True,
                    ).start()
            elif (
                mensagem == "!ensinar-local"
                or mensagem.startswith("!ensinar-local ")
            ):
                dados = mensagem[len("!ensinar-local"):].strip()
                if "=>" not in dados:
                    self.chat.add_system_message(
                        "Uso: !ensinar-local <pergunta> => <resposta>"
                    )
                else:
                    pergunta, resposta = (
                        parte.strip() for parte in dados.split("=>", 1)
                    )
                    if not pergunta or not resposta:
                        self.chat.add_system_message(
                            "Informe a pergunta e a resposta para ensinar."
                        )
                    else:
                        self.chat.add_system_message(
                            "Salvando o exemplo na memória local da Sylpf..."
                        )
                        threading.Thread(
                            target=self._ensinar_local,
                            args=(pergunta, resposta),
                            daemon=True,
                        ).start()
            elif mensagem.startswith("!aprender "):
                self.chat.add_system_message(
                    executar_aprender(
                        mensagem[len("!aprender "):].strip(),
                        self.personagem,
                    )
                )
            elif mensagem == "!refletir" or mensagem.startswith("!refletir "):
                texto = mensagem[len("!refletir"):].strip()
                self.chat.add_system_message(
                    executar_reflexao(texto, self.personagem)
                )
            elif mensagem == "!analisar" or mensagem.startswith("!analisar "):
                texto = mensagem[len("!analisar"):].strip()
                if not texto:
                    self.chat.add_system_message("Uso: !analisar <texto>")
                else:
                    analise = self.personagem.analisar_mensagem(texto)
                    sentimento = analise["sentimento"]
                    entidades = analise["entidades"]
                    lista_entidades = (
                        ", ".join(
                            f"{item['texto']} ({item['tipo']})"
                            for item in entidades
                        )
                        if entidades else "nenhuma detectada"
                    )
                    self.chat.add_system_message(
                        "Análise local heurística (não conclusiva):\n"
                        f"Intenção provável: {analise['intencao']['tipo']} "
                        f"({analise['intencao']['confianca']:.0%})\n"
                        f"Sentimento textual: {sentimento['classificacao']} "
                        f"({sentimento['sentimento']:.2f})\n"
                        f"Entidades possíveis: {lista_entidades}"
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

    def _responder_local(self, pergunta):
        try:
            with self._local_model_lock:
                resposta = self.personagem.responder_local(pergunta)
            texto = f"Motor local (experimental): {resposta}"
        except Exception as erro:
            texto = f"Não foi possível responder localmente: {erro}"
        self._agendar_mensagem_sistema(texto)

    def _ensinar_local(self, pergunta, resposta):
        try:
            with self._local_model_lock:
                self.personagem.ensinar_local(pergunta, resposta)
            texto = "Exemplo adicionado à memória local da Sylpf."
        except Exception as erro:
            texto = f"Não foi possível salvar o exemplo local: {erro}"
        self._agendar_mensagem_sistema(texto)

    def _agendar_mensagem_sistema(self, texto):
        try:
            self.root.after(
                0,
                lambda texto=texto: self.chat.add_system_message(texto),
            )
        except tk.TclError:
            pass

    def _mostrar_ajuda(self):
        self.chat.add_system_message(texto_ajuda())


