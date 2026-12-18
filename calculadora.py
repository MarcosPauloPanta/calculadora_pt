"""
Calculadora de Preço Teto
Abra este arquivo no IDLE e aperte F5.
"""

import json
import math
import statistics
from pathlib import Path


# --------------------------------------------------
# 1. CLASSE ATIVO
# Guarda as informações de cada ativo.
# --------------------------------------------------

class Ativo:
    def __init__(self, ticker, tipo, preco, dividendos, lpa, vpa,
                 dados_online=None, dividendos_anuais=True):
        self.ticker = ticker.upper()
        self.tipo = tipo.lower()
        self.preco = float(preco)
        self.dividendos = dividendos
        self.lpa = lpa
        self.vpa = vpa
        self.dados_online = dados_online or {}
        self.dividendos_anuais = dividendos_anuais


# --------------------------------------------------
# 2. CLASSE RESULTADO
# Guarda o resultado de cada modelo.
# --------------------------------------------------

class Resultado:
    def __init__(self, nome, teto, nota, preco):
        self.nome = nome
        self.teto = teto
        self.nota = nota
        self.preco = preco

    def margem(self):
        return (self.teto - self.preco) / self.preco


# --------------------------------------------------
# 3. MODELOS DE PREÇO TETO
# Cada modelo calcula o preço teto de uma maneira.
# --------------------------------------------------

class Modelo:
    def calcular(self, ativo):
        # Este método será reescrito pelas classes filhas.
        pass


class Graham(Modelo):
    def __init__(self, constante=22.5):
        self.constante = constante

    def calcular(self, ativo):
        if ativo.tipo != "acao":
            return Resultado("Graham", None, "Modelo destinado a ações", ativo.preco)
        if ativo.lpa is None or ativo.vpa is None:
            return Resultado("Graham", None, "precisa de LPA e VPA", ativo.preco)
        if ativo.lpa <= 0 or ativo.vpa <= 0:
            return Resultado("Graham", None, "LPA e VPA precisam ser positivos", ativo.preco)
        teto = math.sqrt(self.constante * ativo.lpa * ativo.vpa)
        return Resultado("Graham", round(teto, 2), f"LPA × VPA × {self.constante:g} (raiz)", ativo.preco)


class Bazin(Modelo):
    def __init__(self, taxa=0.06):
        self.taxa = taxa

    def calcular(self, ativo):
        if ativo.tipo not in ("acao", "fii"):
            return Resultado("Bazin", None, "Não aplicado a ETFs", ativo.preco)
        if not ativo.dividendos_anuais:
            return Resultado("Bazin", None, "Revise os proventos: informe totais anuais", ativo.preco)
        dividendos = ativo.dividendos
        if not dividendos or not any(d > 0 for d in dividendos):
            return Resultado("Bazin", None, "não há dividendos utilizáveis", ativo.preco)
        teto = statistics.mean(dividendos) / self.taxa
        return Resultado("Bazin", round(teto, 2), f"Yield exigido: {self.taxa:.1%}", ativo.preco)


class Gordon(Modelo):
    def __init__(self, taxa=0.10, crescimento=0.03):
        self.taxa = taxa
        self.crescimento = crescimento

    def calcular(self, ativo):
        if ativo.tipo not in ("acao", "fii"):
            return Resultado("Gordon", None, "Não aplicado a ETFs", ativo.preco)
        if not ativo.dividendos_anuais:
            return Resultado("Gordon", None, "Revise os proventos: informe totais anuais", ativo.preco)
        if not ativo.dividendos or ativo.dividendos[-1] <= 0:
            return Resultado("Gordon", None, "Sem provento anual recente positivo", ativo.preco)
        if self.taxa <= self.crescimento or self.crescimento <= -1:
            return Resultado("Gordon", None, "Taxa deve ser maior que crescimento", ativo.preco)
        teto = ativo.dividendos[-1] * (1 + self.crescimento) / (self.taxa - self.crescimento)
        nota = f"Retorno: {self.taxa:.1%} | Crescimento: {self.crescimento:.1%}"
        return Resultado("Gordon", round(teto, 2), nota, ativo.preco)


class ProjecaoDividendos(Modelo):
    """Projeta o último dividendo e aplica uma margem de segurança."""
    def __init__(self, taxa=0.10, crescimento=0.05, anos=5, margem=0.20):
        self.taxa = taxa
        self.crescimento = crescimento
        self.anos = anos
        self.margem = margem

    def calcular(self, ativo):
        if ativo.tipo not in ("acao", "fii"):
            return Resultado("Projeção", None, "Aplicado a ações e FIIs", ativo.preco)
        if not ativo.dividendos_anuais or not ativo.dividendos or ativo.dividendos[-1] <= 0:
            return Resultado("Projeção", None, "Precisa do último dividendo anual", ativo.preco)
        if self.taxa <= self.crescimento or self.crescimento <= -1 or self.anos <= 0:
            return Resultado("Projeção", None, "Revise retorno, crescimento e anos", ativo.preco)
        futuro = ativo.dividendos[-1] * (1 + self.crescimento) ** self.anos
        teto = futuro / (self.taxa - self.crescimento) * (1 - self.margem)
        nota = f"{self.anos:g} anos | crescimento {self.crescimento:.1%} | margem {self.margem:.1%}"
        return Resultado("Projeção", round(teto, 2), nota, ativo.preco)


