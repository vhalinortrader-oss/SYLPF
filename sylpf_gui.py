"""Interface desktop cyber-fantasia da Sylpf usando Tkinter."""

from __future__ import annotations

import importlib.util
import json
import math
import os
import sys
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk
from sylpf_paths import diretorio_dados

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = None
    ImageTk = None


# ============================================================
#  ⚙️  CONFIGURAÇÃO DO QWEN 2.5
#  Mantida em UM único lugar para facilitar a troca.
#  Prioridade de resolução (ver carregar_config_qwen):
#    1. Variáveis de ambiente QWEN_API_KEY / QWEN_BASE_URL / QWEN_MODEL
#    2. Arquivo qwen_config.json ({"api_key":"...","base_url":"...","modelo":"..."})
#    3. Constantes abaixo
#
#  Ollama local (padrão):
#    base_url = "http://localhost:11434/v1"
#    modelo   = "qwen2.5:7b"       (chat) ou "qwen2.5-coder:7b" (código)
#    api_key  = ""                  (Ollama ignora)
#
#  DashScope (nuvem Alibaba):
#    base_url = "https://dashscope.aliyuncs.com/compatible-mode/v1"
#    modelo   = "qwen2.5-72b-instruct" (ou 7b/14b/32b-instruct)
#    api_key  = "sk-..."            (sua chave DashScope)
# ============================================================
QWEN_API_KEY = ""
QWEN_BASE_URL = "http://localhost:11434/v1"
MODELO_QWEN = "qwen2.5:7b"


BASE_DIR = Path(__file__).resolve().parent
ENGINE_FILE = BASE_DIR / "sylpf.ai.py"
AVATAR_FILE = BASE_DIR / "avatar" / "sylpf_avatar.jpeg"
AVATAR_3D_ANIMATION = BASE_DIR / "avatar" / "animacoes" / "sylpf_avatar_3d.gif"
QWEN_CONFIG_FILE = BASE_DIR / "qwen_config.json"
AVATAR_PATH_SIZE = (320, 430)
AVATAR_ANIMATION_INTERVAL_MS = 75


def carregar_config_qwen() -> tuple[str, str, str]:
    """Resolve (api_key, base_url, modelo) do Qwen nesta ordem:

    1. Variáveis de ambiente QWEN_API_KEY / QWEN_BASE_URL / QWEN_MODEL
    2. Arquivo local qwen_config.json
    3. Constantes QWEN_API_KEY / QWEN_BASE_URL / MODELO_QWEN
    """
    api_key = os.environ.get("QWEN_API_KEY", "").strip()
    base_url = os.environ.get("QWEN_BASE_URL", "").strip()
    modelo = os.environ.get("QWEN_MODEL", "").strip()

    if QWEN_CONFIG_FILE.exists():
        try:
            dados = json.loads(QWEN_CONFIG_FILE.read_text(encoding="utf-8"))
            if not api_key:
                api_key = str(dados.get("api_key", "")).strip()
            if not base_url:
                base_url = str(dados.get("base_url", "")).strip()
            if not modelo:
                modelo = str(dados.get("modelo", "")).strip()
        except Exception:
            pass

    return (
        api_key or QWEN_API_KEY.strip(),
        base_url or QWEN_BASE_URL.strip(),
        modelo or MODELO_QWEN.strip(),
    )


