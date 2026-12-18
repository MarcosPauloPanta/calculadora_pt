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


def referencias(ativo):
    """Dados observados para apoiar a escolha das premissas."""
    indicadores = ativo.dados_online.get("indicadores", {})
    ajustes = ativo.dados_online.get("referencias_manuais", {})
    roe = ajustes.get("roe", indicadores.get("ROE (%)"))
    payout = ajustes.get("payout", indicadores.get("Payout (%)"))
    dividendos = ativo.dividendos if ativo.dividendos_anuais else []
    taxas = [100 * (atual / anterior - 1) if anterior > 0 else None
             for anterior, atual in zip(dividendos, dividendos[1:])]
    periodos = ativo.dados_online.get("periodos_dividendos", [])
    # Dados editados manualmente são registrados como períodos consecutivos.
    if [p["total"] for p in periodos] == dividendos:
        from datetime import date
        for i in range(len(taxas)):
            if not 300 <= (date.fromisoformat(periodos[i + 1]["fim"]) - date.fromisoformat(periodos[i]["fim"])).days <= 430:
                taxas[i] = None
    validas = [t for t in taxas if t is not None]
    cagr = None
    if len(dividendos) >= 2 and dividendos[0] > 0 and all(t is not None for t in taxas):
        cagr = 100 * ((dividendos[-1] / dividendos[0]) ** (1 / len(taxas)) - 1)
    sustentavel = None
    if ativo.tipo == "acao" and roe is not None and payout is not None and roe >= 0 and 0 <= payout <= 100:
        sustentavel = roe * (1 - payout / 100)
    return {
        "roe": roe, "payout": payout, "crescimento": taxas,
        "media_g": statistics.mean(validas) if validas else None,
        "mediana_g": statistics.median(validas) if validas else None,
        "cagr": cagr, "sustentavel": sustentavel,
        "yield": 100 * dividendos[-1] / ativo.preco if dividendos and ativo.preco > 0 else None,
        "yield_medio": 100 * statistics.mean(dividendos) / ativo.preco if dividendos and ativo.preco > 0 else None,
        "pl": ativo.preco / ativo.lpa if ativo.lpa and ativo.lpa > 0 else None,
        "pvp": ativo.preco / ativo.vpa if ativo.vpa and ativo.vpa > 0 else None,
    }


def cotacoes_mensais(ativo, meses=60):
    """Últimos fechamentos mensais válidos dentro da janela em meses."""
    por_mes = {}
    for item in ativo.dados_online.get("historico", []):
        try:
            ano, mes = map(int, item["data"].split("-"))
            preco = float(item["preco"])
            if 1 <= mes <= 12 and math.isfinite(preco) and preco > 0:
                por_mes[ano * 12 + mes] = preco
        except (ValueError, TypeError, KeyError):
            continue
    if not por_mes:
        return []
    ultimo = max(por_mes)
    return [(f"{(mes-1)//12:04d}-{(mes-1)%12+1:02d}", preco)
            for mes, preco in sorted(por_mes.items()) if mes > ultimo - meses]


def historico_etf(ativo, meses=12):
    return [preco for _, preco in cotacoes_mensais(ativo, meses)]


def crescimento_historico(ativo, meses=60):
    """CAGR do preço em reais, sem incluir distribuições; mínimo de 12 meses."""
    serie = cotacoes_mensais(ativo, meses)
    if len(serie) < 2:
        return None, 0
    inicio, fim = [int(d[:4])*12+int(d[5:]) for d in (serie[0][0], serie[-1][0])]
    intervalo = fim - inicio
    if intervalo < 12:
        return None, intervalo
    return (serie[-1][1]/serie[0][1])**(12/intervalo)-1, intervalo


def referencias_etf(ativo):
    dados = ativo.dados_online
    manuais = dados.get("etf_manuais", {})
    nav = manuais.get("nav", dados.get("nav"))
    return {"nav": nav, "nav_manual": "nav" in manuais,
            "agio": 100 * (ativo.preco / nav - 1) if nav and nav > 0 else None,
            "alvo": manuais.get("alvo"), "taxa": manuais.get("taxa", 0.10),
            "anos": manuais.get("anos", 5)}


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
    def __init__(self, taxa=0.10, crescimento=0.05, anos=5, margem=0.20, crescimento_terminal=0.03):
        self.taxa = taxa
        self.crescimento = crescimento
        self.anos = anos
        self.margem = margem
        self.crescimento_terminal = crescimento_terminal

    def calcular(self, ativo):
        if ativo.tipo not in ("acao", "fii"):
            return Resultado("Projeção", None, "Aplicado a ações e FIIs", ativo.preco)
        if not ativo.dividendos_anuais or not ativo.dividendos or ativo.dividendos[-1] <= 0:
            return Resultado("Projeção", None, "Precisa do último dividendo anual", ativo.preco)
        if (self.taxa <= 0 or self.taxa <= self.crescimento_terminal
                or min(self.crescimento, self.crescimento_terminal) <= -1
                or not 1 <= self.anos <= 50 or self.anos != int(self.anos)
                or not 0 <= self.margem < 1):
            return Resultado("Projeção", None, "Revise retorno, crescimento e anos", ativo.preco)
        dividendos = [ativo.dividendos[-1] * (1 + self.crescimento) ** ano
                      for ano in range(1, int(self.anos) + 1)]
        terminal = dividendos[-1] * (1 + self.crescimento_terminal) / (self.taxa - self.crescimento_terminal)
        presente = sum(d / (1 + self.taxa) ** ano for ano, d in enumerate(dividendos, 1))
        teto = (presente + terminal / (1 + self.taxa) ** self.anos) * (1 - self.margem)
        nota = f"{self.anos:g} anos | crescimento {self.crescimento:.1%} | margem {self.margem:.1%}"
        return Resultado("Projeção", round(teto, 2), nota, ativo.preco)


