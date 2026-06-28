"""
============================================================
  APLICATIVO DE FIDELIDADE COM INTERNET GRÁTIS
  Protótipo Funcional - Python 3.x + Tkinter + SQLite3
  Arquitetura: OOP com separação por módulos (classes)
============================================================
  Jornada:
    • Cliente: check-in → valor da compra → gera acesso Wi-Fi
    • Lojista: configura regras → visualiza relatório de taxas
============================================================
"""

import tkinter as tk
from tkinter import ttk, messagebox, font as tkfont
import sqlite3
import random
import string
import datetime
import hashlib
import os
import sys

# ─────────────────────────────────────────────────────────
#  CONSTANTES GLOBAIS
# ─────────────────────────────────────────────────────────
DB_PATH          = "fidelidade_wifi.db"   # arquivo do banco de dados SQLite
TAXA_WIFI        = 0.99                   # taxa cobrada pelo voucher Wi-Fi (R$)
VALOR_MINIMO_PAD = 20.00                  # valor mínimo padrão para liberar o Wi-Fi
DURACAO_WIFI_MIN = 60                     # duração do acesso em minutos
SENHA_ADMIN      = "admin123"             # senha de acesso ao painel do lojista

# ─────────────────────────────────────────────────────────
#  PALETA DE CORES (tema moderno para comércio local)
# ─────────────────────────────────────────────────────────
COR_FUNDO        = "#0F1923"   # fundo principal escuro (azul-petróleo profundo)
COR_PAINEL       = "#1A2635"   # cards e painéis
COR_BORDA        = "#243447"   # bordas sutis
COR_PRIMARIA     = "#00C896"   # verde-neon (ação principal)
COR_SECUNDARIA   = "#0099FF"   # azul-elétrico (destaques)
COR_ALERTA       = "#FF6B35"   # laranja (avisos)
COR_ERRO         = "#FF4757"   # vermelho (erros)
COR_TEXTO        = "#E8F0FE"   # texto principal (quase branco)
COR_TEXTO_SUB    = "#8899AA"   # texto secundário (cinza)
COR_SUCESSO      = "#00E676"   # verde-brilhante (confirmações)
COR_WIFI_BG      = "#0D3B2E"   # fundo especial do voucher Wi-Fi


