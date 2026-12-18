"""
Interface gráfica da Calculadora de Preço Teto.

Execute com: python app.py
Dependências: pip install -r requirements.txt
"""

import tkinter as tk
import json
from tkinter import ttk, messagebox, filedialog
from pathlib import Path
from queue import Queue, Empty
from threading import Thread
from statistics import median
import math

from api import buscar_ativo, buscar_relatorios, normalizar_ticker

from calculadora import Ativo, Carteira, Calculadora, referencias, referencias_etf, historico_etf, cotacoes_mensais, crescimento_historico

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
from matplotlib.ticker import StrMethodFormatter


class Aplicativo:
    def __init__(self, raiz):
        self.raiz = raiz
        self.raiz.title("Valora")
        self.raiz.geometry("1180x800")
        self.raiz.minsize(900, 640)

        self.carteira = Carteira(Path(__file__).resolve().with_name("carteira.json"))
        self.arquivo_parametros = Path(__file__).resolve().with_name("parametros.json")
        self.parametros = self._carregar_parametros()
        self.calculadora = Calculadora(self.parametros)
        self.ativos = []
        self.dados_online = {}
        self.legado = False
        self.ticker_formulario = None
        self.ocupado = False
        self.ativo_analisado = None

        self._configurar_estilo()
        self._montar_interface()
        self.atualizar_carteira()

    def _configurar_estilo(self):
        estilo = ttk.Style()
        try:
            estilo.theme_use("clam")
        except tk.TclError:
            pass
        # Paleta centralizada: altere aqui as cores da interface.
        fundo = "#F1F5F4"
        texto = "#19332E"
        azul = "#087F70"
        self.raiz.configure(bg=fundo)
        estilo.configure(".", font=("Segoe UI", 11), background=fundo, foreground=texto)
        estilo.configure("TFrame", background=fundo)
        estilo.configure("TLabel", background=fundo)
        estilo.configure("Treeview", rowheight=29, background="white",
                         fieldbackground="white", borderwidth=0)
        estilo.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                         background="#E2ECE8", relief="flat", padding=8)
        estilo.map("Treeview", background=[("selected", "#D0EAE2")],
                   foreground=[("selected", texto)])
        estilo.configure("TButton", padding=(14, 10), relief="flat",
                         background="#E0EBE7", borderwidth=0)
        estilo.map("TButton", background=[("active", "#CBE2DB")])
        estilo.configure("Principal.TButton", background=azul, foreground="white")
        estilo.map("Principal.TButton", background=[("active", "#066357")])
        estilo.configure("TEntry", padding=8, fieldbackground="white")
        estilo.configure("TCombobox", padding=8)
        estilo.configure("TNotebook", borderwidth=0, background=fundo)
        estilo.configure("TNotebook.Tab", padding=(17, 8), background=fundo)
        estilo.map("TNotebook.Tab", background=[("selected", "#D0EAE2")],
                   foreground=[("selected", azul)])
        estilo.configure("Titulo.TLabel", font=("Segoe UI", 19, "bold"))
        estilo.configure("Subtitulo.TLabel", font=("Segoe UI", 10), foreground="#64748B")
        estilo.configure("Dados.Treeview", rowheight=27)
        estilo.configure("Dados.TNotebook.Tab", padding=(8, 6))
        estilo.configure("Ajuda.TButton", padding=(3, 2))
        estilo.configure("Compacto.TButton", padding=(8, 5))
        estilo.configure("Premissa.TEntry", padding=4)
        estilo.configure("Topo.TFrame", background="#173D36")
        estilo.configure("Marca.TLabel", background="#173D36", foreground="#FFFFFF", font=("Segoe UI", 22, "bold"))
        estilo.configure("Topo.TLabel", background="#173D36", foreground="#BCE0D5", font=("Segoe UI", 10))
        estilo.configure("Cartao.TFrame", background="white")
        estilo.configure("CartaoTitulo.TLabel", background="white", foreground="#556C65", font=("Segoe UI", 10))
        estilo.configure("CartaoValor.TLabel", background="white", foreground=texto, font=("Segoe UI", 19, "bold"))
        estilo.configure("Positivo.CartaoValor.TLabel", foreground="#087F70")
        estilo.configure("Negativo.CartaoValor.TLabel", foreground="#B34A50")

    def _montar_interface(self):
        topo = ttk.Frame(self.raiz, padding=(23, 9), style="Topo.TFrame")
        topo.pack(fill="x")
        ttk.Label(topo, text="Valora", style="Marca.TLabel").pack(anchor="w")

        self.abas = ttk.Notebook(self.raiz)
        self.abas.pack(fill="both", expand=True, padx=18, pady=(10, 14))

        self.aba_carteira = ttk.Frame(self.abas, padding=12)
        self.aba_cadastro = ttk.Frame(self.abas, padding=12)
        self.aba_analise = ttk.Frame(self.abas, padding=12)
        self.aba_comparacao = ttk.Frame(self.abas, padding=12)
        self.aba_parametros = ttk.Frame(self.abas, padding=12)

        self.abas.add(self.aba_carteira, text="Carteira")
        self.abas.add(self.aba_cadastro, text="Cadastro")
        self.abas.add(self.aba_analise, text="Análise")
        self.abas.add(self.aba_comparacao, text="Comparar")
        self.abas.add(self.aba_parametros, text="Configuração")

        self._montar_aba_carteira()
        self._montar_aba_cadastro()
        self._montar_aba_analise()
        self._montar_aba_comparacao()
        self._montar_aba_parametros()

    def _carregar_parametros(self):
        try:
            with self.arquivo_parametros.open("r", encoding="utf-8") as arquivo:
                return json.load(arquivo)
        except (FileNotFoundError, OSError, ValueError):
            return {}

    def _montar_aba_parametros(self):
        ttk.Label(self.aba_parametros, text="Premissas da análise", style="Titulo.TLabel").pack(anchor="w")
        barra = ttk.Frame(self.aba_parametros)
        barra.pack(fill="x", pady=(6, 8))
        ttk.Label(barra, text="Ativo de referência").pack(side="left")
        self.referencia_ticker = ttk.Combobox(barra, state="readonly", width=13)
        self.referencia_ticker.pack(side="left", padx=8)
        self.referencia_ticker.bind("<<ComboboxSelected>>", lambda _: self._atualizar_referencias())
        ttk.Button(barra, text="Editar dados", command=self._editar_referencia).pack(side="right")
        ttk.Button(barra, text="Editar ROE/payout", command=self._editar_indicadores).pack(side="right", padx=5)
        previa = ttk.Frame(self.aba_parametros, style="Cartao.TFrame", padding=(12, 7))
        previa.pack(fill="x", pady=(0, 8))
        self.previa_titulo = tk.StringVar(value="Preço-teto")
        self.previa_detalhe = tk.StringVar(value="Selecione um ativo.")
        ttk.Button(previa, text="Ver análise", style="Principal.TButton",
                   command=lambda: self.aplicar_parametros(abrir=True)).pack(side="right")
        ttk.Label(previa, textvariable=self.previa_titulo, style="CartaoValor.TLabel").pack(anchor="w")
        ttk.Label(previa, textvariable=self.previa_detalhe, style="CartaoTitulo.TLabel", wraplength=660).pack(anchor="w")
        c = self.calculadora.configuracao
        self.formulas = {}
        self.referencias_campos = {}
        conteudo = ttk.Frame(self.aba_parametros)
        conteudo.pack(fill="both", expand=True)
        conteudo.columnconfigure(0, weight=1, uniform="painel")
        conteudo.columnconfigure(1, weight=1, uniform="painel")
        conteudo.rowconfigure(0, weight=1)
        modelos_abas = ttk.Notebook(conteudo, style="Dados.TNotebook")
        self.abas_modelos = modelos_abas
        modelos_abas.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        dados_abas = ttk.Notebook(conteudo, style="Dados.TNotebook")
        dados_abas.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.tabelas_referencia = {}
        for chave, nome, colunas in (
            ("indicadores", "Indicadores", ("Indicador", "Valor")),
            ("resultados", "Resultados", ("Modelo", "Preço-teto", "Observação")),
            ("proventos", "Proventos", ("Fim do período", "R$/ação", "g anual")),
            ("fundamentos", "Exercícios", ("Data", "ROE", "Payout caixa", "LPA")),
            ("cotacoes", "Cotações", ("Mês", "Preço (R$)")),
        ):
            aba = ttk.Frame(dados_abas, padding=4)
            dados_abas.add(aba, text=nome)
            tabela = ttk.Treeview(aba, columns=colunas, show="headings", height=8, style="Dados.Treeview")
            for coluna in colunas:
                tabela.heading(coluna, text=coluna)
                tabela.column(coluna, width=175 if coluna in ("Indicador", "Observação", "Modelo") else 90, anchor="w" if coluna == "Indicador" else "center")
            scroll = ttk.Scrollbar(aba, command=tabela.yview)
            tabela.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right", fill="y")
            tabela.pack(fill="both", expand=True)
            self.tabelas_referencia[chave] = tabela
        self.tabelas_referencia["fundamentos"].bind("<Double-1>", lambda _: self._editar_exercicio())
        self.fonte_referencia = tk.StringVar(value="Cadastre um ativo para consultar referências.")
        ttk.Label(conteudo, textvariable=self.fonte_referencia, wraplength=750, style="Subtitulo.TLabel").grid(row=1, column=0, columnspan=2, sticky="w", pady=5)

        def ajuda(titulo, texto):
            def abrir():
                messagebox.showinfo(titulo, texto, parent=self.raiz)
            return abrir

        modelos = [
            ("Graham", "graham_ativo", "Graham = √(K × LPA × VPA)", "Estima um valor usando lucro por ação e valor patrimonial. K maior deixa o teto maior.", [("graham_k", "Constante K", c["graham_k"])]),
            ("Bazin", "bazin_ativo", "Bazin = dividendos médios ÷ yield exigido", "Relaciona renda anual e retorno mínimo. Yield maior deixa o preço-teto menor.", [("bazin_taxa", "Yield exigido (%)", c["bazin_taxa"] * 100)]),
            ("Gordon", "gordon_ativo", "Gordon = D₁ ÷ (retorno − crescimento)", "Projeta dividendos com crescimento constante. Use crescimento abaixo do retorno.", [("gordon_taxa", "Retorno exigido (%)", c["gordon_taxa"] * 100), ("gordon_crescimento", "Crescimento (%)", c["gordon_crescimento"] * 100)]),
            ("Projeção", "projecao_ativa", "Teto = (Σ Dₜ/(1+k)ᵗ + VT/(1+k)ⁿ) × (1−m)\nVT = Dₙ × (1+g final)/(k−g final)", "Desconta os proventos e o valor terminal a hoje. O crescimento inicial pode ser diferente do crescimento perpétuo.", [("projecao_taxa", "Retorno k (%)", c["projecao_taxa"] * 100), ("projecao_crescimento", "Crescimento g (%)", c["projecao_crescimento"] * 100), ("projecao_terminal", "g final (%)", c["projecao_terminal"] * 100), ("projecao_anos", "Anos (n)", c["projecao_anos"]), ("projecao_margem", "Segurança m (%)", c["projecao_margem"] * 100)]),
        ]
        dicas = {
            "graham_k": "K representa o produto dos múltiplos P/L e P/VP assumidos. 22,5 é a referência tradicional; os múltiplos atuais são apenas contexto.",
            "bazin_taxa": "Yield mínimo anual. Uma taxa maior reduz o teto. Compare com o yield histórico observado.",
            "gordon_taxa": "Retorno anual que você exige pelo risco assumido. Deve superar g. Um k maior reduz o teto.",
            "gordon_crescimento": "Crescimento perpétuo dos dividendos. Compare média, mediana e crescimento composto histórico. ROE × retenção é uma hipótese para ações.",
            "projecao_taxa": "Taxa de desconto anual. Quanto maior, menor o valor presente. Deve superar o crescimento final.",
            "projecao_crescimento": "Crescimento dos dividendos durante o horizonte explícito. Consulte o histórico à direita.",
            "projecao_terminal": "Crescimento perpétuo após o horizonte explícito. Deve ser menor que k; pequenas mudanças têm grande efeito.",
            "projecao_anos": "Quantidade de anos da fase inicial (1 a 50). Depende da duração plausível da fase de crescimento.",
            "projecao_margem": "Desconto adicional sobre o valor presente. Aumentá-lo reduz o preço-teto.",
        }
        for nome, chave_ativo, formula, explicacao, campos in modelos:
            card = ttk.Frame(modelos_abas, padding=8)
            modelos_abas.add(card, text=nome)
            ativo_var = tk.BooleanVar(value=c[chave_ativo])
            self.formulas[chave_ativo] = ativo_var
            ttk.Checkbutton(card, text="Incluir no resultado", variable=ativo_var).grid(row=0, column=0, sticky="w")
            ttk.Button(card, text="ⓘ", width=2, style="Ajuda.TButton", command=ajuda(nome, explicacao)).grid(row=0, column=2, sticky="e")
            ttk.Label(card, text=formula, wraplength=370, font=("Segoe UI", 10, "bold")).grid(row=1, column=0, columnspan=3, sticky="w", pady=(5, 6))
            for linha, (chave, rotulo, valor) in enumerate(campos, start=2):
                ttk.Label(card, text=rotulo).grid(row=linha, column=0, sticky="w", pady=2)
                entrada = ttk.Entry(card, width=9, style="Premissa.TEntry")
                entrada.insert(0, f"{valor:g}".replace(".", ","))
                entrada.grid(row=linha, column=1, sticky="e", pady=2)
                ttk.Button(card, text="ⓘ", width=2, style="Ajuda.TButton", command=ajuda(rotulo, dicas[chave])).grid(row=linha, column=2)
                self.formulas[chave] = entrada
            card.columnconfigure(0, weight=0)
            ref = tk.StringVar(value="Selecione um ativo.")
            self.referencias_campos[nome] = ref
            ttk.Label(card, textvariable=ref, wraplength=370, style="Subtitulo.TLabel").grid(row=8, column=0, columnspan=3, sticky="w", pady=6)
            if nome in ("Gordon", "Projeção"):
                opcoes = ttk.Combobox(card, state="readonly", values=("g médio", "g mediano", "g composto (CAGR)", "g sustentável"), width=19)
                opcoes.current(2)
                opcoes.grid(row=9, column=0, sticky="w")
                destino = "gordon_crescimento" if nome == "Gordon" else "projecao_crescimento"
                ttk.Button(card, text="Usar g", style="Ajuda.TButton", command=lambda o=opcoes, d=destino: self._usar_crescimento(o, d)).grid(row=9, column=1, columnspan=2, sticky="e")
        self.aba_etf = ttk.Frame(modelos_abas, padding=10)
        modelos_abas.add(self.aba_etf, text="ETFs")
        self._montar_configuracao_etf(c, ajuda)
        rodape = ttk.Frame(self.aba_parametros)
        rodape.pack(fill="x", pady=(5, 0))
        ttk.Button(rodape, text="Aplicar e recalcular", style="Principal.TButton", command=self.aplicar_parametros).pack(side="left")
        for campo in self.formulas.values():
            if isinstance(campo, tk.BooleanVar):
                campo.trace_add("write", lambda *_: self._previa_configuracao())
            else:
                campo.bind("<KeyRelease>", lambda _: self._previa_configuracao())
        self.status_parametros = tk.StringVar(value="")
        ttk.Label(rodape, textvariable=self.status_parametros, style="Subtitulo.TLabel").pack(side="left", padx=10)

    def _montar_configuracao_etf(self, c, ajuda):
        card = ttk.Frame(self.aba_etf, padding=(4, 0))
        card.pack(anchor="nw")
        for linha, (chave, nome, formula, dica) in enumerate((
            ("etf_nav_ativo", "Patrimônio por cota (NAV)", "Teto = NAV × (1 − desconto)", "Compara com o patrimônio líquido por cota. NAV acompanha o valor dos ativos do fundo, que pode cair. Confira a data e a moeda."),
            ("etf_historico_ativo", "Faixa histórica", "Teto = percentil P dos fechamentos", "P25 indica um nível dentro do quarto inferior dos preços observados. É referência técnica, não valor intrínseco."),
            ("etf_cenario_ativo", "Retorno exigido", "Teto = preço futuro ÷ (1 + k)ⁿ", "Simulação de retorno por valorização, sem distribuições. Informe preço futuro em reais, prazo e retorno anual para cada ETF."),
        )):
            base = linha * 4
            var = tk.BooleanVar(value=c[chave])
            self.formulas[chave] = var
            ttk.Checkbutton(card, text=nome, variable=var).grid(row=base, column=0, columnspan=2, sticky="w", pady=(4, 0))
            ttk.Button(card, text="ⓘ", width=2, style="Ajuda.TButton", command=ajuda(nome, dica)).grid(row=base, column=2)
            ttk.Label(card, text=formula, style="Subtitulo.TLabel").grid(row=base+1, column=0, columnspan=3, sticky="w")
            campos = {
                "etf_nav_ativo": [("etf_desconto", "Desconto (%)", c["etf_desconto"]*100)],
                "etf_historico_ativo": [("etf_meses", "Janela (meses)", c["etf_meses"]), ("etf_percentil", "Percentil (0–100)", c["etf_percentil"])],
                "etf_cenario_ativo": [],
            }[chave]
            for i, (key, titulo, valor) in enumerate(campos, base+2):
                ttk.Label(card, text=titulo).grid(row=i, column=0, sticky="w")
                entrada = ttk.Entry(card, width=9, style="Premissa.TEntry")
                entrada.insert(0, f"{valor:g}".replace(".", ","))
                entrada.grid(row=i, column=1, sticky="e")
                self.formulas[key] = entrada
        ttk.Button(card, text="Editar NAV e cenário do ETF", command=self._editar_etf, style="Principal.TButton").grid(row=10, column=0, columnspan=3, sticky="w", pady=4)
        self.referencias_campos["ETFs"] = tk.StringVar(value="Selecione um ETF.")
        ttk.Label(card, textvariable=self.referencias_campos["ETFs"], wraplength=370, style="Subtitulo.TLabel").grid(row=11, column=0, columnspan=3, sticky="w")

    def _editar_etf(self):
        ativo = self._ativo_referencia()
        if not ativo or ativo.tipo != "etf":
            messagebox.showinfo("ETF", "Selecione um ativo do tipo ETF na configuração.")
            return
        janela = tk.Toplevel(self.raiz)
        janela.title(f"{ativo.ticker} · Premissas do ETF")
        janela.transient(self.raiz)
        janela.grab_set()
        quadro = ttk.Frame(janela, padding=18)
        quadro.pack(fill="both", expand=True)
        ttk.Label(quadro, text="Dados específicos deste ETF", style="Titulo.TLabel").grid(row=0, column=0, columnspan=2, sticky="w")
        r = referencias_etf(ativo)
        entradas = {}
        for i, (chave, rotulo, valor) in enumerate((
            ("nav", "NAV manual (R$ por cota)", r["nav"] if r["nav_manual"] else None),
            ("alvo", "Preço futuro esperado (R$)", r["alvo"]),
            ("taxa", "Retorno exigido k (% ao ano)", r["taxa"]*100),
            ("anos", "Horizonte n (anos)", r["anos"]),
        ), 1):
            ttk.Label(quadro, text=rotulo).grid(row=i, column=0, sticky="w", pady=5, padx=(0, 10))
            entrada = ttk.Entry(quadro, width=16)
            entrada.grid(row=i, column=1)
            if valor is not None:
                entrada.insert(0, f"{valor:g}")
            entradas[chave] = entrada
        g, intervalo = crescimento_historico(ativo)
        ttk.Label(quadro, text="Crescimento anual do cenário (%)").grid(row=5, column=0, sticky="w")
        crescimento = ttk.Entry(quadro, width=16)
        crescimento.grid(row=5, column=1)
        if g is not None:
            crescimento.insert(0, f"{g*100:.2f}")
        def calcular_alvo():
            try:
                taxa = self._numero(crescimento.get(), "g", True)/100
                anos = self._numero(entradas["anos"].get(), "anos", True)
                if taxa <= -1 or not 1 <= anos <= 50:
                    raise ValueError("Use g > -100% e prazo de 1 a 50 anos.")
                alvo = ativo.preco * (1+taxa)**anos
                entradas["alvo"].delete(0, "end")
                entradas["alvo"].insert(0, f"{alvo:.2f}")
            except (ValueError, OverflowError) as erro:
                messagebox.showerror("Cenário", str(erro), parent=janela)
        ttk.Button(quadro, text="Projetar preço futuro", command=calcular_alvo).grid(row=6, column=0, columnspan=2, sticky="w")
        ttk.Label(quadro, text=f"CAGR observado: {g:.1%} em {intervalo} meses." if g is not None else "CAGR anual indisponível (mínimo de 12 meses entre cotações).",
                  style="Subtitulo.TLabel").grid(row=7, column=0, columnspan=2, sticky="w")
        ttk.Label(quadro, text="NAV vazio usa a fonte online, quando disponível.\nPreço futuro vazio desativa o cálculo do cenário.\nUse estimativas em reais, inclusive o efeito cambial.", style="Subtitulo.TLabel").grid(row=8, column=0, columnspan=2, sticky="w", pady=8)
        def salvar():
            try:
                valores = {k: self._numero(e.get(), k, k in ("taxa", "anos")) for k,e in entradas.items()}
                if any(valores[k] is not None and valores[k] <= 0 for k in ("nav", "alvo", "taxa")):
                    raise ValueError("NAV, preço futuro e retorno precisam ser positivos.")
                n = valores["anos"]
                if not 1 <= n <= 50 or n != int(n):
                    raise ValueError("Horizonte deve ser um número inteiro de 1 a 50 anos.")
                valores["taxa"] /= 100
                ativo.dados_online["ticker"] = ativo.ticker
                ativo.dados_online["etf_manuais"] = {k: v for k,v in valores.items() if v is not None}
                self.carteira.salvar(ativo)
                if self.ticker_formulario == ativo.ticker:
                    self.dados_online["etf_manuais"] = ativo.dados_online["etf_manuais"]
                self.atualizar_carteira()
                self.analisar(ativo, abrir=False)
                janela.destroy()
            except (ValueError, OSError) as erro:
                messagebox.showerror("ETF", str(erro), parent=janela)
        ttk.Button(quadro, text="Salvar e recalcular", style="Principal.TButton", command=salvar).grid(row=9, column=0, columnspan=2, sticky="ew")

    def _ativo_referencia(self):
        return next((a for a in self.ativos if a.ticker == self.referencia_ticker.get()), None)

    def _usar_crescimento(self, opcoes, destino):
        ativo = self._ativo_referencia()
        if ativo:
            chave = ("media_g", "mediana_g", "cagr", "sustentavel")[opcoes.current()]
            valor = referencias(ativo)[chave]
            if valor is not None:
                entrada = self.formulas[destino]
                entrada.delete(0, "end")
                entrada.insert(0, f"{valor:.4f}")
                self.status_parametros.set("Referência copiada. Revise e aplique.")
                self._previa_configuracao()
                return
        self.status_parametros.set("Referência indisponível.")

    def _atualizar_referencias(self):
        ativo = self._ativo_referencia()
        for tabela in self.tabelas_referencia.values():
            tabela.delete(*tabela.get_children())
        self._previa_configuracao()
        if not ativo:
            self.fonte_referencia.set("Cadastre um ativo para consultar referências.")
            for ref in self.referencias_campos.values():
                ref.set("Selecione um ativo.")
            return
        r = referencias(ativo)
        def fmt(n, sufixo=""):
            return "—" if n is None else f"{n:.2f}{sufixo}".replace(".", ",")
        indicadores = self.tabelas_referencia["indicadores"]
        etf = referencias_etf(ativo)
        precos = historico_etf(ativo, self.calculadora.configuracao["etf_meses"])
        if ativo.tipo == "etf":
            self.abas_modelos.select(self.aba_etf)
            g, intervalo = crescimento_historico(ativo)
            dados = [
                ("Preço (R$)", fmt(ativo.preco)),
                ("NAV (R$)", fmt(etf["nav"])),
                ("Origem do NAV", "Manual" if etf["nav_manual"] else ("Yahoo · sem data confirmada" if etf["nav"] else "Indisponível")),
                ("Ágio / desconto", fmt(etf["agio"], "%")),
                ("Meses com cotação", len(precos)),
                ("Mínimo da janela", fmt(min(precos) if precos else None)),
                ("Mediana da janela", fmt(median(precos) if precos else None)),
                ("Máximo da janela", fmt(max(precos) if precos else None)),
                ("CAGR do preço", fmt(g*100 if g is not None else None, "%")),
                ("Intervalo do CAGR (meses)", intervalo),
                ("Preço futuro (R$)", fmt(etf["alvo"])),
                ("Retorno exigido", fmt(etf["taxa"]*100, "%")),
                ("Prazo (anos)", fmt(etf["anos"])),
            ]
        else:
            if self.abas_modelos.select() == str(self.aba_etf):
                self.abas_modelos.select(0)
            dados = [
            ("Preço (R$)", fmt(ativo.preco)), ("LPA (R$)", fmt(ativo.lpa)), ("VPA (R$)", fmt(ativo.vpa)),
            ("P/L", fmt(r["pl"])), ("P/VP", fmt(r["pvp"])), ("Yield recente", fmt(r["yield"], "%")),
            ("Yield médio / preço atual", fmt(r["yield_medio"], "%")), ("ROE (12m)", fmt(r["roe"], "%")),
            ("Payout (12m)", fmt(r["payout"], "%")), ("g médio", fmt(r["media_g"], "%")),
            ("g mediano", fmt(r["mediana_g"], "%")), ("g composto (CAGR)", fmt(r["cagr"], "%")),
            ("g = ROE × retenção", fmt(r["sustentavel"], "%")),
            ]
        for nome, valor in dados:
            indicadores.insert("", "end", values=(nome, valor))
        for item in reversed(ativo.dados_online.get("historico", [])):
            self.tabelas_referencia["cotacoes"].insert("", "end", values=(item["data"], fmt(item["preco"])))
        self.referencias_campos["ETFs"].set(
            f"NAV R$ {fmt(etf['nav'])} · ágio {fmt(etf['agio'], '%')}\n"
            f"{len(precos)} fechamentos na janela · mediana R$ {fmt(median(precos) if precos else None)}"
            if ativo.tipo == "etf" else "Selecione um ETF.")
        periodos = ativo.dados_online.get("periodos_dividendos", [])
        datas = [p["fim"] for p in periodos] if [p["total"] for p in periodos] == ativo.dividendos else []
        if ativo.dividendos_anuais:
            for i, d in enumerate(ativo.dividendos):
                self.tabelas_referencia["proventos"].insert("", "end", values=(datas[i] if datas else f"Período {i+1}", fmt(d), fmt(r["crescimento"][i-1], "%") if i else "—"))
        ajustes = ativo.dados_online.get("exercicios_manuais", {})
        for ano in ativo.dados_online.get("fundamentos_anuais", []):
            valores = {**ano, **ajustes.get(ano["data"], {})}
            self.tabelas_referencia["fundamentos"].insert("", "end", iid=ano["data"], values=(ano["data"] + (" *" if ano["data"] in ajustes else ""), fmt(valores["roe"], "%"), fmt(valores["payout"], "%"), fmt(valores["lpa"])))
        crescimento = f"g médio {fmt(r['media_g'], '%')} · mediano {fmt(r['mediana_g'], '%')} · CAGR {fmt(r['cagr'], '%')}\nROE {fmt(r['roe'], '%')} · payout {fmt(r['payout'], '%')} · g sustentável {fmt(r['sustentavel'], '%')}"
        self.referencias_campos["Graham"].set(f"LPA: R$ {fmt(ativo.lpa)} · VPA: R$ {fmt(ativo.vpa)}\nP/L: {fmt(r['pl'])} · P/VP: {fmt(r['pvp'])}")
        self.referencias_campos["Bazin"].set(f"Yield recente: {fmt(r['yield'], '%')} · médio: {fmt(r['yield_medio'], '%')}")
        for nome in ("Gordon", "Projeção"):
            self.referencias_campos[nome].set(crescimento)
        dados = ativo.dados_online
        manual = " · ROE/payout ajustados manualmente" if dados.get("referencias_manuais") else ""
        nota = "NAV é patrimônio por cota. Histórico e cenário são referências de entrada." if ativo.tipo == "etf" else "Payout anual = dividendos pagos em caixa / lucro. Duplo clique em exercício para editar (*)."
        self.fonte_referencia.set(f"{ativo.ticker} · {dados.get('fonte', 'Dados manuais')} · {dados.get('data_preco', 'sem data')}{manual} | {nota}")

    def _editar_referencia(self):
        ativo = self._ativo_referencia()
        if ativo:
            self._preencher_formulario(ativo)
            self.abas.select(self.aba_cadastro)

    def _editar_indicadores(self):
        ativo = self._ativo_referencia()
        if not ativo:
            return
        r = referencias(ativo)
        janela = tk.Toplevel(self.raiz)
        janela.title(f"Referências manuais — {ativo.ticker}")
        janela.transient(self.raiz)
        quadro = ttk.Frame(janela, padding=15)
        quadro.pack(fill="both", expand=True)
        ttk.Label(quadro, text="Valores em %. Vazio usa o dado da fonte.", style="Subtitulo.TLabel").grid(row=0, column=0, columnspan=2)
        entradas = {}
        for i, (chave, rotulo) in enumerate((("roe", "ROE"), ("payout", "Payout")), 1):
            ttk.Label(quadro, text=rotulo).grid(row=i, column=0, sticky="w", pady=5)
            entrada = ttk.Entry(quadro, width=16)
            entrada.grid(row=i, column=1)
            if r[chave] is not None:
                entrada.insert(0, str(r[chave]))
            entradas[chave] = entrada
        def salvar():
            try:
                ajustes = {k: self._numero(e.get(), k) for k, e in entradas.items()}
                ativo.dados_online["ticker"] = ativo.ticker
                ativo.dados_online["referencias_manuais"] = {k: v for k, v in ajustes.items() if v is not None}
                self.carteira.salvar(ativo)
                self.atualizar_carteira()
                janela.destroy()
            except (ValueError, OSError) as erro:
                messagebox.showerror("Dados", str(erro), parent=janela)
        ttk.Button(quadro, text="Salvar referências", command=salvar, style="Principal.TButton").grid(row=3, column=0, columnspan=2, pady=8)

    def _editar_exercicio(self):
        ativo = self._ativo_referencia()
        selecao = self.tabelas_referencia["fundamentos"].selection()
        if not ativo or not selecao:
            return
        data = selecao[0]
        original = next(a for a in ativo.dados_online["fundamentos_anuais"] if a["data"] == data)
        ajustes = ativo.dados_online.get("exercicios_manuais", {}).get(data, {})
        janela = tk.Toplevel(self.raiz)
        janela.title(f"{ativo.ticker} — {data}")
        janela.transient(self.raiz)
        quadro = ttk.Frame(janela, padding=12)
        quadro.pack()
        entradas = {}
        for i, (chave, rotulo) in enumerate((("roe", "ROE (%)"), ("payout", "Payout caixa (%)"), ("lpa", "LPA"))):
            ttk.Label(quadro, text=rotulo).grid(row=i, column=0, sticky="w", pady=4)
            entrada = ttk.Entry(quadro, width=15)
            entrada.grid(row=i, column=1)
            valor = ajustes.get(chave, original[chave])
            if valor is not None:
                entrada.insert(0, str(valor))
            entradas[chave] = entrada
        def salvar():
            try:
                novos = {k: self._numero(e.get(), k) for k, e in entradas.items()}
                ativo.dados_online.setdefault("exercicios_manuais", {})[data] = novos
                self.carteira.salvar(ativo)
                self.atualizar_carteira()
                janela.destroy()
            except (ValueError, OSError) as erro:
                messagebox.showerror("Exercício", str(erro), parent=janela)
        ttk.Button(quadro, text="Salvar ajustes", command=salvar).grid(row=3, column=0, columnspan=2, pady=8)

    def _ler_configuracao(self):
        def numero(chave):
            return self._numero(self.formulas[chave].get(), chave, True)
        configuracao = {
            "graham_ativo": self.formulas["graham_ativo"].get(),
            "bazin_ativo": self.formulas["bazin_ativo"].get(),
            "gordon_ativo": self.formulas["gordon_ativo"].get(),
            "graham_k": numero("graham_k"),
            "bazin_taxa": numero("bazin_taxa") / 100,
            "gordon_taxa": numero("gordon_taxa") / 100,
            "gordon_crescimento": numero("gordon_crescimento") / 100,
            "projecao_ativa": self.formulas["projecao_ativa"].get(),
            "projecao_taxa": numero("projecao_taxa") / 100,
            "projecao_crescimento": numero("projecao_crescimento") / 100,
            "projecao_anos": numero("projecao_anos"),
            "projecao_margem": numero("projecao_margem") / 100,
            "projecao_terminal": numero("projecao_terminal") / 100,
            "etf_nav_ativo": self.formulas["etf_nav_ativo"].get(),
            "etf_historico_ativo": self.formulas["etf_historico_ativo"].get(),
            "etf_cenario_ativo": self.formulas["etf_cenario_ativo"].get(),
            "etf_desconto": numero("etf_desconto") / 100,
            "etf_meses": numero("etf_meses"),
            "etf_percentil": numero("etf_percentil"),
        }
        if configuracao["graham_k"] <= 0 or configuracao["bazin_taxa"] <= 0:
            raise ValueError("K e a taxa do Bazin precisam ser maiores que zero.")
        if configuracao["gordon_taxa"] <= max(0, configuracao["gordon_crescimento"]) or configuracao["gordon_crescimento"] <= -1:
            raise ValueError("No Gordon, o retorno exigido precisa ser maior que o crescimento.")
        anos = configuracao["projecao_anos"]
        if (configuracao["projecao_taxa"] <= max(0, configuracao["projecao_terminal"])
                or min(configuracao["projecao_crescimento"], configuracao["projecao_terminal"]) <= -1
                or not 1 <= anos <= 50 or anos != int(anos)):
            raise ValueError("Projeção: k > g final; crescimentos > -100%; horizonte inteiro de 1 a 50 anos.")
        if not 0 <= configuracao["projecao_margem"] < 1:
            raise ValueError("A margem de segurança deve ficar entre 0% e 100%.")
        meses = configuracao["etf_meses"]
        if not 3 <= meses <= 60 or meses != int(meses) or not 0 <= configuracao["etf_percentil"] <= 100 or not 0 <= configuracao["etf_desconto"] < 1:
            raise ValueError("ETFs: janela inteira de 3 a 60 meses, percentil de 0 a 100 e desconto de 0 a menos de 100%.")
        if not any(configuracao[k] for k in ("graham_ativo", "bazin_ativo", "gordon_ativo", "projecao_ativa", "etf_nav_ativo", "etf_historico_ativo", "etf_cenario_ativo")):
            raise ValueError("Escolha pelo menos um modelo.")
        return configuracao

    def _previa_configuracao(self):
        if not hasattr(self, "previa_titulo"):
            return
        tabela = self.tabelas_referencia["resultados"]
        tabela.delete(*tabela.get_children())
        ativo = self._ativo_referencia()
        if not ativo:
            self.previa_titulo.set("Preço-teto —")
            self.previa_detalhe.set("Selecione um ativo.")
            return
        try:
            resultados = Calculadora(self._ler_configuracao()).analisar(ativo)
        except (ValueError, OverflowError) as erro:
            self.previa_titulo.set("Revise as premissas")
            self.previa_detalhe.set(str(erro))
            return
        validos = [r.teto for r in resultados if r.teto is not None]
        self.previa_titulo.set(f"{ativo.ticker}  |  Prévia: R$ {median(validos):.2f}" if validos else f"{ativo.ticker}  |  Sem estimativa")
        self.previa_detalhe.set("  ·  ".join(f"{r.nome}: " + (f"R$ {r.teto:.2f}" if r.teto is not None else "sem dados") for r in resultados) or "Nenhum modelo selecionado para este ativo.")
        for r in resultados:
            tabela.insert("", "end", values=(r.nome, f"R$ {r.teto:.2f}" if r.teto is not None else "—", r.nota))

    def aplicar_parametros(self, abrir=False):
        try:
            configuracao = self._ler_configuracao()
            temporario = self.arquivo_parametros.with_suffix(".tmp")
            with temporario.open("w", encoding="utf-8") as arquivo:
                json.dump(configuracao, arquivo, indent=2, ensure_ascii=False)
            temporario.replace(self.arquivo_parametros)
            self.parametros = configuracao
            self.calculadora.atualizar_configuracao(configuracao)
            self.status_parametros.set("Escolhas aplicadas e salvas.")
            ativo = self._ativo_referencia() or self.ativo_analisado
            if ativo:
                self.analisar(ativo, abrir=abrir)
            self.atualizar_carteira()
        except (ValueError, OSError) as erro:
            messagebox.showerror("Parâmetros", str(erro))

    def _montar_aba_carteira(self):
        barra = ttk.Frame(self.aba_carteira)
        barra.pack(fill="x", pady=(0, 10))
        ttk.Label(barra, text="Minha carteira", style="Titulo.TLabel").pack(side="left")
        ttk.Button(barra, text="Atualizar lista", command=self.atualizar_carteira).pack(side="right")
        ttk.Button(barra, text="+ Novo ativo", style="Principal.TButton", command=self.novo_ativo).pack(side="right", padx=6)

        resumo = ttk.Frame(self.aba_carteira)
        resumo.pack(fill="x", pady=(0, 12))
        self.resumo_carteira = {}
        for chave, titulo in (("total", "Ativos cadastrados"), ("acao", "Ações"), ("fii", "Fundos imobiliários"), ("etf", "ETFs")):
            cartao = ttk.Frame(resumo, padding=(14, 8), style="Cartao.TFrame")
            cartao.pack(side="left", fill="x", expand=True, padx=(0, 7))
            ttk.Label(cartao, text=titulo, style="CartaoTitulo.TLabel").pack(anchor="w")
            var = tk.StringVar(value="0")
            self.resumo_carteira[chave] = var
            ttk.Label(cartao, textvariable=var, style="CartaoValor.TLabel").pack(anchor="w")
        colunas = ("ticker", "tipo", "preco", "mediana", "diferenca")
        self.tabela = ttk.Treeview(self.aba_carteira, columns=colunas, show="headings", height=15)
        titulos = {"ticker": "Ticker", "tipo": "Tipo", "preco": "Preço atual", "mediana": "Mediana das estimativas", "diferenca": "Diferença (%)"}
        larguras = {"ticker": 120, "tipo": 100, "preco": 135, "mediana": 200, "diferenca": 130}
        for coluna in colunas:
            self.tabela.heading(coluna, text=titulos[coluna])
            self.tabela.column(coluna, width=larguras[coluna], anchor="center")
        self.tabela.pack(fill="both", expand=True)
        self.tabela.tag_configure("alternada", background="#F5F9F7")
        self.tabela.bind("<Double-1>", lambda evento: self.analisar_selecionado())

        rodape = ttk.Frame(self.aba_carteira)
        rodape.pack(fill="x", pady=(10, 0))
        ttk.Button(rodape, text="Analisar", style="Principal.TButton", command=self.analisar_selecionado).pack(side="left")
        ttk.Button(rodape, text="Editar", command=self.editar_selecionado).pack(side="left", padx=6)
        ttk.Button(rodape, text="Remover", command=self.remover_selecionado).pack(side="left")
        ttk.Button(rodape, text="Buscar atualização", command=self.atualizar_selecionado).pack(side="right")

    def _montar_aba_cadastro(self):
        ttk.Label(self.aba_cadastro, text="Dados do ativo", style="Titulo.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 14)
        )
        self.campos = {}
        self.botao_buscar = ttk.Button(self.aba_cadastro, text="Buscar online",
                                      style="Principal.TButton", command=self.consultar)
        self.botao_buscar.grid(row=0, column=1, sticky="e", pady=(0, 14))
        definicoes = [
            ("ticker", "Ticker"),
            ("preco", "Preço atual (R$)"),
            ("dividendos", "Proventos anuais por cota/ação (R$)"),
            ("lpa", "LPA (deixe vazio se não tiver)"),
            ("vpa", "VPA (deixe vazio se não tiver)"),
        ]
        for linha, (chave, rotulo) in enumerate(definicoes, start=1):
            ttk.Label(self.aba_cadastro, text=rotulo).grid(row=linha, column=0, sticky="w", pady=7, padx=(0, 18))
            entrada = ttk.Entry(self.aba_cadastro, width=48)
            entrada.grid(row=linha, column=1, sticky="ew", pady=7)
            self.campos[chave] = entrada

        ttk.Label(self.aba_cadastro, text="Tipo").grid(row=6, column=0, sticky="w", pady=7)
        self.tipo_var = tk.StringVar(value="acao")
        self.tipo_combo = ttk.Combobox(
            self.aba_cadastro, textvariable=self.tipo_var,
            values=("acao", "fii", "etf"), state="readonly", width=45
        )
        self.tipo_combo.grid(row=6, column=1, sticky="ew", pady=7)

        self.aba_cadastro.columnconfigure(1, weight=1)
        ttk.Label(
            self.aba_cadastro,
            text="Proventos: totais de cada período de 12 meses, separados por ; (antigo → recente). LPA e VPA são opcionais.",
            wraplength=700, style="Subtitulo.TLabel",
        ).grid(row=7, column=0, columnspan=2, sticky="w", pady=(4, 8))

        botoes = ttk.Frame(self.aba_cadastro)
        botoes.grid(row=8, column=0, columnspan=2, sticky="w")
        ttk.Button(botoes, text="Salvar ativo", style="Principal.TButton", command=self.salvar_ativo).pack(side="left")
        ttk.Button(botoes, text="Limpar", command=self.limpar_formulario).pack(side="left", padx=6)
        self.botao_relatorios = ttk.Button(botoes, text="Ver relatórios", command=self.consultar_relatorios)
        self.botao_relatorios.pack(side="left")
        self.status_online = tk.StringVar(value="Digite o ticker e clique em Buscar online.")
        ttk.Label(self.aba_cadastro, textvariable=self.status_online, wraplength=760,
                  style="Subtitulo.TLabel").grid(row=9, column=0, columnspan=2, sticky="w", pady=(10, 0))

    def _montar_aba_analise(self):
        topo = ttk.Frame(self.aba_analise)
        topo.pack(fill="x")
        ttk.Label(topo, text="Análise do ativo", style="Titulo.TLabel").pack(side="left")
        ttk.Button(topo, text="Histórico e indicadores", command=self.exibir_historico).pack(side="right")
        ttk.Button(topo, text="Editar premissas", command=lambda: self.abas.select(self.aba_parametros)).pack(side="right", padx=5)
        self.resumo_var = tk.StringVar(value="Selecione um ativo na aba Carteira.")
        ttk.Label(self.aba_analise, textvariable=self.resumo_var, style="Subtitulo.TLabel").pack(anchor="w", pady=(5, 8))
        painel = ttk.Frame(self.aba_analise)
        painel.pack(fill="x", pady=(0, 12))
        self.cartoes_analise = {}
        self.rotulos_cartoes = {}
        for chave, titulo in (("preco", "Preço atual"), ("mediana", "Mediana das estimativas"), ("potencial", "Diferença até a mediana"), ("modelos", "Modelos válidos")):
            cartao = ttk.Frame(painel, padding=(15, 12), style="Cartao.TFrame")
            cartao.pack(side="left", fill="x", expand=True, padx=(0, 8))
            ttk.Label(cartao, text=titulo, style="CartaoTitulo.TLabel").pack(anchor="w")
            valor = tk.StringVar(value="—")
            self.cartoes_analise[chave] = valor
            rotulo = ttk.Label(cartao, textvariable=valor, style="CartaoValor.TLabel")
            rotulo.pack(anchor="w", pady=(5, 0))
            self.rotulos_cartoes[chave] = rotulo

        colunas = ("modelo", "teto", "margem", "situacao", "observacao")
        self.resultados_tabela = ttk.Treeview(self.aba_analise, columns=colunas, show="headings", height=4)
        nomes = {"modelo": "Modelo", "teto": "Preço teto", "margem": "Diferença para o teto", "situacao": "Situação", "observacao": "Observações"}
        larguras = {"modelo": 145, "teto": 100, "margem": 130, "situacao": 125, "observacao": 330}
        for coluna in colunas:
            self.resultados_tabela.heading(coluna, text=nomes[coluna])
            self.resultados_tabela.column(coluna, width=larguras[coluna], anchor="w" if coluna == "observacao" else "center")
        self.resultados_tabela.pack(fill="x", pady=(0, 10))

        controles = ttk.Frame(self.aba_analise)
        controles.pack(fill="x", pady=(0, 4))
        self.grafico_analise = ttk.Combobox(controles, state="readonly",
            values=("Preços-teto", "Preço histórico", "Proventos e projeção", "Sensibilidade ao g (Gordon)", "Cenário da mediana"), width=32)
        self.grafico_analise.current(0)
        self.grafico_analise.pack(side="left")
        self._controles_grafico(controles, "analise", self._desenhar_analise)
        self.grafico_analise.bind("<<ComboboxSelected>>", lambda _: self._desenhar_analise())
        self.figura_analise = Figure(figsize=(7, 3.2), dpi=100, facecolor="white", layout="constrained")
        self.eixo_analise = self.figura_analise.add_subplot(111)
        self.canvas_analise = FigureCanvasTkAgg(self.figura_analise, master=self.aba_analise)
        self.toolbar_analise = NavigationToolbar2Tk(self.canvas_analise, self.aba_analise, pack_toolbar=False)
        self.toolbar_analise.pack(side="bottom", fill="x")
        self.canvas_analise.get_tk_widget().pack(fill="both", expand=True)

    def _montar_aba_comparacao(self):
        ttk.Label(self.aba_comparacao, text="Comparação da carteira", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(
            self.aba_comparacao,
            text="Compara o preço atual com a mediana dos preços-teto válidos de cada ativo.",
        ).pack(anchor="w", pady=(4, 10))
        barra = ttk.Frame(self.aba_comparacao)
        barra.pack(fill="x", pady=(0, 8))
        ttk.Button(barra, text="Gerar comparação", style="Principal.TButton", command=self.gerar_comparacao).pack(side="left")
        self.grafico_comparacao = ttk.Combobox(barra, state="readonly", width=24,
            values=("Preço e mediana", "Diferença (%)", "Faixa dos modelos", "Yield recente (%)", "Desempenho (base 100)"))
        self.grafico_comparacao.current(0)
        self.grafico_comparacao.pack(side="left", padx=8)
        self.grafico_comparacao.bind("<<ComboboxSelected>>", lambda _: self.gerar_comparacao())
        self._controles_grafico(barra, "comparacao", self.gerar_comparacao)
        colunas = ("Ticker", "Preço R$", "Mínimo R$", "Mediana R$", "Máximo R$", "Diferença %", "Yield %")
        quadro = ttk.Frame(self.aba_comparacao)
        quadro.pack(fill="x", pady=(0, 6))
        self.tabela_comparacao = ttk.Treeview(quadro, columns=colunas, show="headings", height=4, style="Dados.Treeview")
        for coluna in colunas:
            self.tabela_comparacao.heading(coluna, text=coluna)
            self.tabela_comparacao.column(coluna, width=100, anchor="center")
        scroll = ttk.Scrollbar(quadro, command=self.tabela_comparacao.yview)
        self.tabela_comparacao.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tabela_comparacao.pack(fill="x", expand=True)
        self.tabela_comparacao.bind("<Double-1>", lambda _: self._abrir_comparacao())
        self.figura_comparacao = Figure(figsize=(8, 4.5), dpi=100, facecolor="white", layout="constrained")
        self.eixo_comparacao = self.figura_comparacao.add_subplot(111)
        self.canvas_comparacao = FigureCanvasTkAgg(self.figura_comparacao, master=self.aba_comparacao)
        self.toolbar_comparacao = NavigationToolbar2Tk(self.canvas_comparacao, self.aba_comparacao, pack_toolbar=False)
        self.toolbar_comparacao.pack(side="bottom", fill="x")
        self.canvas_comparacao.get_tk_widget().pack(fill="both", expand=True)

    def _controles_grafico(self, barra, chave, atualizar):
        periodo = ttk.Combobox(barra, state="readonly", width=8, values=("12m", "24m", "36m", "60m"))
        periodo.set("36m")
        periodo.pack(side="left", padx=(6, 3))
        periodo.bind("<<ComboboxSelected>>", lambda _: atualizar())
        grade = tk.BooleanVar(value=True)
        ttk.Checkbutton(barra, text="Grade", variable=grade, command=atualizar).pack(side="left", padx=3)
        rotulos = tk.BooleanVar(value=True)
        ttk.Checkbutton(barra, text="Valores", variable=rotulos, command=atualizar).pack(side="left", padx=3)
        setattr(self, "periodo_"+chave, periodo)
        setattr(self, "grade_"+chave, grade)
        setattr(self, "rotulos_"+chave, rotulos)
        if chave == "analise":
            ttk.Label(barra, text="± p.p.").pack(side="left", padx=(5, 2))
            self.amplitude = ttk.Spinbox(barra, from_=0, to=30, increment=1, width=4, command=atualizar)
            self.amplitude.set("3")
            self.amplitude.pack(side="left")
            self.amplitude.bind("<Return>", lambda _: atualizar())

    def _cenarios(self, eixo, anos, base, taxa, desconto=False):
        try:
            amplitude = float(self.amplitude.get().replace(",", "."))/100
            if not 0 <= amplitude <= .30:
                raise ValueError()
        except ValueError:
            amplitude = .03
            self.amplitude.set("3")
        taxas = [max(0 if desconto else -.99, taxa-amplitude), taxa, taxa+amplitude]
        cores = ("#D18D3D", "#087F70", "#5276BA")
        curvas = []
        for t, cor in zip(taxas, cores):
            valores = [base/(1+t)**i if desconto else base*(1+t)**i for i in anos]
            curvas.append(valores)
            eixo.plot(anos, valores, color=cor, lw=2, label=f"{t:.1%} a.a.", marker="o" if len(anos)<=10 else None)
        eixo.fill_between(anos, curvas[0], curvas[2], color="#5276BA", alpha=.10)
        eixo.legend(frameon=False, fontsize=9)


    @staticmethod
    def _numero(texto, campo, obrigatorio=False):
        texto = texto.strip()
        if not texto:
            if obrigatorio:
                raise ValueError(f"Preencha o campo {campo}.")
            return None
        try:
            valor = float(texto.replace(",", "."))
            if not math.isfinite(valor):
                raise ValueError()
        except ValueError:
            raise ValueError(f"O campo {campo} precisa ser numérico.")
        return valor

    def salvar_ativo(self):
        try:
            ticker = normalizar_ticker(self.campos["ticker"].get())
            if self.tipo_var.get() not in ("acao", "fii", "etf"):
                raise ValueError("Selecione o tipo do ativo.")
            if self.legado and self.campos["dividendos"].get().strip():
                if not messagebox.askyesno("Revisar proventos", "Você confirmou que cada valor é o total de 12 meses, e não um pagamento individual?"):
                    return
            preco = self._numero(self.campos["preco"].get(), "Preço atual", True)
            if preco <= 0:
                raise ValueError("O preço atual precisa ser maior que zero.")

            texto_dividendos = self.campos["dividendos"].get().strip()
            dividendos = []
            if texto_dividendos:
                for parte in texto_dividendos.split(";"):
                    valor = self._numero(parte, "Dividendos", True)
                    if valor < 0:
                        raise ValueError("Dividendos não podem ser negativos.")
                    dividendos.append(valor)

            lpa = self._numero(self.campos["lpa"].get(), "LPA")
            vpa = self._numero(self.campos["vpa"].get(), "VPA")
            dados = self.dados_online if self.dados_online.get("ticker") == ticker else {}
            ativo = Ativo(ticker, self.tipo_var.get(), preco, dividendos, lpa, vpa, dados)
            if self.carteira.buscar(ticker) is not None and not messagebox.askyesno("Atualizar ativo", f"Substituir os dados salvos de {ticker}?"):
                return
            self.carteira.salvar(ativo)
            self.atualizar_carteira()
            self.limpar_formulario()
            messagebox.showinfo("Salvo", f"{ticker} foi salvo na carteira.")
            self.analisar(ativo)
        except (ValueError, OSError, TypeError, KeyError) as erro:
            messagebox.showerror("Não foi possível salvar", str(erro))

    def atualizar_carteira(self):
        try:
            self.ativos = self.carteira.listar()
        except (OSError, ValueError, KeyError, TypeError) as erro:
            messagebox.showerror("Erro ao carregar carteira", str(erro))
            self.ativos = []

        for item in self.tabela.get_children():
            self.tabela.delete(item)
        self.resumo_carteira["total"].set(str(len(self.ativos)))
        for tipo in ("acao", "fii", "etf"):
            self.resumo_carteira[tipo].set(str(sum(a.tipo == tipo for a in self.ativos)))
        for i, ativo in enumerate(self.ativos):
            consenso = self.calculadora.consenso(self.calculadora.analisar(ativo))
            meio = consenso[1] if consenso else None
            self.tabela.insert(
                "", "end", iid=ativo.ticker,
                values=(ativo.ticker, {"acao":"AÇÃO", "fii":"FII", "etf":"ETF"}.get(ativo.tipo, ativo.tipo.upper()), f"R$ {ativo.preco:.2f}",
                        "—" if meio is None else f"R$ {meio:.2f}", "—" if meio is None else f"{(meio/ativo.preco-1):+.1%}"),
                tags=("alternada",) if i % 2 else ()
            )
        tickers = [a.ticker for a in self.ativos]
        anterior = self.referencia_ticker.get()
        self.referencia_ticker.configure(values=tickers)
        self.referencia_ticker.set(anterior if anterior in tickers else (tickers[0] if tickers else ""))
        self._atualizar_referencias()
        self.gerar_comparacao()

    def _selecionado(self):
        selecao = self.tabela.selection()
        if not selecao:
            messagebox.showwarning("Seleção necessária", "Selecione um ativo na tabela.")
            return None
        ticker = selecao[0]
        return next((a for a in self.ativos if a.ticker == ticker), None)

    def _selecionar_da_tabela(self, _evento=None):
        ativo = self._selecionado_sem_aviso()
        if ativo:
            self._preencher_formulario(ativo)

    def _selecionado_sem_aviso(self):
        selecao = self.tabela.selection()
        if not selecao:
            return None
        return next((a for a in self.ativos if a.ticker == selecao[0]), None)

    def _preencher_formulario(self, ativo):
        valores = {
            "ticker": ativo.ticker,
            "preco": str(ativo.preco),
            "dividendos": "; ".join(str(x) for x in ativo.dividendos),
            "lpa": "" if ativo.lpa is None else str(ativo.lpa),
            "vpa": "" if ativo.vpa is None else str(ativo.vpa),
        }
        for chave, valor in valores.items():
            self.campos[chave].delete(0, "end")
            self.campos[chave].insert(0, valor)
        self.tipo_var.set(ativo.tipo)
        self.dados_online = ativo.dados_online
        self.ticker_formulario = ativo.ticker
        self.legado = not ativo.dividendos_anuais
        if self.legado:
            self.status_online.set("Dados antigos: verifique se os dividendos são totais anuais antes de salvar.")
        elif self.dados_online:
            self.status_online.set(f"Consulta anterior: {self.dados_online.get('data_preco', '—')} | Yahoo Finance. Valores editáveis.")
        else:
            self.status_online.set("Dados manuais.")

    def novo_ativo(self):
        self.limpar_formulario()
        self.abas.select(self.aba_cadastro)
        self.campos["ticker"].focus_set()

    def editar_selecionado(self):
        ativo = self._selecionado()
        if ativo:
            self._preencher_formulario(ativo)
            self.abas.select(self.aba_cadastro)

    def limpar_formulario(self):
        for entrada in self.campos.values():
            entrada.delete(0, "end")
        self.tipo_var.set("acao")
        self.dados_online = {}
        self.legado = False
        self.ticker_formulario = None
        self.status_online.set("Digite o ticker e clique em Buscar online.")

    # A internet roda em uma thread; somente a thread principal modifica a GUI.
    def _executar_online(self, funcao, receber):
        if self.ocupado:
            messagebox.showinfo("Aguarde", "Outra consulta está em andamento.")
            return
        self.ocupado = True
        self.botao_buscar.configure(state="disabled")
        self.botao_relatorios.configure(state="disabled")
        self.status_online.set("Consultando dados públicos... aguarde.")
        fila = Queue()

        def tarefa():
            try:
                fila.put((True, funcao()))
            except Exception as erro:
                fila.put((False, str(erro)))

        def verificar():
            try:
                sucesso, resultado = fila.get_nowait()
            except Empty:
                self.raiz.after(100, verificar)
                return
            self.ocupado = False
            self.botao_buscar.configure(state="normal")
            self.botao_relatorios.configure(state="normal")
            if sucesso:
                receber(resultado)
            else:
                self.status_online.set("Consulta sem sucesso. Os dados manuais continuam disponíveis.")
                messagebox.showerror("Consulta online", resultado)

        Thread(target=tarefa, daemon=True).start()
        self.raiz.after(100, verificar)

    def consultar(self):
        try:
            ticker = normalizar_ticker(self.campos["ticker"].get())
        except ValueError as erro:
            messagebox.showwarning("Ticker", str(erro))
            return
        # Se o usuário alterar o cadastro enquanto aguarda, não sobrescreva.
        antes = [campo.get() for campo in self.campos.values()] + [self.tipo_var.get()]

        def receber(dados):
            agora = [campo.get() for campo in self.campos.values()] + [self.tipo_var.get()]
            if antes != agora:
                self.status_online.set("Formulário alterado durante a busca. Consulte novamente.")
                return
            iguais = self.ticker_formulario == ticker
            tipo_anterior = self.tipo_var.get() if iguais else ""
            if iguais and self.dados_online.get("referencias_manuais"):
                dados["referencias_manuais"] = self.dados_online["referencias_manuais"]
            if iguais and self.dados_online.get("exercicios_manuais"):
                dados["exercicios_manuais"] = self.dados_online["exercicios_manuais"]
            if iguais and self.dados_online.get("etf_manuais"):
                dados["etf_manuais"] = self.dados_online["etf_manuais"]
            if iguais and not dados.get("historico") and self.dados_online.get("historico"):
                dados["historico"] = self.dados_online["historico"]
                dados["avisos"].append("Histórico anterior preservado; fonte não retornou novos fechamentos.")
            self.dados_online = dados
            self.ticker_formulario = ticker
            # Um valor antigo sem periodicidade conhecida exige confirmação
            # mesmo quando a busca online retorna apenas parte dos dados.
            self.legado = self.legado and iguais and dados["dividendos"] is None
            valores = {"ticker": ticker, "preco": dados["preco"], "lpa": dados["lpa"],
                       "vpa": dados["vpa"],
                       "dividendos": "; ".join(str(x) for x in (dados["dividendos"] or []))}
            preservados = []
            for chave, valor in valores.items():
                entrada = self.campos[chave]
                if iguais and chave in ("lpa", "vpa", "dividendos") and (valor is None or valor == "") and entrada.get():
                    preservados.append(chave.upper())
                    continue
                entrada.delete(0, "end")
                entrada.insert(0, "" if valor is None else str(valor))
            self.tipo_var.set(dados["tipo"] or tipo_anterior)
            texto = f"{dados['nome']} | Último preço diário: {dados['data_preco']} | Fonte: {dados.get('fonte', '—')}."
            if dados["avisos"]:
                texto += " " + " ".join(dados["avisos"])
            if preservados:
                texto += " Valores anteriores mantidos: " + ", ".join(preservados) + "."
            self.status_online.set(texto + " Revise os campos e salve.")

        self._executar_online(lambda: buscar_ativo(ticker), receber)

    def atualizar_selecionado(self):
        ativo = self._selecionado()
        if ativo:
            self._preencher_formulario(ativo)
            self.abas.select(self.aba_cadastro)
            self.consultar()

    def consultar_relatorios(self):
        try:
            ticker = normalizar_ticker(self.campos["ticker"].get())
        except ValueError as erro:
            messagebox.showwarning("Ticker", str(erro))
            return

        def receber(resultado):
            relatorios, avisos = resultado
            self.status_online.set("Relatórios consultados. " + " ".join(avisos))
            janela = tk.Toplevel(self.raiz)
            janela.title(f"Relatórios anuais - {ticker}")
            janela.geometry("900x570")
            ttk.Label(janela, text="Yahoo Finance · dados estruturados, não documentos oficiais",
                      padding=10).pack(anchor="w")
            abas = ttk.Notebook(janela)
            abas.pack(fill="both", expand=True, padx=10, pady=10)

            for nome, tabela in relatorios.items():
                aba = ttk.Frame(abas, padding=6)
                abas.add(aba, text=nome)
                tabela_view = ttk.Treeview(aba, show="headings")
                colunas = ["Conta"] + [str(coluna)[:18] for coluna in tabela.columns]
                tabela_view.configure(columns=colunas)
                for coluna in colunas:
                    tabela_view.heading(coluna, text=coluna)
                    tabela_view.column(coluna, width=150 if coluna == "Conta" else 115, anchor="w")
                barra_y = ttk.Scrollbar(aba, orient="vertical", command=tabela_view.yview)
                barra_x = ttk.Scrollbar(aba, orient="horizontal", command=tabela_view.xview)
                tabela_view.configure(yscrollcommand=barra_y.set, xscrollcommand=barra_x.set)
                barra_y.pack(side="right", fill="y")
                barra_x.pack(side="bottom", fill="x")
                tabela_view.pack(fill="both", expand=True)
                for indice, linha in tabela.iterrows():
                    valores = [str(indice)] + [self._formatar_relatorio(valor) for valor in linha]
                    tabela_view.insert("", "end", values=valores)

            def exportar():
                caminho = filedialog.askdirectory(parent=janela, title="Pasta para os CSV")
                if caminho:
                    try:
                        for nome, tabela in relatorios.items():
                            tabela.to_csv(Path(caminho) / f"{ticker}_{nome}.csv",
                                          sep=";", decimal=",", encoding="utf-8-sig")
                    except OSError as erro:
                        messagebox.showerror("Exportar", str(erro), parent=janela)
                        return
                    messagebox.showinfo("Exportar", "CSV salvos na pasta escolhida.", parent=janela)

            ttk.Button(janela, text="Exportar CSV", command=exportar).pack(pady=(0, 10))

        self._executar_online(lambda: buscar_relatorios(ticker), receber)

    @staticmethod
    def _formatar_relatorio(valor):
        if valor is None:
            return "—"
        try:
            if math.isnan(float(valor)):
                return "—"
            return f"{float(valor):,.2f}"
        except (TypeError, ValueError):
            return str(valor)

    def exibir_historico(self):
        ativo = self.ativo_analisado
        if not ativo or not ativo.dados_online:
            messagebox.showinfo("Histórico", "Busque o ativo online e salve para consultar seu histórico.")
            return
        dados = ativo.dados_online
        janela = tk.Toplevel(self.raiz)
        janela.title(f"Histórico - {ativo.ticker}")
        janela.geometry("850x660")
        ttk.Label(janela, text=f"{ativo.ticker} · consulta Yahoo até {dados.get('data_preco', '—')}",
                  padding=10, style="Titulo.TLabel").pack(anchor="w")
        indicadores = dados.get("indicadores", {})
        texto = "\n".join(f"{k}: {v:,.2f}" if isinstance(v, (int, float)) else f"{k}: {v if v is not None else 'Indisponível'}"
                          for k, v in indicadores.items())
        ttk.Label(janela, text=texto, padding=10).pack(anchor="w")
        figura = Figure(figsize=(8, 4), dpi=100)
        eixo, proventos = figura.subplots(2, 1)
        serie = dados.get("historico", [])
        eixo.plot([x["data"] for x in serie], [x["preco"] for x in serie], color="#2563EB")
        eixo.set_title("Último preço disponível de cada mês (R$)")
        if serie:
            passo = max(1, len(serie) // 6)
            eixo.set_xticks(range(0, len(serie), passo))
        periodos = dados.get("periodos_dividendos", [])
        proventos.bar([x["fim"] for x in periodos], [x["total"] for x in periodos], color="#2563EB")
        proventos.set_title("Proventos por período de 12 meses (R$ por ação/cota)")
        if not periodos:
            proventos.text(0.5, 0.5, "Sem dados suficientes", ha="center", va="center",
                           transform=proventos.transAxes)
        figura.tight_layout()
        canvas = FigureCanvasTkAgg(figura, master=janela)
        canvas.get_tk_widget().pack(fill="both", expand=True)
        canvas.draw()

    def remover_selecionado(self):
        ativo = self._selecionado()
        if not ativo:
            return
        if messagebox.askyesno("Confirmar remoção", f"Remover {ativo.ticker} da carteira?"):
            self.carteira.remover(ativo.ticker)
            self.atualizar_carteira()
            self._limpar_analise()

    def analisar_selecionado(self):
        ativo = self._selecionado()
        if ativo:
            self.analisar(ativo)

    def analisar(self, ativo, abrir=True):
        self.ativo_analisado = ativo
        self.referencia_ticker.set(ativo.ticker)
        self._atualizar_referencias()
        resultados = self.calculadora.analisar(ativo)
        modos = ("Preços-teto", "Preço histórico", "Preço indexado (base 100)", "Histórico e referências ETF", "Cenário de retorno ETF") if ativo.tipo == "etf" else ("Preços-teto", "Preço histórico", "Preço indexado (base 100)", "Proventos e projeção", "Sensibilidade ao g (Gordon)", "Cenário da mediana")
        self.grafico_analise.configure(values=modos)
        if self.grafico_analise.get() not in modos:
            self.grafico_analise.current(0)
        for item in self.resultados_tabela.get_children():
            self.resultados_tabela.delete(item)

        validos = []
        for resultado in resultados:
            if resultado.teto is None:
                teto = "—"
                margem = "—"
                situacao = "Sem cálculo"
            else:
                validos.append(resultado.teto)
                teto = f"R$ {resultado.teto:.2f}"
                margem_valor = resultado.margem()
                margem = f"{margem_valor:+.1%}"
                situacao = "Abaixo do teto" if ativo.preco <= resultado.teto else "Acima do teto"
            self.resultados_tabela.insert(
                "", "end",
                values=(resultado.nome, teto, margem, situacao, resultado.nota)
            )

        if validos:
            mediana = median(validos)
            potencial = (mediana / ativo.preco - 1) if ativo.preco else 0
            self.cartoes_analise["preco"].set(f"R$ {ativo.preco:.2f}")
            self.cartoes_analise["mediana"].set(f"R$ {mediana:.2f}")
            self.cartoes_analise["potencial"].set(f"{potencial:+.1%}")
            self.rotulos_cartoes["potencial"].configure(style="Positivo.CartaoValor.TLabel" if potencial >= 0 else "Negativo.CartaoValor.TLabel")
            self.cartoes_analise["modelos"].set(f"{len(validos)} de {len(resultados)}")
            nota = "Mediana de referências distintas; não representa valor intrínseco." if ativo.tipo == "etf" else f"Preço {'abaixo' if potencial >= 0 else 'acima'} da mediana dos modelos válidos."
            self.resumo_var.set(f"{ativo.ticker} · {ativo.tipo.upper()} | {nota}")
        else:
            self.cartoes_analise["preco"].set(f"R$ {ativo.preco:.2f}")
            self.cartoes_analise["mediana"].set("—")
            self.cartoes_analise["potencial"].set("—")
            self.rotulos_cartoes["potencial"].configure(style="CartaoValor.TLabel")
            self.cartoes_analise["modelos"].set(f"0 de {len(resultados)}")
            nota = "Atualize o histórico ou informe NAV e cenário em Configuração > ETFs." if ativo.tipo == "etf" else "Nenhum modelo retornou preço-teto válido."
            self.resumo_var.set(f"{ativo.ticker} · {ativo.tipo.upper()} | {nota}")

        self._desenhar_analise()
        if abrir:
            self.abas.select(self.aba_analise)

    def _desenhar_analise(self):
        ativo = self.ativo_analisado
        if not ativo:
            return
        resultados = self.calculadora.analisar(ativo)
        modo = self.grafico_analise.get()
        c = self.calculadora.configuracao
        eixo = self.eixo_analise
        eixo.clear()
        self.eixo_analise.set_axis_on()
        nomes = [r.nome for r in resultados if r.teto is not None]
        tetos = [r.teto for r in resultados if r.teto is not None]
        d = ativo.dividendos if ativo.dividendos_anuais else []
        serie = cotacoes_mensais(ativo, int(self.periodo_analise.get()[:-1]))
        if modo in ("Preço histórico", "Histórico e referências ETF", "Preço indexado (base 100)") and serie:
            valores = [p for _, p in serie]
            indexado = modo == "Preço indexado (base 100)"
            if indexado:
                valores = [100*p/valores[0] for p in valores]
            eixo.plot(range(len(serie)), valores, color="#087F70", linewidth=2)
            eixo.fill_between(range(len(serie)), valores, min(valores), color="#087F70", alpha=.09)
            ticks = list(range(0, len(serie), max(1, math.ceil(len(serie)/7))))
            eixo.set_xticks(ticks, [serie[i][0] for i in ticks])
            eixo.set_title("Preço indexado • início = 100" if indexado else "Fechamentos mensais (R$)")
            if self.rotulos_analise.get():
                eixo.annotate(f"{valores[-1]:.2f}", (len(serie)-1, valores[-1]), xytext=(-5, 6), textcoords="offset points", ha="right", color="#087F70")
            if modo == "Histórico e referências ETF":
                for i, resultado in enumerate(r for r in resultados if r.teto is not None):
                    eixo.axhline(resultado.teto, linestyle="--", color=("#C17E39", "#536E9C", "#864E84")[i], label=f"{resultado.nome} · R$ {resultado.teto:.2f}")
                if tetos:
                    eixo.legend(fontsize=8, frameon=False)
        elif modo == "Cenário de retorno ETF" and referencias_etf(ativo)["alvo"]:
            r = referencias_etf(ativo)
            anos = list(range(1, int(r["anos"])+1))
            self._cenarios(eixo, anos, r["alvo"], r["taxa"], desconto=True)
            eixo.axhline(ativo.preco, linestyle="--", color="#64748B", label="Preço atual")
            eixo.set_xlabel("Prazo até o preço futuro (anos)")
            eixo.set_title(f"Preço de entrada para alvo de R$ {r['alvo']:.2f} e retorno de {r['taxa']:.1%} a.a.")
            eixo.legend(frameon=False, fontsize=9)
        elif modo == "Proventos e projeção" and d:
            anos = int(c["projecao_anos"])
            eixo.bar(range(1-len(d), 1), d, label="Histórico", color="#94A3B8")
            self._cenarios(eixo, range(anos+1), d[-1], c["projecao_crescimento"])
            eixo.set_title("Proventos por ação/cota (R$)")
            eixo.set_xlabel("Anos em relação ao último período")
            eixo.legend(frameon=False, fontsize=9)
        elif modo == "Sensibilidade ao g (Gordon)" and d and d[-1] > 0:
            k = c["gordon_taxa"]
            gs = [c["gordon_crescimento"] + i/100 for i in range(-3, 4)]
            gs = [g for g in gs if -1 < g < k]
            eixo.plot([g*100 for g in gs], [d[-1]*(1+g)/(k-g) for g in gs], marker="o", color="#2563EB")
            eixo.axhline(ativo.preco, linestyle="--", color="#64748B")
            eixo.set_xlabel("Crescimento perpétuo g (%)")
            eixo.set_title("Sensibilidade do teto de Gordon (R$)")
        elif modo == "Cenário da mediana" and tetos:
            anos = range(int(c["projecao_anos"])+1)
            g = c["projecao_crescimento"]
            self._cenarios(eixo, list(anos), median(tetos), g)
            eixo.axhline(ativo.preco, linestyle="--", color="#64748B")
            eixo.set_xlabel("Anos")
            eixo.set_title("Evolução hipotética da mediana (R$)")
        elif modo == "Preços-teto" and tetos:
            posicoes = list(range(len(tetos)))
            barras = eixo.bar(posicoes, tetos, label="Preço teto", color=["#087F70" if t >= ativo.preco else "#D18D3D" for t in tetos], width=.58)
            if self.rotulos_analise.get():
                eixo.bar_label(barras, fmt="%.2f", padding=4, fontsize=9)
            self.eixo_analise.axhline(ativo.preco, linestyle="--", label="Preço atual", color="#64748B")
            self.eixo_analise.set_xticks(posicoes, [n.replace(" ", "\n", 1) for n in nomes])
            self.eixo_analise.set_ylabel("Preço (R$)")
            self.eixo_analise.set_title(f"{ativo.ticker}: preço atual x preços-teto")
            self.eixo_analise.legend(frameon=False, fontsize=9)
            self.eixo_analise.grid(axis="y", alpha=0.25)
        else:
            self.eixo_analise.text(0.5, 0.5, "Sem dados suficientes para gerar o gráfico.", ha="center", va="center")
            self.eixo_analise.set_axis_off()
        self._estilizar_grafico(eixo)
        eixo.grid(self.grade_analise.get(), axis="y")
        eixo.margins(x=.08, y=.18)
        eixo.yaxis.set_major_formatter(StrMethodFormatter("{x:,.2f}"))
        self.toolbar_analise.update()
        self.canvas_analise.draw_idle()

    def _limpar_analise(self):
        for item in self.resultados_tabela.get_children():
            self.resultados_tabela.delete(item)
        self.ativo_analisado = None
        self.resumo_var.set("Selecione um ativo na aba Carteira.")
        for valor in self.cartoes_analise.values():
            valor.set("—")
        self.eixo_analise.clear()
        self.canvas_analise.draw()

    def gerar_comparacao(self):
        linhas = []
        self.tabela_comparacao.delete(*self.tabela_comparacao.get_children())
        for ativo in self.ativos:
            resultados = self.calculadora.analisar(ativo)
            tetos = sorted(r.teto for r in resultados if r.teto is not None)
            meio = median(tetos) if tetos else None
            diferenca = 100 * (meio / ativo.preco - 1) if meio is not None else None
            dy = referencias(ativo)["yield"]
            valores = (ativo.preco, min(tetos) if tetos else None, meio, max(tetos) if tetos else None, diferenca, dy)
            self.tabela_comparacao.insert("", "end", iid=ativo.ticker, values=(ativo.ticker, *("—" if v is None else f"{v:.2f}" for v in valores)))
            if self.grafico_comparacao.get() == "Yield recente (%)":
                if dy is not None:
                    linhas.append((ativo.ticker, dy, dy, dy, dy))
            elif tetos:
                linhas.append((ativo.ticker, ativo.preco, meio, min(tetos), max(tetos)))

        self.eixo_comparacao.clear()
        self.eixo_comparacao.set_axis_on()
        modo = self.grafico_comparacao.get()
        if modo == "Desempenho (base 100)":
            series = {a.ticker: dict(cotacoes_mensais(a, int(self.periodo_comparacao.get()[:-1]))) for a in self.ativos}
            series = {k:v for k,v in series.items() if len(v)>1}
            datas = sorted(set.intersection(*(set(v) for v in series.values()))) if series else []
            if len(datas) >= 2:
                for ticker, serie in series.items():
                    valores = [100*serie[d]/serie[datas[0]] for d in datas]
                    self.eixo_comparacao.plot(range(len(datas)), valores, lw=2, label=ticker)
                ticks = list(range(0, len(datas), max(1, math.ceil(len(datas)/7))))
                self.eixo_comparacao.set_xticks(ticks, [datas[i] for i in ticks])
                self.eixo_comparacao.axhline(100, color="#94A3B8", linestyle="--")
                self.eixo_comparacao.legend(frameon=False, fontsize=9, ncol=min(4,len(series)))
                self.eixo_comparacao.set_title("Desempenho no período comum · base 100")
            else:
                self.eixo_comparacao.text(.5,.5,"Sem dois meses de cotações em comum.",ha="center",va="center")
                self.eixo_comparacao.set_axis_off()
        elif not linhas:
            self.eixo_comparacao.text(0.5, 0.5, "Não há ativos com modelos válidos.", ha="center", va="center")
            self.eixo_comparacao.set_axis_off()
        else:
            nomes = [linha[0] for linha in linhas]
            precos = [linha[1] for linha in linhas]
            tetos = [linha[2] for linha in linhas]
            posicoes = list(range(len(nomes)))
            largura = 0.38
            modo = self.grafico_comparacao.get()
            if modo == "Diferença (%)":
                valores = [100*(t/p-1) for p,t in zip(precos,tetos)]
                barras = self.eixo_comparacao.bar(posicoes, valores, color=["#16836b" if v >= 0 else "#be5252" for v in valores])
                
                if self.rotulos_comparacao.get():
                    self.eixo_comparacao.bar_label(barras, fmt="%.1f%%", padding=3, fontsize=9)
                self.eixo_comparacao.axhline(0, color="#64748B")
            elif modo == "Faixa dos modelos":
                self.eixo_comparacao.errorbar(posicoes, tetos, yerr=[[x[2]-x[3] for x in linhas], [x[4]-x[2] for x in linhas]], fmt="o", capsize=5, label="Mediana e faixa", color="#2563EB")
                self.eixo_comparacao.scatter(posicoes, precos, marker="x", label="Preço atual", color="#64748B")
            elif modo == "Yield recente (%)":
                barras = self.eixo_comparacao.bar(posicoes, precos, color="#2563EB")
                
                if self.rotulos_comparacao.get():
                    self.eixo_comparacao.bar_label(barras, fmt="%.1f%%", padding=3, fontsize=9)
            else:
                barras_a = self.eixo_comparacao.bar([p - largura / 2 for p in posicoes], precos, largura, label="Preço atual", color="#94A3B8")
                barras_b = self.eixo_comparacao.bar([p + largura / 2 for p in posicoes], tetos, largura, label="Mediana dos tetos", color="#087F70")
                if self.rotulos_comparacao.get() and len(nomes) <= 12:
                    for barras in (barras_a, barras_b):
                        self.eixo_comparacao.bar_label(barras, fmt="%.2f", padding=3, fontsize=8)
            self.eixo_comparacao.set_xticks(posicoes, nomes, rotation=0 if len(nomes)<=6 else 35, ha="center" if len(nomes)<=6 else "right")
            self.eixo_comparacao.set_ylabel("%" if "%" in modo else "Preço (R$)")
            self.eixo_comparacao.set_title(modo)
            if modo in ("Preço e mediana", "Faixa dos modelos"):
                self.eixo_comparacao.legend(frameon=False, fontsize=9)
            self.eixo_comparacao.grid(axis="y", alpha=0.25)
        self._estilizar_grafico(self.eixo_comparacao)
        self.eixo_comparacao.grid(self.grade_comparacao.get(), axis="y")
        self.eixo_comparacao.margins(x=.06, y=.18)
        self.toolbar_comparacao.update()
        self.canvas_comparacao.draw_idle()

    def _abrir_comparacao(self):
        selecao = self.tabela_comparacao.selection()
        if selecao:
            ativo = next((a for a in self.ativos if a.ticker == selecao[0]), None)
            if ativo:
                self.analisar(ativo)

    @staticmethod
    def _estilizar_grafico(eixo):
        eixo.set_facecolor("white")
        eixo.set_axisbelow(True)
        eixo.grid(axis="y", color="#DFE9E4", linewidth=.8)
        for lado in ("top", "right", "left"):
            eixo.spines[lado].set_visible(False)
        eixo.spines["bottom"].set_color("#D2DFD9")
        eixo.tick_params(axis="both", colors="#536A63", labelsize=9, length=0)
        eixo.title.set_color("#19332E")
        eixo.title.set_fontsize(12)
        eixo.xaxis.label.set_color("#536A63")
        eixo.yaxis.label.set_color("#536A63")


def main():
    raiz = tk.Tk()
    Aplicativo(raiz)
    raiz.mainloop()


if __name__ == "__main__":
    main()
