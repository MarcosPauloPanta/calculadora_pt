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

from calculadora import Ativo, Carteira, Calculadora, referencias

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure


class Aplicativo:
    def __init__(self, raiz):
        self.raiz = raiz
        self.raiz.title("Calculadora de Preço Teto")
        self.raiz.geometry("1050x700")
        self.raiz.minsize(850, 580)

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
        fundo = "#F5F6FA"
        texto = "#182335"
        azul = "#2563EB"
        self.raiz.configure(bg=fundo)
        estilo.configure(".", font=("Segoe UI", 11), background=fundo, foreground=texto)
        estilo.configure("TFrame", background=fundo)
        estilo.configure("TLabel", background=fundo)
        estilo.configure("Treeview", rowheight=40, background="white",
                         fieldbackground="white", borderwidth=0)
        estilo.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"),
                         background="#E8EDF5", relief="flat", padding=10)
        estilo.map("Treeview", background=[("selected", "#DBEAFE")],
                   foreground=[("selected", texto)])
        estilo.configure("TButton", padding=(14, 10), relief="flat",
                         background="#E8EDF5", borderwidth=0)
        estilo.map("TButton", background=[("active", "#D8E2F0")])
        estilo.configure("Principal.TButton", background=azul, foreground="white")
        estilo.map("Principal.TButton", background=[("active", "#1D4ED8")])
        estilo.configure("TEntry", padding=8, fieldbackground="white")
        estilo.configure("TCombobox", padding=8)
        estilo.configure("TNotebook", borderwidth=0, background=fundo)
        estilo.configure("TNotebook.Tab", padding=(22, 12), background=fundo)
        estilo.map("TNotebook.Tab", background=[("selected", "#DBEAFE")],
                   foreground=[("selected", azul)])
        estilo.configure("Titulo.TLabel", font=("Segoe UI", 19, "bold"))
        estilo.configure("Subtitulo.TLabel", font=("Segoe UI", 10), foreground="#64748B")
        estilo.configure("Dados.Treeview", rowheight=27)
        estilo.configure("Dados.TNotebook.Tab", padding=(8, 6))
        estilo.configure("Ajuda.TButton", padding=(4, 3))
        estilo.configure("Premissa.TEntry", padding=4)

    def _montar_interface(self):
        topo = ttk.Frame(self.raiz, padding=(18, 14))
        topo.pack(fill="x")
        ttk.Label(topo, text="Preço teto", style="Titulo.TLabel").pack(anchor="w")
        ttk.Label(
            topo,
            text="Sua carteira, seus cálculos.",
            style="Subtitulo.TLabel",
        ).pack(anchor="w", pady=(3, 0))

        self.abas = ttk.Notebook(self.raiz)
        self.abas.pack(fill="both", expand=True, padx=14, pady=(0, 14))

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
        c = self.calculadora.configuracao
        self.formulas = {}
        self.referencias_campos = {}
        conteudo = ttk.Frame(self.aba_parametros)
        conteudo.pack(fill="both", expand=True)
        conteudo.columnconfigure(0, weight=1, uniform="painel")
        conteudo.columnconfigure(1, weight=1, uniform="painel")
        conteudo.rowconfigure(0, weight=1)
        modelos_abas = ttk.Notebook(conteudo, style="Dados.TNotebook")
        modelos_abas.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        dados_abas = ttk.Notebook(conteudo, style="Dados.TNotebook")
        dados_abas.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.tabelas_referencia = {}
        for chave, nome, colunas in (
            ("indicadores", "Indicadores", ("Indicador", "Valor")),
            ("proventos", "Proventos", ("Fim do período", "R$/ação", "g anual")),
            ("fundamentos", "Exercícios", ("Data", "ROE", "Payout caixa", "LPA")),
        ):
            aba = ttk.Frame(dados_abas, padding=4)
            dados_abas.add(aba, text=nome)
            tabela = ttk.Treeview(aba, columns=colunas, show="headings", height=8, style="Dados.Treeview")
            for coluna in colunas:
                tabela.heading(coluna, text=coluna)
                tabela.column(coluna, width=175 if coluna == "Indicador" else 90, anchor="w" if coluna == "Indicador" else "center")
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
            card.columnconfigure(0, weight=1)
            ref = tk.StringVar(value="Selecione um ativo.")
            self.referencias_campos[nome] = ref
            ttk.Label(card, textvariable=ref, wraplength=370, style="Subtitulo.TLabel").grid(row=8, column=0, columnspan=3, sticky="w", pady=6)
            if nome in ("Gordon", "Projeção"):
                opcoes = ttk.Combobox(card, state="readonly", values=("g médio", "g mediano", "g composto (CAGR)", "g sustentável"), width=19)
                opcoes.current(2)
                opcoes.grid(row=9, column=0, sticky="w")
                destino = "gordon_crescimento" if nome == "Gordon" else "projecao_crescimento"
                ttk.Button(card, text="Usar g", style="Ajuda.TButton", command=lambda o=opcoes, d=destino: self._usar_crescimento(o, d)).grid(row=9, column=1, columnspan=2, sticky="e")
        rodape = ttk.Frame(self.aba_parametros)
        rodape.pack(fill="x", pady=(5, 0))
        ttk.Button(rodape, text="Aplicar e recalcular", style="Principal.TButton", command=self.aplicar_parametros).pack(side="left")
        self.status_parametros = tk.StringVar(value="")
        ttk.Label(rodape, textvariable=self.status_parametros, style="Subtitulo.TLabel").pack(side="left", padx=10)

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
                return
        self.status_parametros.set("Referência indisponível.")

    def _atualizar_referencias(self):
        ativo = self._ativo_referencia()
        for tabela in self.tabelas_referencia.values():
            tabela.delete(*tabela.get_children())
        if not ativo:
            self.fonte_referencia.set("Cadastre um ativo para consultar referências.")
            for ref in self.referencias_campos.values():
                ref.set("Selecione um ativo.")
            return
        r = referencias(ativo)
        def fmt(n, sufixo=""):
            return "—" if n is None else f"{n:.2f}{sufixo}".replace(".", ",")
        indicadores = self.tabelas_referencia["indicadores"]
        for nome, valor in [
            ("Preço (R$)", fmt(ativo.preco)), ("LPA (R$)", fmt(ativo.lpa)), ("VPA (R$)", fmt(ativo.vpa)),
            ("P/L", fmt(r["pl"])), ("P/VP", fmt(r["pvp"])), ("Yield recente", fmt(r["yield"], "%")),
            ("Yield médio / preço atual", fmt(r["yield_medio"], "%")), ("ROE (12m)", fmt(r["roe"], "%")),
            ("Payout (12m)", fmt(r["payout"], "%")), ("g médio", fmt(r["media_g"], "%")),
            ("g mediano", fmt(r["mediana_g"], "%")), ("g composto (CAGR)", fmt(r["cagr"], "%")),
            ("g = ROE × retenção", fmt(r["sustentavel"], "%")),
        ]:
            indicadores.insert("", "end", values=(nome, valor))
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
        self.fonte_referencia.set(f"{ativo.ticker} · {dados.get('fonte', 'Dados manuais')} · {dados.get('data_preco', 'sem data')}{manual} | Payout anual = dividendos pagos em caixa / lucro. Duplo clique em exercício para editar (*).")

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

    def aplicar_parametros(self):
        try:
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
            if not any(configuracao[k] for k in ("graham_ativo", "bazin_ativo", "gordon_ativo", "projecao_ativa")):
                raise ValueError("Escolha pelo menos um modelo.")
            self.parametros = configuracao
            self.calculadora.atualizar_configuracao(configuracao)
            with self.arquivo_parametros.open("w", encoding="utf-8") as arquivo:
                json.dump(configuracao, arquivo, indent=2, ensure_ascii=False)
            self.status_parametros.set("Escolhas aplicadas e salvas.")
            ativo = self._ativo_referencia() or self.ativo_analisado
            if ativo:
                self.analisar(ativo, abrir=False)
            self.gerar_comparacao()
        except (ValueError, OSError) as erro:
            messagebox.showerror("Parâmetros", str(erro))

    def _montar_aba_carteira(self):
        barra = ttk.Frame(self.aba_carteira)
        barra.pack(fill="x", pady=(0, 10))
        ttk.Label(barra, text="Minha carteira", style="Titulo.TLabel").pack(side="left")
        ttk.Button(barra, text="Atualizar lista", command=self.atualizar_carteira).pack(side="right")
        ttk.Button(barra, text="+ Novo ativo", style="Principal.TButton", command=self.novo_ativo).pack(side="right", padx=6)

        colunas = ("ticker", "tipo", "preco", "dividendos")
        self.tabela = ttk.Treeview(self.aba_carteira, columns=colunas, show="headings", height=15)
        titulos = {"ticker": "Ticker", "tipo": "Tipo", "preco": "Preço atual", "dividendos": "Dividendos registrados"}
        larguras = {"ticker": 130, "tipo": 130, "preco": 150, "dividendos": 220}
        for coluna in colunas:
            self.tabela.heading(coluna, text=titulos[coluna])
            self.tabela.column(coluna, width=larguras[coluna], anchor="center")
        self.tabela.pack(fill="both", expand=True)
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
        for chave, titulo in (("preco", "Preço atual"), ("mediana", "Mediana dos tetos"), ("potencial", "Potencial até a mediana"), ("modelos", "Modelos válidos")):
            cartao = ttk.Frame(painel, padding=(12, 9), relief="solid", borderwidth=1)
            cartao.pack(side="left", fill="x", expand=True, padx=(0, 8))
            ttk.Label(cartao, text=titulo, style="Subtitulo.TLabel").pack(anchor="w")
            valor = tk.StringVar(value="—")
            self.cartoes_analise[chave] = valor
            ttk.Label(cartao, textvariable=valor, font=("Segoe UI", 15, "bold")).pack(anchor="w", pady=(5, 0))

        colunas = ("modelo", "teto", "margem", "situacao", "observacao")
        self.resultados_tabela = ttk.Treeview(self.aba_analise, columns=colunas, show="headings", height=4)
        nomes = {"modelo": "Modelo", "teto": "Preço teto", "margem": "Diferença para o teto", "situacao": "Situação", "observacao": "Observações"}
        larguras = {"modelo": 130, "teto": 120, "margem": 160, "situacao": 150, "observacao": 360}
        for coluna in colunas:
            self.resultados_tabela.heading(coluna, text=nomes[coluna])
            self.resultados_tabela.column(coluna, width=larguras[coluna], anchor="w" if coluna == "observacao" else "center")
        self.resultados_tabela.pack(fill="x", pady=(0, 10))

        self.grafico_analise = ttk.Combobox(self.aba_analise, state="readonly",
            values=("Preços-teto", "Preço histórico", "Proventos e projeção", "Sensibilidade ao g (Gordon)", "Cenário da mediana"), width=32)
        self.grafico_analise.current(0)
        self.grafico_analise.pack(anchor="w")
        self.grafico_analise.bind("<<ComboboxSelected>>", lambda _: self._desenhar_analise())
        self.figura_analise = Figure(figsize=(7, 3.2), dpi=100)
        self.eixo_analise = self.figura_analise.add_subplot(111)
        self.canvas_analise = FigureCanvasTkAgg(self.figura_analise, master=self.aba_analise)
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
            values=("Preço e mediana", "Diferença (%)", "Faixa dos modelos", "Yield recente (%)"))
        self.grafico_comparacao.current(0)
        self.grafico_comparacao.pack(side="left", padx=8)
        self.grafico_comparacao.bind("<<ComboboxSelected>>", lambda _: self.gerar_comparacao())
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
        self.figura_comparacao = Figure(figsize=(8, 4.5), dpi=100)
        self.eixo_comparacao = self.figura_comparacao.add_subplot(111)
        self.canvas_comparacao = FigureCanvasTkAgg(self.figura_comparacao, master=self.aba_comparacao)
        self.canvas_comparacao.get_tk_widget().pack(fill="both", expand=True)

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
        for ativo in self.ativos:
            self.tabela.insert(
                "", "end", iid=ativo.ticker,
                values=(ativo.ticker, ativo.tipo.upper(), f"R$ {ativo.preco:.2f}", len(ativo.dividendos))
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
            self.cartoes_analise["modelos"].set(f"{len(validos)} de {len(resultados)}")
            self.resumo_var.set(
                f"{ativo.ticker}  |  Preço atual: R$ {ativo.preco:.2f}  |  "
                f"Leitura: {'abaixo' if potencial >= 0 else 'acima'} da mediana dos modelos válidos."
            )
        else:
            self.cartoes_analise["preco"].set(f"R$ {ativo.preco:.2f}")
            self.cartoes_analise["mediana"].set("—")
            self.cartoes_analise["potencial"].set("—")
            self.cartoes_analise["modelos"].set(f"0 de {len(resultados)}")
            self.resumo_var.set(f"{ativo.ticker}  |  Preço atual: R$ {ativo.preco:.2f}  |  Nenhum modelo retornou preço-teto válido.")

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
        if modo == "Preço histórico" and ativo.dados_online.get("historico"):
            serie = ativo.dados_online["historico"]
            eixo.plot([x["data"] for x in serie], [x["preco"] for x in serie], color="#2563EB")
            eixo.set_xticks(range(0, len(serie), max(1, len(serie)//6)))
            eixo.set_title("Fechamentos mensais (R$)")
        elif modo == "Proventos e projeção" and d:
            anos = int(c["projecao_anos"])
            eixo.bar(range(1-len(d), 1), d, label="Histórico", color="#94A3B8")
            eixo.plot(range(anos+1), [d[-1]*(1+c["projecao_crescimento"])**i for i in range(anos+1)], label="Cenário g", marker="o", color="#2563EB")
            eixo.set_title("Proventos por ação/cota (R$)")
            eixo.set_xlabel("Anos em relação ao último período")
            eixo.legend()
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
            eixo.plot(list(anos), [median(tetos)*(1+g)**i for i in anos], marker="o", color="#2563EB")
            eixo.axhline(ativo.preco, linestyle="--", color="#64748B")
            eixo.set_xlabel("Anos")
            eixo.set_title("Mediana × (1+g)ⁿ — cenário hipotético (R$)")
        elif modo == "Preços-teto" and tetos:
            posicoes = list(range(len(tetos)))
            self.eixo_analise.bar(posicoes, tetos, label="Preço teto", color="#2563EB")
            for i, teto in enumerate(tetos):
                eixo.annotate(f"{teto:.2f}", (i, teto), ha="center", va="bottom", fontsize=9)
            self.eixo_analise.axhline(ativo.preco, linestyle="--", label="Preço atual", color="#64748B")
            self.eixo_analise.set_xticks(posicoes, nomes)
            self.eixo_analise.set_ylabel("Preço (R$)")
            self.eixo_analise.set_title(f"{ativo.ticker}: preço atual x preços-teto")
            self.eixo_analise.legend()
            self.eixo_analise.grid(axis="y", alpha=0.25)
        else:
            self.eixo_analise.text(0.5, 0.5, "Sem dados suficientes para gerar o gráfico.", ha="center", va="center")
            self.eixo_analise.set_axis_off()
        self.figura_analise.tight_layout()
        self.canvas_analise.draw()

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
        if not linhas:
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
                self.eixo_comparacao.bar_label(barras, fmt="%.1f%%")
                self.eixo_comparacao.axhline(0, color="#64748B")
            elif modo == "Faixa dos modelos":
                self.eixo_comparacao.errorbar(posicoes, tetos, yerr=[[x[2]-x[3] for x in linhas], [x[4]-x[2] for x in linhas]], fmt="o", capsize=5, label="Mediana e faixa", color="#2563EB")
                self.eixo_comparacao.scatter(posicoes, precos, marker="x", label="Preço atual", color="#64748B")
            elif modo == "Yield recente (%)":
                barras = self.eixo_comparacao.bar(posicoes, precos, color="#2563EB")
                self.eixo_comparacao.bar_label(barras, fmt="%.1f%%")
            else:
                self.eixo_comparacao.bar([p - largura / 2 for p in posicoes], precos, largura, label="Preço atual", color="#94A3B8")
                self.eixo_comparacao.bar([p + largura / 2 for p in posicoes], tetos, largura, label="Mediana dos tetos", color="#2563EB")
            self.eixo_comparacao.set_xticks(posicoes, nomes, rotation=35, ha="right")
            self.eixo_comparacao.set_ylabel("%" if "%" in modo else "Preço (R$)")
            self.eixo_comparacao.set_title(modo)
            if modo in ("Preço e mediana", "Faixa dos modelos"):
                self.eixo_comparacao.legend()
            self.eixo_comparacao.grid(axis="y", alpha=0.25)
        self.figura_comparacao.tight_layout()
        self.canvas_comparacao.draw()

    def _abrir_comparacao(self):
        selecao = self.tabela_comparacao.selection()
        if selecao:
            ativo = next((a for a in self.ativos if a.ticker == selecao[0]), None)
            if ativo:
                self.analisar(ativo)


def main():
    raiz = tk.Tk()
    Aplicativo(raiz)
    raiz.mainloop()


if __name__ == "__main__":
    main()
