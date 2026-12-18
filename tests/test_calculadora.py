"""Testes básicos das fórmulas e da persistência JSON."""

import tempfile
import unittest
from pathlib import Path

from calculadora import Ativo, Bazin, Carteira, Gordon, Graham, ProjecaoDividendos, referencias


class ModelosTest(unittest.TestCase):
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
