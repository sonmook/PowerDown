import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
import platform
import os
import threading
import time
from datetime import datetime, timedelta
import ctypes

# ── Configurações Globais de Tema ─────────────────────────────────────────────
ctk.set_appearance_mode("dark")  
ctk.set_default_color_theme("blue")

# Paleta de Cores 'Premium'
COLORS = {
    "background": "#0D0D0F",
    "card": "#16161F",
    "border": "#252535",
    "accent": "#6C63FF",        # Roxo moderno para destaque
    "accent_hover": "#8278FF",
    "red": "#FF6B6B",
    "red_hover": "#FF8585",
    "green": "#3DD68C",
    "text": "#E8E8F0",
    "muted": "#6B6B8A",
    "white": "#FFFFFF"
}

# Tipografia
# Fontes monoespaçadas evitam que o layout "pule" quando os números do relógio mudam
FONT_UI = "Segoe UI" if platform.system() == "Windows" else "Helvetica"
FONT_MONO = "Consolas" if platform.system() == "Windows" else "Courier New"


# ── Camada de Integração com o Sistema Operacional ────────────────────────────
def schedule_shutdown(delay_in_seconds=0):
    """
    Envia o comando de desligamento nativo de acordo com o sistema operacional.
    """
    os_name = platform.system()
    
    if os_name == "Windows":
        os.system(f"shutdown /s /t {delay_in_seconds}")
    elif os_name in ("Linux", "Darwin"):
        minutes = max(1, delay_in_seconds // 60)
        command = "sudo shutdown -h now" if delay_in_seconds == 0 else f"sudo shutdown -h +{minutes}"
        os.system(command)

def abort_shutdown():
    """
    Cancela qualquer comando de desligamento previamente agendado no sistema.
    """
    os_name = platform.system()
    
    if os_name == "Windows":
        os.system("shutdown /a")
    elif os_name in ("Linux", "Darwin"):
        os.system("sudo shutdown -c")


# ── Componentes de Interface Customizados ─────────────────────────────────────
class CTkSpinner(ctk.CTkFrame):
    """
    Componente customizado de Spinbox (caixa de entrada com setas).
    Agrupa um campo de texto e dois botões para incrementar/decrementar valores.
    """
    def __init__(self, parent, variable, min_val, max_val, label_text, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        
        self.variable = variable
        self.min_val = min_val
        self.max_val = max_val

        button_config = {
            "width": 40, "height": 24, "fg_color": COLORS["card"], 
            "text_color": COLORS["accent"], "hover_color": COLORS["border"], 
            "corner_radius": 6, "font": (FONT_UI, 12, "bold")
        }

        # Botão Incrementar (Cima)
        btn_up = ctk.CTkButton(self, text="▲", command=self._increment_value, **button_config)
        btn_up.pack(fill="x", pady=(0, 4))

        # Campo de Exibição Numérica
        self.entry = ctk.CTkEntry(
            self, textvariable=self.variable, width=50, height=45,
            font=(FONT_MONO, 22, "bold"), fg_color=COLORS["card"], 
            border_color=COLORS["border"], text_color=COLORS["text"], justify="center"
        )
        self.entry.pack(pady=2)

        # Botão Decrementar (Baixo)
        btn_down = ctk.CTkButton(self, text="▼", command=self._decrement_value, **button_config)
        btn_down.pack(fill="x", pady=(4, 0))

        # Rótulo Indicativo (ex: "HORAS")
        lbl_indicator = ctk.CTkLabel(
            self, text=label_text.upper(), font=(FONT_UI, 10, "bold"), text_color=COLORS["muted"]
        )
        lbl_indicator.pack(pady=(4, 0))

    def _increment_value(self):
        try:
            current_val = int(self.variable.get())
        except ValueError:
            current_val = 0
        self.variable.set(f"{min(current_val + 1, self.max_val):02d}")

    def _decrement_value(self):
        try:
            current_val = int(self.variable.get())
        except ValueError:
            current_val = 0
        self.variable.set(f"{max(current_val - 1, self.min_val):02d}")

def create_time_separator(parent):
    """Cria os dois pontos ':' estilizados para separar os campos de tempo."""
    separator = ctk.CTkLabel(
        parent, text=":", font=(FONT_MONO, 24, "bold"), text_color=COLORS["muted"]
    )
    separator.pack(side="left", pady=(0, 20), padx=5)


# ── Aplicação Principal ───────────────────────────────────────────────────────
class PowerDownApp(ctk.CTk):
    WINDOW_WIDTH = 480
    WINDOW_HEIGHT = 800  

    def __init__(self):
        super().__init__(fg_color=COLORS["background"])
        
        self.title("PowerDown")
        self.resizable(False, False)
        self.geometry(f"{self.WINDOW_WIDTH}x{self.WINDOW_HEIGHT}+120+60")

        self._setup_taskbar_icon()

        # Estado interno da aplicação
        self.is_timer_active = False
        self.remaining_seconds = 0
        self.total_seconds = 0
        
        # Variáveis vinculadas à interface
        self.timer_hours_var = ctk.StringVar(value="00")
        self.timer_minutes_var = ctk.StringVar(value="30")
        self.timer_seconds_var = ctk.StringVar(value="00")
        
        self.exact_hour_var = ctk.StringVar(value="22")
        self.exact_minute_var = ctk.StringVar(value="00")

        # Inicialização
        self._build_interface()
        self._start_live_clock()
        self._animate_idle_ring(0)

    def _setup_taskbar_icon(self):
        """
        Garante que o Windows exiba o ícone correto na barra de tarefas,
        evitando o agrupamento padrão do Python.
        """
        try:
            if platform.system() == "Windows":
                app_id = 'emerson.powerdown.gradient_v2'
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)

            script_dir = os.path.dirname(os.path.abspath(__file__))
            icon_path = os.path.join(script_dir, "iconDown.ico")
            self.iconbitmap(icon_path)
            
        except Exception as error:
            print(f"Aviso: Ícone não carregado. Erro: {error}")

    def _build_interface(self):
        """Constrói todos os elementos visuais da tela."""
        
        # 1. Cabeçalho
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.pack(fill="x", pady=(25, 10))

        lbl_title = ctk.CTkLabel(header_frame, text="POWERDOWN", font=(FONT_UI, 28, "bold"), text_color=COLORS["accent"])
        lbl_title.pack()
        
        self.lbl_live_clock = ctk.CTkLabel(header_frame, text="", font=(FONT_MONO, 12), text_color=COLORS["muted"])
        self.lbl_live_clock.pack(pady=(2, 0))

        # 2. Área do Gráfico Circular (Canvas)
        canvas_height = 240
        center_x = self.WINDOW_WIDTH // 2
        center_y = canvas_height // 2
        radius = 105 

        self.canvas = tk.Canvas(self, width=self.WINDOW_WIDTH, height=canvas_height, bg=COLORS["background"], highlightthickness=0)
        self.canvas.pack()

        # Fundo do anel
        self.canvas.create_arc(
            center_x - radius, center_y - radius, center_x + radius, center_y + radius, 
            start=90, extent=360, outline=COLORS["border"], width=8, style="arc"
        )
        
        # Anel de progresso dinâmico
        self.progress_arc = self.canvas.create_arc(
            center_x - radius, center_y - radius, center_x + radius, center_y + radius, 
            start=90, extent=0, outline=COLORS["muted"], width=8, style="arc"
        )
        
        self.lbl_countdown_timer = self.canvas.create_text(
            center_x, center_y - 10, text="00:00:00", font=(FONT_MONO, 28, "bold"), fill=COLORS["text"]
        )
        self.lbl_status_subtitle = self.canvas.create_text(
            center_x, center_y + 24, text="aguardando", font=(FONT_UI, 10), fill=COLORS["muted"]
        )

        self.canvas.tag_raise(self.lbl_countdown_timer)
        self.canvas.tag_raise(self.lbl_status_subtitle)

        # 3. Abas de Configuração
        self.tab_view = ctk.CTkTabview(
            self, width=420, height=200, fg_color=COLORS["card"],
            segmented_button_selected_color=COLORS["accent"],
            segmented_button_selected_hover_color=COLORS["accent_hover"]
        )
        self.tab_view.pack(pady=(15, 10))
        
        tab_timer = self.tab_view.add("⏱ TEMPORIZADOR")
        tab_exact = self.tab_view.add("🕐 HORÁRIO EXATO")

        # Configuração: Temporizador
        spinner_frame = ctk.CTkFrame(tab_timer, fg_color="transparent")
        spinner_frame.pack(pady=10)

        CTkSpinner(spinner_frame, self.timer_hours_var, 0, 23, "horas").pack(side="left", padx=10)
        create_time_separator(spinner_frame)
        CTkSpinner(spinner_frame, self.timer_minutes_var, 0, 59, "min").pack(side="left", padx=10)
        create_time_separator(spinner_frame)
        CTkSpinner(spinner_frame, self.timer_seconds_var, 0, 59, "seg").pack(side="left", padx=10)

        # Botões de Atalho (Presets)
        preset_frame = ctk.CTkFrame(tab_timer, fg_color="transparent")
        preset_frame.pack(pady=(10, 0))
        
        presets = [("15 min", 0, 15, 0), ("30 min", 0, 30, 0), ("1 hora", 1, 0, 0), ("2 horas", 2, 0, 0)]
        
        for label, h, m, s in presets:
            btn_preset = ctk.CTkButton(
                preset_frame, text=label, width=60, height=28, fg_color=COLORS["background"], 
                text_color=COLORS["text"], hover_color=COLORS["border"], font=(FONT_UI, 11, "bold"), 
                corner_radius=6, command=lambda h=h, m=m, s=s: self._apply_preset(h, m, s)
            )
            btn_preset.pack(side="left", padx=5)

        # Configuração: Horário Exato
        exact_time_frame = ctk.CTkFrame(tab_exact, fg_color="transparent")
        exact_time_frame.pack(pady=20)
        
        CTkSpinner(exact_time_frame, self.exact_hour_var, 0, 23, "horas").pack(side="left", padx=15)
        create_time_separator(exact_time_frame)
        CTkSpinner(exact_time_frame, self.exact_minute_var, 0, 59, "min").pack(side="left", padx=15)

        # 4. Botões de Ação Principal
        action_frame = ctk.CTkFrame(self, fg_color="transparent")
        action_frame.pack(pady=10)

        self.btn_schedule = ctk.CTkButton(
            action_frame, text="AGENDAR", fg_color=COLORS["accent"], hover_color=COLORS["accent_hover"],
            font=(FONT_UI, 13, "bold"), height=45, width=150, corner_radius=8, command=self._start_countdown
        )
        self.btn_schedule.pack(side="left", padx=10)

        self.btn_cancel = ctk.CTkButton(
            action_frame, text="CANCELAR", fg_color=COLORS["border"], text_color=COLORS["muted"], 
            hover_color=COLORS["red_hover"], font=(FONT_UI, 13, "bold"), height=45, width=150, 
            corner_radius=8, state="disabled", command=self._cancel_countdown
        )
        self.btn_cancel.pack(side="left", padx=10)

        # 5. Terminal de Logs
        self.log_console = ctk.CTkTextbox(
            self, height=70, width=420, fg_color=COLORS["card"], text_color=COLORS["green"],
            font=(FONT_MONO, 11), border_width=1, border_color=COLORS["border"], corner_radius=8, wrap="word"
        )
        self.log_console.pack(pady=(15, 5))
        self.log_console.configure(state="disabled")

        lbl_footer = ctk.CTkLabel(
            self, text=f"© {datetime.now().year} PowerDown • {platform.system()} {platform.release()}",
            font=(FONT_UI, 10), text_color=COLORS["muted"]
        )
        lbl_footer.pack()

        self._append_log(f"Sistema: {platform.system()} {platform.release()}")
        self._append_log("Pronto. Configure o tempo e clique em Agendar.")

    def _apply_preset(self, hours, minutes, seconds):
        """Preenche rapidamente o temporizador."""
        self.timer_hours_var.set(f"{hours:02d}")
        self.timer_minutes_var.set(f"{minutes:02d}")
        self.timer_seconds_var.set(f"{seconds:02d}")

    def _append_log(self, message):
        """Adiciona uma mensagem ao terminal visual com timestamp."""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.log_console.configure(state="normal")
        self.log_console.insert("end", f"[{timestamp}] {message}\n")
        self.log_console.see("end")
        self.log_console.configure(state="disabled")

    def _start_live_clock(self):
        """Atualiza o relógio principal do cabeçalho a cada 1 segundo."""
        current_time = datetime.now().strftime("%a, %d/%m/%Y  •  %H:%M:%S")
        self.lbl_live_clock.configure(text=current_time)
        self.after(1000, self._start_live_clock)

    def _animate_idle_ring(self, angle):
        """Cria um efeito de radar no anel enquanto o app não está ativo."""
        if not self.is_timer_active:
            self.canvas.itemconfig(self.progress_arc, extent=28, start=90 + angle, outline=COLORS["border"])
            self.after(28, lambda: self._animate_idle_ring((angle + 4) % 360))

    def _update_progress_ring(self, fraction_remaining):
        """Muda a cor do anel para vermelho nos últimos 25% do tempo."""
        ring_color = COLORS["accent"] if fraction_remaining > 0.25 else COLORS["red"]
        self.canvas.itemconfig(self.progress_arc, extent=-360 * fraction_remaining, start=90, outline=ring_color)

    def _start_countdown(self):
        """Valida os inputs, calcula o tempo e inicia o agendamento."""
        if self.is_timer_active: 
            return

        active_tab = self.tab_view.get()
        
        if active_tab == "⏱ TEMPORIZADOR":
            try:
                hours = int(self.timer_hours_var.get())
                minutes = int(self.timer_minutes_var.get())
                seconds = int(self.timer_seconds_var.get())
            except ValueError:
                messagebox.showerror("Erro", "Valores inválidos inseridos no temporizador.")
                return
            
            calculated_total = hours * 3600 + minutes * 60 + seconds
            if calculated_total <= 0:
                messagebox.showwarning("Atenção", "Defina um tempo maior que zero.")
                return
            
            shutdown_time = (datetime.now() + timedelta(seconds=calculated_total)).strftime("%H:%M:%S")
            self._append_log(f"Agendado: em {hours:02d}h {minutes:02d}m {seconds:02d}s (às {shutdown_time})")
            
        else: # Aba Horário Exato
            try:
                target_hour = int(self.exact_hour_var.get())
                target_minute = int(self.exact_minute_var.get())
            except ValueError:
                messagebox.showerror("Erro", "Horário exato inválido.")
                return
            
            now = datetime.now()
            target_datetime = now.replace(hour=target_hour, minute=target_minute, second=0, microsecond=0)
            
            # Agenda para o dia seguinte se o horário já passou
            if target_datetime <= now:
                target_datetime += timedelta(days=1)
                
            calculated_total = int((target_datetime - now).total_seconds())
            shutdown_time = target_datetime.strftime("%H:%M")
            self._append_log(f"Agendado: às {shutdown_time} (em {calculated_total//3600:02d}h {(calculated_total%3600)//60:02d}m)")

        self.remaining_seconds = calculated_total
        self.total_seconds = calculated_total
        self.is_timer_active = True

        # Atualiza Interface Visual (Botões e Status)
        self.btn_schedule.configure(state="disabled", fg_color=COLORS["border"], text_color=COLORS["muted"])
        self.btn_cancel.configure(state="normal", fg_color=COLORS["red"], text_color=COLORS["white"])
        self.canvas.itemconfig(self.lbl_status_subtitle, text=f"desligando às {shutdown_time}")

        # Envia comando para o SO
        schedule_shutdown(calculated_total)
        
        # Executa o loop do cronômetro em Background (Thread) para não travar a UI
        threading.Thread(target=self._countdown_loop, daemon=True).start()

    def _countdown_loop(self):
        """Processo executado em segundo plano para decrementar o tempo."""
        while self.remaining_seconds > 0 and self.is_timer_active:
            hours = self.remaining_seconds // 3600
            minutes = (self.remaining_seconds % 3600) // 60
            seconds = self.remaining_seconds % 60
            
            formatted_time = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
            fraction = self.remaining_seconds / self.total_seconds
            
            # Utiliza after para atualizar elementos da interface na Thread principal de forma segura
            self.after(0, lambda t=formatted_time, f=fraction: (
                self.canvas.itemconfig(self.lbl_countdown_timer, text=t),
                self._update_progress_ring(f)
            ))
            
            time.sleep(1)
            self.remaining_seconds -= 1

        if self.is_timer_active:
            self.after(0, self._on_countdown_finished)

    def _on_countdown_finished(self):
        """Ações executadas quando o cronômetro zera naturalmente."""
        self.is_timer_active = False
        self._append_log("Contagem finalizada. O sistema será desligado agora...")
        self.canvas.itemconfig(self.lbl_countdown_timer, text="00:00:00")
        self.canvas.itemconfig(self.lbl_status_subtitle, text="desligando...")

    def _cancel_countdown(self):
        """Interrompe o cronômetro, aborta o desligamento do SO e reseta a interface."""
        if not self.is_timer_active: 
            return
            
        self.is_timer_active = False
        abort_shutdown()
        
        self._append_log("Agendamento CANCELADO pelo usuário.")
        self.canvas.itemconfig(self.lbl_countdown_timer, text="00:00:00")
        self.canvas.itemconfig(self.lbl_status_subtitle, text="cancelado")
        self._update_progress_ring(0)
        
        self.btn_schedule.configure(state="normal", fg_color=COLORS["accent"], text_color=COLORS["white"])
        self.btn_cancel.configure(state="disabled", fg_color=COLORS["border"], text_color=COLORS["muted"])
        
        self._animate_idle_ring(0)


if __name__ == "__main__":
    app = PowerDownApp()
    app.mainloop()
