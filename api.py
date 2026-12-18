"""Acesso ao Yahoo Finance. Nenhum dado ausente é inventado."""
import math
import re
import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from datetime import datetime, timezone


def normalizar_ticker(ticker):
    ticker = ticker.strip().upper().removesuffix(".SA")
    if not re.fullmatch(r"[A-Z0-9]{4,10}", ticker):
        raise ValueError("Informe um ticker da B3, como BBDC4 ou MXRF11.")
    return ticker


def numero(valor):
    """Converte números do provedor, inclusive NaN, para valores JSON."""
    try:
        n = float(valor)
        return n if math.isfinite(n) else None
    except (TypeError, ValueError, OverflowError):
        return None


def _ticker(ticker):
    try:
        import yfinance as yf
    except ImportError as exc:
        raise RuntimeError("Instale yfinance: python -m pip install yfinance") from exc
    return yf.Ticker(normalizar_ticker(ticker) + ".SA")


def _percentual(valor):
    valor = numero(valor)
    return None if valor is None else valor * 100


def _fundamentos_anuais(cliente):
    """Razões anuais dos demonstrativos, usando o mesmo exercício fiscal."""
    tabelas = {}
    for nome in ("income_stmt", "balance_sheet", "cashflow"):
        try:
            tabelas[nome] = getattr(cliente, nome)
        except Exception:
            continue
    dre = tabelas.get("income_stmt")
    if dre is None or dre.empty:
        return []

    def valor(tabela, conta, data):
        try:
            return numero(tabelas[tabela].loc[conta, data])
        except (KeyError, AttributeError, TypeError):
            return None

    historico = []
    datas = sorted(dre.columns)
    for i, data in enumerate(datas):
        lucro = valor("income_stmt", "Net Income", data)
        pl = valor("balance_sheet", "Stockholders Equity", data)
        anterior = valor("balance_sheet", "Stockholders Equity", datas[i - 1]) if i else None
        pagos = valor("cashflow", "Cash Dividends Paid", data)
        roe = None
        if lucro is not None and pl is not None and anterior is not None and pl > 0 and anterior > 0 and 300 <= (data - datas[i - 1]).days <= 430:
            roe = 100 * lucro / ((pl + anterior) / 2)
        payout = -100 * pagos / lucro if lucro is not None and lucro > 0 and pagos is not None and pagos <= 0 else None
        historico.append({"data": str(data)[:10], "roe": roe, "payout": payout,
                          "lpa": valor("income_stmt", "Diluted EPS", data),
                          "lucro": lucro, "pl": pl})
    return historico