def _criar_frames_avatar(imagem, quantidade: int = 24):
    if quantidade < 1:
        raise ValueError("A quantidade de quadros deve ser positiva.")
    if Image is None:
        raise RuntimeError("Pillow é necessário para animar o avatar.")

    largura, altura = imagem.size
    cor_fundo = imagem.getpixel((0, 0))
    frames = []

    for indice in range(quantidade):
        fase = 2 * math.pi * indice / quantidade
        escala_horizontal = 0.90 + 0.10 * (0.5 + 0.5 * math.cos(fase))
        largura_frame = max(1, round(largura * escala_horizontal))
        avatar = imagem.resize(
            (largura_frame, altura),
            Image.Resampling.LANCZOS,
        )
        quadro = Image.new(imagem.mode, (largura, altura), cor_fundo)
        deslocamento_y = round(3 * math.sin(2 * fase))
        quadro.paste(
            avatar,
            ((largura - largura_frame) // 2, deslocamento_y),
        )
        frames.append(
            quadro.rotate(
                3.5 * math.sin(fase),
                resample=Image.Resampling.BICUBIC,
                expand=False,
                fillcolor=cor_fundo,
            )
        )

    return frames


def carregar_motor():
    spec = importlib.util.spec_from_file_location("sylpf_ai", ENGINE_FILE)
    if spec is None or spec.loader is None:
        raise RuntimeError("Não foi possível carregar o motor da Sylpf.")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules["sylpf_ai"] = modulo
    spec.loader.exec_module(modulo)
    return modulo.InteligenciaSylpf(
        diretorio=str(diretorio_dados()),
        diretorio_recursos=str(BASE_DIR),
    )


class AplicacaoSylpf:
    def __init__(self, raiz: tk.Tk) -> None:
        # Propaga a configuração Qwen para o motor via variável de ambiente
        api_key, base_url, modelo = carregar_config_qwen()
        if api_key:
            os.environ["QWEN_API_KEY"] = api_key
        os.environ["QWEN_BASE_URL"] = base_url
        os.environ["QWEN_MODEL"] = modelo

        self.raiz = raiz
        self.raiz.title("SYLPF - Presença Inteligente")
        self.raiz.geometry("1100x800")
        self.raiz.minsize(940, 720)
        self.raiz.configure(bg="#070b17")

        self.motor = None
        self.avatar_tk = None
        self.avatar_frames = []
        self.avatar_animation_index = 0
        self.processando = False
        self._configurar_estilos()
        self._montar_interface()

        threading.Thread(target=self._iniciar_motor, daemon=True).start()

    def _configurar_estilos(self) -> None:
        estilo = ttk.Style(self.raiz)
        estilo.theme_use("clam")
        estilo.configure(
            "Cyan.TEntry",
            fieldbackground="#11182b",
            foreground="#eaf7ff",
            insertcolor="#72dcff",
            borderwidth=1,
            relief="solid",
        )
        estilo.configure(
            "Cyan.TButton",
            background="#102a46",
            foreground="#dff7ff",
            borderwidth=1,
            focusthickness=2,
            padding=(16, 9),
        )
        estilo.map(
            "Cyan.TButton",
            background=[("active", "#17658b"), ("pressed", "#0b3c5b")],
        )

    def _montar_interface(self) -> None:
        painel_principal = tk.Frame(self.raiz, bg="#070b17")
        painel_principal.pack(fill="both", expand=True)

        lateral = tk.Frame(
            painel_principal,
            bg="#0d1324",
            width=370,
            highlightbackground="#1d87ad",
            highlightthickness=1,
        )
        lateral.pack(side="left", fill="y")
        lateral.pack_propagate(False)

        tk.Label(
            lateral,
            text="SYLPF",
            bg="#0d1324",
            fg="#86e7ff",
            font=("Segoe UI", 25, "bold"),
        ).pack(pady=(18, 2))
        tk.Label(
            lateral,
            text="COMPANHEIRA DIGITAL",
            bg="#0d1324",
            fg="#7187a7",
            font=("Segoe UI", 8, "bold"),
        ).pack()

        self.avatar_label = tk.Label(
            lateral,
            bg="#0d1324",
            text="Carregando avatar...",
            fg="#86e7ff",
        )
        self.avatar_label.pack(padx=16, pady=(14, 10))
        self._carregar_avatar()

        self.status_label = tk.Label(
            lateral,
            text="● Inicializando...",
            bg="#0d1324",
            fg="#d6aa4b",
            font=("Segoe UI", 10),
        )
        self.status_label.pack(pady=(4, 4))

        self.modelo_label = tk.Label(
            lateral,
            text="Modelo: verificando",
            bg="#0d1324",
            fg="#8fa3bf",
            font=("Segoe UI", 9),
        )
        self.modelo_label.pack()

        self.estado_label = tk.Label(
            lateral,
            text="Estado: neutro",
            bg="#0d1324",
            fg="#b8c8d9",
            font=("Segoe UI", 9),
        )
        self.estado_label.pack(pady=(8, 0))
        self.aprendizado_label = tk.Label(
            lateral,
            text="MLP: verificando",
            bg="#0d1324",
            fg="#8fa3bf",
            font=("Segoe UI", 9),
        )
        self.aprendizado_label.pack(pady=(4, 0))
        self.consciencia_label = tk.Label(
            lateral,
            text="Consciência: verificando",
            bg="#0d1324",
            fg="#8fa3bf",
            font=("Segoe UI", 9),
        )
        self.consciencia_label.pack(pady=(4, 0))
        self.modelos_label = tk.Label(
            lateral,
            text="Modelos: verificando",
            bg="#0d1324",
            fg="#8fa3bf",
            font=("Segoe UI", 9),
        )
        self.modelos_label.pack(pady=(4, 0))
        self.effects_label = tk.Label(
            lateral,
            text="Effects: verificando",
            bg="#0d1324",
            fg="#8fa3bf",
            font=("Segoe UI", 9),
        )
        self.effects_label.pack(pady=(4, 0))

        area_conversa = tk.Frame(
            painel_principal,
            bg="#090e1b",
            highlightbackground="#174d66",
            highlightthickness=1,
        )
        area_conversa.pack(side="right", fill="both", expand=True)

        cabecalho = tk.Frame(area_conversa, bg="#090e1b", height=64)
        cabecalho.pack(fill="x")
        cabecalho.pack_propagate(False)

        tk.Label(
            cabecalho,
            text="Conversa privada",
            bg="#090e1b",
            fg="#e5f6ff",
            font=("Segoe UI", 14, "bold"),
        ).pack(side="left", padx=20, pady=18)

        ttk.Button(
            cabecalho,
            text="Encerrar sessão",
            style="Cyan.TButton",
            command=self.encerrar_sessao,
        ).pack(side="right", padx=16)
        ttk.Button(
            cabecalho,
            text="Configurar Qwen",
            style="Cyan.TButton",
            command=self.abrir_configuracao_qwen,
        ).pack(side="right", padx=(0, 8))

        corpo = tk.Frame(area_conversa, bg="#090e1b")
        corpo.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        self.chat = tk.Text(
            corpo,
            bg="#0c1222",
            fg="#dcefff",
            insertbackground="#86e7ff",
            relief="flat",
            font=("Segoe UI", 11),
            padx=18,
            pady=16,
            wrap="word",
            state="disabled",
            cursor="arrow",
        )
        self.chat.tag_configure(
            "usuario",
            foreground="#76ddff",
            font=("Segoe UI", 11, "bold"),
        )
        self.chat.tag_configure(
            "sylpf",
            foreground="#f1e7ff",
            font=("Segoe UI", 11),
        )
        self.chat.tag_configure(
            "erro",
            foreground="#ff9d9d",
            font=("Segoe UI", 10),
        )
        self.chat.pack(fill="both", expand=True)

        entrada = tk.Frame(area_conversa, bg="#090e1b")
        entrada.pack(fill="x", padx=16, pady=(0, 16))

        self.campo = ttk.Entry(
            entrada,
            style="Cyan.TEntry",
            font=("Segoe UI", 11),
        )
        self.campo.pack(side="left", fill="x", expand=True, ipady=10)
        self.campo.bind("<Return>", lambda _evento: self.enviar())

        self.botao_enviar = ttk.Button(
            entrada,
            text="Enviar",
            style="Cyan.TButton",
            command=self.enviar,
        )
        self.botao_enviar.pack(side="right", padx=(10, 0), ipady=2)

        self._adicionar_mensagem(
            "sylpf",
            "Olá. Estou pronta para conversar com você.",
        )

    def _carregar_avatar(self) -> None:
        if not AVATAR_3D_ANIMATION.exists() and not AVATAR_FILE.exists():
            return
        try:
            if Image is not None and ImageTk is not None:
                largura, altura = AVATAR_PATH_SIZE
                if AVATAR_3D_ANIMATION.exists():
                    with Image.open(AVATAR_3D_ANIMATION) as animacao:
                        for indice in range(animacao.n_frames):
                            animacao.seek(indice)
                            quadro = animacao.convert("RGBA")
                            quadro.thumbnail(
                                (largura, altura),
                                Image.Resampling.LANCZOS,
                            )
                            self.avatar_frames.append(
                                ImageTk.PhotoImage(quadro.copy())
                            )
                else:
                    imagem = Image.open(AVATAR_FILE).convert("RGB")
                    imagem.thumbnail((largura, altura), Image.Resampling.LANCZOS)
                    self.avatar_frames = [
                        ImageTk.PhotoImage(frame)
                        for frame in _criar_frames_avatar(imagem)
                    ]
                if not self.avatar_frames:
                    raise RuntimeError("A animação 3D não contém quadros.")
                self.avatar_tk = self.avatar_frames[0]
                self.avatar_label.configure(image=self.avatar_tk, text="")
                self._animar_avatar()
            else:
                self.avatar_tk = tk.PhotoImage(file=str(AVATAR_FILE))
                self.avatar_label.configure(image=self.avatar_tk, text="")
        except Exception as erro:
            self.avatar_label.configure(
                text=f"Avatar indisponível\n{erro}",
                fg="#ff9d9d",
            )

    def _animar_avatar(self) -> None:
        if not self.avatar_frames:
            return
        self.avatar_animation_index = (
            self.avatar_animation_index + 1
        ) % len(self.avatar_frames)
        self.avatar_tk = self.avatar_frames[self.avatar_animation_index]
        self.avatar_label.configure(image=self.avatar_tk)
        self.raiz.after(AVATAR_ANIMATION_INTERVAL_MS, self._animar_avatar)

    def _adicionar_mensagem(self, remetente: str, texto: str) -> None:
        self.chat.configure(state="normal")
        if remetente == "usuario":
            self.chat.insert("end", "\nVocê\n", "usuario")
        elif remetente == "sylpf":
            self.chat.insert("end", "\nSylpf\n", "sylpf")
        else:
            self.chat.insert("end", "\nSistema\n", "erro")
        self.chat.insert("end", texto + "\n")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def _iniciar_motor(self) -> None:
        try:
            self.motor = carregar_motor()
            modelo = self.motor.modelo_local
            self.raiz.after(0, lambda: self._definir_status(True, modelo))
            self.raiz.after(0, self._atualizar_estado)
        except Exception as erro:
            self.raiz.after(0, lambda: self._definir_status(False, str(erro)))

    def _definir_status(self, pronto: bool, detalhe: str) -> None:
        if pronto:
            self.status_label.configure(
                text="● Motor Sylpf carregado",
                fg="#55dfae",
            )
            self.modelo_label.configure(text=f"Modelo: {detalhe}")
            self.botao_enviar.configure(state="normal")
            if self.motor.aprendizado_profundo is not None:
                status = self.motor.aprendizado_profundo.get_status()
                frameworks = status["frameworks_disponiveis"]
                framework = "PyTorch" if frameworks["pytorch"] else "indisponível"
                self.aprendizado_label.configure(
                    text=f"MLP: {framework} • {status['device']}"
                )
            if self.motor.consciencia is not None:
                status = self.motor.consciencia.get_status()
                self.consciencia_label.configure(
                    text=f"Consciência: {status['estado']} "
                    f"• {status['metricas']['nivel_consciencia']:.0%}"
                )
            if self.motor.integracao_modelos is not None:
                status = self.motor.integracao_modelos.get_status()
                self.modelos_label.configure(
                    text=f"Modelos: {status['modelos_encontrados']} "
                    f"• erros: {status['erros']}"
                )
            if self.motor.integracao_effects is not None:
                status = self.motor.integracao_effects.get_status()
                self.effects_label.configure(
                    text=f"Effects: {status['efeitos_encontrados']} "
                    f"• shaders: {status['shaders_encontrados']}"
                )
        else:
            self.status_label.configure(
                text="● Erro ao iniciar",
                fg="#ff7777",
            )
            self.modelo_label.configure(text=str(detalhe))
            self.botao_enviar.configure(state="disabled")

    def _atualizar_estado(self) -> None:
        if self.motor is None:
            return
        estado = self.motor.sentir()
        valencia = estado["valencia"]
        afeicao = estado["afeicao"]
        if valencia > 0.25:
            humor = "alegre"
        elif valencia < -0.25:
            humor = "preocupada"
        elif afeicao > 0.65:
            humor = "carinhosa"
        else:
            humor = "serena"
        self.estado_label.configure(text=f"Estado: {humor}")
        if self.motor.consciencia is not None:
            status = self.motor.consciencia.get_status()
            self.consciencia_label.configure(
                text=f"Consciência: {status['estado']} "
                f"• {status['metricas']['nivel_consciencia']:.0%}"
            )
        if self.motor.integracao_modelos is not None:
            status = self.motor.integracao_modelos.get_status()
            self.modelos_label.configure(
                text=f"Modelos: {status['modelos_encontrados']} "
                f"• erros: {status['erros']}"
            )

    def enviar(self) -> None:
        if self.processando:
            return
        mensagem = self.campo.get().strip()
        if not mensagem:
            return
        if self.motor is None:
            messagebox.showwarning(
                "Sylpf",
                "A Sylpf ainda está inicializando.",
            )
            return

        comandos = mensagem.lower()
        if comandos in {"sair", "exit", "quit"}:
            self.encerrar_sessao()
            return

        self.campo.delete(0, "end")
        self._adicionar_mensagem("usuario", mensagem)
        self.processando = True
        self.botao_enviar.configure(state="disabled")
        self.status_label.configure(
            text="● Sylpf pensando...",
            fg="#7edcff",
        )
        threading.Thread(
            target=self._processar_mensagem,
            args=(mensagem,),
            daemon=True,
        ).start()

    def _processar_mensagem(self, mensagem: str) -> None:
        try:
            if mensagem.lower().startswith("/ensinar "):
                instrucao = mensagem[len("/ensinar "):]
                pergunta, separador, resposta_ensinada = instrucao.partition("=>")
                if not separador:
                    raise ValueError(
                        "Formato: /ensinar pergunta => resposta que devo usar"
                    )
                self.motor.ensinar(pergunta.strip(), resposta_ensinada.strip())
                resposta = "Aprendi esse exemplo e o salvei na memória deste computador."
            elif mensagem.lower().startswith("/pesquisar "):
                consulta = mensagem[len("/pesquisar "):].strip()
                from sylpf_pesquisa_web import pesquisar

                resultados = pesquisar(consulta)
                if resultados:
                    texto_local = "\n\n".join(
                        f"{item['titulo']}\n{item.get('resumo', '')}\nFonte: {item['url']}"
                        for item in resultados
                    )
                    self.motor.aprender_conteudo_local(
                        texto_local, "pesquisa web", consulta
                    )
                    resposta = "Pesquisei e guardei os resultados localmente:\n" + "\n".join(
                        f"• {item['titulo']} — {item['url']}" for item in resultados
                    )
                else:
                    resposta = "Não encontrei resultados para essa pesquisa."
            else:
                resposta = self.motor.interagir(mensagem)
            self.raiz.after(
                0,
                lambda: self._concluir_mensagem(resposta),
            )
        except Exception as erro:
            texto = str(erro)
            self.raiz.after(
                0,
                lambda: self._concluir_mensagem(
                    f"Não consegui concluir a resposta: {texto}",
                    erro=True,
                ),
            )

    def _concluir_mensagem(self, resposta: str, erro: bool = False) -> None:
        self._adicionar_mensagem("erro" if erro else "sylpf", resposta)
        self.processando = False
        self.botao_enviar.configure(state="normal")
        self.status_label.configure(
            text="● Erro na resposta" if erro else "● Sylpf conectada",
            fg="#ff7777" if erro else "#55dfae",
        )
        self._atualizar_estado()
        self.campo.focus_set()

    def abrir_configuracao_qwen(self) -> None:
        """Mostra a configuração atual do Qwen e abre o link relevante."""
        api_key, base_url, modelo = carregar_config_qwen()
        local = "localhost" in base_url or "127.0.0.1" in base_url

        if local:
            webbrowser.open("https://ollama.com/library/qwen2.5")
            resumo = (
                f"Configuração atual: Ollama local ({base_url}), "
                f"modelo '{modelo}'. "
                f"Para trocar, edite '{QWEN_CONFIG_FILE.name}' ao lado da "
                "interface ou defina as variáveis QWEN_* no ambiente."
            )
        else:
            webbrowser.open("https://help.aliyun.com/zh/model-studio/get-api-key")
            resumo = (
                f"Configuração atual: DashScope ({base_url}), "
                f"modelo '{modelo}'. "
                f"Arquivo de configuração: '{QWEN_CONFIG_FILE}'."
            )

        # Propaga para esta sessão
        if api_key:
            os.environ["QWEN_API_KEY"] = api_key
        os.environ["QWEN_BASE_URL"] = base_url
        os.environ["QWEN_MODEL"] = modelo

        self._adicionar_mensagem("sylpf", resumo)

    def encerrar_sessao(self) -> None:
        if self.motor is not None:
            try:
                self.motor.encerrar_conversa()
            except Exception:
                pass
        self._adicionar_mensagem(
            "sylpf",
            "A sessão foi encerrada. Os dados preservados continuam disponíveis.",
        )
        self.campo.delete(0, "end")


def main() -> None:
    raiz = tk.Tk()
    AplicacaoSylpf(raiz)
    raiz.protocol("WM_DELETE_WINDOW", lambda: raiz.destroy())
    raiz.mainloop()


if __name__ == "__main__":
    main()
