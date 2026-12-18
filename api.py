"""Acesso ao Yahoo Finance. Nenhum dado ausente é inventado."""
import math
import re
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


def buscar_ativo(ticker, *, cliente=None):
    """Retorna cotação, totais anuais e fundamentos em um dicionário.

    cliente é opcional para os testes offline. O preço é o último
    fechamento disponível, não uma promessa de cotação em tempo real.
    """
    ticker = normalizar_ticker(ticker)
    cliente = cliente if cliente is not None else _ticker(ticker)
    try:
        historico = cliente.history(period="5y", interval="1d",
                                    auto_adjust=False, actions=True,
                                    timeout=12, raise_errors=True)
    except Exception as exc:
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
    if tipo_yahoo == "ETF":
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

    return {
        "ticker": ticker, "nome": info.get("longName") or info.get("shortName") or ticker,
        "tipo": tipo, "preco": float(precos.iloc[-1]),
        "data_preco": precos.index[-1].date().isoformat(),
        "fonte": "Yahoo Finance via yfinance",
        "consultado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "dividendos": dividendos, "periodos_dividendos": periodos,
        "lpa": lpa, "vpa": vpa, "historico": serie,
        "indicadores": {
            "ROE (%)": numero(info.get("returnOnEquity")) * 100 if numero(info.get("returnOnEquity")) is not None else None,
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
