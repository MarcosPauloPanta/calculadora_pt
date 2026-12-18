"""Testes básicos das fórmulas e da persistência JSON."""

import tempfile
import unittest
from pathlib import Path

from calculadora import Ativo, Bazin, Carteira, Calculadora, Gordon, Graham, Modelo, Resultado, ProjecaoDividendos, referencias, referencias_etf, cotacoes_mensais, crescimento_historico


class ModelosTest(unittest.TestCase):
    def test_cotacoes_e_cagr(self):
        ativo = Ativo("ETF11", "etf", 121, [], None, None, {"historico": [
            {"data": "2026-01", "preco": 121},
            {"data": "2024-01", "preco": 100},
            {"data": "2025-01", "preco": 110},
            {"data": "2025-99", "preco": 3},
            {"data": "2025-12", "preco": -1},
        ]})
        self.assertEqual(cotacoes_mensais(ativo, 12), [("2026-01", 121)])
        g, n = crescimento_historico(ativo)
        self.assertEqual(n, 24)
        self.assertAlmostEqual(g, .1)
        self.assertEqual(crescimento_historico(ativo, 12), (None, 0))

    def test_contrato_de_modelo_e_substituicao_polimorfica(self):
        class ModeloControlado(Modelo):
            def calcular(self, ativo):
                return Resultado("Controlado", 7.5, "implementação de teste", ativo.preco)

        with self.assertRaises(TypeError):
            Modelo()
        ativo = Ativo("TEST3", "acao", 10, [], None, None)
        calculadora = Calculadora()
        calculadora.modelos = [ModeloControlado()]
        resultados = calculadora.analisar(ativo)
        self.assertEqual([(r.nome, r.teto) for r in resultados], [("Controlado", 7.5)])

    def test_etfs_sem_dividendos(self):
        historico = [{"data": f"2026-0{i}", "preco": p} for i,p in enumerate([80, 100, 120, 140], 1)]
        for ticker in ("SPXI11", "QBTC11"):
            with self.subTest(ticker=ticker):
                ativo = Ativo(ticker, "etf", 110, [], None, None,
                              {"historico": historico, "nav": 100,
                               "etf_manuais": {"nav": 105, "alvo": 121, "taxa": .10, "anos": 2}})
                calculadora = Calculadora({"etf_desconto": .10})
                resultados = calculadora.analisar(ativo)
                self.assertEqual([r.teto for r in resultados], [94.5, 95.0, 100.0])
                self.assertEqual(calculadora.consenso(resultados)[1], 95)
                self.assertTrue(referencias_etf(ativo)["nav_manual"])

    def test_etf_historico_sem_nav_ou_alvo(self):
        ativo = Ativo("QBTC11", "etf", 15, [], None, None,
                      {"historico": [{"data": "2025-01", "preco": 1},
                                     {"data": "2026-01", "preco": 10},
                                     {"data": "2026-02", "preco": 20},
                                     {"data": "2026-03", "preco": 30}]})
        resultados = Calculadora().analisar(ativo)
        self.assertEqual([r.teto for r in resultados], [None, 15.0, None])
        self.assertEqual(Calculadora({"etf_historico_ativo":False}).consenso(
            Calculadora({"etf_historico_ativo":False}).analisar(ativo)), None)

    def test_projecao_desconta_fluxos_e_terminal(self):
        ativo = Ativo("TEST3", "acao", 20, [1.0], 2, 10)
        # Crescimento inicial e terminal iguais reproduzem Gordon antes da margem.
        resultado = ProjecaoDividendos(.10, .03, 5, .20, .03).calcular(ativo)
        self.assertAlmostEqual(resultado.teto, round(1.03 / .07 * .8, 2))

    def test_referencias_de_crescimento_e_ajustes(self):
        ativo = Ativo("TEST3", "acao", 20, [1, 1.1, 1.21], 2, 10,
                      {"indicadores": {"ROE (%)": 18, "Payout (%)": 50},
                       "referencias_manuais": {"roe": 20}})
        r = referencias(ativo)
        self.assertAlmostEqual(r["cagr"], 10)
        self.assertAlmostEqual(r["media_g"], 10)
        self.assertAlmostEqual(r["sustentavel"], 10)
        self.assertAlmostEqual(r["yield"], 6.05)
        ativo.tipo = "fii"
        self.assertIsNone(referencias(ativo)["sustentavel"])

    def test_graham_calcula_com_lpa_e_vpa_positivos(self):
        ativo = Ativo("TEST3", "acao", 20, [], 2, 10)
        resultado = Graham().calcular(ativo)
        self.assertAlmostEqual(resultado.teto, (22.5 * 2 * 10) ** 0.5, places=2)

    def test_graham_retorna_motivo_sem_dados(self):
        ativo = Ativo("TEST3", "acao", 20, [], None, 10)
        resultado = Graham().calcular(ativo)
        self.assertIsNone(resultado.teto)
        self.assertIn("LPA e VPA", resultado.nota)

    def test_bazin_usa_media_de_dividendos(self):
        ativo = Ativo("TEST3", "acao", 20, [0.8, 1.0, 1.2], None, None)
        resultado = Bazin().calcular(ativo)
        self.assertAlmostEqual(resultado.teto, 1.0 / 0.06, places=2)

    def test_gordon_calcula_com_dividendo(self):
        ativo = Ativo("TEST3", "acao", 20, [1.0], None, None)
        resultado = Gordon().calcular(ativo)
        self.assertIsNotNone(resultado.teto)

    def test_carteira_salva_carrega_atualiza_e_remove(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "carteira.json"
            carteira = Carteira(str(arquivo))
            primeiro = Ativo("TEST3", "acao", 20, [1.0], 2, 10)
            carteira.salvar(primeiro)
            self.assertEqual(carteira.buscar("test3").preco, 20)

            atualizado = Ativo("TEST3", "acao", 22, [1.1], 2.2, 11)
            carteira.salvar(atualizado)
            self.assertEqual(len(carteira.listar()), 1)
            self.assertEqual(carteira.buscar("TEST3").preco, 22)

            self.assertTrue(carteira.remover("TEST3"))
            self.assertEqual(carteira.listar(), [])


if __name__ == "__main__":
    unittest.main()