# --------------------------------------------------
# 4. CALCULADORA
# Executa todos os modelos.
# --------------------------------------------------

class Calculadora:
    def __init__(self, configuracao=None):
        configuracao = configuracao or {}
        self.configuracao = {
            "graham_ativo": bool(configuracao.get("graham_ativo", True)),
            "bazin_ativo": bool(configuracao.get("bazin_ativo", True)),
            "gordon_ativo": bool(configuracao.get("gordon_ativo", True)),
            "graham_k": float(configuracao.get("graham_k", 22.5)),
            "bazin_taxa": float(configuracao.get("bazin_taxa", 0.06)),
            "gordon_taxa": float(configuracao.get("gordon_taxa", 0.10)),
            "gordon_crescimento": float(configuracao.get("gordon_crescimento", 0.03)),
            "projecao_ativa": bool(configuracao.get("projecao_ativa", True)),
            "projecao_taxa": float(configuracao.get("projecao_taxa", 0.10)),
            "projecao_crescimento": float(configuracao.get("projecao_crescimento", 0.05)),
            "projecao_anos": float(configuracao.get("projecao_anos", 5)),
            "projecao_margem": float(configuracao.get("projecao_margem", 0.20)),
        }
        self._montar_modelos()

    def _montar_modelos(self):
        c = self.configuracao
        self.modelos = []
        if c["graham_ativo"]:
            self.modelos.append(Graham(c["graham_k"]))
        if c["bazin_ativo"]:
            self.modelos.append(Bazin(c["bazin_taxa"]))
        if c["gordon_ativo"]:
            self.modelos.append(Gordon(c["gordon_taxa"], c["gordon_crescimento"]))
        if c["projecao_ativa"]:
            self.modelos.append(ProjecaoDividendos(c["projecao_taxa"], c["projecao_crescimento"], c["projecao_anos"], c["projecao_margem"]))

    def atualizar_configuracao(self, configuracao):
        self.configuracao.update(configuracao)
        self._montar_modelos()

    def analisar(self, ativo):
        resultados = []

        # POLIMORFISMO:
        # Cada objeto da lista executa seu próprio método calcular().
        for modelo in self.modelos:
            resultado = modelo.calcular(ativo)
            resultados.append(resultado)

        return resultados

    def consenso(self, resultados):
        tetos = []

        for resultado in resultados:
            if resultado.teto is not None:
                tetos.append(resultado.teto)

        if len(tetos) == 0:
            return None

        media = statistics.mean(tetos)
        mediana = statistics.median(tetos)
        return media, mediana


# --------------------------------------------------
# 5. CARTEIRA
# Salva, procura, lista e remove ativos no arquivo JSON.
# --------------------------------------------------

class Carteira:
    def __init__(self, arquivo="carteira.json"):
        self.arquivo = arquivo

    def carregar(self):
        try:
            with open(self.arquivo, "r", encoding="utf-8") as arquivo:
                dados = json.load(arquivo)
        except FileNotFoundError:
            return []

        ativos = []

        for item in dados:
            ativo = Ativo(
                item["ticker"],
                item["tipo"],
                item["preco"],
                item["dividendos"],
                item["lpa"],
                item["vpa"],
                item.get("dados_online"),
                item.get("dividendos_anuais", not item["dividendos"])
            )
            ativos.append(ativo)

        return ativos

    def salvar(self, ativo):
        ativos = self.carregar()

        # Se o ticker já existir, substitui o ativo antigo.
        encontrou = False

        for i in range(len(ativos)):
            if ativos[i].ticker == ativo.ticker:
                ativos[i] = ativo
                encontrou = True

        if not encontrou:
            ativos.append(ativo)

        dados = []

        for a in ativos:
            dados.append({
                "ticker": a.ticker,
                "tipo": a.tipo,
                "preco": a.preco,
                "dividendos": a.dividendos,
                "lpa": a.lpa,
                "vpa": a.vpa,
                "dados_online": a.dados_online,
                "dividendos_anuais": a.dividendos_anuais
            })

        self._gravar(dados)

    def _gravar(self, dados):
        caminho = Path(self.arquivo)
        temporario = caminho.with_suffix(caminho.suffix + ".tmp")
        with temporario.open("w", encoding="utf-8") as arquivo:
            json.dump(dados, arquivo, indent=4, ensure_ascii=False, allow_nan=False)
        temporario.replace(caminho)

    def buscar(self, ticker):
        ativos = self.carregar()

        for ativo in ativos:
            if ativo.ticker == ticker.upper():
                return ativo

        return None

    def listar(self):
        return self.carregar()

    def remover(self, ticker):
        ativos = self.carregar()
        nova_lista = []

        for ativo in ativos:
            if ativo.ticker != ticker.upper():
                nova_lista.append(ativo)

        if len(nova_lista) == len(ativos):
            return False

        dados = []

        for a in nova_lista:
            dados.append({
                "ticker": a.ticker,
                "tipo": a.tipo,
                "preco": a.preco,
                "dividendos": a.dividendos,
                "lpa": a.lpa,
                "vpa": a.vpa,
                "dados_online": a.dados_online,
                "dividendos_anuais": a.dividendos_anuais
            })

        self._gravar(dados)

        return True


