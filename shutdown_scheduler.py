import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
import platform
import os
import threading
import time
from datetime import datetime, timedelta
import ctypes

# Forçamos o dark mode para manter a consistência da paleta de cores 'Premium'
ctk.set_appearance_mode("dark")  
ctk.set_default_color_theme("blue")

# ── Camada de Integração com o SO ─────────────────────────────────────────────
# Como este app mexe com o sistema de energia, precisamos tratar as 
# diferenças entre Windows, Linux e macOS.

def shutdown_system(delay_seconds=0):
    """Envia o comando de desligamento nativo de acordo com o SO do usuário."""
    system = platform.system()
    if system == "Windows":
        # /s = shutdown, /t = tempo em segundos
        os.system(f"shutdown /s /t {delay_seconds}")
    elif system in ("Linux", "Darwin"): # Darwin = macOS
        # Linux/Mac usam minutos em vez de segundos para agendamento futuro
        minutes = max(1, delay_seconds // 60)
        cmd = "sudo shutdown -h now" if delay_seconds == 0 else f"sudo shutdown -h +{minutes}"
        os.system(cmd)

def cancel_shutdown():
    """Aborta o desligamento previamente agendado."""
    system = platform.system()
    if system == "Windows":
        os.system("shutdown /a") # /a = abort
    elif system in ("Linux", "Darwin"):
        os.system("sudo shutdown -c") # -c = cancel

# ── Design System (Paleta e Fontes) ───────────────────────────────────────────
BG      = "#0D0D0F"
CARD    = "#16161F"
BORDER  = "#252535"
ACCENT  = "#6C63FF" # Roxo moderno, excelente contraste com fundo escuro
ACCENT_HOVER = "#8278FF"
RED     = "#FF6B6B"
RED_HOVER = "#FF8585"
GREEN   = "#3DD68C"
TEXT    = "#E8E8F0"
MUTED   = "#6B6B8A"
WHITE   = "#FFFFFF"

# Dica de UI: Usar fontes monoespaçadas (Consolas/Courier) para números que 
# mudam constantemente evita que o relógio "dance" (fique mudando de largura).
FONT_UI = "Segoe UI" if platform.system() == "Windows" else "Helvetica"
FONT_MONO = "Consolas" if platform.system() == "Windows" else "Courier New"

# ── Componentes Customizados ──────────────────────────────────────────────────
class CTkSpinner(ctk.CTkFrame):
    """
    O CustomTkinter não possui um widget nativo de Spinbox (aquelas caixinhas com setas de cima/baixo).
    Então, criamos este componente customizado agrupando dois botões e um Entry.
    """
    def __init__(self, parent, var, lo, hi, label, **kw):
        super().__init__(parent, fg_color="transparent", **kw)
        self.var, self.lo, self.hi = var, lo, hi

        btn_cfg = dict(width=40, height=24, fg_color=CARD, text_color=ACCENT,
                       hover_color=BORDER, corner_radius=6, font=(FONT_UI, 12, "bold"))

        # Botão Cima
        ctk.CTkButton(self, text="▲", command=self._inc, **btn_cfg).pack(fill="x", pady=(0, 4))

        # Campo Numérico
        self.entry = ctk.CTkEntry(self, textvariable=var, width=50, height=45,
                                  font=(FONT_MONO, 22, "bold"), fg_color=CARD, 
                                  border_color=BORDER, text_color=TEXT, justify="center")
        self.entry.pack(pady=2)

        # Botão Baixo
        ctk.CTkButton(self, text="▼", command=self._dec, **btn_cfg).pack(fill="x", pady=(4, 0))

        # Rótulo (ex: "HORAS", "MIN")
        ctk.CTkLabel(self, text=label.upper(), font=(FONT_UI, 10, "bold"),
                     text_color=MUTED).pack(pady=(4, 0))

    def _inc(self):
        try: v = int(self.var.get())
        except: v = 0
        self.var.set(f"{min(v + 1, self.hi):02d}")

    def _dec(self):
        try: v = int(self.var.get())
        except: v = 0
        self.var.set(f"{max(v - 1, self.lo):02d}")

def add_colon(parent):
    """Função auxiliar para adicionar os ':' separadores entre os spinners de tempo."""
    ctk.CTkLabel(parent, text=":", font=(FONT_MONO, 24, "bold"),
                 text_color=MUTED).pack(side="left", pady=(0, 20), padx=5)

# ── Aplicação Principal ───────────────────────────────────────────────────────
class PowerDownCTK(ctk.CTk):
    W, H = 480, 800  

    def __init__(self):
        super().__init__(fg_color=BG)
        self.title("PowerDown")
        self.resizable(False, False) # Impede a quebra do layout responsivo
        self.geometry(f"{self.W}x{self.H}+120+60")

        self._configurar_icone()

        # Variáveis de Estado da Aplicação
        self.active    = False
        self.remaining = 0
        self.total     = 0
        
        # Variáveis atreladas aos campos de input da interface
        self.h_var  = ctk.StringVar(value="00")
        self.m_var  = ctk.StringVar(value="30")
        self.s_var  = ctk.StringVar(value="00")
        self.ch_var = ctk.StringVar(value="22")
        self.cm_var = ctk.StringVar(value="00")

        self._build_ui()
        self._tick()
        self._idle_spin(0) # Inicia a animação do anel aguardando ação

    def _configurar_icone(self):
        """
        Hack crítico para o Windows: O Windows costuma agrupar apps Python 
        sob o ícone padrão da linguagem na Barra de Tarefas. 
        Usamos o ctypes para registrar um 'App ID' único para este processo, 
        forçando o SO a renderizar nosso .ico corretamente.
        """
        try:
            if platform.system() == "Windows":
                myappid = 'emerson.powerdown.gradient_v2'
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)

            script_dir = os.path.dirname(os.path.abspath(__file__))
            icon_path = os.path.join(script_dir, "iconDown.ico")
            self.iconbitmap(icon_path)
            
        except Exception as e:
            print(f"Aviso: Ícone não carregado. Isso não afeta a funcionalidade. Erro: {e}")

    def _build_ui(self):
        """Monta toda a estrutura visual do app."""
        
        # --- CABEÇALHO ---
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", pady=(25, 10))

        ctk.CTkLabel(hdr, text="POWERDOWN", font=(FONT_UI, 28, "bold"), text_color=ACCENT).pack()
        self.lbl_clock = ctk.CTkLabel(hdr, text="", font=(FONT_MONO, 12), text_color=MUTED)
        self.lbl_clock.pack(pady=(2, 0))

        # --- ÁREA DO GRÁFICO (CANVAS) ---
        # Como o CustomTkinter não desenha vetores facilmente, 
        # chamamos o Canvas original do Tkinter para desenhar o anel de progresso.
        CW, CH = self.W, 240
        cx, cy, r = CW // 2, CH // 2, 105 
        self.cx, self.cy, self.r = cx, cy, r

        self.cv = tk.Canvas(self, width=CW, height=CH, bg=BG, highlightthickness=0)
        self.cv.pack()

        # Fundo do anel
        self.cv.create_arc(cx-r, cy-r, cx+r, cy+r, start=90, extent=360,
                           outline=BORDER, width=8, style="arc")
        # Anel de progresso que vai diminuindo
        self.arc = self.cv.create_arc(cx-r, cy-r, cx+r, cy+r, start=90, extent=0,
                                      outline=MUTED, width=8, style="arc")
        
        self.lbl_ring = self.cv.create_text(cx, cy - 10, text="00:00:00",
                                            font=(FONT_MONO, 28, "bold"), fill=TEXT)
        self.lbl_sub  = self.cv.create_text(cx, cy + 24, text="aguardando",
                                            font=(FONT_UI, 10), fill=MUTED)

        # z-index hack: Força os textos a ficarem por cima do arco, 
        # caso a janela seja redimensionada ou renderize de forma sobreposta.
        self.cv.tag_raise(self.lbl_ring)
        self.cv.tag_raise(self.lbl_sub)

        # --- ABAS DE CONFIGURAÇÃO ---
        self.tabs = ctk.CTkTabview(self, width=420, height=200, fg_color=CARD,
                                   segmented_button_selected_color=ACCENT,
                                   segmented_button_selected_hover_color=ACCENT_HOVER)
        self.tabs.pack(pady=(15, 10))
        
        tab_t = self.tabs.add("⏱ TEMPORIZADOR")
        tab_c = self.tabs.add("🕐 HORÁRIO EXATO")

        # Tab: Temporizador (Daqui a X horas/minutos)
        spin_row = ctk.CTkFrame(tab_t, fg_color="transparent")
        spin_row.pack(pady=10)

        CTkSpinner(spin_row, self.h_var, 0, 23, "horas").pack(side="left", padx=10)
        add_colon(spin_row)
        CTkSpinner(spin_row, self.m_var, 0, 59, "min").pack(side="left", padx=10)
        add_colon(spin_row)
        CTkSpinner(spin_row, self.s_var, 0, 59, "seg").pack(side="left", padx=10)

        # Botões de atalho rápido (Presets)
        pr = ctk.CTkFrame(tab_t, fg_color="transparent")
        pr.pack(pady=(10, 0))
        presets = [("15 min", 0, 15, 0), ("30 min", 0, 30, 0), 
                   ("1 hora", 1, 0, 0), ("2 horas", 2, 0, 0)]
        
        for lbl, h, m, s in presets:
            ctk.CTkButton(pr, text=lbl, width=60, height=28, fg_color=BG, text_color=TEXT,
                          hover_color=BORDER, font=(FONT_UI, 11, "bold"), corner_radius=6,
                          command=lambda h=h,m=m,s=s: self._preset(h,m,s)).pack(side="left", padx=5)

        # Tab: Horário Exato (Desligar às X horas)
        cr = ctk.CTkFrame(tab_c, fg_color="transparent")
        cr.pack(pady=20)
        CTkSpinner(cr, self.ch_var, 0, 23, "horas").pack(side="left", padx=15)
        add_colon(cr)
        CTkSpinner(cr, self.cm_var, 0, 59, "min").pack(side="left", padx=15)

        # --- BOTÕES DE AÇÃO ---
        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(pady=10)

        self.btn_go = ctk.CTkButton(btn_row, text="AGENDAR", fg_color=ACCENT, hover_color=ACCENT_HOVER,
                                    font=(FONT_UI, 13, "bold"), height=45, width=150, corner_radius=8,
                                    command=self._start)
        self.btn_go.pack(side="left", padx=10)

        self.btn_no = ctk.CTkButton(btn_row, text="CANCELAR", fg_color=BORDER, text_color=MUTED, 
                                    hover_color=RED_HOVER, font=(FONT_UI, 13, "bold"), height=45, 
                                    width=150, corner_radius=8, state="disabled", command=self._cancel)
        self.btn_no.pack(side="left", padx=10)

        # --- TERMINAL DE LOGS ---
        self.log = ctk.CTkTextbox(self, height=70, width=420, fg_color=CARD, text_color=GREEN,
                                  font=(FONT_MONO, 11), border_width=1, border_color=BORDER,
                                  corner_radius=8, wrap="word")
        self.log.pack(pady=(15, 5))
        self.log.configure(state="disabled")

        ctk.CTkLabel(self, text=f"© 2026 PowerDown • {platform.system()} {platform.release()}",
                     font=(FONT_UI, 10), text_color=MUTED).pack()

        self._log(f"Sistema: {platform.system()} {platform.release()}")
        self._log("Pronto. Configure o tempo e clique em Agendar.")

    def _preset(self, h, m, s):
        """Preenche o temporizador rapidamente através dos botões de atalho."""
        self.h_var.set(f"{h:02d}")
        self.m_var.set(f"{m:02d}")
        self.s_var.set(f"{s:02d}")

    def _log(self, msg):
        """Gerencia o terminal interno, adicionando timestamps automáticos."""
        ts = datetime.now().strftime("%H:%M:%S")
        self.log.configure(state="normal")
        self.log.insert("end", f"[{ts}] {msg}\n")
        self.log.see("end") # Força o scroll a descer para a última mensagem
        self.log.configure(state="disabled")

    def _tick(self):
        """Atualiza o relógio principal do cabeçalho a cada 1 segundo sem travar a thread."""
        now = datetime.now().strftime("%a, %d/%m/%Y  •  %H:%M:%S")
        self.lbl_clock.configure(text=now)
        self.after(1000, self._tick)

    def _idle_spin(self, a):
        """Cria um efeito de radar rodando no anel enquanto o app aguarda o usuário."""
        if not self.active:
            self.cv.itemconfig(self.arc, extent=28, start=90 + a, outline=BORDER)
            self.after(28, lambda: self._idle_spin((a + 4) % 360))

    def _set_arc(self, frac):
        """Pinta o anel de vermelho dinamicamente quando o tempo está acabando (últimos 25%)."""
        color = ACCENT if frac > 0.25 else RED
        self.cv.itemconfig(self.arc, extent=-360 * frac, start=90, outline=color)

    def _start(self):
        """Faz os cálculos matemáticos para transformar o tempo escolhido em segundos totais."""
        if self.active: return

        mode = self.tabs.get()
        
        if mode == "⏱ TEMPORIZADOR":
            try:
                h = int(self.h_var.get())
                m = int(self.m_var.get())
                s = int(self.s_var.get())
            except ValueError:
                messagebox.showerror("Erro", "Valores inválidos.")
                return
            
            total = h * 3600 + m * 60 + s
            if total <= 0:
                messagebox.showwarning("Atenção", "Defina um tempo maior que zero.")
                return
            
            at = (datetime.now() + timedelta(seconds=total)).strftime("%H:%M:%S")
            self._log(f"Agendado: em {h:02d}h {m:02d}m {s:02d}s (às {at})")
            
        else: # Aba Horário Exato
            try:
                ch = int(self.ch_var.get())
                cm = int(self.cm_var.get())
            except ValueError:
                messagebox.showerror("Erro", "Horário inválido.")
                return
            
            now = datetime.now()
            tgt = now.replace(hour=ch, minute=cm, second=0, microsecond=0)
            
            # Se o horário escolhido já passou hoje, agenda para amanhã
            if tgt <= now:
                tgt += timedelta(days=1)
                
            total = int((tgt - now).total_seconds())
            at = tgt.strftime("%H:%M")
            self._log(f"Agendado: às {at} (em {total//3600:02d}h {(total%3600)//60:02d}m)")

        self.remaining = total
        self.total     = total
        self.active    = True

        # Troca de estados dos botões
        self.btn_go.configure(state="disabled", fg_color=BORDER, text_color=MUTED)
        self.btn_no.configure(state="normal", fg_color=RED, text_color=WHITE)
        self.cv.itemconfig(self.lbl_sub, text=f"desligando às {at}")

        shutdown_system(total)
        
        # CRÍTICO: Rodamos o cronômetro visual numa Thread separada 
        # para o `time.sleep(1)` não congelar a janela do usuário.
        threading.Thread(target=self._countdown, daemon=True).start()

    def _countdown(self):
        """Lógica do cronômetro regressivo rodando em background."""
        while self.remaining > 0 and self.active:
            h = self.remaining // 3600
            m = (self.remaining % 3600) // 60
            s = self.remaining % 60
            display = f"{h:02d}:{m:02d}:{s:02d}"
            frac    = self.remaining / self.total
            
            # Usamos o `after(0, ...)` para mandar a thread secundária 
            # atualizar a interface na thread principal do Tkinter de forma segura.
            self.after(0, lambda d=display, f=frac: (
                self.cv.itemconfig(self.lbl_ring, text=d),
                self._set_arc(f)
            ))
            time.sleep(1)
            self.remaining -= 1

        if self.active:
            self.after(0, self._done)

    def _done(self):
        self.active = False
        self._log("Contagem finalizada. Sistema sendo desligado…")
        self.cv.itemconfig(self.lbl_ring, text="00:00:00")
        self.cv.itemconfig(self.lbl_sub, text="desligando…")

    def _cancel(self):
        """Manda o comando pro SO cancelar o timer e reseta a interface."""
        if not self.active: return
        self.active = False
        
        cancel_shutdown()
        
        self._log("Agendamento CANCELADO pelo usuário.")
        self.cv.itemconfig(self.lbl_ring, text="00:00:00")
        self.cv.itemconfig(self.lbl_sub,  text="cancelado")
        self._set_arc(0)
        
        self.btn_go.configure(state="normal", fg_color=ACCENT, text_color=WHITE)
        self.btn_no.configure(state="disabled", fg_color=BORDER, text_color=MUTED)
        
        self._idle_spin(0) # Retorna a animação de repouso do anel

if __name__ == "__main__":
    app = PowerDownCTK()
    app.mainloop()
