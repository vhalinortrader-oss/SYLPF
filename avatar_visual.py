"""
Avatar Visual para Sylpf-IA
Sistema completo de representação visual da IA com animações, emoções e interface gráfica
"""

import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText
import math
import time
import random
import queue
import threading
from datetime import datetime
from enum import Enum

# ============================================
# CONSTANTES E CONFIGURAÇÕES
# ============================================

class ExpressaoFacial(Enum):
    """Expressões faciais da IA"""
    NEUTRA = "neutra"
    FELIZ = "feliz"
    TRISTE = "triste"
    CONFUSA = "confusa"
    EMPOLGADA = "empolgada"
    CANSADA = "cansada"
    PREOCUPADA = "preocupada"
    MALICIOSA = "maliciosa"
    SURPRESA = "surpresa"
    AMANDO = "amando"

class EstadoAvatar(Enum):
    """Estados visuais do avatar"""
    NORMAL = "normal"
    PENSANDO = "pensando"
    FALANDO = "falando"
    TRADING = "trading"
    DESCANSO = "descanso"
    DORMINDO = "dormindo"
    ACORDANDO = "acordando"

# ============================================
# AVATAR ANIMADO
# ============================================

class AvatarSylpf:
    """
    Avatar animado da IA Sylpf com expressões faciais
    e animações em tempo real
    """
    
    def __init__(self, master, ia_instance=None, tamanho=200, compact=False):
        """
        Inicializa o avatar visual
        
        Args:
            master: Janela pai Tkinter
            ia_instance: IA opcional que expõe seu estado afetivo por sentir()
        """
        self.master = master
        self.ia = ia_instance
        self.compact = compact
        self.estado_atual = EstadoAvatar.NORMAL
        self.expressao_atual = ExpressaoFacial.NEUTRA
        self._fala_id = 0
        
        # Configurações visuais
        self.tamanho = tamanho
        self.altura_canvas = int(2 * (self.tamanho / 2.5) + 28) if compact else tamanho
        self.cor_pele = "#FFD1B3"
        self.cor_olhos = "#2C3E50"
        self.cor_iris = "#2E8B57"
        self.cor_boca = "#E74C3C"
        self.cor_bochechas = "#FF9999"
        
        # Animações
        self.animando = False
        self.frame_atual = 0
        self.piscar_olhos = True
        self.ultimo_piscar = time.time()
        
        # Canvas para desenho
        self.canvas = tk.Canvas(
            master, width=self.tamanho, height=self.altura_canvas,
            bg='#2C3E50', highlightthickness=0,
        )
        self.canvas.pack(
            side="left" if compact else "top",
            pady=2 if compact else 10,
        )

        if compact:
            self.label_fala = None
            self.status_msg = None
            self.animar_avatar()
            self.piscar_rotina()
            self.master.after(1000, self.atualizar_status)
            return
        
        # Texto de fala
        self.texto_frame = tk.Frame(master, bg='#34495E', padx=10, pady=5)
        self.texto_frame.pack(fill='x', padx=20, pady=5)
        
        self.label_fala = tk.Label(self.texto_frame, text="", 
                                   font=("Arial", 11), 
                                   bg='#34495E', 
                                   fg='white',
                                   wraplength=300)
        self.label_fala.pack()
        
        # Barras de status da IA
        self.status_frame = tk.Frame(master, bg='#2C3E50')
        self.status_frame.pack(fill='x', padx=20, pady=5)
        
        # Barra de valência
        tk.Label(self.status_frame, text="😊 Valência:", 
                bg='#2C3E50', fg='white', font=("Arial", 10)).grid(row=0, column=0, sticky='w')
        self.valencia_bar = ttk.Progressbar(self.status_frame, length=150, mode='determinate')
        self.valencia_bar.grid(row=0, column=1, padx=5)
        self.valencia_label = tk.Label(self.status_frame, text="+0.0", 
                                       bg='#2C3E50', fg='white', font=("Arial", 10))
        self.valencia_label.grid(row=0, column=2)
        
        # Barra de ativação
        tk.Label(self.status_frame, text="⚡ Ativação:", 
                bg='#2C3E50', fg='white', font=("Arial", 10)).grid(row=1, column=0, sticky='w')
        self.excitacao_bar = ttk.Progressbar(self.status_frame, length=150, mode='determinate')
        self.excitacao_bar.grid(row=1, column=1, padx=5)
        self.excitacao_label = tk.Label(self.status_frame, text="30%", 
                                        bg='#2C3E50', fg='white', font=("Arial", 10))
        self.excitacao_label.grid(row=1, column=2)
        
        # Barra de afeição
        tk.Label(self.status_frame, text="💛 Afeição:", 
                bg='#2C3E50', fg='white', font=("Arial", 10)).grid(row=2, column=0, sticky='w')
        self.afeicao_bar = ttk.Progressbar(self.status_frame, length=150, mode='determinate')
        self.afeicao_bar.grid(row=2, column=1, padx=5)
        self.afeicao_label = tk.Label(self.status_frame, text="50%", 
                                      bg='#2C3E50', fg='white', font=("Arial", 10))
        self.afeicao_label.grid(row=2, column=2)
        
        # Status emocional
        self.emocao_label = tk.Label(master, text="😐 Neutro", 
                                     font=("Arial", 12, "bold"),
                                     bg='#2C3E50', fg='white')
        self.emocao_label.pack(pady=5)
        
        # Mensagem de status
        self.status_msg = tk.Label(master, text="Pronto para operar", 
                                   font=("Arial", 9, "italic"),
                                   bg='#2C3E50', fg='#95A5A6')
        self.status_msg.pack()
        
        # Inicia animação
        self.atualizar_status()
        self.animar_avatar()
        
        # Timer para piscar olhos
        self.piscar_rotina()
    
    def desenhar_avatar(self):
        """Desenha o avatar com expressão atual"""
        self.canvas.delete("all")
        
        # Centro do avatar
        raio_face = self.tamanho // 2.5
        cx = self.tamanho // 2
        cy = raio_face + 28 if self.compact else self.tamanho // 2
        
        # Sombra
        self.canvas.create_oval(cx - raio_face + 5, cy - raio_face + 5,
                                cx + raio_face + 5, cy + raio_face + 5,
                                fill='#1A252F', outline='')
        
        # Rosto
        self.canvas.create_oval(cx - raio_face, cy - raio_face,
                                cx + raio_face, cy + raio_face,
                                fill=self.cor_pele, outline='#D4A574', width=2)
        
        # Bochechas (se aplicável)
        if self.expressao_atual in [ExpressaoFacial.FELIZ, ExpressaoFacial.EMPOLGADA]:
            self.canvas.create_oval(cx - raio_face//1.5, cy + raio_face//4,
                                    cx - raio_face//2.5, cy + raio_face//2,
                                    fill=self.cor_bochechas, outline='', stipple='gray50')
            self.canvas.create_oval(cx + raio_face//2.5, cy + raio_face//4,
                                    cx + raio_face//1.5, cy + raio_face//2,
                                    fill=self.cor_bochechas, outline='', stipple='gray50')
        
        # Olhos
        self.desenhar_olhos(cx, cy, raio_face)
        
        # Sobrancelhas
        self.desenhar_sobrancelhas(cx, cy, raio_face)
        
        # Boca
        self.desenhar_boca(cx, cy, raio_face)
        
        # Nariz
        self.canvas.create_oval(cx - 5, cy - 5, cx + 5, cy + 5,
                                fill='#E8B88A', outline='#D4A574')
        
        # Cabelo/Antena (personalidade)
        self.desenhar_acessorios(cx, cy, raio_face)
        
        # Animação de pensamento
        if self.estado_atual == EstadoAvatar.PENSANDO:
            self.desenhar_pensamentos(cx, cy)
        
        # Animação de fala
        if self.estado_atual == EstadoAvatar.FALANDO:
            self.desenhar_fala(cx, cy)
    
    def desenhar_olhos(self, cx, cy, raio_face):
        """Desenha os olhos com expressão"""
        distancia_olhos = raio_face // 2
        raio_olho = raio_face // 4
        
        # Posição dos olhos
        olho_esq_x = cx - distancia_olhos
        olho_dir_x = cx + distancia_olhos
        olho_y = cy - raio_face // 3
        
        # Olhos abertos ou fechados
        if self.piscar_olhos and self.estado_atual != EstadoAvatar.DORMINDO:
            # Olhos abertos
            self.canvas.create_oval(olho_esq_x - raio_olho, olho_y - raio_olho//2,
                                    olho_esq_x + raio_olho, olho_y + raio_olho//2,
                                    fill='white', outline=self.cor_olhos, width=2)
            self.canvas.create_oval(olho_dir_x - raio_olho, olho_y - raio_olho//2,
                                    olho_dir_x + raio_olho, olho_y + raio_olho//2,
                                    fill='white', outline=self.cor_olhos, width=2)
            
            # Íris
            self.canvas.create_oval(olho_esq_x - raio_olho//2, olho_y - raio_olho//3,
                                    olho_esq_x + raio_olho//2, olho_y + raio_olho//3,
                                    fill=self.cor_iris, outline='')
            self.canvas.create_oval(olho_dir_x - raio_olho//2, olho_y - raio_olho//3,
                                    olho_dir_x + raio_olho//2, olho_y + raio_olho//3,
                                    fill=self.cor_iris, outline='')
            
            # Brilho nos olhos
            self.canvas.create_oval(olho_esq_x - raio_olho//3, olho_y - raio_olho//4,
                                    olho_esq_x, olho_y,
                                    fill='white', outline='')
            self.canvas.create_oval(olho_dir_x - raio_olho//3, olho_y - raio_olho//4,
                                    olho_dir_x, olho_y,
                                    fill='white', outline='')
        else:
            # Olhos fechados
            self.canvas.create_line(olho_esq_x - raio_olho, olho_y,
                                   olho_esq_x + raio_olho, olho_y,
                                   fill=self.cor_olhos, width=3)
            self.canvas.create_line(olho_dir_x - raio_olho, olho_y,
                                   olho_dir_x + raio_olho, olho_y,
                                   fill=self.cor_olhos, width=3)
    
    def desenhar_sobrancelhas(self, cx, cy, raio_face):
        """Desenha sobrancelhas de acordo com a expressão"""
        distancia_olhos = raio_face // 2
        sobrancelha_y = cy - raio_face // 2.2
        
        # Posição
        esq_x = cx - distancia_olhos - raio_face//6
        dir_x = cx + distancia_olhos + raio_face//6
        
        # Ângulo baseado na expressão
        if self.expressao_atual == ExpressaoFacial.FELIZ:
            # Sobrancelhas arqueadas
            self.canvas.create_line(esq_x - 10, sobrancelha_y + 5,
                                   esq_x + 15, sobrancelha_y - 5,
                                   fill=self.cor_olhos, width=3)
            self.canvas.create_line(dir_x - 15, sobrancelha_y - 5,
                                   dir_x + 10, sobrancelha_y + 5,
                                   fill=self.cor_olhos, width=3)
        elif self.expressao_atual == ExpressaoFacial.TRISTE:
            # Sobrancelhas inclinadas para baixo
            self.canvas.create_line(esq_x - 10, sobrancelha_y - 5,
                                   esq_x + 15, sobrancelha_y + 5,
                                   fill=self.cor_olhos, width=3)
            self.canvas.create_line(dir_x - 15, sobrancelha_y + 5,
                                   dir_x + 10, sobrancelha_y - 5,
                                   fill=self.cor_olhos, width=3)
        elif self.expressao_atual == ExpressaoFacial.CONFUSA:
            # Sobrancelhas irregulares
            self.canvas.create_line(esq_x - 10, sobrancelha_y,
                                   esq_x + 15, sobrancelha_y - 10,
                                   fill=self.cor_olhos, width=3)
            self.canvas.create_line(dir_x - 15, sobrancelha_y,
                                   dir_x + 10, sobrancelha_y + 10,
                                   fill=self.cor_olhos, width=3)
        elif self.expressao_atual == ExpressaoFacial.PREOCUPADA:
            # Sobrancelhas juntas
            self.canvas.create_line(esq_x - 10, sobrancelha_y - 10,
                                   esq_x + 15, sobrancelha_y - 5,
                                   fill=self.cor_olhos, width=3)
            self.canvas.create_line(dir_x - 15, sobrancelha_y - 5,
                                   dir_x + 10, sobrancelha_y - 10,
                                   fill=self.cor_olhos, width=3)
        else:
            # Neutro
            self.canvas.create_line(esq_x - 10, sobrancelha_y,
                                   esq_x + 15, sobrancelha_y,
                                   fill=self.cor_olhos, width=3)
            self.canvas.create_line(dir_x - 15, sobrancelha_y,
                                   dir_x + 10, sobrancelha_y,
                                   fill=self.cor_olhos, width=3)
    
    def desenhar_boca(self, cx, cy, raio_face):
        """Desenha a boca de acordo com a expressão"""
        boca_y = cy + raio_face // 3
        
        if self.expressao_atual == ExpressaoFacial.FELIZ:
            # Sorriso
            self.canvas.create_arc(cx - 30, boca_y - 15, cx + 30, boca_y + 25,
                                  start=0, extent=-180, fill=self.cor_boca, outline='')
        elif self.expressao_atual == ExpressaoFacial.TRISTE:
            # Triste
            self.canvas.create_arc(cx - 30, boca_y - 15, cx + 30, boca_y + 25,
                                  start=0, extent=180, fill=self.cor_boca, outline='')
        elif self.expressao_atual == ExpressaoFacial.SURPRESA:
            # Surpresa (boca O)
            self.canvas.create_oval(cx - 15, boca_y - 10, cx + 15, boca_y + 20,
                                   fill=self.cor_boca, outline='')
        elif self.expressao_atual == ExpressaoFacial.MALICIOSA:
            # Sorriso malicioso
            self.canvas.create_line(cx - 25, boca_y, cx + 25, boca_y + 10,
                                   fill=self.cor_boca, width=3)
            self.canvas.create_line(cx - 25, boca_y, cx - 15, boca_y - 5,
                                   fill=self.cor_boca, width=2)
        elif self.expressao_atual == ExpressaoFacial.AMANDO:
            # Coração na boca
            self.canvas.create_text(cx, boca_y + 5, text="❤️", font=("Arial", 20))
        elif self.expressao_atual == ExpressaoFacial.CANSADA:
            # Linha reta
            self.canvas.create_line(cx - 25, boca_y, cx + 25, boca_y,
                                   fill=self.cor_boca, width=2)
        else:
            # Neutro (linha reta)
            self.canvas.create_line(cx - 25, boca_y, cx + 25, boca_y,
                                   fill=self.cor_boca, width=2)
    
    def desenhar_acessorios(self, cx, cy, raio_face):
        """Desenha acessórios como antena/cabelo"""
        # Antena (símbolo de IA)
        self.canvas.create_line(cx, cy - raio_face, cx, cy - raio_face - 20,
                               fill=self.cor_olhos, width=3)
        self.canvas.create_oval(cx - 8, cy - raio_face - 28,
                               cx + 8, cy - raio_face - 12,
                               fill='#FFD700', outline='#FFA500', width=2)
        
        # Brilho na antena
        self.canvas.create_oval(cx - 3, cy - raio_face - 25,
                               cx + 3, cy - raio_face - 19,
                               fill='white', outline='')
    
    def desenhar_pensamentos(self, cx, cy):
        """Desenha balão de pensamento"""
        pensamentos = ["💭", "🤔", "📊", "💰", "📈", "🎯"]
        for i, pensamento in enumerate(pensamentos[:3]):
            self.canvas.create_text(cx - 40 + (i * 30), cy - 60,
                                   text=pensamento, font=("Arial", 16))
    
    def desenhar_fala(self, cx, cy):
        """Desenha balão de fala animado"""
        self.frame_atual = (self.frame_atual + 1) % 20
        tamanho = 10 + abs(self.frame_atual - 10) // 2
        
        for i in range(3):
            x = cx - 15 + (i * 15)
            y = cy - 40 - (tamanho // 2)
            self.canvas.create_oval(x - tamanho//2, y - tamanho//2,
                                   x + tamanho//2, y + tamanho//2,
                                   fill='white', outline='#3498DB')
    
    def piscar_rotina(self):
        """Rotina para piscar os olhos automaticamente"""
        if time.time() - self.ultimo_piscar > random.uniform(2, 4):
            self.piscar_olhos = False
            self.desenhar_avatar()
            self.master.after(100, self.fechar_olhos)
            self.ultimo_piscar = time.time()
        
        self.master.after(100, self.piscar_rotina)
    
    def fechar_olhos(self):
        """Fecha os olhos (piscada)"""
        self.piscar_olhos = True
        self.desenhar_avatar()
    
    def animar_avatar(self):
        """Loop principal de animação"""
        self.desenhar_avatar()
        self.master.after(50, self.animar_avatar)
    
    def atualizar_status(self):
        """Atualiza expressão e indicadores com o estado afetivo disponível."""
        estado = self._obter_estado_afetivo()
        valencia = estado["valencia"]
        excitacao = estado["excitacao"]
        afeicao = estado["afeicao"]

        if not self.compact:
            self.valencia_bar["value"] = (valencia + 1) * 50
            self.valencia_label.config(text=f"{valencia:+.1f}")
            self.excitacao_bar["value"] = excitacao * 100
            self.excitacao_label.config(text=f"{excitacao * 100:.0f}%")
            self.afeicao_bar["value"] = afeicao * 100
            self.afeicao_label.config(text=f"{afeicao * 100:.0f}%")

        if valencia <= -0.4 and excitacao >= 0.65:
            expressao = ExpressaoFacial.PREOCUPADA
        elif valencia <= -0.3:
            expressao = ExpressaoFacial.TRISTE
        elif valencia >= 0.4 and excitacao >= 0.65:
            expressao = ExpressaoFacial.EMPOLGADA
        elif valencia >= 0.25:
            expressao = ExpressaoFacial.FELIZ
        else:
            expressao = ExpressaoFacial.NEUTRA

        self.set_expressao(expressao)
        if not self.compact:
            nomes = {
                ExpressaoFacial.NEUTRA: "😐 Neutro",
                ExpressaoFacial.FELIZ: "😊 Feliz",
                ExpressaoFacial.TRISTE: "😔 Triste",
                ExpressaoFacial.PREOCUPADA: "😟 Preocupado",
                ExpressaoFacial.EMPOLGADA: "✨ Empolgado",
            }
            self.emocao_label.config(text=nomes[expressao])

        self.master.after(1000, self.atualizar_status)

    def _obter_estado_afetivo(self):
        """Lê o contrato de ``sentir()`` da IA sem exigir um modelo específico."""
        estado = None
        if self.ia is not None:
            sentir = getattr(self.ia, "sentir", None)
            if callable(sentir):
                estado = sentir()
            elif isinstance(self.ia, dict):
                estado = self.ia

        if not isinstance(estado, dict):
            estado = {}

        return {
            "valencia": self._limitar_valor(estado.get("valencia"), 0.0, -1.0, 1.0),
            "excitacao": self._limitar_valor(estado.get("excitacao"), 0.3, 0.0, 1.0),
            "afeicao": self._limitar_valor(estado.get("afeicao"), 0.5, 0.0, 1.0),
        }

    @staticmethod
    def _limitar_valor(valor, padrao, minimo, maximo):
        try:
            valor = float(valor)
        except (TypeError, ValueError):
            return padrao
        if not math.isfinite(valor):
            return padrao
        return min(max(valor, minimo), maximo)
    
    def set_expressao(self, expressao: ExpressaoFacial):
        """Define expressão facial"""
        self.expressao_atual = expressao
        self.desenhar_avatar()
    
    def set_estado(self, estado: EstadoAvatar):
        """Define estado do avatar"""
        self.estado_atual = estado
        self.desenhar_avatar()
    
    def falar(self, mensagem: str, duracao: float = 3):
        """Avatar fala uma mensagem"""
        self._fala_id += 1
        fala_id = self._fala_id
        self.set_estado(EstadoAvatar.FALANDO)
        if self.label_fala is not None:
            self.label_fala.config(text=mensagem)
        if self.status_msg is not None:
            self.status_msg.config(
                text=mensagem[:50] + "..." if len(mensagem) > 50 else mensagem
            )
        
        def finalizar_fala():
            if fala_id != self._fala_id:
                return
            if self.estado_atual == EstadoAvatar.FALANDO:
                self.set_estado(EstadoAvatar.NORMAL)
            if self.label_fala is not None:
                self.label_fala.config(text="")

        self.master.after(int(duracao * 1000), finalizar_fala)
    
    def pensar(self, mensagem: str = ""):
        """Avatar entra em modo pensamento"""
        self.set_estado(EstadoAvatar.PENSANDO)
        if mensagem and self.label_fala is not None:
            self.label_fala.config(text=f"🤔 {mensagem}")
        self.master.after(2000, lambda: self.set_estado(EstadoAvatar.NORMAL))
    
    def comemorar(self):
        """Avatar comemora um progresso."""
        self.set_expressao(ExpressaoFacial.FELIZ)
        self.falar("🎉 Que bom! Aprendemos algo novo.", 2)
        self.master.after(2000, lambda: self.set_expressao(ExpressaoFacial.NEUTRA))
    
    def lamentar(self):
        """Avatar reage a uma dificuldade."""
        self.set_expressao(ExpressaoFacial.TRISTE)
        self.falar("😔 Não consegui responder. Vou tentar novamente.", 2)
        self.master.after(2000, lambda: self.set_expressao(ExpressaoFacial.NEUTRA))

# ============================================
# INTERFACE COMPLETA
# ============================================

class _InterfaceVhalinorLegada:
    """Interface gráfica completa para o bot"""
    
    def __init__(self, ia_instance=None):
        """
        Inicializa a interface
        
        Args:
            ia_instance: Instância da classe Vhalinor
        """
        self.ia = ia_instance
        self.avatar = None
        self.running = True
        
        # Cria janela principal
        self.root = tk.Tk()
        self.root.title("Sylpf- Avatar Inteligente")
        self.root.geometry("500x700")
        self.root.configure(bg='#2C3E50')
        
        # Ícone (opcional - se tiver imagem)
        try:
            self.root.iconbitmap('vhalinor.ico')
        except:
            pass
        
        # Centraliza janela
        self.centralizar_janela()
        
        # Cria interface
        self.criar_interface()
        
        # Inicia thread de atualização
        self.atualizar_dados()
        
        # Configura fechamento
        self.root.protocol("WM_DELETE_WINDOW", self.fechar)
    
    def centralizar_janela(self):
        """Centraliza a janela na tela"""
        self.root.update_idletasks()
        width = self.root.winfo_width()
        height = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() // 2) - (width // 2)
        y = (self.root.winfo_screenheight() // 2) - (height // 2)
        self.root.geometry(f'{width}x{height}+{x}+{y}')
    
    def criar_interface(self):
        """Cria todos os elementos da interface"""
        
        # Frame principal
        main_frame = tk.Frame(self.root, bg='#2C3E50')
        main_frame.pack(fill='both', expand=True, padx=20, pady=20)
        
        # Avatar
        self.avatar = AvatarSylpf(main_frame, self.ia)
        
        # Frame de controles
        controls_frame = tk.Frame(main_frame, bg='#34495E', padx=10, pady=10)
        controls_frame.pack(fill='x', pady=10)
        
        # Botões de controle
        tk.Button(controls_frame, text="💬 Falar", command=self.falar_manual,
                 bg='#3498DB', fg='white', font=("Arial", 10, "bold")).pack(side='left', padx=5)
        
        tk.Button(controls_frame, text="🤔 Pensar", command=self.pensar_manual,
                 bg='#E67E22', fg='white', font=("Arial", 10, "bold")).pack(side='left', padx=5)
        
        tk.Button(controls_frame, text="😊 Mudar Humor", command=self.mudar_humor,
                 bg='#9B59B6', fg='white', font=("Arial", 10, "bold")).pack(side='left', padx=5)
        
        tk.Button(controls_frame, text="🎨 Expressão", command=self.mudar_expressao,
                 bg='#1ABC9C', fg='white', font=("Arial", 10, "bold")).pack(side='left', padx=5)
        
        # Frame de simulação de trading
        trading_frame = tk.LabelFrame(main_frame, text="Simular Trading", 
                                     bg='#34495E', fg='white', font=("Arial", 10, "bold"))
        trading_frame.pack(fill='x', pady=10)
        
        # Entrada de preço
        price_frame = tk.Frame(trading_frame, bg='#34495E')
        price_frame.pack(pady=5)
        tk.Label(price_frame, text="Preço BTC:", bg='#34495E', fg='white').pack(side='left', padx=5)
        self.price_entry = tk.Entry(price_frame, width=15)
        self.price_entry.insert(0, "45000")
        self.price_entry.pack(side='left', padx=5)
        
        # Botões de ação
        action_frame = tk.Frame(trading_frame, bg='#34495E')
        action_frame.pack(pady=5)
        
        tk.Button(action_frame, text="📈 Sinal BUY", command=lambda: self.simular_sinal("BUY"),
                 bg='#27AE60', fg='white', font=("Arial", 10, "bold")).pack(side='left', padx=5)
        
        tk.Button(action_frame, text="📉 Sinal SELL", command=lambda: self.simular_sinal("SELL"),
                 bg='#E74C3C', fg='white', font=("Arial", 10, "bold")).pack(side='left', padx=5)
        
        # Frame de histórico
        history_frame = tk.LabelFrame(main_frame, text="Histórico de Decisões", 
                                     bg='#34495E', fg='white', font=("Arial", 10, "bold"))
        history_frame.pack(fill='both', expand=True, pady=10)
        
        # Listbox para histórico
        self.history_list = tk.Listbox(history_frame, height=8, bg='#2C3E50', 
                                       fg='white', font=("Arial", 9))
        self.history_list.pack(fill='both', expand=True, padx=5, pady=5)
        
        # Scrollbar
        scrollbar = tk.Scrollbar(self.history_list)
        scrollbar.pack(side='right', fill='y')
        self.history_list.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.history_list.yview)
    
    def falar_manual(self):
        """Fala manual via input do usuário"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Falar com Vhalinor")
        dialog.geometry("400x150")
        dialog.configure(bg='#34495E')
        
        tk.Label(dialog, text="Digite sua mensagem:", 
                bg='#34495E', fg='white').pack(pady=10)
        
        entry = tk.Entry(dialog, width=50)
        entry.pack(pady=10)
        
        def enviar():
            mensagem = entry.get()
            if mensagem:
                self.avatar.falar(mensagem, 3)
                self.adicionar_historico(f"💬 Falou: {mensagem}")
            dialog.destroy()
        
        tk.Button(dialog, text="Enviar", command=enviar,
                 bg='#3498DB', fg='white').pack(pady=10)
    
    def pensar_manual(self):
        """Ativa modo pensamento"""
        self.avatar.pensar("Analisando mercado...")
        self.adicionar_historico("🤔 Entrou em modo pensamento")
    
    def mudar_humor(self):
        """Muda o humor da IA aleatoriamente"""
        humores = [
            ("Feliz", ExpressaoFacial.FELIZ),
            ("Triste", ExpressaoFacial.TRISTE),
            ("Empolgado", ExpressaoFacial.EMPOLGADA),
            ("Confuso", ExpressaoFacial.CONFUSA),
            ("Malicioso", ExpressaoFacial.MALICIOSA),
            ("Amoroso", ExpressaoFacial.AMANDO)
        ]
        
        humor, expressao = random.choice(humores)
        self.avatar.set_expressao(expressao)
        self.avatar.falar(f"Estou me sentindo {humor} hoje! 😊", 2)
        self.adicionar_historico(f"🎭 Humor alterado para: {humor}")
    
    def mudar_expressao(self):
        """Menu para mudar expressão manualmente"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Escolher Expressão")
        dialog.geometry("300x400")
        dialog.configure(bg='#34495E')
        
        tk.Label(dialog, text="Selecione uma expressão:", 
                bg='#34495E', fg='white', font=("Arial", 12, "bold")).pack(pady=10)
        
        for expressao in ExpressaoFacial:
            btn = tk.Button(dialog, text=expressao.value.upper(),
                           command=lambda e=expressao: self.definir_expressao(e, dialog),
                           bg='#3498DB', fg='white', width=20)
            btn.pack(pady=5)
    
    def definir_expressao(self, expressao, dialog):
        """Define expressão selecionada"""
        self.avatar.set_expressao(expressao)
        self.adicionar_historico(f"🎨 Expressão alterada para: {expressao.value}")
        dialog.destroy()
    
    def simular_sinal(self, sinal: str):
        """Simula recebimento de sinal de trading"""
        try:
            preco = float(self.price_entry.get())
        except:
            preco = 45000
        
        self.avatar.pensar(f"Analisando sinal {sinal} a ${preco:,.2f}...")
        
        # Simula decisão
        if self.ia:
            decisao = self.ia.decidir(sinal, preco)
            if decisao.get('executar'):
                self.avatar.comemorar()
                self.adicionar_historico(f"📊 Sinal {sinal} - COMPRADO a ${preco:,.2f}")
            else:
                self.avatar.falar(decisao.get('justificativa', 'Decisão de hold'), 2)
                self.adicionar_historico(f"📊 Sinal {sinal} - HOLD: {decisao.get('justificativa')}")
        else:
            # Simulação sem IA
            if random.random() > 0.5:
                self.avatar.comemorar()
                self.adicionar_historico(f"📈 Simulação: Comprado {sinal} a ${preco:,.2f}")
            else:
                self.avatar.lamentar()
                self.adicionar_historico(f"📉 Simulação: Não executou {sinal}")
    
    def adicionar_historico(self, mensagem: str):
        """Adiciona mensagem ao histórico"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.history_list.insert(0, f"[{timestamp}] {mensagem}")
        
        # Limita tamanho do histórico
        if self.history_list.size() > 50:
            self.history_list.delete(50)
    
    def atualizar_dados(self):
        """Atualiza dados em tempo real"""
        if self.running:
            # Atualiza status da IA se disponível
            if self.ia:
                stats = self.ia.get_estatisticas()
                # Pode adicionar mais informações aqui
            
            self.root.after(1000, self.atualizar_dados)
    
    def fechar(self):
        """Fecha a aplicação"""
        self.running = False
        self.root.destroy()
    
    def executar(self):
        """Executa a interface"""
        self.avatar.falar("Olá! Sou Vhalinor, sua IA de trading! 🚀", 3)
        self.root.mainloop()

# ============================================
# INTEGRAÇÃO COM A CLASSE VHALINOR ORIGINAL
# ============================================

class InterfaceAssistentePessoal:
    """Janela de conversa local integrada ao avatar Sylpf."""

    def __init__(self, ia_instance=None):
        if ia_instance is None:
            from assistente.caminhos import RAIZ
            from assistente.ia_sylpf import InteligenciaSylpf

            ia_instance = InteligenciaSylpf(
                diretorio=str(RAIZ / "sylpf_ia_dados")
            )
        if not callable(getattr(ia_instance, "interagir", None)):
            raise TypeError("A IA precisa implementar interagir(mensagem).")

        self.ia = ia_instance
        self.running = True
        self.enviando = False
        self.respostas = queue.Queue()

        self.root = tk.Tk()
        self.root.title("Sylpf — Assistente Pessoal")
        self.root.geometry("660x820")
        self.root.minsize(520, 640)
        self.root.configure(bg="#2C3E50")

        self.criar_interface()
        self.root.protocol("WM_DELETE_WINDOW", self.fechar)
        self.root.after(100, self.processar_respostas)

    def criar_interface(self):
        main_frame = tk.Frame(self.root, bg="#2C3E50")
        main_frame.pack(fill="both", expand=True, padx=16, pady=12)

        self.avatar = AvatarSylpf(main_frame, self.ia, tamanho=180)

        chat_frame = tk.LabelFrame(
            main_frame,
            text="Conversa",
            bg="#34495E",
            fg="white",
            font=("Arial", 10, "bold"),
        )
        chat_frame.pack(fill="both", expand=True, pady=(8, 10))

        self.chat = ScrolledText(
            chat_frame,
            wrap="word",
            state="disabled",
            bg="#1F2D3A",
            fg="white",
            insertbackground="white",
            font=("Arial", 10),
            padx=10,
            pady=8,
        )
        self.chat.pack(fill="both", expand=True, padx=6, pady=6)
        self.chat.tag_configure("user", foreground="#85C1E9")
        self.chat.tag_configure("assistant", foreground="#A9DFBF")
        self.chat.tag_configure("system", foreground="#F5B7B1")

        input_frame = tk.Frame(main_frame, bg="#2C3E50")
        input_frame.pack(fill="x")
        self.input_entry = ttk.Entry(input_frame)
        self.input_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.input_entry.bind("<Return>", self.enviar_mensagem)
        self.send_button = tk.Button(
            input_frame,
            text="Enviar",
            command=self.enviar_mensagem,
            bg="#3498DB",
            fg="white",
            font=("Arial", 10, "bold"),
        )
        self.send_button.pack(side="right")

        self.adicionar_mensagem(
            "assistant",
            "Olá! Sou Sylpf, sua assistente pessoal. Como posso ajudar?",
        )
        if not getattr(self.ia, "memoria", None):
            self.adicionar_mensagem(
                "system",
                "O motor local ainda não tem exemplos de treino; "
                "as primeiras respostas podem ser limitadas.",
            )
        self.input_entry.focus_set()

    def adicionar_mensagem(self, papel, mensagem):
        nomes = {"user": "Você", "assistant": "Sylpf", "system": "Aviso"}
        self.chat.configure(state="normal")
        self.chat.insert("end", f"{nomes[papel]}: ", papel)
        self.chat.insert("end", f"{mensagem}\n\n", papel)
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def enviar_mensagem(self, _evento=None):
        if self.enviando:
            return "break"

        mensagem = self.input_entry.get().strip()
        if not mensagem:
            return "break"

        self.adicionar_mensagem("user", mensagem)
        self.input_entry.delete(0, "end")
        self.enviando = True
        self.input_entry.configure(state="disabled")
        self.send_button.configure(text="Pensando…", state="disabled")
        self.avatar.set_estado(EstadoAvatar.PENSANDO)
        threading.Thread(
            target=self.gerar_resposta,
            args=(mensagem,),
            daemon=True,
        ).start()
        return "break"

    def gerar_resposta(self, mensagem):
        try:
            resposta = self.ia.interagir(mensagem)
            if not isinstance(resposta, str) or not resposta.strip():
                raise RuntimeError("A IA local retornou uma resposta vazia.")
        except Exception as erro:
            self.respostas.put(("erro", str(erro)))
        else:
            self.respostas.put(("resposta", resposta.strip()))

    def processar_respostas(self):
        if not self.running:
            return

        while True:
            try:
                tipo, mensagem = self.respostas.get_nowait()
            except queue.Empty:
                break

            if tipo == "resposta":
                self.adicionar_mensagem("assistant", mensagem)
                self.avatar.falar(mensagem)
            else:
                self.adicionar_mensagem(
                    "system", f"Não foi possível responder: {mensagem}"
                )
                self.avatar.set_estado(EstadoAvatar.NORMAL)

            self.enviando = False
            self.input_entry.configure(state="normal")
            self.send_button.configure(text="Enviar", state="normal")
            self.input_entry.focus_set()

        self.root.after(100, self.processar_respostas)

    def fechar(self):
        self.running = False
        self.root.destroy()

    def executar(self):
        self.root.mainloop()


InterfaceVhalinor = InterfaceAssistentePessoal


def integrar_com_assistente():
    InterfaceAssistentePessoal().executar()


integrar_com_silpf = integrar_com_assistente
integrar_com_vhalinor = integrar_com_assistente


def _integrar_com_silpf_legado():
    """Integra o avatar com a classe Vhalinor original"""
    from ia_sylp import Sylpf  # Importa sua classe original
    
    # Cria IA com personalidade
    ia = Vhalinor()
    ia.curiosidade = 0.9
    ia.energia = 80.0
    ia.ansiedade = 0.3
    
    # Cria interface com IA integrada
    app = InterfaceVhalinor(ia_instance=ia)
    app.executar()

# ============================================
# EXECUÇÃO PRINCIPAL
# ============================================

if __name__ == "__main__":
    integrar_com_assistente()