def _buscar_brapi(ticker):
    """Fallback leve para cotação e indicadores públicos da brapi.

    A função usa apenas a biblioteca padrão. Ela não substitui os relatórios
    oficiais e retorna None quando a API não estiver disponível.
    """
    ticker = normalizar_ticker(ticker)
    url = f"https://brapi.dev/api/quote/{ticker}?fundamental=true"
    # Se o plano não liberar o histórico, ainda tentamos a cotação simples.
    for endereco in (url + "&range=1y&interval=1mo", url):
        requisicao = Request(endereco, headers={"User-Agent": "calculadora-pt/1.0"})
        try:
            with urlopen(requisicao, timeout=12) as resposta:
                dados = json.load(resposta)
            if dados.get("results"):
                break
        except (HTTPError, URLError, TimeoutError, OSError, ValueError):
            continue
    else:
        return None

    resultados = dados.get("results") or []
    if not resultados:
        return None
    item = resultados[0]
    preco = numero(item.get("regularMarketPrice"))
    if preco is None or preco <= 0:
        return None

    tipo_fonte = str(item.get("quoteType") or item.get("type") or "").upper()
    tipo = "etf" if tipo_fonte == "ETF" or ticker in ("SPXI11", "QBTC11") else None
    if tipo is None and ("FII" in tipo_fonte or "REIT" in tipo_fonte):
        tipo = "fii"
    if tipo is None and tipo_fonte in ("EQUITY", "STOCK", "ACAO"):
        tipo = "acao"
    if tipo is None and not ticker.endswith("11"):
        tipo = "acao"

    lpa = numero(item.get("earningsPerShare"))
    vpa = numero(item.get("bookValuePerShare"))
    avisos = ["Fonte: brapi. Revise os campos antes de salvar."]
    if lpa is None or vpa is None:
        avisos.append("A brapi não retornou LPA/VPA completos.")
    serie = {}
    for ponto in item.get("historicalDataPrice") or []:
        fechamento = numero(ponto.get("close"))
        if fechamento is None or fechamento <= 0:
            continue
        try:
            mes = datetime.fromtimestamp(float(ponto["date"]), timezone.utc).strftime("%Y-%m")
        except (KeyError, TypeError, ValueError, OverflowError, OSError):
            continue
        serie[mes] = fechamento
    return {
        "ticker": ticker,
        "nome": item.get("longName") or item.get("shortName") or ticker,
        "tipo": tipo,
        "preco": preco,
        "data_preco": datetime.now(timezone.utc).date().isoformat(),
        "fonte": "brapi.dev",
        "consultado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dividendos": None,
        "periodos_dividendos": [],
        "lpa": lpa,
        "vpa": vpa,
        "historico": [{"data": mes, "preco": serie[mes]} for mes in sorted(serie)],
        "indicadores": {
            "ROE (%)": None,
            "Dívida/PL (%)": None,
            "Receita (12m, moeda do relatório)": None,
            "Dívida total (moeda do relatório)": None,
            "Caixa total (moeda do relatório)": None,
            "Moeda do relatório": "BRL",
        },
        "avisos": avisos,
    }