class ETFPatrimonio(Modelo):
    def __init__(self, margem=0):
        self.margem = margem

    def calcular(self, ativo):
        nav = referencias_etf(ativo)["nav"] if ativo.tipo == "etf" else None
        if nav is None or nav <= 0 or not math.isfinite(nav):
            return Resultado("ETF · Patrimônio", None, "Informe o NAV por cota em reais", ativo.preco)
        if not 0 <= self.margem < 1:
            return Resultado("ETF · Patrimônio", None, "Revise o desconto", ativo.preco)
        return Resultado("ETF · Patrimônio", round(nav * (1 - self.margem), 2),
                         f"NAV R$ {nav:.2f} | desconto {self.margem:.1%}", ativo.preco)


class ETFHistorico(Modelo):
    def __init__(self, meses=12, percentil=25):
        self.meses = meses
        self.percentil = percentil

    def calcular(self, ativo):
        if not 3 <= self.meses <= 60 or not 0 <= self.percentil <= 100:
            return Resultado("ETF · Histórico", None, "Revise a janela e o percentil", ativo.preco)
        precos = sorted(historico_etf(ativo, self.meses)) if ativo.tipo == "etf" else []
        if len(precos) < 3:
            return Resultado("ETF · Histórico", None, "Busque histórico (mínimo de 3 meses)", ativo.preco)
        posicao = (len(precos) - 1) * self.percentil / 100
        inferior, superior = math.floor(posicao), math.ceil(posicao)
        teto = precos[inferior] + (posicao - inferior) * (precos[superior] - precos[inferior])
        return Resultado("ETF · Histórico", round(teto, 2),
                         f"P{self.percentil:g} | {len(precos)} preços mensais; referência técnica", ativo.preco)


class ETFCenario(Modelo):
    def calcular(self, ativo):
        r = referencias_etf(ativo)
        alvo, k, n = r["alvo"], r["taxa"], r["anos"]
        if ativo.tipo != "etf" or alvo is None or alvo <= 0:
            return Resultado("ETF · Cenário", None, "Informe o preço futuro estimado do ETF", ativo.preco)
        if not all(math.isfinite(v) for v in (alvo, k, n)) or k <= 0 or not 1 <= n <= 50 or n != int(n):
            return Resultado("ETF · Cenário", None, "Revise preço futuro, retorno e prazo", ativo.preco)
        teto = alvo / (1 + k) ** n
        return Resultado("ETF · Cenário", round(teto, 2),
                         f"Alvo R$ {alvo:.2f} | {k:.1%} a.a. | {n:g} anos", ativo.preco)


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
            "projecao_terminal": float(configuracao.get("projecao_terminal", 0.03)),
            "etf_nav_ativo": bool(configuracao.get("etf_nav_ativo", True)),
            "etf_historico_ativo": bool(configuracao.get("etf_historico_ativo", True)),
            "etf_cenario_ativo": bool(configuracao.get("etf_cenario_ativo", True)),
            "etf_desconto": float(configuracao.get("etf_desconto", 0)),
            "etf_meses": float(configuracao.get("etf_meses", 12)),
            "etf_percentil": float(configuracao.get("etf_percentil", 25)),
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
            self.modelos.append(ProjecaoDividendos(c["projecao_taxa"], c["projecao_crescimento"], c["projecao_anos"], c["projecao_margem"], c["projecao_terminal"]))
        self.modelos_etf = []
        if c["etf_nav_ativo"]:
            self.modelos_etf.append(ETFPatrimonio(c["etf_desconto"]))
        if c["etf_historico_ativo"]:
            self.modelos_etf.append(ETFHistorico(c["etf_meses"], c["etf_percentil"]))
        if c["etf_cenario_ativo"]:
            self.modelos_etf.append(ETFCenario())

    def atualizar_configuracao(self, configuracao):
        self.configuracao.update(configuracao)
        self._montar_modelos()

    def analisar(self, ativo):
        resultados = []

        # POLIMORFISMO:
        # Cada objeto da lista executa seu próprio método calcular().
        for modelo in self.modelos_etf if ativo.tipo == "etf" else self.modelos:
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
