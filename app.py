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

from calculadora import Ativo, Carteira, Calculadora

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
        ttk.Label(self.aba_parametros, text="Cada modelo é um cenário. Ative os que deseja comparar e altere somente os valores que entende.", style="Subtitulo.TLabel").pack(anchor="w", pady=(4, 12))
        c = self.calculadora.configuracao
        self.formulas = {}
        conteudo = ttk.Frame(self.aba_parametros)
        conteudo.pack(fill="both", expand=True)

        def ajuda(titulo, texto):
            def abrir():
                messagebox.showinfo(titulo, texto, parent=self.raiz)
            return abrir

        modelos = [
            ("Graham", "graham_ativo", "Graham = √(K × LPA × VPA)", "Estima um valor usando lucro por ação e valor patrimonial. K maior deixa o teto maior.", [("graham_k", "Constante K", c["graham_k"])]),
            ("Bazin", "bazin_ativo", "Bazin = dividendos médios ÷ yield exigido", "Relaciona renda anual e retorno mínimo. Yield maior deixa o preço-teto menor.", [("bazin_taxa", "Yield exigido (%)", c["bazin_taxa"] * 100)]),
            ("Gordon", "gordon_ativo", "Gordon = D₁ ÷ (retorno − crescimento)", "Projeta dividendos com crescimento constante. Use crescimento abaixo do retorno.", [("gordon_taxa", "Retorno exigido (%)", c["gordon_taxa"] * 100), ("gordon_crescimento", "Crescimento (%)", c["gordon_crescimento"] * 100)]),
            ("Projeção futura", "projecao_ativa", "Projeção = dividendo futuro ÷ (retorno − crescimento) × (1 − margem)", "Projeta o último dividendo por alguns anos e aplica uma margem de segurança editável.", [("projecao_taxa", "Retorno exigido (%)", c["projecao_taxa"] * 100), ("projecao_crescimento", "Crescimento anual (%)", c["projecao_crescimento"] * 100), ("projecao_anos", "Horizonte (anos)", c["projecao_anos"]), ("projecao_margem", "Margem de segurança (%)", c["projecao_margem"] * 100)]),
        ]
        for nome, chave_ativo, formula, explicacao, campos in modelos:
            card = ttk.LabelFrame(conteudo, text=f"  {nome}  ", padding=10)
            card.pack(fill="x", pady=(0, 8))
            ativo_var = tk.BooleanVar(value=c[chave_ativo])
            self.formulas[chave_ativo] = ativo_var
            ttk.Checkbutton(card, text="Incluir no resultado", variable=ativo_var).grid(row=0, column=0, sticky="w")
            ttk.Button(card, text="?", width=3, command=ajuda(nome, explicacao)).grid(row=0, column=1, sticky="e", padx=(8, 0))
            ttk.Label(card, text=formula, style="Subtitulo.TLabel").grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 8))
            for linha, (chave, rotulo, valor) in enumerate(campos, start=2):
                ttk.Label(card, text=rotulo).grid(row=linha, column=0, sticky="w", pady=3)
                entrada = ttk.Entry(card, width=14)
                entrada.insert(0, str(valor).replace(".", ","))
                entrada.grid(row=linha, column=1, sticky="e", pady=3)
                self.formulas[chave] = entrada
            card.columnconfigure(0, weight=1)
        ttk.Label(self.aba_parametros, text="Use vírgula ou ponto nos números. Recalculará imediatamente a análise do ativo selecionado.", style="Subtitulo.TLabel").pack(anchor="w", pady=(2, 0))
        ttk.Button(self.aba_parametros, text="Aplicar e recalcular", style="Principal.TButton", command=self.aplicar_parametros).pack(anchor="w", pady=12)
        self.status_parametros = tk.StringVar(value="")
        ttk.Label(self.aba_parametros, textvariable=self.status_parametros, style="Subtitulo.TLabel").pack(anchor="w")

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
            }
            if configuracao["graham_k"] <= 0 or configuracao["bazin_taxa"] <= 0:
                raise ValueError("K e a taxa do Bazin precisam ser maiores que zero.")
            if configuracao["gordon_taxa"] <= configuracao["gordon_crescimento"]:
                raise ValueError("No Gordon, o retorno exigido precisa ser maior que o crescimento.")
            if configuracao["projecao_taxa"] <= configuracao["projecao_crescimento"] or configuracao["projecao_anos"] <= 0:
                raise ValueError("Na projeção, o retorno deve superar o crescimento e os anos devem ser positivos.")
            if not 0 <= configuracao["projecao_margem"] < 1:
                raise ValueError("A margem de segurança deve ficar entre 0% e 100%.")
            if not any(configuracao[k] for k in ("graham_ativo", "bazin_ativo", "gordon_ativo", "projecao_ativa")):
                raise ValueError("Escolha pelo menos um modelo.")
            self.parametros = configuracao
            self.calculadora.atualizar_configuracao(configuracao)
            with self.arquivo_parametros.open("w", encoding="utf-8") as arquivo:
                json.dump(configuracao, arquivo, indent=2, ensure_ascii=False)
            self.status_parametros.set("Escolhas aplicadas e salvas.")
            if self.ativo_analisado:
                self.analisar(self.ativo_analisado)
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
        self.resultados_tabela = ttk.Treeview(self.aba_analise, columns=colunas, show="headings", height=6)
        nomes = {"modelo": "Modelo", "teto": "Preço teto", "margem": "Diferença para o teto", "situacao": "Situação", "observacao": "Observações"}
        larguras = {"modelo": 130, "teto": 120, "margem": 160, "situacao": 150, "observacao": 360}
        for coluna in colunas:
            self.resultados_tabela.heading(coluna, text=nomes[coluna])
            self.resultados_tabela.column(coluna, width=larguras[coluna], anchor="w" if coluna == "observacao" else "center")
        self.resultados_tabela.pack(fill="x", pady=(0, 10))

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

    def analisar(self, ativo):
        self.ativo_analisado = ativo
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

        self.eixo_analise.clear()
        self.eixo_analise.set_axis_on()
        nomes = [r.nome for r in resultados if r.teto is not None]
        tetos = [r.teto for r in resultados if r.teto is not None]
        if tetos:
            posicoes = list(range(len(tetos)))
            self.eixo_analise.bar(posicoes, tetos, label="Preço teto", color="#2563EB")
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
        self.abas.select(self.aba_analise)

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
        for ativo in self.ativos:
            resultados = self.calculadora.analisar(ativo)
            tetos = sorted(r.teto for r in resultados if r.teto is not None)
            if not tetos:
                continue
            mediana = median(tetos)
            linhas.append((ativo.ticker, ativo.preco, mediana))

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
            self.eixo_comparacao.bar([p - largura / 2 for p in posicoes], precos, largura, label="Preço atual", color="#94A3B8")
            self.eixo_comparacao.bar([p + largura / 2 for p in posicoes], tetos, largura, label="Mediana dos tetos", color="#2563EB")
            self.eixo_comparacao.set_xticks(posicoes, nomes, rotation=35, ha="right")
            self.eixo_comparacao.set_ylabel("Preço (R$)")
            self.eixo_comparacao.set_title("Preço atual x mediana dos preços-teto")
            self.eixo_comparacao.legend()
            self.eixo_comparacao.grid(axis="y", alpha=0.25)
        self.figura_comparacao.tight_layout()
        self.canvas_comparacao.draw()


def main():
    raiz = tk.Tk()
    Aplicativo(raiz)
    raiz.mainloop()


if __name__ == "__main__":
    main()
