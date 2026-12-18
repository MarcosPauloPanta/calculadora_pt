"""
Interface gráfica da Calculadora de Preço Teto.

Execute com: python app.py
Dependências: pip install -r requirements.txt
"""

import tkinter as tk
from tkinter import ttk, messagebox

from calculadora import Ativo, Carteira, Calculadora

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure


class Aplicativo:
    def __init__(self, raiz):
        self.raiz = raiz
        self.raiz.title("Calculadora de Preço Teto")
        self.raiz.geometry("1050x700")
        self.raiz.minsize(850, 580)

        self.carteira = Carteira("carteira.json")
        self.calculadora = Calculadora()
        self.ativos = []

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

        self.abas.add(self.aba_carteira, text="Carteira")
        self.abas.add(self.aba_cadastro, text="Cadastro")
        self.abas.add(self.aba_analise, text="Análise")
        self.abas.add(self.aba_comparacao, text="Comparar")

        self._montar_aba_carteira()
        self._montar_aba_cadastro()
        self._montar_aba_analise()
        self._montar_aba_comparacao()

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
        self.tabela.bind("<<TreeviewSelect>>", self._selecionar_da_tabela)

        rodape = ttk.Frame(self.aba_carteira)
        rodape.pack(fill="x", pady=(10, 0))
        ttk.Button(rodape, text="Analisar", style="Principal.TButton", command=self.analisar_selecionado).pack(side="left")
        ttk.Button(rodape, text="Editar", command=self.editar_selecionado).pack(side="left", padx=6)
        ttk.Button(rodape, text="Remover", command=self.remover_selecionado).pack(side="left")

    def _montar_aba_cadastro(self):
        ttk.Label(self.aba_cadastro, text="Dados do ativo", style="Titulo.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 14)
        )
        self.campos = {}
        definicoes = [
            ("ticker", "Ticker"),
            ("preco", "Preço atual (R$)"),
            ("dividendos", "Dividendos por pagamento (separados por ;)"),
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
            text="Use ponto ou vírgula nos decimais. Para dividendos, informe os valores do mais antigo ao mais recente.",
            wraplength=700,
        ).grid(row=7, column=0, columnspan=2, sticky="w", pady=(12, 18))

        botoes = ttk.Frame(self.aba_cadastro)
        botoes.grid(row=8, column=0, columnspan=2, sticky="w")
        ttk.Button(botoes, text="Salvar ativo", style="Principal.TButton", command=self.salvar_ativo).pack(side="left")
        ttk.Button(botoes, text="Limpar", command=self.limpar_formulario).pack(side="left", padx=6)

    def _montar_aba_analise(self):
        ttk.Label(self.aba_analise, text="Análise do ativo", style="Titulo.TLabel").pack(anchor="w")
        self.resumo_var = tk.StringVar(value="Selecione um ativo na aba Carteira.")
        ttk.Label(self.aba_analise, textvariable=self.resumo_var).pack(anchor="w", pady=(5, 12))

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
        except ValueError:
            raise ValueError(f"O campo {campo} precisa ser numérico.")
        return valor

    def salvar_ativo(self):
        try:
            ticker = self.campos["ticker"].get().strip().upper()
            if not ticker:
                raise ValueError("Informe o ticker.")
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
            ativo = Ativo(ticker, self.tipo_var.get(), preco, dividendos, lpa, vpa)
            self.carteira.salvar(ativo)
            self.atualizar_carteira()
            self.limpar_formulario()
            messagebox.showinfo("Salvo", f"{ticker} foi salvo na carteira.")
            self.abas.select(self.aba_carteira)
        except (ValueError, OSError, TypeError) as erro:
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
            mediana = sorted(validos)[len(validos) // 2] if len(validos) % 2 else sum(sorted(validos)[len(validos)//2-1:len(validos)//2+1]) / 2
            self.resumo_var.set(
                f"{ativo.ticker}  |  Preço atual: R$ {ativo.preco:.2f}  |  "
                f"Mediana dos tetos válidos: R$ {mediana:.2f}"
            )
        else:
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
        self.resumo_var.set("Selecione um ativo na aba Carteira.")
        self.eixo_analise.clear()
        self.canvas_analise.draw()

    def gerar_comparacao(self):
        linhas = []
        for ativo in self.ativos:
            resultados = self.calculadora.analisar(ativo)
            tetos = sorted(r.teto for r in resultados if r.teto is not None)
            if not tetos:
                continue
            meio = len(tetos) // 2
            mediana = tetos[meio] if len(tetos) % 2 else (tetos[meio - 1] + tetos[meio]) / 2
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
