import customtkinter as ctk
from database.db_manager import get_connection, get_config
from datetime import datetime, timedelta
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.patches import FancyBboxPatch
import numpy as np
from PIL import Image
import os

# Cores da Marca
from screens.theme import *

# Paleta de cores para gráficos
# Estilo do matplotlib
plt.style.use('dark_background')
plt.rcParams['figure.facecolor'] = COR_CARD
plt.rcParams['axes.facecolor'] = COR_CARD
plt.rcParams['axes.labelcolor'] = COR_TEXTO
plt.rcParams['xtick.color'] = COR_TEXTO
plt.rcParams['ytick.color'] = COR_TEXTO
plt.rcParams['text.color'] = COR_TEXTO
plt.rcParams['legend.facecolor'] = COR_CARD
plt.rcParams['legend.edgecolor'] = COR_BORDA

META_MENSAL_PADRAO = 7000.0

class DashboardScreen(ctk.CTkFrame):
    SCREEN_KEY = "dashboard"

    def __init__(self, master):
        super().__init__(master)
        self.master = master
        self.configure(fg_color=COR_FUNDO)
        
        self.auto_update = True
        self.update_interval = 30000  # 30 segundos
        
        self.icons_path = os.path.join(os.path.dirname(__file__), '..', 'icons')
        try:
            ramao_img = Image.open(os.path.join(self.icons_path, 'ramao.png'))
            self.logo_ramao = ctk.CTkImage(light_image=ramao_img, dark_image=ramao_img, size=(40, 40))
        except:
            self.logo_ramao = None

        # ==========================================================
        # TOPO
        # ==========================================================
        top_frame, header_actions = create_page_header(
            self,
            "Dashboard gerencial",
            "Indicadores e tendências do negócio",
            image=self.logo_ramao,
        )
        top_frame.pack(fill="x", padx=30, pady=(20, 10))
        
        self.lbl_status = ctk.CTkLabel(
            header_actions,
            text="Atualizando automaticamente",
            font=("Segoe UI", 11),
            text_color=COR_VERDE,
        )
        self.lbl_status.pack(side="left", padx=(0, 12))

        self.btn_voltar = create_button(
            header_actions, "Voltar", self.go_back, width=80
        )
        self.btn_voltar.pack(side="right", padx=10)

        filter_frame = create_card(
            self, corner_radius=RAIO_CONTROLE, border_width=0
        )
        filter_frame.pack(fill="x", padx=30, pady=(0, 8))
        
        ctk.CTkLabel(filter_frame, text="Inicio:", text_color=COR_TEXTO_SECUNDARIO, font=("Segoe UI", 11)).pack(side="left", padx=5)
        self.entry_inicio = ctk.CTkEntry(filter_frame, width=110, fg_color=COR_CARD, border_color=COR_BORDA)
        self.entry_inicio.insert(0, datetime.now().replace(day=1).strftime("%Y-%m-%d"))
        self.entry_inicio.pack(side="left", padx=5)
        
        ctk.CTkLabel(filter_frame, text="Fim:", text_color=COR_TEXTO_SECUNDARIO, font=("Segoe UI", 11)).pack(side="left", padx=5)
        self.entry_fim = ctk.CTkEntry(filter_frame, width=110, fg_color=COR_CARD, border_color=COR_BORDA)
        self.entry_fim.insert(0, datetime.now().strftime("%Y-%m-%d"))
        self.entry_fim.pack(side="left", padx=5)
        
        ctk.CTkButton(filter_frame, text="Atualizar", fg_color=COR_VERMELHO, hover_color=COR_HOVER_VERMELHO, 
                      width=80, command=self.load_data).pack(side="left", padx=5)
        
        # ==========================================================
        # INDICADORES (Cards)
        # ==========================================================
        self.stats_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.stats_frame.pack(fill="x", padx=30, pady=10)
        self.stats_frame.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)

        self.stats = {}
        labels = [
            ("Faturamento Periodo", "R$ 0,00", COR_VERDE),
            ("Faturamento Hoje", "R$ 0,00", COR_AZUL),
            ("Ticket Medio", "R$ 0,00", COR_AMARELO),
            ("Mensalistas Ativos", "0", COR_ROXO),
            ("Faturamento Mes", "R$ 0,00", COR_ROSA)
        ]
        
        for i, (label, valor_default, cor) in enumerate(labels):
            card = create_card(self.stats_frame)
            card.grid(row=0, column=i, sticky="nsew", padx=5)
            
            ctk.CTkLabel(card, text=label, font=("Segoe UI", 10), text_color=COR_TEXTO_SECUNDARIO).pack(pady=(10, 0))
            lbl_valor = ctk.CTkLabel(card, text=valor_default, font=("Segoe UI", 22, "bold"),
                                     text_color=cor)
            lbl_valor.pack(pady=(0, 10))
            self.stats[label] = lbl_valor

        # ==========================================================
        # GRAFICOS (2x2)
        # ==========================================================
        self.graphs_main_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.graphs_main_frame.pack(fill="both", expand=True, padx=30, pady=10)
        self.graphs_main_frame.grid_columnconfigure(0, weight=1)
        self.graphs_main_frame.grid_columnconfigure(1, weight=1)
        self.graphs_main_frame.grid_rowconfigure(0, weight=1)
        self.graphs_main_frame.grid_rowconfigure(1, weight=1)

        self.graphs = {}
        
        # Grafico 1: Desempenho por Barbeiro
        self.graphs['barbeiros'] = self._criar_grafico(
            self.graphs_main_frame, 
            "Desempenho por Barbeiro", 
            0, 0
        )
        
        # Grafico 2: Faturamento Diario
        self.graphs['semana'] = self._criar_grafico(
            self.graphs_main_frame, 
            "Faturamento Diario", 
            0, 1
        )
        
        # Grafico 3: Formas de Pagamento
        self.graphs['pagamentos'] = self._criar_grafico(
            self.graphs_main_frame, 
            "Formas de Pagamento", 
            1, 0
        )
        
        # Grafico 4: Progresso de Metas
        self.graphs['metas'] = self._criar_grafico(
            self.graphs_main_frame, 
            "Progresso de Metas", 
            1, 1
        )

        # ==========================================================
        # INICIALIZACAO E AUTO-UPDATE
        # ==========================================================
        self.load_data()
        self._start_auto_update()

    def _criar_grafico(self, parent, titulo, row, col):
        """Cria um container para grafico"""
        frame = create_card(parent)
        frame.grid(row=row, column=col, sticky="nsew", padx=5, pady=5)
        
        ctk.CTkLabel(frame, text=titulo, font=("Segoe UI", 13, "bold"),
                     text_color=COR_TEXTO).pack(anchor="w", padx=15, pady=5)
        
        canvas_frame = ctk.CTkFrame(frame, fg_color="transparent")
        canvas_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        return canvas_frame

    def _start_auto_update(self):
        """Inicia a atualizacao automatica"""
        if self.auto_update:
            self._refresh_after_id = self.after(
                self.update_interval, self._refresh_data
            )

    def _refresh_data(self):
        self._refresh_after_id = None
        if self.auto_update:
            self.load_data()
            self._start_auto_update()

    # ==========================================================
    # CARREGAR DADOS
    # ==========================================================
    def load_data(self):
        try:
            start_str = self.entry_inicio.get()
            end_str = self.entry_fim.get()
            start = datetime.strptime(start_str, "%Y-%m-%d").date()
            end = datetime.strptime(end_str, "%Y-%m-%d").date()
        except ValueError:
            hoje = datetime.now().date()
            start = hoje.replace(day=1)
            end = hoje
            self.entry_inicio.delete(0, 'end')
            self.entry_inicio.insert(0, start.strftime("%Y-%m-%d"))
            self.entry_fim.delete(0, 'end')
            self.entry_fim.insert(0, end.strftime("%Y-%m-%d"))

        hoje = datetime.now().date()
        inicio_mes = hoje.replace(day=1)
        hoje_str = hoje.isoformat()
        
        try:
            META_MENSAL = float(get_config('meta_mensal', META_MENSAL_PADRAO))
        except ValueError:
            META_MENSAL = META_MENSAL_PADRAO

        conn = get_connection()
        cursor = conn.cursor()

        # ==========================================================
        # CALCULOS FINANCEIROS
        # ==========================================================
        
        # Faturamento Periodo
        cursor.execute('SELECT SUM(valor_cobrado_total) FROM atendimentos WHERE ativo = 1 AND date(data) BETWEEN date(?) AND date(?)',
                       (start.isoformat(), end.isoformat()))
        fat_atend_periodo = cursor.fetchone()[0] or 0.0
        cursor.execute('SELECT SUM(p.preco) FROM clientes_planos cp JOIN planos p ON cp.plano_id = p.id WHERE date(cp.data_contratacao) BETWEEN date(?) AND date(?)', 
                       (start.isoformat(), end.isoformat()))
        fat_planos_periodo = cursor.fetchone()[0] or 0.0
        self.stats["Faturamento Periodo"].configure(text=f"R$ {fat_atend_periodo + fat_planos_periodo:.2f}")

        # Faturamento Hoje
        cursor.execute('SELECT SUM(valor_cobrado_total) FROM atendimentos WHERE ativo = 1 AND date(data) = ?', (hoje_str,))
        fat_atend_hoje = cursor.fetchone()[0] or 0.0
        cursor.execute('SELECT SUM(p.preco) FROM clientes_planos cp JOIN planos p ON cp.plano_id = p.id WHERE date(cp.data_contratacao) = ?', (hoje_str,))
        fat_planos_hoje = cursor.fetchone()[0] or 0.0
        self.stats["Faturamento Hoje"].configure(text=f"R$ {fat_atend_hoje + fat_planos_hoje:.2f}")

        # Faturamento Mes
        cursor.execute('SELECT SUM(valor_cobrado_total) FROM atendimentos WHERE ativo = 1 AND date(data) BETWEEN date(?) AND date(?)',
                       (inicio_mes.isoformat(), hoje_str))
        fat_atend_mes = cursor.fetchone()[0] or 0.0
        cursor.execute('SELECT SUM(p.preco) FROM clientes_planos cp JOIN planos p ON cp.plano_id = p.id WHERE date(cp.data_contratacao) BETWEEN date(?) AND date(?)', 
                       (inicio_mes.isoformat(), hoje_str))
        fat_planos_mes = cursor.fetchone()[0] or 0.0
        self.stats["Faturamento Mes"].configure(text=f"R$ {fat_atend_mes + fat_planos_mes:.2f}")

        # Ticket Medio
        cursor.execute('SELECT COUNT(*), SUM(valor_cobrado_total) FROM atendimentos WHERE ativo = 1 AND date(data) BETWEEN date(?) AND date(?)',
                       (start.isoformat(), end.isoformat()))
        qtd, fat = cursor.fetchone()
        ticket = (fat / qtd) if qtd > 0 else 0.0
        self.stats["Ticket Medio"].configure(text=f"R$ {ticket:.2f}")

        # Mensalistas Ativos
        cursor.execute('SELECT COUNT(*) FROM clientes_planos WHERE status = "Ativo" AND usos_restantes > 0')
        self.stats["Mensalistas Ativos"].configure(text=str(cursor.fetchone()[0] or 0))

        # ==========================================================
        # DADOS PARA GRAFICOS
        # ==========================================================
        
        # 1. Desempenho por Barbeiro
        cursor.execute('''
            SELECT b.nome, COUNT(a.id) as total 
            FROM barbeiros b 
            LEFT JOIN atendimentos a ON b.id = a.barbeiro_atendeu_id AND a.ativo = 1 AND date(a.data) BETWEEN date(?) AND date(?)
            GROUP BY b.id
            ORDER BY total DESC
        ''', (start.isoformat(), end.isoformat()))
        dados_barbeiros = cursor.fetchall()
        
        # 2. Faturamento Diario
        inicio_semana = hoje - timedelta(days=hoje.weekday())
        dias_semana = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sab", "Dom"]
        fim_semana = inicio_semana + timedelta(days=6)
        cursor.execute(
            """
            SELECT date(data), COALESCE(SUM(valor_cobrado_total), 0)
            FROM atendimentos
            WHERE ativo = 1 AND date(data) BETWEEN date(?) AND date(?)
            GROUP BY date(data)
            """,
            (inicio_semana.isoformat(), fim_semana.isoformat()),
        )
        valores_semana = dict(cursor.fetchall())
        fat_semana = [
            valores_semana.get((inicio_semana + timedelta(days=i)).isoformat(), 0.0)
            for i in range(7)
        ]

        # 3. Formas de Pagamento
        formas_fixas = ["PIX", "Dinheiro", "Debito", "Credito", "Assinatura"]
        dados_formas = []
        for forma in formas_fixas:
            if forma == "Assinatura":
                cursor.execute('''
                    SELECT SUM(p.preco)
                    FROM clientes_planos cp
                    JOIN planos p ON cp.plano_id = p.id
                    WHERE date(cp.data_contratacao) BETWEEN date(?) AND date(?)
                ''', (start.isoformat(), end.isoformat()))
            else:
                cursor.execute('''
                    SELECT SUM(p.valor) 
                    FROM pagamentos p
                    JOIN atendimentos a ON p.atendimento_id = a.id
                    WHERE a.ativo = 1 AND p.forma = ? AND date(a.data) BETWEEN date(?) AND date(?)
                ''', (forma, start.isoformat(), end.isoformat()))
            dados_formas.append((forma, cursor.fetchone()[0] or 0.0))
        
        conn.close()

        # ==========================================================
        # GERAR GRAFICOS
        # ==========================================================
        self._plot_barber_chart(dados_barbeiros)
        self._plot_weekly_chart(dias_semana, fat_semana)
        self._plot_payment_chart(dados_formas)
        self._plot_metas(fat_atend_mes + fat_planos_mes, fat_atend_hoje + fat_planos_hoje, META_MENSAL)

    # ==========================================================
    # GRAFICO 1: DESEMPENHO POR BARBEIRO
    # ==========================================================
    def _plot_barber_chart(self, data):
        for widget in self.graphs['barbeiros'].winfo_children():
            widget.destroy()
            
        if not data:
            return
            
        fig, ax = plt.subplots(figsize=(5, 3.2), dpi=100)
        fig.patch.set_facecolor(COR_CARD)
        ax.set_facecolor(COR_CARD)
        
        nomes = [row[0] for row in data]
        valores = [row[1] for row in data]
        cores = CORES_GRAFICOS['barbeiros'][:len(nomes)]
        
        bars = ax.bar(nomes, valores, color=cores, edgecolor='white', linewidth=1, alpha=0.8)
        
        for bar, valor in zip(bars, valores):
            if valor > 0:
                ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5, 
                       str(valor), ha='center', va='bottom', color='white', fontsize=10, fontweight='bold')
        
        ax.set_ylim(0, max(max(valores) * 1.2, 1) if valores else 1)
        ax.tick_params(axis='x', colors='white', labelsize=10)
        ax.tick_params(axis='y', colors='white', labelsize=9)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['left'].set_color(COR_BORDA)
        ax.spines['bottom'].set_color(COR_BORDA)
        ax.grid(axis='y', color=COR_BORDA, linestyle='--', alpha=0.3)
        
        plt.tight_layout()
        canvas = FigureCanvasTkAgg(fig, master=self.graphs['barbeiros'])
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        plt.close(fig)

    # ==========================================================
    # GRAFICO 2: FATURAMENTO DIARIO
    # ==========================================================
    def _plot_weekly_chart(self, dias, valores):
        for widget in self.graphs['semana'].winfo_children():
            widget.destroy()
            
        if not dias:
            return
            
        fig, ax = plt.subplots(figsize=(5, 3.2), dpi=100)
        fig.patch.set_facecolor(COR_CARD)
        ax.set_facecolor(COR_CARD)
        
        cores = [COR_AZUL_GRAFICO if v > 0 else COR_CINZA for v in valores]
        bars = ax.bar(dias, valores, color=cores, edgecolor='white', linewidth=1, alpha=0.8)
        
        for bar, valor in zip(bars, valores):
            if valor > 0:
                ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5, 
                       f'R${valor:.0f}', ha='center', va='bottom', color='white', fontsize=8)
        
        ax.set_ylim(0, max(max(valores) * 1.3, 1) if valores else 1)
        ax.tick_params(axis='x', colors='white', labelsize=10)
        ax.tick_params(axis='y', colors='white', labelsize=9)
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.spines['left'].set_color(COR_BORDA)
        ax.spines['bottom'].set_color(COR_BORDA)
        ax.grid(axis='y', color=COR_BORDA, linestyle='--', alpha=0.3)
        
        plt.tight_layout()
        canvas = FigureCanvasTkAgg(fig, master=self.graphs['semana'])
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        plt.close(fig)

    # ==========================================================
    # GRAFICO 3: FORMAS DE PAGAMENTO (CORRIGIDO)
    # ==========================================================
    def _plot_payment_chart(self, data):
        for widget in self.graphs['pagamentos'].winfo_children():
            widget.destroy()
            
        if not data:
            return
            
        fig, ax = plt.subplots(figsize=(5, 3.2), dpi=100)
        fig.patch.set_facecolor(COR_CARD)
        ax.set_facecolor(COR_CARD)
        
        formas = [row[0] for row in data]
        valores = [row[1] for row in data]
        cores = CORES_GRAFICOS['pagamentos']
        
        total = sum(valores)
        if total > 0:
            # Remove valores zero para não aparecerem no gráfico
            dados_filtrados = [(f, v) for f, v in zip(formas, valores) if v > 0]
            if not dados_filtrados:
                ax.text(0.5, 0.5, 'Sem dados', ha='center', va='center', 
                       color=COR_TEXTO_DISCRETO, fontsize=12, transform=ax.transAxes)
            else:
                formas_filtradas, valores_filtrados = zip(*dados_filtrados)
                cores_filtradas = cores[:len(formas_filtradas)]
                
                # Cria gráfico de pizza
                wedges, texts, autotexts = ax.pie(
                    valores_filtrados, 
                    labels=formas_filtradas, 
                    autopct=lambda pct: f'{pct:.0f}%' if pct > 0 else '',
                    colors=cores_filtradas, 
                    startangle=90,
                    textprops={'color': 'white', 'fontsize': 9, 'weight': 'bold'},
                    wedgeprops={'edgecolor': COR_CARD, 'linewidth': 2}
                )
                
                # Ajusta posição das legendas para não sobrepor
                for text in texts:
                    text.set_fontsize(10)
                    text.set_color('white')
                
                # Círculo central para efeito donut
                centre_circle = plt.Circle((0, 0), 0.70, fc=COR_CARD)
                ax.add_artist(centre_circle)
                
                # Total central
                ax.text(0, 0, f'R${total:.0f}', ha='center', va='center', 
                       color='white', fontsize=12, fontweight='bold')
        else:
            ax.text(0.5, 0.5, 'Sem dados', ha='center', va='center', 
                   color=COR_TEXTO_DISCRETO, fontsize=12, transform=ax.transAxes)
        
        ax.axis('equal')
        
        plt.tight_layout()
        canvas = FigureCanvasTkAgg(fig, master=self.graphs['pagamentos'])
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        plt.close(fig)

    # ==========================================================
    # GRAFICO 4: PROGRESSO DE METAS
    # ==========================================================
    def _plot_metas(self, fat_mes_total, fat_hoje_total, meta_mensal):
        for widget in self.graphs['metas'].winfo_children():
            widget.destroy()
            
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(5, 3.2), dpi=100)
        fig.patch.set_facecolor(COR_CARD)
        
        hoje = datetime.now().date()
        inicio_mes = hoje.replace(day=1)
        
        # Meta Mensal
        pct_mes = min(100, (fat_mes_total / meta_mensal) * 100)
        cor_mes = COR_VERDE if pct_mes >= 100 else (COR_AMARELO if pct_mes > 50 else COR_VERMELHO)
        
        ax1.set_facecolor(COR_CARD)
        ax1.set_title('Meta Mensal', color='white', fontsize=11, fontweight='bold')
        
        ax1.barh([''], [pct_mes], color=cor_mes, height=0.5, alpha=0.8)
        ax1.barh([''], [100 - pct_mes], left=[pct_mes], color=COR_CINZA_GRAFICO, height=0.5)
        ax1.text(50, 0, f'{pct_mes:.0f}%', ha='center', va='center', 
                color='white', fontsize=14, fontweight='bold')
        ax1.text(50, -0.3, f'R$ {fat_mes_total:.0f} / R$ {meta_mensal:.0f}', 
                ha='center', va='center', color=COR_TEXTO_SECUNDARIO, fontsize=8)
        ax1.set_xlim(0, 100)
        ax1.set_ylim(-0.5, 0.5)
        ax1.set_xticks([])
        ax1.set_yticks([])
        for spine in ax1.spines.values():
            spine.set_visible(False)
        
        # Meta Hoje
        peso_total_mes = 0
        dia = inicio_mes
        while dia.month == hoje.month:
            weekday = dia.weekday()
            peso_total_mes += 2.0 if weekday == 5 else (0.0 if weekday == 6 else 1.0)
            dia += timedelta(days=1)
        
        peso_hoje = 2.0 if hoje.weekday() == 5 else (0.0 if hoje.weekday() == 6 else 1.0)
        if peso_hoje > 0 and peso_total_mes > 0:
            meta_dia = (meta_mensal / peso_total_mes) * peso_hoje
            pct_hoje = min(100, (fat_hoje_total / meta_dia) * 100)
            cor_hoje = COR_VERDE if pct_hoje >= 100 else (COR_AZUL if pct_hoje > 30 else COR_CINZA_GRAFICO)
            label_hoje = f'R$ {fat_hoje_total:.0f}'
        else:
            pct_hoje = 0
            cor_hoje = COR_CINZA_GRAFICO
            label_hoje = 'Fechado'
        
        ax2.set_facecolor(COR_CARD)
        ax2.set_title('Meta Hoje', color='white', fontsize=11, fontweight='bold')
        
        ax2.barh([''], [pct_hoje], color=cor_hoje, height=0.5, alpha=0.8)
        ax2.barh([''], [100 - pct_hoje], left=[pct_hoje], color=COR_CINZA_GRAFICO, height=0.5)
        ax2.text(50, 0, f'{pct_hoje:.0f}%' if pct_hoje > 0 else '0%', 
                ha='center', va='center', color='white', fontsize=14, fontweight='bold')
        ax2.text(50, -0.3, label_hoje, ha='center', va='center', color=COR_TEXTO_SECUNDARIO, fontsize=8)
        ax2.set_xlim(0, 100)
        ax2.set_ylim(-0.5, 0.5)
        ax2.set_xticks([])
        ax2.set_yticks([])
        for spine in ax2.spines.values():
            spine.set_visible(False)
        
        plt.tight_layout()
        canvas = FigureCanvasTkAgg(fig, master=self.graphs['metas'])
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        plt.close(fig)

    # ==========================================================
    # VOLTAR
    # ==========================================================
    def go_back(self):
        from screens.home_screen import HomeScreen
        self.master.show_screen(HomeScreen)

    def destroy(self):
        self.auto_update = False
        if getattr(self, "_refresh_after_id", None):
            self.after_cancel(self._refresh_after_id)
            self._refresh_after_id = None
        super().destroy()
