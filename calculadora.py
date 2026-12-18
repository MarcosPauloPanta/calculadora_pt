"""
Calculadora de Preço Teto
Abra este arquivo no IDLE e aperte F5.
"""

import json
import math
import statistics


# --------------------------------------------------
# 1. CLASSE ATIVO
# Guarda as informações de cada ativo.
# --------------------------------------------------

class Ativo:
    def __init__(self, ticker, tipo, preco, dividendos, lpa, vpa):
        self.ticker = ticker.upper()
        self.tipo = tipo.lower()
        self.preco = float(preco)
        self.dividendos = dividendos
        self.lpa = lpa
        self.vpa = vpa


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
    def calcular(self, ativo):
        if ativo.lpa is None or ativo.vpa is None:
            return Resultado("Graham", None, "precisa de LPA e VPA", ativo.preco)

        if ativo.lpa <= 0 or ativo.vpa <= 0:
            return Resultado("Graham", None, "LPA e VPA precisam ser positivos", ativo.preco)

        teto = math.sqrt(22.5 * ativo.lpa * ativo.vpa)

        if teto < 0.3 * ativo.preco or teto > 3 * ativo.preco:
            return Resultado("Graham", None, "teto fora do intervalo considerado realista", ativo.preco)

        return Resultado("Graham", round(teto, 2), "", ativo.preco)


class Bazin(Modelo):
    def calcular(self, ativo):
        dividendos = [d for d in ativo.dividendos if 0 < d <= ativo.preco]

        if len(dividendos) == 0:
            return Resultado("Bazin", None, "não há dividendos utilizáveis", ativo.preco)

        # Primeiro tenta usar todos os dividendos.
        # Se o resultado ficar fora do intervalo, remove o mais distante da mediana.
        while len(dividendos) > 0:
            media = statistics.mean(dividendos)
            teto = media / 0.06

            if 0.3 * ativo.preco <= teto <= 3 * ativo.preco:
                return Resultado("Bazin", round(teto, 2), "", ativo.preco)

            if len(dividendos) == 1:
                break

            mediana = statistics.median(dividendos)
            pior_dividendo = max(dividendos, key=lambda d: abs(d - mediana))
            dividendos.remove(pior_dividendo)

        return Resultado("Bazin", None, "teto fora do intervalo considerado realista", ativo.preco)


class Gordon(Modelo):
    def calcular(self, ativo):
        dividendos = [d for d in ativo.dividendos if 0 < d <= ativo.preco]

        if len(dividendos) == 0:
            return Resultado("Gordon", None, "não há dividendos utilizáveis", ativo.preco)

        taxa = 0.10
        crescimento = 0.03
        ultimo_dividendo = dividendos[-1]

        # Se o teto ficar fora do intervalo, diminui o crescimento aos poucos.
        while crescimento >= 0:
            teto = ultimo_dividendo * (1 + crescimento) / (taxa - crescimento)

            if 0.3 * ativo.preco <= teto <= 3 * ativo.preco:
                return Resultado("Gordon", round(teto, 2),
                                 f"crescimento usado: {crescimento:.0%}", ativo.preco)

            crescimento = round(crescimento - 0.01, 2)

        return Resultado("Gordon", None, "teto fora do intervalo considerado realista", ativo.preco)


# --------------------------------------------------
# 4. CALCULADORA
# Executa todos os modelos.
# --------------------------------------------------

class Calculadora:
    def __init__(self):
        self.modelos = [Graham(), Bazin(), Gordon()]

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
                item["vpa"]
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
                "vpa": a.vpa
            })

        with open(self.arquivo, "w", encoding="utf-8") as arquivo:
            json.dump(dados, arquivo, indent=4, ensure_ascii=False)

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
                "vpa": a.vpa
            })

        with open(self.arquivo, "w", encoding="utf-8") as arquivo:
            json.dump(dados, arquivo, indent=4, ensure_ascii=False)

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
        "Dividendos, do mais antigo ao mais recente, separados por ponto e vírgula: "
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