# --------------------------------------------------
# 6. ENTRADA DE DADOS
# Tudo é digitado manualmente pelo usuário.
# --------------------------------------------------

def cadastrar_ativo():
    ticker = input("Ticker: ")
    tipo = input("Tipo (acao/fii/etf): ").lower()
    preco = float(input("Preço atual: ").replace(",", "."))

    texto_dividendos = input(
        "Dividendos TOTAIS de cada ano, do mais antigo ao recente, separados por ponto e vírgula: "
    )

    dividendos = []

    if texto_dividendos.strip() != "":
        partes = texto_dividendos.split(";")

        for parte in partes:
            dividendos.append(float(parte.strip().replace(",", ".")))

    texto_lpa = input("LPA (deixe vazio se não tiver): ")
    texto_vpa = input("VPA (deixe vazio se não tiver): ")

    if texto_lpa.strip() == "":
        lpa = None
    else:
        lpa = float(texto_lpa.replace(",", "."))

    if texto_vpa.strip() == "":
        vpa = None
    else:
        vpa = float(texto_vpa.replace(",", "."))

    return Ativo(ticker, tipo, preco, dividendos, lpa, vpa)


# --------------------------------------------------
# 7. EXIBIR RESULTADOS
# --------------------------------------------------

def mostrar_resultado(ativo, calculadora):
    resultados = calculadora.analisar(ativo)

    print("\n", ativo.ticker, "-", ativo.tipo)
    print("Preço atual: R$", ativo.preco)

    for resultado in resultados:
        if resultado.teto is None:
            print(resultado.nome, ":", resultado.nota)
        else:
            margem = resultado.margem()

            if ativo.preco <= resultado.teto:
                situacao = "ABAIXO DO TETO"
            else:
                situacao = "ACIMA DO TETO"

            print(
                resultado.nome,
                "| Preço teto: R$", resultado.teto,
                "| Margem:", f"{margem:.1%}",
                "|", situacao,
                resultado.nota
            )

    consenso = calculadora.consenso(resultados)

    if consenso is None:
        print("Consenso: nenhum modelo válido.")
    else:
        media, mediana = consenso
        print("Média dos tetos: R$", round(media, 2))
        print("Mediana dos tetos: R$", round(mediana, 2))


def comparar_carteira(carteira, calculadora):
    ativos = carteira.listar()

    if len(ativos) == 0:
        print("Carteira vazia.")
        return

    for ativo in ativos:
        print("\n-------------------------")
        mostrar_resultado(ativo, calculadora)


# --------------------------------------------------
# 8. MENU PRINCIPAL
# --------------------------------------------------

def menu():
    carteira = Carteira()
    calculadora = Calculadora()

    while True:
        print("""
=== CALCULADORA DE PREÇO TETO ===

1 - Cadastrar ativo e calcular
2 - Calcular ativo salvo
3 - Listar carteira
4 - Comparar carteira
5 - Remover ativo
0 - Sair
""")

        opcao = input("Escolha uma opção: ")

        try:
            if opcao == "1":
                ativo = cadastrar_ativo()
                carteira.salvar(ativo)
                print("Ativo cadastrado!")
                mostrar_resultado(ativo, calculadora)

            elif opcao == "2":
                ticker = input("Digite o ticker: ")
                ativo = carteira.buscar(ticker)

                if ativo is None:
                    print("Ativo não encontrado.")
                else:
                    mostrar_resultado(ativo, calculadora)

            elif opcao == "3":
                ativos = carteira.listar()

                if len(ativos) == 0:
                    print("Carteira vazia.")
                else:
                    for ativo in ativos:
                        print(ativo.ticker, "-", ativo.tipo, "- R$", ativo.preco)

            elif opcao == "4":
                comparar_carteira(carteira, calculadora)

            elif opcao == "5":
                ticker = input("Digite o ticker que deseja remover: ")

                if carteira.remover(ticker):
                    print("Ativo removido.")
                else:
                    print("Ativo não encontrado.")

            elif opcao == "0":
                print("Até logo!")
                break

            else:
                print("Opção inválida.")

        except ValueError:
            print("Erro: digite um número válido.")
        except (KeyError, TypeError):
            print("Erro ao ler os dados salvos da carteira.")


if __name__ == "__main__":
    menu()
