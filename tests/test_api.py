"""Testes offline: simulam as respostas do provedor sem usar internet."""
import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from api import buscar_ativo, buscar_relatorios, normalizar_ticker
from calculadora import Ativo, Bazin, Carteira, Gordon, Graham


class YahooSimulado:
    def __init__(self):
        datas = pd.date_range("2022-01-01", "2026-01-31", freq="D")
        self.dados = pd.DataFrame({"Close": 100.0, "Dividends": 0.0}, index=datas)
        for data in pd.date_range("2022-01-15", "2026-01-15", freq="MS"):
            self.dados.loc[data, "Dividends"] = 0.8
        self.balance_sheet = pd.DataFrame({"2025": [200]}, index=["Total Assets"])
        self.income_stmt = pd.DataFrame()
        self.cashflow = pd.DataFrame()

    def history(self, **kwargs):
        assert kwargs["auto_adjust"] is False
        return self.dados

    def get_info(self):
        return {"quoteType": "ETF", "currency": "BRL", "trailingEps": float("nan"),
                "bookValue": 90, "returnOnEquity": 0.18}


class ApiTest(unittest.TestCase):
    def test_normalizacao(self):
        self.assertEqual(normalizar_ticker(" bbdc4.sa "), "BBDC4")
        with self.assertRaises(ValueError):
            normalizar_ticker("BBDC4 USA")

    def test_busca_e_agregacao(self):
        dados = buscar_ativo("ivvb11", cliente=YahooSimulado())
        self.assertEqual(dados["preco"], 100)
        self.assertEqual(dados["tipo"], "etf")
        self.assertEqual(dados["dividendos"], [9.6, 9.6, 9.6])
        self.assertEqual(dados["indicadores"]["ROE (%)"], 18)
        self.assertIsNone(dados["lpa"])
        json.dumps(dados, allow_nan=False)

    def test_sem_proventos_desconhecidos(self):
        cliente = YahooSimulado()
        cliente.dados["Dividends"] = 0.0
        dados = buscar_ativo("MXRF11", cliente=cliente)
        self.assertIsNone(dados["dividendos"])

    def test_etfs_identificados_e_nav_em_reais(self):
        cliente = YahooSimulado()
        cliente.get_info = lambda: {"quoteType": "EQUITY", "currency": "BRL", "navPrice": 101.5}
        for ticker in ("SPXI11", "QBTC11"):
            dados = buscar_ativo(ticker, cliente=cliente)
            self.assertEqual(dados["tipo"], "etf")
            self.assertEqual(dados["nav"], 101.5)
        cliente.get_info = lambda: {"quoteType": "ETF", "navPrice": 101.5}
        self.assertIsNone(buscar_ativo("SPXI11", cliente=cliente)["nav"])

    def test_11_ambiguo(self):
        cliente = YahooSimulado()
        cliente.get_info = lambda: {"quoteType": "EQUITY"}
        self.assertIsNone(buscar_ativo("MXRF11", cliente=cliente)["tipo"])

    def test_sem_cotacao(self):
        cliente = YahooSimulado()
        cliente.dados = pd.DataFrame()
        with self.assertRaises(ValueError):
            buscar_ativo("TEST3", cliente=cliente)

    def test_info_falha_mas_preco_ok(self):
        cliente = YahooSimulado()
        def falhar():
            raise RuntimeError("limite")
        cliente.get_info = falhar
        dados = buscar_ativo("BBDC4", cliente=cliente)
        self.assertEqual(dados["preco"], 100)
        self.assertIsNone(dados["lpa"])
        self.assertTrue(dados["avisos"])

    def test_relatorios_parciais(self):
        relatorios, avisos = buscar_relatorios("BBDC4", cliente=YahooSimulado())
        self.assertIn("Balanço patrimonial", relatorios)
        self.assertEqual(len(avisos), 2)

    def test_legacy_e_persistencia(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "carteira.json"
            arquivo.write_text(json.dumps([{"ticker":"BBDC4", "tipo":"acao", "preco":10,
                                            "dividendos":[0.10], "lpa":2, "vpa":10}]))
            c = Carteira(arquivo)
            legado = c.buscar("BBDC4")
            self.assertFalse(legado.dividendos_anuais)
            self.assertIsNone(Bazin().calcular(legado).teto)
            novo = Ativo("BBDC4","acao",10,[1.2],2,10,{"ticker":"BBDC4"})
            c.salvar(novo)
            self.assertTrue(c.buscar("BBDC4").dividendos_anuais)
            self.assertEqual(c.buscar("BBDC4").dados_online, {"ticker":"BBDC4"})

    def test_modelos_independentes_do_preco_e_tipo(self):
        ativo = Ativo("TEST3","acao",1000,[1,0,2],2,10)
        self.assertIsNotNone(Graham().calcular(ativo).teto)
        self.assertAlmostEqual(Bazin().calcular(ativo).teto, 16.67)
        self.assertAlmostEqual(Gordon().calcular(ativo).teto, 29.43)
        ativo.tipo = "etf"
        self.assertTrue(all(m.calcular(ativo).teto is None for m in (Graham(),Bazin(),Gordon())))


if __name__ == "__main__":
    unittest.main()
