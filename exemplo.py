"""Cenário didático offline; não consulta provedores externos."""
from calculadora import Ativo, Calculadora


def main():
    ativo = Ativo(
        ticker="DEMO3",
        tipo="acao",
        preco=10.00,
        dividendos=[0.60, 0.75, 0.90],  # totais anuais do mais antigo ao recente
        lpa=1.20,
        vpa=8.00,
    )
    calculadora = Calculadora()
    resultados = calculadora.analisar(ativo)
    print(f"Cenário fictício: {ativo.ticker} | preço atual R$ {ativo.preco:.2f}")
    for resultado in resultados:
        teto = "indisponível" if resultado.teto is None else f"R$ {resultado.teto:.2f}"
        print(f"{resultado.nome:12} {teto:16} ({resultado.nota})")
    consenso = calculadora.consenso(resultados)
    if consenso:
        media, mediana = consenso
        print(f"Média: R$ {media:.2f} | Mediana: R$ {mediana:.2f}")


if __name__ == "__main__":
    main()
