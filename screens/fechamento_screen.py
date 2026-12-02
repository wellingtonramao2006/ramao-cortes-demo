import customtkinter as ctk
from database.sqlite_compat import sqlite3
from database.db_manager import (
    cancel_attendance,
    get_connection,
    update_attendance_amount,
)
from datetime import datetime
import os
from tkinter import filedialog, messagebox

from screens.theme import *
from utils.admin_auth import verify_admin_pin
from decimal import Decimal, InvalidOperation

class FechamentoScreen(ctk.CTkFrame):
    SCREEN_KEY = "fechamento"

    def __init__(self, master):
        super().__init__(master)
        self.master = master
        self.configure(fg_color=COR_FUNDO)
        self.edit_mode = False
        self.current_date_str = datetime.now().strftime("%Y-%m-%d")
        
        # ==========================================================
        # TOPO (Título e Filtro)
        # ==========================================================
        top_frame, right_top = create_page_header(
            self, "Fechamento do dia", "Resumo e conferência das movimentações"
        )
        top_frame.pack(fill="x", padx=30, pady=(20, 10))
        
        self.btn_edit = ctk.CTkButton(right_top, text="✏️ Corrigir", width=80, fg_color=COR_CINZA_BOTAO, hover_color=COR_TEXTO_DISCRETO, command=self.toggle_edit_mode)
        self.btn_edit.pack(side="left", padx=5)
        
        date_frame = ctk.CTkFrame(right_top, fg_color="transparent")
        date_frame.pack(side="left", padx=10)
        ctk.CTkLabel(date_frame, text="Data:", text_color=COR_TEXTO_SECUNDARIO, font=("Segoe UI", 11)).pack(side="left", padx=5)
        self.entry_data = ctk.CTkEntry(date_frame, width=120, fg_color=COR_CARD, border_color=COR_BORDA)
        self.entry_data.insert(0, self.current_date_str)
        self.entry_data.pack(side="left", padx=5)
        
        ctk.CTkButton(right_top, text="Carregar", fg_color=COR_CINZA_BOTAO, hover_color=COR_TEXTO_DISCRETO, width=80, command=self.load_data).pack(side="left", padx=5)
        
        self.btn_voltar = create_button(
            right_top, "Voltar", self.go_back, width=80
        )
        self.btn_voltar.pack(side="right", padx=10)

        # ==========================================================
        # CONTEÚDO PRINCIPAL
        # ==========================================================
        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.pack(fill="both", expand=True, padx=30, pady=10)
        self.content_frame.grid_columnconfigure(0, weight=2)
        self.content_frame.grid_columnconfigure(1, weight=1)
        self.content_frame.grid_rowconfigure(0, weight=1)

        # Coluna Esquerda: Extrato
        self.left_card = create_card(self.content_frame)
        self.left_card.grid(row=0, column=0, sticky="nsew", padx=5, pady=5)
        ctk.CTkLabel(self.left_card, text="EXTRATO DE ATENDIMENTOS E PLANOS", font=("Segoe UI", 14, "bold"), text_color=COR_TEXTO).pack(anchor="w", padx=20, pady=(15, 5))
        self.extrato_container = ctk.CTkScrollableFrame(self.left_card, fg_color="transparent")
        self.extrato_container.pack(fill="both", expand=True, padx=15, pady=10)

        # Coluna Direita: Resumo
        self.right_card = create_card(self.content_frame)
        self.right_card.grid(row=0, column=1, sticky="nsew", padx=5, pady=5)
        ctk.CTkLabel(self.right_card, text="RESUMO DO DIA", font=("Segoe UI", 14, "bold"), text_color=COR_TEXTO).pack(anchor="w", padx=20, pady=(15, 5))
        
        self.confirm_frame = ctk.CTkFrame(self.right_card, fg_color="transparent")
        self.confirm_frame.pack(fill="x", padx=20, pady=5)
        
        self.lbl_pix_destaque = ctk.CTkLabel(self.confirm_frame, text="PIX: R$ 0,00", font=("Segoe UI", 20, "bold"), text_color=COR_AZUL)
        self.lbl_pix_destaque.pack(side="left", padx=10)
        
        self.lbl_dinheiro_destaque = ctk.CTkLabel(self.confirm_frame, text="Dinheiro: R$ 0,00", font=("Segoe UI", 20, "bold"), text_color=COR_VERDE)
        self.lbl_dinheiro_destaque.pack(side="left", padx=10)
        
        ctk.CTkFrame(self.right_card, fg_color=COR_BORDA, height=1).pack(fill="x", padx=20, pady=5)

        self.resumo_container = ctk.CTkFrame(self.right_card, fg_color="transparent")
        self.resumo_container.pack(fill="both", expand=True, padx=20, pady=5)

        # ==========================================================
        # RODAPÉ
        # ==========================================================
        footer_frame = ctk.CTkFrame(self, fg_color="transparent")
        footer_frame.pack(fill="x", padx=30, pady=(0, 20))
        
        self.lbl_total_geral = ctk.CTkLabel(footer_frame, text="TOTAL GERAL: R$ 0,00", font=("Segoe UI", 20, "bold"), text_color=COR_VERDE)
        self.lbl_total_geral.pack(side="left")
        
        self.btn_export = ctk.CTkButton(footer_frame, text="📄 Exportar Resumo", fg_color=COR_CINZA_BOTAO, hover_color=COR_TEXTO_DISCRETO, width=130, command=self.abrir_dialogo_export)
        self.btn_export.pack(side="right", padx=10)
        
        self.btn_fechar_dia = ctk.CTkButton(footer_frame, text="FECHAR DIA", fg_color=COR_VERMELHO, hover_color=COR_HOVER_VERMELHO, width=150, height=40, font=("Segoe UI", 14, "bold"), command=self.fechar_dia)
        self.btn_fechar_dia.pack(side="right")

        self.toast_label = ctk.CTkLabel(self, text="", fg_color=COR_CARD, corner_radius=10, padx=20, pady=10, border_width=1, border_color=COR_BORDA)
        self.toast_label.place(relx=0.5, rely=0.1, anchor="center")
        self.toast_label.place_forget()

        self.load_data()

    def toggle_edit_mode(self):
        modal = ctk.CTkToplevel(self)
        modal.title("Acesso de Correção")
        modal.geometry("300x200")
        modal.attributes("-topmost", True)
        modal.grab_set()
        
        ctk.CTkLabel(modal, text="Digite o PIN do administrador para corrigir:", font=("Segoe UI", 14)).pack(pady=20)
        entry_senha = ctk.CTkEntry(modal, placeholder_text="PIN", show="*")
        entry_senha.pack(pady=10)
        
        def check_pass():
            if verify_admin_pin(entry_senha.get()):
                modal.destroy()
                self.edit_mode = True
                self.btn_edit.configure(fg_color=COR_VERDE, text="✏️ Ativo")
                self.load_data()
            else:
                self.show_toast(
                    "PIN incorreto ou não configurado em Configurações.", COR_ERRO
                )
                
        ctk.CTkButton(modal, text="Confirmar", fg_color=COR_VERMELHO, command=check_pass).pack(pady=10)

    def load_data(self):
        for widget in self.extrato_container.winfo_children(): widget.destroy()
        for widget in self.resumo_container.winfo_children(): widget.destroy()
            
        data_str = self.entry_data.get()
        self.current_date_str = data_str
        conn = get_connection()
        cursor = conn.cursor()
        
        total_geral = 0.0
        valor_pix = 0.0
        valor_dinheiro = 0.0

        # 1. CARREGAR ATENDIMENTOS
        cursor.execute('''
            SELECT a.id, a.data, b.nome as barbeiro, a.valor_cobrado_total, a.cliente_id,
                   c.nome as cliente_nome
            FROM atendimentos a
            JOIN barbeiros b ON a.barbeiro_atendeu_id = b.id
            LEFT JOIN clientes c ON a.cliente_id = c.id
            WHERE a.ativo = 1 AND date(a.data) = ?
            ORDER BY a.id DESC
        ''', (data_str,))
        atendimentos = cursor.fetchall()
        
        # 2. CARREGAR PLANOS CONTRATADOS NO DIA
        cursor.execute('''
            SELECT cp.id, c.nome as cliente, p.nome as plano, p.preco, cp.data_contratacao
            FROM clientes_planos cp
            JOIN clientes c ON cp.cliente_id = c.id
            JOIN planos p ON cp.plano_id = p.id
            WHERE date(cp.data_contratacao) = ?
            ORDER BY cp.id DESC
        ''', (data_str,))
        planos_contratados = cursor.fetchall()
        
        if not atendimentos and not planos_contratados:
            create_empty_state(
                self.extrato_container,
                "Sem movimentações neste dia",
                "Atendimentos e planos registrados aparecerão neste extrato.",
            ).pack(fill="x", padx=12, pady=16)
        else:
            for item in atendimentos:
                id_atend, data, barbeiro, valor, cliente_id, cliente_nome = item
                
                cursor.execute('''
                    SELECT s.nome, COUNT(s.id) as qtd
                    FROM atendimento_servicos a_s
                    JOIN servicos s ON a_s.servico_id = s.id
                    WHERE a_s.atendimento_id = ?
                    GROUP BY s.id
                ''', (id_atend,))
                servicos = cursor.fetchall()
                str_servicos = []
                for s_nome, qtd in servicos:
                    if qtd > 1:
                        str_servicos.append(f"({qtd}x) {s_nome}")
                    else:
                        str_servicos.append(s_nome)
                str_servicos_final = ", ".join(str_servicos)

                cursor.execute('''
                    SELECT forma, SUM(valor) as total_pago
                    FROM pagamentos
                    WHERE atendimento_id = ?
                    GROUP BY forma
                ''', (id_atend,))
                pagamentos = cursor.fetchall()
                str_pagamentos = []
                for forma, total_pago in pagamentos:
                    total_geral += total_pago
                    if forma == "PIX": valor_pix += total_pago
                    elif forma == "Dinheiro": valor_dinheiro += total_pago
                    str_pagamentos.append(f"{forma}: R${total_pago:.2f}")
                str_pagamentos_final = " | ".join(str_pagamentos)
                
                row = create_card(
                    self.extrato_container,
                    fg_color=COR_CARD_ELEVADO,
                    corner_radius=RAIO_CONTROLE,
                    border_width=0,
                )
                row.pack(fill="x", pady=3)
                
                info_col = ctk.CTkFrame(row, fg_color="transparent")
                info_col.pack(side="left", padx=10, pady=5, fill="x", expand=True)
                
                if cliente_nome:
                    ctk.CTkLabel(info_col, text=cliente_nome, font=("Segoe UI", 15, "bold"), text_color=COR_TEXTO, anchor="w").pack(anchor="w")
                else:
                    ctk.CTkLabel(info_col, text=f"Atendimento #{id_atend}", font=("Segoe UI", 15, "bold"), text_color=COR_TEXTO_SECUNDARIO, anchor="w").pack(anchor="w")
                
                sub_info = ctk.CTkFrame(info_col, fg_color="transparent")
                sub_info.pack(anchor="w", pady=(2, 5))
                hora_formatada = "00:00"
                try:
                    dt_obj = datetime.strptime(data, "%Y-%m-%d %H:%M:%S")
                    hora_formatada = dt_obj.strftime("%H:%M")
                except:
                    pass
                ctk.CTkLabel(sub_info, text=f"👤 {barbeiro}", font=("Segoe UI", 11), text_color=COR_TEXTO_SECUNDARIO).pack(side="left")
                ctk.CTkLabel(sub_info, text=f"🕒 {hora_formatada}", font=("Segoe UI", 11), text_color=COR_TEXTO_SECUNDARIO).pack(side="left", padx=15)
                ctk.CTkLabel(info_col, text=str_servicos_final, font=("Segoe UI", 12), text_color=COR_TEXTO, anchor="w").pack(anchor="w")
                
                val_col = ctk.CTkFrame(row, fg_color="transparent")
                val_col.pack(side="right", padx=10, pady=5)
                if valor == 0 and cliente_id is not None:
                    ctk.CTkLabel(val_col, text="🟢 Mensalista", font=("Segoe UI", 14, "bold"), text_color=COR_VERDE).pack(anchor="e")
                else:
                    ctk.CTkLabel(val_col, text=f"R$ {valor:.2f}", font=("Segoe UI", 16, "bold"), text_color=COR_VERDE).pack(anchor="e")
                ctk.CTkLabel(val_col, text=f"{str_pagamentos_final}", font=("Segoe UI", 11), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="e")
                
                if self.edit_mode:
                    btn_row = ctk.CTkFrame(row, fg_color="transparent")
                    btn_row.pack(side="right", padx=5, pady=5)
                    btn_edit = ctk.CTkButton(btn_row, text="Editar Valor", width=90, fg_color=COR_AMARELO, hover_color=COR_HOVER_AMARELO, 
                                              command=lambda i=id_atend, v=valor: self.edit_value(i, v))
                    btn_edit.pack(side="left", padx=2)
                    btn_del = ctk.CTkButton(btn_row, text="Anular", width=70, fg_color=COR_VERMELHO, hover_color=COR_ERRO,
                                            command=lambda i=id_atend: self.delete_attendance(i))
                    btn_del.pack(side="left", padx=2)

            for item in planos_contratados:
                cp_id, cliente, plano, preco, data = item
                total_geral += preco
                row = create_card(
                    self.extrato_container,
                    fg_color=COR_CARD_ELEVADO,
                    corner_radius=RAIO_CONTROLE,
                    border_width=0,
                )
                row.pack(fill="x", pady=3)
                info_col = ctk.CTkFrame(row, fg_color="transparent")
                info_col.pack(side="left", padx=10, pady=5, fill="x", expand=True)
                ctk.CTkLabel(info_col, text=cliente, font=("Segoe UI", 15, "bold"), text_color=COR_TEXTO, anchor="w").pack(anchor="w")
                sub_info = ctk.CTkFrame(info_col, fg_color="transparent")
                sub_info.pack(anchor="w", pady=(2, 5))
                ctk.CTkLabel(sub_info, text=f"📋 Novo Contrato: {plano}", font=("Segoe UI", 11), text_color=COR_AZUL).pack(side="left")
                val_col = ctk.CTkFrame(row, fg_color="transparent")
                val_col.pack(side="right", padx=10, pady=5)
                ctk.CTkLabel(val_col, text=f"R$ {preco:.2f}", font=("Segoe UI", 16, "bold"), text_color=COR_VERDE).pack(anchor="e")
                ctk.CTkLabel(val_col, text="Contrato assinado", font=("Segoe UI", 11), text_color=COR_TEXTO_SECUNDARIO).pack(anchor="e")
                if self.edit_mode:
                    btn_row = ctk.CTkFrame(row, fg_color="transparent")
                    btn_row.pack(side="right", padx=10, pady=5)
                    btn_edit = ctk.CTkButton(btn_row, text="Editar Plano", width=90, fg_color=COR_AZUL, hover_color=COR_HOVER_AZUL, 
                                              command=lambda c=cp_id, p=preco: self.edit_plan(c, p))
                    btn_edit.pack(side="left", padx=2)
                    btn_del = ctk.CTkButton(btn_row, text="Cancelar", width=70, fg_color=COR_VERMELHO, hover_color=COR_ERRO,
                                            command=lambda c=cp_id: self.delete_plan(c))
                    btn_del.pack(side="left", padx=2)

        # 3. CARREGAR RESUMO E CONFERÊNCIA
        self.lbl_pix_destaque.configure(text=f"PIX: R$ {valor_pix:.2f}")
        self.lbl_dinheiro_destaque.configure(text=f"Dinheiro: R$ {valor_dinheiro:.2f}")
        
        ctk.CTkLabel(self.resumo_container, text="TOTAIS POR PAGAMENTO", font=("Segoe UI", 12, "bold"), text_color=COR_TEXTO).pack(anchor="w", pady=(0, 5))
        cursor.execute('''
            SELECT forma, SUM(valor) 
            FROM pagamentos p
            JOIN atendimentos a ON p.atendimento_id = a.id
            WHERE a.ativo = 1 AND date(a.data) = ?
            GROUP BY forma
        ''', (data_str,))
        dados_formas = cursor.fetchall()
        for forma, valor in dados_formas:
            row = ctk.CTkFrame(self.resumo_container, fg_color="transparent")
            row.pack(fill="x", pady=2)
            ctk.CTkLabel(row, text=forma, font=("Segoe UI", 11), text_color=COR_TEXTO).pack(side="left")
            ctk.CTkLabel(row, text=f"R$ {valor:.2f}", font=("Segoe UI", 11, "bold"), text_color=COR_TEXTO_SECUNDARIO).pack(side="right")
        
        ctk.CTkFrame(self.resumo_container, fg_color=COR_BORDA, height=1).pack(fill="x", pady=10)

        ctk.CTkLabel(self.resumo_container, text="TOTAIS POR BARBEIRO", font=("Segoe UI", 12, "bold"), text_color=COR_TEXTO).pack(anchor="w", pady=(0, 5))
        cursor.execute('''
            SELECT b.nome, SUM(a.valor_cobrado_total)
            FROM atendimentos a
            JOIN barbeiros b ON a.barbeiro_cobrou_id = b.id
            WHERE a.ativo = 1 AND date(a.data) = ?
            GROUP BY b.id
        ''', (data_str,))
        dados_barbeiros = cursor.fetchall()
        for nome, valor in dados_barbeiros:
            row = ctk.CTkFrame(self.resumo_container, fg_color="transparent")
            row.pack(fill="x", pady=2)
            ctk.CTkLabel(row, text=nome, font=("Segoe UI", 11), text_color=COR_TEXTO).pack(side="left")
            ctk.CTkLabel(row, text=f"R$ {valor:.2f}", font=("Segoe UI", 11, "bold"), text_color=COR_TEXTO_SECUNDARIO).pack(side="right")
            
        conn.close()
        self.lbl_total_geral.configure(text=f"TOTAL GERAL: R$ {total_geral:.2f}")

    # ==========================================================
    # FUNÇÕES DE EDIÇÃO E EXPORTAÇÃO
    # ==========================================================
    def edit_value(self, id_atendimento, valor_atual):
        modal = ctk.CTkToplevel(self)
        modal.title("Editar Valor")
        modal.geometry("250x180")
        modal.attributes("-topmost", True)
        modal.grab_set()
        ctk.CTkLabel(modal, text="Novo Valor (R$):", font=("Segoe UI", 12)).pack(pady=15)
        entry_valor = ctk.CTkEntry(modal, placeholder_text="Ex: 50.00")
        entry_valor.insert(0, f"{valor_atual:.2f}")
        entry_valor.pack(pady=10)
        def save_edit():
            try:
                novo_valor = Decimal(entry_valor.get().strip().replace(",", "."))
                if not novo_valor.is_finite():
                    raise ValueError("Informe um valor válido.")
                update_attendance_amount(id_atendimento, novo_valor)
                modal.destroy()
                self.show_toast(f"Atendimento atualizado para R${novo_valor:.2f}", COR_VERDE)
                self.load_data()
            except (InvalidOperation, ValueError, sqlite3.Error) as error:
                self.show_toast(str(error), COR_ERRO)
        ctk.CTkButton(modal, text="Salvar", fg_color=COR_VERDE, command=save_edit).pack(pady=10)

    def delete_attendance(self, id_atendimento):
        confirm = ctk.CTkToplevel(self)
        confirm.title("Confirmar Exclusão")
        confirm.geometry("360x260")
        confirm.attributes("-topmost", True)
        confirm.grab_set()
        ctk.CTkLabel(
            confirm,
            text=f"Anular atendimento #{id_atendimento}?\nO histórico financeiro será preservado.",
            font=("Segoe UI", 12),
        ).pack(pady=(15, 5))
        ctk.CTkLabel(
            confirm, text="Motivo da anulação", text_color=COR_TEXTO_SECUNDARIO
        ).pack(anchor="w", padx=20)
        reason = ctk.CTkTextbox(confirm, height=70)
        reason.pack(fill="x", padx=20, pady=8)

        def confirm_delete():
            detail = reason.get("1.0", "end").strip()
            try:
                cancel_attendance(id_atendimento, detail)
                confirm.destroy()
                self.show_toast("Atendimento anulado; histórico preservado.", COR_VERDE)
                self.load_data()
            except (ValueError, sqlite3.Error) as error:
                self.show_toast(str(error), COR_ERRO)
        btn_frame = ctk.CTkFrame(confirm, fg_color="transparent")
        btn_frame.pack(pady=10)
        ctk.CTkButton(btn_frame, text="Anular", fg_color=COR_VERMELHO, command=confirm_delete).pack(side="left", padx=10)
        ctk.CTkButton(btn_frame, text="Cancelar", fg_color=COR_CINZA_BOTAO, command=confirm.destroy).pack(side="left", padx=10)

    def edit_plan(self, cp_id, preco_atual):
        modal = ctk.CTkToplevel(self)
        modal.title("Editar Plano")
        modal.geometry("250x180")
        modal.attributes("-topmost", True)
        modal.grab_set()
        ctk.CTkLabel(modal, text="Novo Valor do Plano (R$):", font=("Segoe UI", 12)).pack(pady=15)
        entry_plano = ctk.CTkEntry(modal, placeholder_text="Ex: 160.00")
        entry_plano.insert(0, f"{preco_atual:.2f}")
        entry_plano.pack(pady=10)
        def save_plan():
            try:
                novo_preco = float(entry_plano.get().replace(",", "."))
                conn = get_connection()
                cursor = conn.cursor()
                cursor.execute('UPDATE planos SET preco = ? WHERE id = (SELECT plano_id FROM clientes_planos WHERE id = ?)', (novo_preco, cp_id))
                conn.commit()
                conn.close()
                modal.destroy()
                self.show_toast(f"Plano atualizado para R${novo_preco:.2f}", COR_VERDE)
                self.load_data()
            except ValueError:
                self.show_toast("Valor inválido.", COR_ERRO)
        ctk.CTkButton(modal, text="Salvar", fg_color=COR_VERDE, command=save_plan).pack(pady=10)

    def delete_plan(self, cp_id):
        confirm = ctk.CTkToplevel(self)
        confirm.title("Cancelar Plano")
        confirm.geometry("300x150")
        confirm.attributes("-topmost", True)
        confirm.grab_set()
        ctk.CTkLabel(
            confirm,
            text="Cancelar este plano? O registro será preservado.",
            font=("Segoe UI", 12),
        ).pack(pady=20)
        def confirm_delete():
            conn = get_connection()
            cursor = conn.cursor()
            try:
                cursor.execute(
                    "UPDATE clientes_planos SET status = 'Cancelado' "
                    "WHERE id = ? AND status = 'Ativo'",
                    (cp_id,),
                )
                if cursor.rowcount != 1:
                    raise ValueError("Plano não encontrado ou já cancelado.")
                cursor.execute(
                    "INSERT INTO audit_log "
                    "(evento, entidade, entidade_id, detalhe, criado_em) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (
                        "cancelamento",
                        "plano",
                        cp_id,
                        "Plano cancelado pelo fechamento.",
                        datetime.now().isoformat(timespec="seconds"),
                    ),
                )
                conn.commit()
                confirm.destroy()
                self.show_toast("Plano cancelado.", COR_VERDE)
                self.load_data()
            except Exception as e:
                confirm.destroy()
                self.show_toast(f"Erro: {str(e)}", COR_ERRO)
            finally:
                conn.close()
        btn_frame = ctk.CTkFrame(confirm, fg_color="transparent")
        btn_frame.pack(pady=10)
        ctk.CTkButton(btn_frame, text="Sim, cancelar", fg_color=COR_VERMELHO, command=confirm_delete).pack(side="left", padx=10)
        ctk.CTkButton(btn_frame, text="Cancelar", fg_color=COR_CINZA_BOTAO, command=confirm.destroy).pack(side="left", padx=10)

    def abrir_dialogo_export(self):
        # Cria uma pequena janela para o usuário escolher o tipo de arquivo
        modal = ctk.CTkToplevel(self)
        modal.title("Exportar Resumo")
        modal.geometry("300x200")
        modal.attributes("-topmost", True)
        modal.grab_set()
        
        ctk.CTkLabel(modal, text="Escolha o formato do arquivo:", font=("Segoe UI", 14)).pack(pady=20)
        
        def exportar_txt():
            modal.destroy()
            self.exportar_resumo("txt")
            
        def exportar_csv():
            modal.destroy()
            self.exportar_resumo("csv")
        
        btn_frame = ctk.CTkFrame(modal, fg_color="transparent")
        btn_frame.pack(pady=10)
        
        ctk.CTkButton(btn_frame, text="📄 TXT (Bloco de Notas)", fg_color=COR_AZUL, width=140, command=exportar_txt).pack(pady=5)
        ctk.CTkButton(btn_frame, text="📊 CSV (Excel)", fg_color=COR_VERDE, width=140, command=exportar_csv).pack(pady=5)
        
        ctk.CTkButton(modal, text="Cancelar", fg_color=COR_CINZA_BOTAO, command=modal.destroy).pack(pady=10)

    def exportar_resumo(self, formato="txt"):
        try:
            data_str = self.current_date_str
            conn = get_connection()
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT a.id, b.nome, a.valor_cobrado_total, c.nome
                FROM atendimentos a
                JOIN barbeiros b ON a.barbeiro_atendeu_id = b.id
                LEFT JOIN clientes c ON a.cliente_id = c.id
                WHERE a.ativo = 1 AND date(a.data) = ?
                ORDER BY a.id DESC
            ''', (data_str,))
            atendimentos_export = cursor.fetchall()
            
            cursor.execute('''
                SELECT forma, SUM(valor)
                FROM pagamentos p
                JOIN atendimentos a ON p.atendimento_id = a.id
                WHERE a.ativo = 1 AND date(a.data) = ?
                GROUP BY forma
            ''', (data_str,))
            formas_export = cursor.fetchall()
            
            conn.close()
            
            # Define o nome padrão do arquivo
            nome_padrao = f"RamaoCortes_Fechamento_{data_str}"
            if formato == "txt":
                nome_padrao += ".txt"
                tipo_arquivo = [("Arquivo de Texto", "*.txt")]
            else:
                nome_padrao += ".csv"
                tipo_arquivo = [("Arquivo CSV", "*.csv")]

            # Abre a janela de Salvar Como do Windows
            caminho_arquivo = filedialog.asksaveasfilename(
                initialfile=nome_padrao,
                defaultextension=f".{formato}",
                filetypes=tipo_arquivo,
                title="Salvar Resumo do Fechamento"
            )

            if not caminho_arquivo:
                return # Usuário cancelou

            if formato == "txt":
                # Cria o conteúdo do TXT (Formatado)
                linhas = []
                linhas.append("="*40)
                linhas.append(f"      RAMÃO CORTES - FECHAMENTO DO DIA")
                linhas.append(f"             Data: {data_str}")
                linhas.append("="*40)
                linhas.append("")
                linhas.append("--- EXTRATO DE ATENDIMENTOS ---")
                for item in atendimentos_export:
                    id_at, barbeiro, valor, cliente = item
                    nome_cliente = cliente if cliente else f"Atendimento #{id_at}"
                    linhas.append(f"{nome_cliente} | {barbeiro} | R$ {valor:.2f}")
                linhas.append("")
                linhas.append("--- TOTAIS ---")
                for forma, total in formas_export:
                    linhas.append(f"{forma}: R$ {total:.2f}")
                linhas.append("")
                linhas.append("="*40)
                linhas.append("FIM DO RELATÓRIO")
                
                texto_final = "\n".join(linhas)
                with open(caminho_arquivo, "w", encoding="utf-8") as f:
                    f.write(texto_final)

            elif formato == "csv":
                # Cria o conteúdo do CSV (Abrível no Excel)
                linhas_csv = ["Cliente,Barbeiro,Valor"]
                for item in atendimentos_export:
                    id_at, barbeiro, valor, cliente = item
                    nome_cliente = cliente if cliente else f"Atendimento #{id_at}"
                    linhas_csv.append(f"{nome_cliente},{barbeiro},{valor:.2f}")
                linhas_csv.append("")
                linhas_csv.append("Forma de Pagamento,Total")
                for forma, total in formas_export:
                    linhas_csv.append(f"{forma},{total:.2f}")
                texto_final = "\n".join(linhas_csv)
                with open(caminho_arquivo, "w", encoding="utf-8") as f:
                    f.write(texto_final)

            self.show_toast(f"✅ Resumo salvo com sucesso!", COR_VERDE)
                
        except Exception as e:
            self.show_toast(f"❌ Erro ao exportar: {str(e)}", COR_ERRO)

    def fechar_dia(self):
        try:
            from utils.backup_utils import make_backup
            make_backup()
            self.show_toast(f"✅ Dia fechado! Backup salvo.", COR_VERDE)
        except Exception as e:
            self.show_toast(f"❌ Erro no backup: {str(e)}", COR_ERRO)

    def show_toast(self, message, color=COR_VERMELHO):
        self.toast_label.configure(text=message, fg_color=color)
        self.toast_label.place(relx=0.5, rely=0.1, anchor="center")
        self.after(4000, self.hide_toast)

    def hide_toast(self):
        self.toast_label.place_forget()

    def go_back(self):
        from screens.home_screen import HomeScreen
        self.master.show_screen(HomeScreen)