def buscar_ativo(ticker, *, cliente=None):
    """Retorna cotação, totais anuais e fundamentos em um dicionário.

    cliente é opcional para os testes offline. O preço é o último
    fechamento disponível, não uma promessa de cotação em tempo real.
    """
    ticker = normalizar_ticker(ticker)
    cliente_explicit = cliente is not None
    if cliente is None:
        try:
            cliente = _ticker(ticker)
        except Exception as exc:
            fallback = _buscar_brapi(ticker)
            if fallback is not None:
                return fallback
            raise RuntimeError("Instale yfinance ou verifique sua conexão com a internet.") from exc
    try:
        historico = cliente.history(period="5y", interval="1d",
                                    auto_adjust=False, actions=True,
                                    timeout=12, raise_errors=True)
    except Exception as exc:
        # Em consulta real, tenta a fonte alternativa. Nos testes offline,
        # mantém o erro do cliente simulado sem fazer uma chamada externa.
        if not cliente_explicit:
            fallback = _buscar_brapi(ticker)
            if fallback is not None:
                return fallback
        raise RuntimeError(f"Não consegui consultar {ticker}. Confira a internet e o ticker; tente novamente mais tarde.") from exc

    if historico.empty or "Close" not in historico.columns:
        raise ValueError(f"Sem cotação disponível para {ticker}. Confira o ticker.")
    historico = historico.sort_index()
    precos = historico["Close"].dropna()
    precos = precos[precos.map(lambda x: numero(x) is not None and x > 0)]
    if precos.empty:
        raise ValueError("A fonte não retornou um preço válido.")

    avisos = []
    try:
        info = cliente.get_info() or {}
    except Exception:
        info = {}
        avisos.append("Indicadores indisponíveis nesta consulta.")

    moeda = info.get("currency")
    if moeda and moeda != "BRL":
        raise ValueError(f"Moeda inesperada: {moeda}. O aplicativo trabalha em reais.")
    tipo_yahoo = str(info.get("quoteType", "")).upper()
    setor = str(info.get("industry", "")).upper()
    # Não classificar todos os códigos terminados em 11 como FII:
    # também existem ETFs e units. O usuário confirma o tipo.
    if tipo_yahoo == "ETF" or ticker in ("SPXI11", "QBTC11"):
        tipo = "etf"
    elif "REIT" in setor or tipo_yahoo == "REIT":
        tipo = "fii"
    elif tipo_yahoo == "EQUITY" and not ticker.endswith("11"):
        tipo = "acao"
    else:
        tipo = None
        avisos.append("Confirme o tipo do ativo no formulário.")

    # Cada valor representa 12 meses completos, do mais antigo ao recente.
    # Não usar a média dos pagamentos individuais para uma taxa anual.
    import pandas as pd
    fim = precos.index[-1].normalize()
    dividendos = None
    periodos = []
    if "Dividends" in historico.columns:
        pagamentos = historico["Dividends"]
        if pagamentos.notna().all() and (pagamentos > 0).any():
            for i in (2, 1, 0):
                ate = fim - pd.DateOffset(years=i)
                desde = fim - pd.DateOffset(years=i + 1)
                if historico.index[0] > desde:
                    continue
                janela = pagamentos[(pagamentos.index > desde) & (pagamentos.index <= ate)]
                if janela.empty or (janela < 0).any():
                    continue
                total = numero(janela.sum())
                if total is not None:
                    periodos.append({"inicio_exclusivo": desde.date().isoformat(),
                                     "fim": ate.date().isoformat(), "total": round(total, 6)})
            if periodos:
                dividendos = [p["total"] for p in periodos]
    if dividendos is None:
        avisos.append("Sem histórico de proventos suficiente; revise ou preencha manualmente.")

    lpa = numero(info.get("trailingEps"))
    vpa = numero(info.get("bookValue"))
    if info.get("financialCurrency") not in (None, "BRL"):
        lpa = vpa = None
        avisos.append("Moeda contábil diferente de BRL: confira LPA/VPA manualmente.")
    if lpa is None or vpa is None:
        avisos.append("LPA/VPA incompletos na fonte.")
    # Série mensal de fechamentos disponíveis, leve para armazenar no JSON.
    mensal = precos.groupby([precos.index.year, precos.index.month]).last()
    serie = [{"data": f"{ano:04d}-{mes:02d}", "preco": float(p)}
             for (ano, mes), p in mensal.items()]
    nav = numero(info.get("navPrice")) if tipo == "etf" and moeda == "BRL" else None

    return {
        "ticker": ticker, "nome": info.get("longName") or info.get("shortName") or ticker,
        "tipo": tipo, "preco": float(precos.iloc[-1]),
        "data_preco": precos.index[-1].date().isoformat(),
        "fonte": "Yahoo Finance via yfinance",
        "consultado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dividendos": dividendos, "periodos_dividendos": periodos,
        "lpa": lpa, "vpa": vpa, "historico": serie,
        "nav": nav if nav is not None and nav > 0 else None,
        "fundamentos_anuais": [] if tipo == "etf" else _fundamentos_anuais(cliente),
        "indicadores": {
            "ROE (%)": _percentual(info.get("returnOnEquity")),
            "Payout (%)": _percentual(info.get("payoutRatio")),
            "Dívida/PL (%)": numero(info.get("debtToEquity")),
            "Receita (12m, moeda do relatório)": numero(info.get("totalRevenue")),
            "Dívida total (moeda do relatório)": numero(info.get("totalDebt")),
            "Caixa total (moeda do relatório)": numero(info.get("totalCash")),
            "Moeda do relatório": info.get("financialCurrency"),
        },
        "avisos": avisos,
    }


def buscar_relatorios(ticker, *, cliente=None):
    """Demonstrações anuais estruturadas disponíveis no Yahoo, não PDFs oficiais."""
    ticker = normalizar_ticker(ticker)
    cliente = cliente if cliente is not None else _ticker(ticker)
    relatorios = {}
    avisos = []
    for nome, atributo in (("Balanço patrimonial", "balance_sheet"),
                          ("DRE", "income_stmt"), ("Fluxo de caixa", "cashflow")):
        try:
            tabela = getattr(cliente, atributo)
            if tabela.empty:
                avisos.append(f"{nome}: indisponível.")
            else:
                relatorios[nome] = tabela
        except Exception:
            avisos.append(f"{nome}: indisponível nesta consulta.")
    if not relatorios:
        raise RuntimeError("Nenhuma demonstração disponível. Consulte os documentos oficiais da CVM.")
    return relatorios, avisos