# ══════════════════════════════════════════════════════════
#  CAMADA DE DADOS — DatabaseManager
#  Responsável por toda interação com o SQLite3
# ══════════════════════════════════════════════════════════
class DatabaseManager:
    """
    Gerencia todas as operações de banco de dados.
    Utiliza SQLite3 como motor de persistência local.
    """

    def __init__(self, db_path: str = DB_PATH):
        """Inicializa a conexão e garante que as tabelas existam."""
        self.db_path = db_path
        self._criar_tabelas()

    def _conectar(self):
        """Retorna uma nova conexão com o banco. Cada operação abre/fecha."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # permite acesso por nome de coluna
        return conn

    def _criar_tabelas(self):
        """
        Cria as tabelas necessárias caso ainda não existam.
        Tabelas: configuracoes, transacoes, vouchers
        """
        conn = self._conectar()
        cursor = conn.cursor()

        # Tabela de configurações do lojista
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS configuracoes (
                chave   TEXT PRIMARY KEY,
                valor   TEXT NOT NULL
            )
        """)

        # Tabela de transações de compra
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS transacoes (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                nome_cliente    TEXT    NOT NULL,
                mac_address     TEXT,
                valor_compra    REAL    NOT NULL,
                taxa_wifi       REAL    NOT NULL DEFAULT 0.0,
                valor_total     REAL    NOT NULL,
                data_hora       TEXT    NOT NULL,
                wifi_liberado   INTEGER NOT NULL DEFAULT 0
            )
        """)

        # Tabela de vouchers Wi-Fi gerados
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS vouchers (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                transacao_id    INTEGER NOT NULL,
                codigo          TEXT    NOT NULL UNIQUE,
                mac_address     TEXT,
                expira_em       TEXT    NOT NULL,
                utilizado       INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (transacao_id) REFERENCES transacoes(id)
            )
        """)

        # Popula configurações padrão se ainda não existirem
        cursor.execute("""
            INSERT OR IGNORE INTO configuracoes (chave, valor)
            VALUES ('valor_minimo', ?)
        """, (str(VALOR_MINIMO_PAD),))

        conn.commit()
        conn.close()

    # ── Configurações ────────────────────────────────────

    def obter_config(self, chave: str) -> str:
        """Recupera o valor de uma configuração pelo nome da chave."""
        conn = self._conectar()
        row = conn.execute(
            "SELECT valor FROM configuracoes WHERE chave = ?", (chave,)
        ).fetchone()
        conn.close()
        return row["valor"] if row else None

    def salvar_config(self, chave: str, valor: str):
        """Insere ou atualiza uma configuração (upsert)."""
        conn = self._conectar()
        conn.execute("""
            INSERT INTO configuracoes (chave, valor)
            VALUES (?, ?)
            ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor
        """, (chave, valor))
        conn.commit()
        conn.close()

    # ── Transações ───────────────────────────────────────

    def registrar_transacao(self, nome: str, mac: str,
                             valor_compra: float, taxa: float) -> int:
        """
        Persiste uma nova transação no banco.
        Retorna o ID gerado para uso posterior.
        """
        valor_total = valor_compra + taxa
        agora       = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn        = self._conectar()
        cursor      = conn.execute("""
            INSERT INTO transacoes
                (nome_cliente, mac_address, valor_compra, taxa_wifi, valor_total,
                 data_hora, wifi_liberado)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (nome, mac, valor_compra, taxa, valor_total, agora,
              1 if taxa > 0 else 0))
        novo_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return novo_id

    def listar_transacoes(self) -> list:
        """Retorna todas as transações ordenadas da mais recente."""
        conn = self._conectar()
        rows = conn.execute("""
            SELECT * FROM transacoes ORDER BY id DESC
        """).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def total_arrecadado_taxa(self) -> float:
        """Soma todas as taxas Wi-Fi cobradas — dado principal do relatório."""
        conn = self._conectar()
        row  = conn.execute(
            "SELECT COALESCE(SUM(taxa_wifi), 0) AS total FROM transacoes"
        ).fetchone()
        conn.close()
        return row["total"]

    # ── Vouchers ─────────────────────────────────────────

    def criar_voucher(self, transacao_id: int, mac: str,
                      duracao_min: int = DURACAO_WIFI_MIN) -> dict:
        """
        Gera e persiste um voucher de acesso Wi-Fi.
        O código é formado por 6 caracteres alfanuméricos maiúsculos.
        A expiração é calculada com base na duração configurada.
        """
        codigo    = self._gerar_codigo_unico()
        expira_em = (
            datetime.datetime.now() +
            datetime.timedelta(minutes=duracao_min)
        ).strftime("%Y-%m-%d %H:%M:%S")

        conn = self._conectar()
        conn.execute("""
            INSERT INTO vouchers (transacao_id, codigo, mac_address, expira_em)
            VALUES (?, ?, ?, ?)
        """, (transacao_id, codigo, mac, expira_em))
        conn.commit()
        conn.close()

        return {"codigo": codigo, "expira_em": expira_em}

    @staticmethod
    def _gerar_codigo_unico() -> str:
        """Gera um código de 6 caracteres alfanuméricos aleatórios em maiúsculas."""
        chars = string.ascii_uppercase + string.digits
        return "".join(random.choices(chars, k=6))


# ══════════════════════════════════════════════════════════
#  SIMULAÇÃO DE INTEGRAÇÃO DE REDE — NetworkSimulator
#  Simula liberação de MAC Address no roteador (Mikrotik/OpenWRT)
# ══════════════════════════════════════════════════════════
class NetworkSimulator:
    """
    Simula as chamadas à API do roteador para liberar/bloquear
    o acesso à internet pelo MAC Address do dispositivo.
    Em produção real, este módulo faria chamadas SSH/API ao roteador.
    """

    @staticmethod
    def liberar_acesso(mac_address: str, codigo: str,
                       duracao_min: int = DURACAO_WIFI_MIN) -> bool:
        """
        Simula a liberação do MAC Address no roteador.
        
        Equivalente real (Mikrotik RouterOS):
        /ip hotspot user add name={codigo} password={codigo}
                         mac-address={mac} limit-uptime={duracao}m
        
        Retorna True se bem-sucedido (simulado).
        """
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print("\n" + "═" * 60)
        print("  [REDE] SIMULADOR DE LIBERAÇÃO DE ACESSO WI-FI")
        print("═" * 60)
        print(f"  Timestamp  : {timestamp}")
        print(f"  MAC Address: {mac_address}")
        print(f"  Voucher    : {codigo}")
        print(f"  Duração    : {duracao_min} minutos")
        print(f"  Protocolo  : Hotspot API (Mikrotik RouterOS simulado)")
        print(f"  Status     : ✓ ACESSO LIBERADO COM SUCESSO")
        print("═" * 60 + "\n")
        return True

    @staticmethod
    def gerar_mac_simulado() -> str:
        """
        Gera um MAC Address aleatório para fins de demonstração.
        Em produção, o MAC seria capturado via DHCP/ARP table do roteador.
        """
        blocos = [
            "{:02X}".format(random.randint(0, 255)) for _ in range(6)
        ]
        return ":".join(blocos)

    @staticmethod
    def revogar_acesso(mac_address: str) -> bool:
        """Simula a revogação do acesso ao Wi-Fi."""
        print(f"\n[REDE] MAC {mac_address} → acesso REVOGADO.\n")
        return True


# ══════════════════════════════════════════════════════════
#  COMPONENTES VISUAIS REUTILIZÁVEIS
# ══════════════════════════════════════════════════════════
class UIHelper:
    """Métodos estáticos para construção de widgets estilizados."""

    @staticmethod
    def frame_card(parent, **kw) -> tk.Frame:
        """Cria um frame com visual de 'card' arredondado."""
        f = tk.Frame(parent, bg=COR_PAINEL,
                     highlightbackground=COR_BORDA,
                     highlightthickness=1, **kw)
        return f

    @staticmethod
    def label_titulo(parent, texto: str, tamanho: int = 16) -> tk.Label:
        """Label com tipografia de título."""
        return tk.Label(
            parent, text=texto, bg=COR_PAINEL,
            fg=COR_PRIMARIA,
            font=("Consolas", tamanho, "bold")
        )

    @staticmethod
    def label_sub(parent, texto: str, tamanho: int = 10) -> tk.Label:
        """Label com tipografia de subtítulo/descrição."""
        return tk.Label(
            parent, text=texto, bg=COR_PAINEL,
            fg=COR_TEXTO_SUB,
            font=("Consolas", tamanho)
        )

    @staticmethod
    def botao_primario(parent, texto: str, comando,
                       largura: int = 20) -> tk.Button:
        """Botão de ação principal (verde-neon)."""
        return tk.Button(
            parent, text=texto, command=comando,
            bg=COR_PRIMARIA, fg="#000000",
            font=("Consolas", 11, "bold"),
            relief="flat", cursor="hand2",
            activebackground="#00A87A",
            activeforeground="#000000",
            width=largura, pady=8
        )

    @staticmethod
    def botao_secundario(parent, texto: str, comando,
                         largura: int = 20) -> tk.Button:
        """Botão secundário (azul-elétrico)."""
        return tk.Button(
            parent, text=texto, command=comando,
            bg=COR_SECUNDARIA, fg="#FFFFFF",
            font=("Consolas", 10, "bold"),
            relief="flat", cursor="hand2",
            activebackground="#007ACC",
            activeforeground="#FFFFFF",
            width=largura, pady=6
        )

    @staticmethod
    def entrada(parent, largura: int = 30,
                placeholder: str = "") -> tk.Entry:
        """Campo de entrada estilizado."""
        e = tk.Entry(
            parent, width=largura,
            bg=COR_BORDA, fg=COR_TEXTO,
            insertbackground=COR_PRIMARIA,
            font=("Consolas", 11),
            relief="flat",
            highlightbackground=COR_SECUNDARIA,
            highlightthickness=1,
            bd=4
        )
        return e

    @staticmethod
    def separador(parent) -> tk.Frame:
        """Linha separadora horizontal."""
        return tk.Frame(parent, bg=COR_BORDA, height=1)

    @staticmethod
    def qr_placeholder(parent, codigo: str) -> tk.Canvas:
        """
        Gera um QR Code visual simulado (placeholder matricial).
        Em produção usaria a biblioteca 'qrcode' para gerar o QR real.
        O padrão de pixels é gerado deterministicamente pelo hash do código.
        """
        size   = 150
        grid   = 15       # grid de células
        cell   = size // grid
        canvas = tk.Canvas(
            parent, width=size, height=size,
            bg="#FFFFFF", highlightthickness=2,
            highlightbackground=COR_PRIMARIA
        )

        # Usa hash do código para gerar padrão "visual" consistente
        digest = hashlib.md5(codigo.encode()).hexdigest()
        bits   = bin(int(digest, 16))[2:].zfill(128)

        idx = 0
        for row in range(grid):
            for col in range(grid):
                # Cantos fixos (pattern finder do QR real)
                is_corner = (
                    (row < 3 and col < 3) or
                    (row < 3 and col >= grid - 3) or
                    (row >= grid - 3 and col < 3)
                )
                if is_corner:
                    cor = "#000000"
                else:
                    cor = "#000000" if bits[idx % 128] == "1" else "#FFFFFF"
                    idx += 1

                x0 = col * cell
                y0 = row * cell
                canvas.create_rectangle(
                    x0, y0, x0 + cell, y0 + cell,
                    fill=cor, outline=""
                )

        return canvas


# ══════════════════════════════════════════════════════════
#  TELA DE LOGIN DO ADMINISTRADOR
# ══════════════════════════════════════════════════════════
class TelaLoginAdmin(tk.Toplevel):
    """
    Janela modal de autenticação para acesso ao painel do lojista.
    Usa senha simples (em produção seria hash+sal no banco).
    """

    def __init__(self, parent, callback_sucesso):
        super().__init__(parent)
        self.callback_sucesso = callback_sucesso
        self.title("Acesso Restrito — Painel do Lojista")
        self.geometry("400x300")
        self.resizable(False, False)
        self.configure(bg=COR_FUNDO)
        self.grab_set()         # torna a janela modal
        self._construir_ui()

    def _construir_ui(self):
        """Monta os elementos visuais do login."""
        # Cabeçalho
        tk.Label(
            self, text="🔐  ACESSO ADMINISTRATIVO",
            bg=COR_FUNDO, fg=COR_ALERTA,
            font=("Consolas", 13, "bold")
        ).pack(pady=(30, 5))

        tk.Label(
            self, text="Painel exclusivo para o lojista",
            bg=COR_FUNDO, fg=COR_TEXTO_SUB,
            font=("Consolas", 9)
        ).pack(pady=(0, 20))

        UIHelper.separador(self).pack(fill="x", padx=30)

        # Formulário
        card = UIHelper.frame_card(self)
        card.pack(fill="x", padx=30, pady=20)

        tk.Label(
            card, text="Senha de acesso:",
            bg=COR_PAINEL, fg=COR_TEXTO,
            font=("Consolas", 10)
        ).pack(anchor="w", padx=15, pady=(15, 3))

        self.entrada_senha = UIHelper.entrada(card, largura=28)
        self.entrada_senha.config(show="●")
        self.entrada_senha.pack(padx=15, pady=(0, 15))
        self.entrada_senha.bind("<Return>", lambda e: self._verificar())
        self.entrada_senha.focus()

        self.label_erro = tk.Label(
            card, text="", bg=COR_PAINEL,
            fg=COR_ERRO, font=("Consolas", 9)
        )
        self.label_erro.pack()

        # Botões
        frame_btns = tk.Frame(self, bg=COR_FUNDO)
        frame_btns.pack(pady=10)

        UIHelper.botao_primario(
            frame_btns, "  ENTRAR  ", self._verificar, largura=14
        ).pack(side="left", padx=5)

        UIHelper.botao_secundario(
            frame_btns, "  CANCELAR  ", self.destroy, largura=14
        ).pack(side="left", padx=5)

        # Dica visual (só para o protótipo)
        tk.Label(
            self, text=f"[protótipo] senha: {SENHA_ADMIN}",
            bg=COR_FUNDO, fg="#334455",
            font=("Consolas", 8)
        ).pack(side="bottom", pady=5)

    def _verificar(self):
        """Valida a senha digitada e chama o callback se correta."""
        senha_digitada = self.entrada_senha.get().strip()
        if senha_digitada == SENHA_ADMIN:
            self.destroy()
            self.callback_sucesso()
        else:
            self.label_erro.config(text="✗  Senha incorreta. Tente novamente.")
            self.entrada_senha.delete(0, "end")
            self.entrada_senha.focus()


# ══════════════════════════════════════════════════════════
#  MÓDULO DO CLIENTE — TelaCliente
# ══════════════════════════════════════════════════════════
class TelaCliente(tk.Frame):
    """
    Módulo principal da jornada do cliente:
      1. Check-in (nome + MAC Address)
      2. Inserção do valor da compra
      3. Validação da regra de negócio
      4. Geração do voucher Wi-Fi com código e QR
    """

    def __init__(self, parent, db: DatabaseManager,
                 net: NetworkSimulator, **kw):
        super().__init__(parent, bg=COR_FUNDO, **kw)
        self.db  = db
        self.net = net

        # Estado interno da sessão atual
        self._transacao_id  = None
        self._codigo_wifi   = None
        self._mac_simulado  = None

        self._construir_ui()

    def _construir_ui(self):
        """Monta todos os widgets da tela do cliente."""
        self.columnconfigure(0, weight=1)

        # ── Cabeçalho ────────────────────────────────────
        cabecalho = tk.Frame(self, bg=COR_FUNDO)
        cabecalho.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 0))

        tk.Label(
            cabecalho,
            text="📶  WIFI FIDELIDADE",
            bg=COR_FUNDO, fg=COR_PRIMARIA,
            font=("Consolas", 22, "bold")
        ).pack(anchor="w")

        tk.Label(
            cabecalho,
            text="Compre, conecte-se, fidelize-se.",
            bg=COR_FUNDO, fg=COR_TEXTO_SUB,
            font=("Consolas", 10)
        ).pack(anchor="w")

        UIHelper.separador(self).grid(
            row=1, column=0, sticky="ew", padx=20, pady=10
        )

        # ── Card de Check-in ──────────────────────────────
        card_checkin = UIHelper.frame_card(self)
        card_checkin.grid(
            row=2, column=0, sticky="ew", padx=20, pady=5
        )
        card_checkin.columnconfigure(1, weight=1)

        UIHelper.label_titulo(
            card_checkin, "1. IDENTIFICAÇÃO", 11
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=15, pady=(12, 5))

        # Nome
        tk.Label(
            card_checkin, text="Nome:", bg=COR_PAINEL,
            fg=COR_TEXTO, font=("Consolas", 10)
        ).grid(row=1, column=0, sticky="w", padx=15, pady=4)

        self.entrada_nome = UIHelper.entrada(card_checkin, largura=25)
        self.entrada_nome.grid(row=1, column=1, sticky="ew", padx=15, pady=4)

        # MAC (simulado automaticamente — aqui apenas exibição)
        tk.Label(
            card_checkin, text="MAC:", bg=COR_PAINEL,
            fg=COR_TEXTO, font=("Consolas", 10)
        ).grid(row=2, column=0, sticky="w", padx=15, pady=4)

        frame_mac = tk.Frame(card_checkin, bg=COR_PAINEL)
        frame_mac.grid(row=2, column=1, sticky="ew", padx=15, pady=(4, 12))

        self.var_mac = tk.StringVar(value="Não detectado")
        self.label_mac = tk.Label(
            frame_mac, textvariable=self.var_mac,
            bg=COR_BORDA, fg=COR_SECUNDARIA,
            font=("Consolas", 10), width=22,
            anchor="w", padx=6
        )
        self.label_mac.pack(side="left")

        tk.Button(
            frame_mac, text="🔄 Detectar",
            bg=COR_BORDA, fg=COR_TEXTO_SUB,
            font=("Consolas", 9), relief="flat",
            cursor="hand2", pady=2, padx=6,
            command=self._detectar_mac
        ).pack(side="left", padx=(5, 0))

        # ── Card de Compra ────────────────────────────────
        card_compra = UIHelper.frame_card(self)
        card_compra.grid(
            row=3, column=0, sticky="ew", padx=20, pady=5
        )
        card_compra.columnconfigure(1, weight=1)

        UIHelper.label_titulo(
            card_compra, "2. VALOR DA COMPRA", 11
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=15, pady=(12, 5))

        tk.Label(
            card_compra, text="R$", bg=COR_PAINEL,
            fg=COR_PRIMARIA, font=("Consolas", 14, "bold")
        ).grid(row=1, column=0, sticky="w", padx=15)

        self.entrada_valor = UIHelper.entrada(card_compra, largura=20)
        self.entrada_valor.grid(row=1, column=1, sticky="w", padx=(0, 15), pady=5)
        self.entrada_valor.bind("<KeyRelease>", self._atualizar_preview)

        # Preview do total
        self.var_preview = tk.StringVar(
            value="Digite o valor para ver o resumo"
        )
        tk.Label(
            card_compra, textvariable=self.var_preview,
            bg=COR_PAINEL, fg=COR_TEXTO_SUB,
            font=("Consolas", 9), justify="left"
        ).grid(row=2, column=0, columnspan=2, sticky="w",
               padx=15, pady=(0, 12))

        # Indicador de elegibilidade
        self.var_elegivel = tk.StringVar(value="")
        self.label_elegivel = tk.Label(
            card_compra, textvariable=self.var_elegivel,
            bg=COR_PAINEL, font=("Consolas", 9, "bold")
        )
        self.label_elegivel.grid(
            row=3, column=0, columnspan=2, sticky="w",
            padx=15, pady=(0, 12)
        )

        # ── Card de Ação ──────────────────────────────────
        card_acao = UIHelper.frame_card(self)
        card_acao.grid(row=4, column=0, sticky="ew", padx=20, pady=5)
        card_acao.columnconfigure(0, weight=1)

        UIHelper.label_titulo(
            card_acao, "3. LIBERAR ACESSO", 11
        ).grid(row=0, column=0, sticky="w", padx=15, pady=(12, 5))

        self.btn_gerar = tk.Button(
            card_acao,
            text="📶  GERAR ACESSO WI-FI",
            bg="#1A3A2A", fg="#336644",
            font=("Consolas", 13, "bold"),
            relief="flat", pady=12, width=30,
            state="disabled",
            command=self._gerar_acesso_wifi
        )
        self.btn_gerar.grid(row=1, column=0, padx=15, pady=(0, 15))

        # ── Área do Voucher (inicialmente oculta) ─────────
        self.frame_voucher = tk.Frame(self, bg=COR_FUNDO)
        self.frame_voucher.grid(
            row=5, column=0, sticky="ew", padx=20, pady=5
        )
        # O conteúdo do voucher é construído dinamicamente

        # ── Botão Novo Check-in ───────────────────────────
        btn_frame = tk.Frame(self, bg=COR_FUNDO)
        btn_frame.grid(row=6, column=0, pady=10)

        UIHelper.botao_secundario(
            btn_frame, "↩  NOVO CHECK-IN", self._resetar, largura=18
        ).pack()

    # ── Métodos de interação ─────────────────────────────

    def _detectar_mac(self):
        """Simula a detecção do MAC Address do dispositivo conectado."""
        self._mac_simulado = self.net.gerar_mac_simulado()
        self.var_mac.set(self._mac_simulado)

    def _obter_valor_minimo(self) -> float:
        """Recupera o valor mínimo configurado pelo lojista no banco."""
        valor = self.db.obter_config("valor_minimo")
        try:
            return float(valor)
        except (TypeError, ValueError):
            return VALOR_MINIMO_PAD

    def _atualizar_preview(self, event=None):
        """
        Callback disparado a cada tecla no campo de valor.
        Atualiza o preview e o indicador de elegibilidade em tempo real.
        """
        texto = self.entrada_valor.get().replace(",", ".").strip()
        valor_min = self._obter_valor_minimo()

        try:
            valor = float(texto)
        except ValueError:
            self.var_preview.set("Valor inválido")
            self.var_elegivel.set("")
            self._desabilitar_botao_wifi()
            return

        total = valor + TAXA_WIFI

        if valor >= valor_min:
            self.var_preview.set(
                f"  Compra: R$ {valor:.2f}  +  Taxa Wi-Fi: R$ {TAXA_WIFI:.2f}"
                f"  =  Total: R$ {total:.2f}"
            )
            self.var_elegivel.set(
                f"✓  Elegível para Wi-Fi grátis!"
            )
            self.label_elegivel.config(fg=COR_SUCESSO)
            self._habilitar_botao_wifi()
        else:
            faltam = valor_min - valor
            self.var_preview.set(
                f"  Compra: R$ {valor:.2f}  —  "
                f"Faltam R$ {faltam:.2f} para o mínimo"
            )
            self.var_elegivel.set(
                f"✗  Compra mínima: R$ {valor_min:.2f}"
            )
            self.label_elegivel.config(fg=COR_ERRO)
            self._desabilitar_botao_wifi()

    def _habilitar_botao_wifi(self):
        """Ativa o botão de geração de Wi-Fi com estilo destacado."""
        self.btn_gerar.config(
            state="normal",
            bg=COR_PRIMARIA,
            fg="#000000",
            activebackground="#00A87A"
        )

    def _desabilitar_botao_wifi(self):
        """Desativa o botão de geração de Wi-Fi."""
        self.btn_gerar.config(
            state="disabled",
            bg="#1A3A2A",
            fg="#336644"
        )

    def _gerar_acesso_wifi(self):
        """
        Fluxo principal de geração de acesso Wi-Fi:
          1. Valida os campos obrigatórios
          2. Registra a transação no banco
          3. Gera o voucher
          4. Simula a liberação no roteador
          5. Exibe o voucher na tela
        """
        nome  = self.entrada_nome.get().strip()
        texto = self.entrada_valor.get().replace(",", ".").strip()

        # Validação de nome
        if not nome:
            messagebox.showwarning(
                "Atenção", "Por favor, informe seu nome para continuar."
            )
            self.entrada_nome.focus()
            return

        # Validação de MAC
        if not self._mac_simulado:
            self._detectar_mac()

        # Validação do valor
        try:
            valor = float(texto)
        except ValueError:
            messagebox.showerror("Erro", "Valor de compra inválido.")
            return

        valor_min = self._obter_valor_minimo()
        if valor < valor_min:
            messagebox.showwarning(
                "Valor Insuficiente",
                f"O valor mínimo para acesso Wi-Fi é R$ {valor_min:.2f}.\n"
                f"Sua compra: R$ {valor:.2f}"
            )
            return

        # Registra transação
        self._transacao_id = self.db.registrar_transacao(
            nome=nome,
            mac=self._mac_simulado,
            valor_compra=valor,
            taxa=TAXA_WIFI
        )

        # Gera voucher
        voucher = self.db.criar_voucher(self._transacao_id, self._mac_simulado)
        self._codigo_wifi = voucher["codigo"]

        # Simula liberação no roteador (log no terminal)
        self.net.liberar_acesso(
            mac_address=self._mac_simulado,
            codigo=self._codigo_wifi
        )

        # Exibe o voucher na tela
        self._exibir_voucher(
            nome=nome,
            codigo=self._codigo_wifi,
            expira_em=voucher["expira_em"],
            total=valor + TAXA_WIFI
        )

    def _exibir_voucher(self, nome: str, codigo: str,
                        expira_em: str, total: float):
        """
        Renderiza o cartão de voucher Wi-Fi com:
          - QR Code simulado
          - Código alfanumérico de 6 dígitos
          - Data/hora de expiração
          - Valor cobrado
        """
        # Limpa área anterior
        for widget in self.frame_voucher.winfo_children():
            widget.destroy()

        card = tk.Frame(
            self.frame_voucher, bg=COR_WIFI_BG,
            highlightbackground=COR_PRIMARIA,
            highlightthickness=2
        )
        card.pack(fill="x", pady=5)

        # Título do voucher
        tk.Label(
            card, text="✅  ACESSO WI-FI LIBERADO!",
            bg=COR_WIFI_BG, fg=COR_SUCESSO,
            font=("Consolas", 14, "bold")
        ).pack(pady=(15, 5))

        tk.Label(
            card, text=f"Bem-vindo(a), {nome}! Conexão ativa.",
            bg=COR_WIFI_BG, fg=COR_TEXTO,
            font=("Consolas", 10)
        ).pack()

        UIHelper.separador(card).pack(fill="x", padx=20, pady=10)

        # Layout em duas colunas: QR | Detalhes
        frame_conteudo = tk.Frame(card, bg=COR_WIFI_BG)
        frame_conteudo.pack(padx=20, pady=5, fill="x")

        # Coluna QR Code
        frame_qr = tk.Frame(frame_conteudo, bg=COR_WIFI_BG)
        frame_qr.pack(side="left", padx=(0, 20))

        tk.Label(
            frame_qr, text="QR Code",
            bg=COR_WIFI_BG, fg=COR_TEXTO_SUB,
            font=("Consolas", 8)
        ).pack()

        qr = UIHelper.qr_placeholder(frame_qr, codigo)
        qr.pack(pady=5)

        tk.Label(
            frame_qr, text="[placeholder visual]",
            bg=COR_WIFI_BG, fg=COR_TEXTO_SUB,
            font=("Consolas", 7)
        ).pack()

        # Coluna Detalhes
        frame_det = tk.Frame(frame_conteudo, bg=COR_WIFI_BG)
        frame_det.pack(side="left", fill="both", expand=True)

        # Código grande
        tk.Label(
            frame_det, text="CÓDIGO DE ACESSO",
            bg=COR_WIFI_BG, fg=COR_TEXTO_SUB,
            font=("Consolas", 9)
        ).pack(anchor="w")

        frame_codigo = tk.Frame(frame_det, bg=COR_BORDA)
        frame_codigo.pack(fill="x", pady=5)

        tk.Label(
            frame_codigo, text=codigo,
            bg=COR_BORDA, fg=COR_PRIMARIA,
            font=("Consolas", 28, "bold"),
            pady=8, padx=12, letterSpacing=8
        ).pack()

        # Detalhes adicionais
        infos = [
            ("Rede Wi-Fi :", "FidelidadeNet"),
            ("Duração    :", f"{DURACAO_WIFI_MIN} minutos"),
            ("Expira em  :", expira_em),
            ("Taxa cobr. :", f"R$ {TAXA_WIFI:.2f}"),
            ("Total pago :", f"R$ {total:.2f}"),
            ("MAC        :", self._mac_simulado or "—"),
        ]

        for chave, valor in infos:
            frame_linha = tk.Frame(frame_det, bg=COR_WIFI_BG)
            frame_linha.pack(fill="x", pady=1)

            tk.Label(
                frame_linha, text=chave,
                bg=COR_WIFI_BG, fg=COR_TEXTO_SUB,
                font=("Consolas", 9), width=12, anchor="w"
            ).pack(side="left")

            tk.Label(
                frame_linha, text=valor,
                bg=COR_WIFI_BG, fg=COR_TEXTO,
                font=("Consolas", 9, "bold"), anchor="w"
            ).pack(side="left")

        # Instrução de uso
        UIHelper.separador(card).pack(fill="x", padx=20, pady=10)

        tk.Label(
            card,
            text=(
                "📱 Como conectar:\n"
                "1. Conecte-se à rede 'FidelidadeNet'\n"
                "2. Abra o navegador e insira o código acima\n"
                "3. Clique em 'Entrar' — pronto! ✓"
            ),
            bg=COR_WIFI_BG, fg=COR_TEXTO,
            font=("Consolas", 9), justify="left"
        ).pack(anchor="w", padx=20, pady=(0, 15))

    def _resetar(self):
        """Limpa todos os campos para um novo atendimento."""
        self.entrada_nome.delete(0, "end")
        self.entrada_valor.delete(0, "end")
        self.var_mac.set("Não detectado")
        self.var_preview.set("Digite o valor para ver o resumo")
        self.var_elegivel.set("")
        self._mac_simulado  = None
        self._transacao_id  = None
        self._codigo_wifi   = None
        self._desabilitar_botao_wifi()

        # Limpa área do voucher
        for widget in self.frame_voucher.winfo_children():
            widget.destroy()


# ══════════════════════════════════════════════════════════
#  MÓDULO DO LOJISTA — TelaAdmin
# ══════════════════════════════════════════════════════════
class TelaAdmin(tk.Frame):
    """
    Painel administrativo do lojista:
      - Configuração do valor mínimo de compra
      - Relatório de transações e taxas arrecadadas
      - Simulação de métricas de fidelização
    """

    def __init__(self, parent, db: DatabaseManager, **kw):
        super().__init__(parent, bg=COR_FUNDO, **kw)
        self.db = db
        self._construir_ui()

    def _construir_ui(self):
        """Monta todos os widgets do painel administrativo."""
        self.columnconfigure(0, weight=1)

        # ── Cabeçalho ────────────────────────────────────
        cabecalho = tk.Frame(self, bg=COR_FUNDO)
        cabecalho.grid(row=0, column=0, sticky="ew", padx=20, pady=(20, 0))

        tk.Label(
            cabecalho,
            text="⚙️  PAINEL DO LOJISTA",
            bg=COR_FUNDO, fg=COR_ALERTA,
            font=("Consolas", 22, "bold")
        ).pack(anchor="w")

        tk.Label(
            cabecalho,
            text="Configure regras · Acompanhe resultados.",
            bg=COR_FUNDO, fg=COR_TEXTO_SUB,
            font=("Consolas", 10)
        ).pack(anchor="w")

        UIHelper.separador(self).grid(
            row=1, column=0, sticky="ew", padx=20, pady=10
        )

        # ── Card de Configurações ─────────────────────────
        card_cfg = UIHelper.frame_card(self)
        card_cfg.grid(row=2, column=0, sticky="ew", padx=20, pady=5)
        card_cfg.columnconfigure(1, weight=1)

        UIHelper.label_titulo(
            card_cfg, "REGRAS DE NEGÓCIO", 11
        ).grid(row=0, column=0, columnspan=3, sticky="w",
               padx=15, pady=(12, 5))

        # Valor mínimo
        tk.Label(
            card_cfg, text="Compra mínima p/ Wi-Fi:",
            bg=COR_PAINEL, fg=COR_TEXTO,
            font=("Consolas", 10)
        ).grid(row=1, column=0, sticky="w", padx=15, pady=5)

        tk.Label(
            card_cfg, text="R$",
            bg=COR_PAINEL, fg=COR_ALERTA,
            font=("Consolas", 12, "bold")
        ).grid(row=1, column=1, sticky="e")

        self.entrada_valor_min = UIHelper.entrada(card_cfg, largura=10)
        self.entrada_valor_min.insert(
            0, self.db.obter_config("valor_minimo") or str(VALOR_MINIMO_PAD)
        )
        self.entrada_valor_min.grid(row=1, column=2, sticky="w",
                                     padx=10, pady=5)

        # Taxa Wi-Fi (informativo — não editável neste protótipo)
        tk.Label(
            card_cfg, text="Taxa Wi-Fi por acesso:",
            bg=COR_PAINEL, fg=COR_TEXTO,
            font=("Consolas", 10)
        ).grid(row=2, column=0, sticky="w", padx=15, pady=5)

        tk.Label(
            card_cfg, text=f"R$ {TAXA_WIFI:.2f}  (fixo neste protótipo)",
            bg=COR_PAINEL, fg=COR_TEXTO_SUB,
            font=("Consolas", 10)
        ).grid(row=2, column=1, columnspan=2, sticky="w",
               padx=10, pady=5)

        # Duração do acesso
        tk.Label(
            card_cfg, text="Duração do acesso:",
            bg=COR_PAINEL, fg=COR_TEXTO,
            font=("Consolas", 10)
        ).grid(row=3, column=0, sticky="w", padx=15, pady=5)

        tk.Label(
            card_cfg, text=f"{DURACAO_WIFI_MIN} minutos  (fixo neste protótipo)",
            bg=COR_PAINEL, fg=COR_TEXTO_SUB,
            font=("Consolas", 10)
        ).grid(row=3, column=1, columnspan=2, sticky="w",
               padx=10, pady=(5, 15))

        # Botão salvar
        self.btn_salvar = UIHelper.botao_primario(
            card_cfg, "💾  SALVAR CONFIGURAÇÕES",
            self._salvar_config, largura=26
        )
        self.btn_salvar.grid(row=4, column=0, columnspan=3,
                              padx=15, pady=(0, 15))

        # Feedback de salvamento
        self.var_cfg_status = tk.StringVar(value="")
        tk.Label(
            card_cfg, textvariable=self.var_cfg_status,
            bg=COR_PAINEL, font=("Consolas", 9)
        ).grid(row=5, column=0, columnspan=3, pady=(0, 10))

        # ── Card de Relatório ─────────────────────────────
        card_rel = UIHelper.frame_card(self)
        card_rel.grid(row=3, column=0, sticky="ew", padx=20, pady=5)
        card_rel.columnconfigure(0, weight=1)

        frame_titulo_rel = tk.Frame(card_rel, bg=COR_PAINEL)
        frame_titulo_rel.grid(row=0, column=0, sticky="ew", padx=15,
                               pady=(12, 5))

        UIHelper.label_titulo(
            frame_titulo_rel, "RELATÓRIO DE TRANSAÇÕES", 11
        ).pack(side="left")

        UIHelper.botao_secundario(
            frame_titulo_rel, "↻ Atualizar",
            self._carregar_relatorio, largura=10
        ).pack(side="right")

        # Métricas em destaque
        frame_metricas = tk.Frame(card_rel, bg=COR_PAINEL)
        frame_metricas.grid(row=1, column=0, sticky="ew", padx=15, pady=5)

        self.var_total_trans  = tk.StringVar(value="0")
        self.var_total_taxa   = tk.StringVar(value="R$ 0,00")
        self.var_media_compra = tk.StringVar(value="R$ 0,00")

        metricas = [
            ("Total de transações", self.var_total_trans,  COR_SECUNDARIA),
            ("Taxas arrecadadas",    self.var_total_taxa,   COR_PRIMARIA),
            ("Ticket médio",         self.var_media_compra, COR_ALERTA),
        ]

        for i, (label, var, cor) in enumerate(metricas):
            frame_m = tk.Frame(frame_metricas, bg=COR_BORDA)
            frame_m.grid(row=0, column=i, padx=8, pady=5, sticky="ew")
            frame_metricas.columnconfigure(i, weight=1)

            tk.Label(
                frame_m, text=label,
                bg=COR_BORDA, fg=COR_TEXTO_SUB,
                font=("Consolas", 8)
            ).pack(pady=(8, 2), padx=10)

            tk.Label(
                frame_m, textvariable=var,
                bg=COR_BORDA, fg=cor,
                font=("Consolas", 14, "bold")
            ).pack(pady=(0, 8), padx=10)

        # Tabela de transações (Treeview)
        frame_tabela = tk.Frame(card_rel, bg=COR_PAINEL)
        frame_tabela.grid(row=2, column=0, sticky="ew", padx=15, pady=5)
        frame_tabela.columnconfigure(0, weight=1)

        colunas = ("id", "cliente", "compra", "taxa", "total", "data_hora", "wifi")
        self.tabela = ttk.Treeview(
            frame_tabela, columns=colunas,
            show="headings", height=8
        )

        # Estilo do Treeview
        estilo = ttk.Style()
        estilo.theme_use("clam")
        estilo.configure(
            "Treeview",
            background=COR_PAINEL,
            foreground=COR_TEXTO,
            rowheight=24,
            fieldbackground=COR_PAINEL,
            bordercolor=COR_BORDA,
            borderwidth=0
        )
        estilo.configure(
            "Treeview.Heading",
            background=COR_BORDA,
            foreground=COR_TEXTO,
            font=("Consolas", 9, "bold"),
            relief="flat"
        )
        estilo.map(
            "Treeview",
            background=[("selected", COR_SECUNDARIA)],
            foreground=[("selected", "#FFFFFF")]
        )

        # Cabeçalhos e larguras
        headers = {
            "id":       ("ID",         50),
            "cliente":  ("Cliente",   130),
            "compra":   ("Compra",     80),
            "taxa":     ("Taxa",       60),
            "total":    ("Total",      80),
            "data_hora":("Data/Hora", 140),
            "wifi":     ("Wi-Fi",      60),
        }
        for col, (titulo, largura) in headers.items():
            self.tabela.heading(col, text=titulo)
            self.tabela.column(col, width=largura, anchor="center")

        # Scrollbar
        sb_y = ttk.Scrollbar(
            frame_tabela, orient="vertical",
            command=self.tabela.yview
        )
        self.tabela.configure(yscrollcommand=sb_y.set)

        self.tabela.grid(row=0, column=0, sticky="nsew")
        sb_y.grid(row=0, column=1, sticky="ns")

        # Tags de cor alternada nas linhas
        self.tabela.tag_configure("par",   background=COR_PAINEL)
        self.tabela.tag_configure("impar", background=COR_FUNDO)
        self.tabela.tag_configure(
            "wifi_sim", foreground=COR_SUCESSO
        )

        # Rodapé do relatório
        tk.Label(
            card_rel,
            text="* Taxa de R$ 0,99 por acesso Wi-Fi gerado.",
            bg=COR_PAINEL, fg=COR_TEXTO_SUB,
            font=("Consolas", 8)
        ).grid(row=3, column=0, sticky="w", padx=15, pady=(0, 12))

        # Carrega dados iniciais
        self._carregar_relatorio()

    # ── Métodos de lógica ────────────────────────────────

    def _salvar_config(self):
        """Valida e persiste o valor mínimo de compra configurado."""
        texto = self.entrada_valor_min.get().replace(",", ".").strip()
        try:
            valor = float(texto)
            if valor <= 0:
                raise ValueError("Deve ser maior que zero.")
        except ValueError as e:
            self.var_cfg_status.set(f"✗  Valor inválido: {e}")
            self.var_cfg_status.set.__self__  # forçar re-draw não é necessário
            self.after(
                10,
                lambda: self.var_cfg_status.set(f"✗  Valor inválido: {e}")
            )
            return

        self.db.salvar_config("valor_minimo", str(valor))
        self.var_cfg_status.config = None  # reset
        self.var_cfg_status.set(
            f"✓  Configuração salva: mínimo = R$ {valor:.2f}"
        )
        # Limpa a mensagem após 3 segundos
        self.after(3000, lambda: self.var_cfg_status.set(""))

    def _carregar_relatorio(self):
        """
        Atualiza a tabela e as métricas de resumo buscando
        os dados mais recentes do banco SQLite.
        """
        # Limpa a tabela
        for item in self.tabela.get_children():
            self.tabela.delete(item)

        transacoes = self.db.listar_transacoes()
        total_taxa = self.db.total_arrecadado_taxa()

        # Calcula métricas
        total_trans = len(transacoes)
        media = (
            sum(t["valor_compra"] for t in transacoes) / total_trans
            if total_trans else 0
        )

        self.var_total_trans.set(str(total_trans))
        self.var_total_taxa.set(f"R$ {total_taxa:.2f}")
        self.var_media_compra.set(f"R$ {media:.2f}")

        # Popula tabela
        for i, t in enumerate(transacoes):
            tag = "par" if i % 2 == 0 else "impar"
            wifi_txt = "✓ Sim" if t["wifi_liberado"] else "✗ Não"
            tags = (tag,)
            if t["wifi_liberado"]:
                tags = (tag, "wifi_sim")

            self.tabela.insert(
                "", "end", tags=tags,
                values=(
                    t["id"],
                    t["nome_cliente"],
                    f"R$ {t['valor_compra']:.2f}",
                    f"R$ {t['taxa_wifi']:.2f}",
                    f"R$ {t['valor_total']:.2f}",
                    t["data_hora"],
                    wifi_txt,
                )
            )


# ══════════════════════════════════════════════════════════
#  APLICATIVO PRINCIPAL — AplicativoFidelidadeWifi
# ══════════════════════════════════════════════════════════
class AplicativoFidelidadeWifi(tk.Tk):
    """
    Classe raiz do aplicativo. Gerencia:
      - Janela principal (Tk root)
      - Instâncias compartilhadas de DB e Network
      - Sistema de abas (Notebook) com Cliente e Admin
    """

    def __init__(self):
        super().__init__()
        self.title("WiFi Fidelidade — Sistema de Acesso por Compra")
        self.geometry("700x780")
        self.minsize(620, 680)
        self.configure(bg=COR_FUNDO)

        # Ícone (ignora silenciosamente se não encontrado)
        try:
            self.iconbitmap("icon.ico")
        except Exception:
            pass

        # Camada de dados e rede (singletons do app)
        self.db  = DatabaseManager(DB_PATH)
        self.net = NetworkSimulator()

        # Constrói a UI
        self._construir_barra_superior()
        self._construir_notebook()
        self._construir_barra_inferior()

        # Centraliza a janela na tela
        self._centralizar_janela()

    def _construir_barra_superior(self):
        """Barra decorativa no topo com logo e nome do sistema."""
        barra = tk.Frame(self, bg=COR_PAINEL, height=50)
        barra.pack(fill="x", side="top")
        barra.pack_propagate(False)

        tk.Label(
            barra,
            text="📶  WiFi Fidelidade",
            bg=COR_PAINEL, fg=COR_TEXTO,
            font=("Consolas", 14, "bold")
        ).pack(side="left", padx=20, pady=10)

        tk.Label(
            barra,
            text="v1.0 — Protótipo",
            bg=COR_PAINEL, fg=COR_TEXTO_SUB,
            font=("Consolas", 9)
        ).pack(side="right", padx=20)

    def _construir_notebook(self):
        """
        Cria o widget Notebook com duas abas:
          • Aba 0: Módulo do Cliente
          • Aba 1: Painel do Lojista (protegido por senha)
        """
        estilo = ttk.Style()
        estilo.configure(
            "Custom.TNotebook",
            background=COR_FUNDO,
            tabmargins=[2, 5, 2, 0]
        )
        estilo.configure(
            "Custom.TNotebook.Tab",
            background=COR_PAINEL,
            foreground=COR_TEXTO_SUB,
            padding=[16, 8],
            font=("Consolas", 10, "bold")
        )
        estilo.map(
            "Custom.TNotebook.Tab",
            background=[("selected", COR_BORDA)],
            foreground=[("selected", COR_TEXTO)],
        )

        self.notebook = ttk.Notebook(self, style="Custom.TNotebook")
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)

        # ── Aba do Cliente ────────────────────────────────
        self.tela_cliente = TelaCliente(
            self.notebook, self.db, self.net
        )
        # Wrapper com scroll
        canvas_cliente = tk.Canvas(
            self.notebook, bg=COR_FUNDO, highlightthickness=0
        )
        sb_cliente = ttk.Scrollbar(
            self.notebook, orient="vertical",
            command=canvas_cliente.yview
        )
        canvas_cliente.configure(yscrollcommand=sb_cliente.set)

        frame_scroll_cliente = tk.Frame(canvas_cliente, bg=COR_FUNDO)
        frame_scroll_cliente.bind(
            "<Configure>",
            lambda e: canvas_cliente.configure(
                scrollregion=canvas_cliente.bbox("all")
            )
        )

        canvas_cliente.create_window(
            (0, 0), window=frame_scroll_cliente, anchor="nw"
        )

        tela_c = TelaCliente(frame_scroll_cliente, self.db, self.net)
        tela_c.pack(fill="both", expand=True)

        frame_aba_cliente = tk.Frame(self.notebook, bg=COR_FUNDO)
        canvas_cliente2 = tk.Canvas(
            frame_aba_cliente, bg=COR_FUNDO, highlightthickness=0
        )
        sb2 = ttk.Scrollbar(
            frame_aba_cliente, orient="vertical",
            command=canvas_cliente2.yview
        )
        canvas_cliente2.configure(yscrollcommand=sb2.set)

        self.tela_cliente_real = TelaCliente(
            canvas_cliente2, self.db, self.net
        )
        canvas_cliente2.create_window(
            (0, 0), window=self.tela_cliente_real, anchor="nw"
        )
        self.tela_cliente_real.bind(
            "<Configure>",
            lambda e: canvas_cliente2.configure(
                scrollregion=canvas_cliente2.bbox("all")
            )
        )

        canvas_cliente2.pack(side="left", fill="both", expand=True)
        sb2.pack(side="right", fill="y")

        self.notebook.add(frame_aba_cliente, text="  📱 Cliente  ")

        # ── Aba do Lojista (placeholder até login) ────────
        self.frame_admin_container = tk.Frame(self.notebook, bg=COR_FUNDO)
        self.notebook.add(
            self.frame_admin_container, text="  🏪 Lojista  "
        )

        # Tela de boas-vindas no painel admin (antes do login)
        self._montar_tela_boas_vindas_admin()

        # Intercepta clique na aba do lojista
        self.notebook.bind("<<NotebookTabChanged>>", self._ao_trocar_aba)

    def _montar_tela_boas_vindas_admin(self):
        """Tela exibida na aba do lojista enquanto não está autenticado."""
        for w in self.frame_admin_container.winfo_children():
            w.destroy()

        frame = tk.Frame(self.frame_admin_container, bg=COR_FUNDO)
        frame.place(relx=0.5, rely=0.5, anchor="center")

        tk.Label(
            frame,
            text="🔐",
            bg=COR_FUNDO, fg=COR_ALERTA,
            font=("Consolas", 48)
        ).pack(pady=(0, 10))

        tk.Label(
            frame,
            text="ÁREA RESTRITA",
            bg=COR_FUNDO, fg=COR_ALERTA,
            font=("Consolas", 18, "bold")
        ).pack()

        tk.Label(
            frame,
            text="Apenas o lojista possui acesso a este painel.",
            bg=COR_FUNDO, fg=COR_TEXTO_SUB,
            font=("Consolas", 10)
        ).pack(pady=(5, 20))

        UIHelper.botao_primario(
            frame, "🔓  ENTRAR COMO LOJISTA",
            self._solicitar_login_admin, largura=26
        ).pack()

    def _ao_trocar_aba(self, event):
        """
        Detecta a troca de aba. Se for para a aba do lojista
        e o painel ainda não estiver montado, exibe tela de boas-vindas.
        """
        idx_selecionado = self.notebook.index(self.notebook.select())
        if idx_selecionado == 1:
            # Verifica se a TelaAdmin já foi instanciada
            filhos = self.frame_admin_container.winfo_children()
            ja_logado = any(isinstance(f, TelaAdmin) for f in filhos)
            if not ja_logado:
                self._montar_tela_boas_vindas_admin()

    def _solicitar_login_admin(self):
        """Abre a janela modal de login do administrador."""
        TelaLoginAdmin(self, callback_sucesso=self._abrir_painel_admin)

    def _abrir_painel_admin(self):
        """
        Chamado após autenticação bem-sucedida.
        Substitui o conteúdo da aba pelo painel completo do lojista.
        """
        for w in self.frame_admin_container.winfo_children():
            w.destroy()

        # Scroll wrapper para o painel admin
        canvas_adm = tk.Canvas(
            self.frame_admin_container, bg=COR_FUNDO,
            highlightthickness=0
        )
        sb_adm = ttk.Scrollbar(
            self.frame_admin_container, orient="vertical",
            command=canvas_adm.yview
        )
        canvas_adm.configure(yscrollcommand=sb_adm.set)

        tela_admin = TelaAdmin(canvas_adm, self.db)
        canvas_adm.create_window((0, 0), window=tela_admin, anchor="nw")
        tela_admin.bind(
            "<Configure>",
            lambda e: canvas_adm.configure(
                scrollregion=canvas_adm.bbox("all")
            )
        )

        canvas_adm.pack(side="left", fill="both", expand=True)
        sb_adm.pack(side="right", fill="y")

        # Habilita scroll com mousewheel
        canvas_adm.bind_all(
            "<MouseWheel>",
            lambda e: canvas_adm.yview_scroll(-1 * (e.delta // 120), "units")
        )

    def _construir_barra_inferior(self):
        """Barra de status na parte inferior da janela."""
        barra = tk.Frame(self, bg=COR_BORDA, height=28)
        barra.pack(fill="x", side="bottom")
        barra.pack_propagate(False)

        tk.Label(
            barra,
            text=f"  🗄️ Banco: {os.path.abspath(DB_PATH)}",
            bg=COR_BORDA, fg=COR_TEXTO_SUB,
            font=("Consolas", 8)
        ).pack(side="left", padx=10)

        self.var_status = tk.StringVar(
            value=f"Python {sys.version.split()[0]}  |  SQLite3  |  Tkinter"
        )
        tk.Label(
            barra, textvariable=self.var_status,
            bg=COR_BORDA, fg=COR_TEXTO_SUB,
            font=("Consolas", 8)
        ).pack(side="right", padx=10)

    def _centralizar_janela(self):
        """Posiciona a janela no centro da tela do monitor."""
        self.update_idletasks()
        w = self.winfo_width()
        h = self.winfo_height()
        x = (self.winfo_screenwidth()  // 2) - (w // 2)
        y = (self.winfo_screenheight() // 2) - (h // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")


# ─────────────────────────────────────────────────────────
#  PONTO DE ENTRADA
# ─────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 60)
    print("  WIFI FIDELIDADE — Sistema de Acesso por Compra")
    print("  Protótipo Funcional | Python + Tkinter + SQLite3")
    print("=" * 60)
    print(f"  Banco de dados : {os.path.abspath(DB_PATH)}")
    print(f"  Senha admin    : {SENHA_ADMIN}")
    print(f"  Taxa Wi-Fi     : R$ {TAXA_WIFI:.2f}")
    print(f"  Valor mínimo   : R$ {VALOR_MINIMO_PAD:.2f} (padrão)")
    print("=" * 60)
    print("  Iniciando interface gráfica...\n")

    app = AplicativoFidelidadeWifi()
    app.mainloop()

    print("\n  Aplicativo encerrado. Banco de dados preservado.")
    print("=" * 60)
