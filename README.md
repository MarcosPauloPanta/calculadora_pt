# Valora — calculadora didática de estimativas para ativos

Aplicativo desktop em Python para registrar ativos da B3, consultar dados públicos quando disponíveis, testar modelos editáveis e visualizar cenários. O sistema é educacional: os resultados dependem dos dados e premissas informados.

## Autoria

- Integrante(s): **PREENCHER NOME COMPLETO E DRE; indicar se trabalho individual ou grupo**.
- Contribuições: **PREENCHER com as contribuições reais de cada integrante**.

## Requisitos

- Python 3.10 ou superior; recomendado Windows 10/11 com Python recente.
- Tkinter (incluído na instalação padrão do Python para Windows).
- Dependências externas listadas em `requirements.txt`: Matplotlib, pandas e yfinance. Matplotlib desenha os gráficos; yfinance consulta o Yahoo Finance; pandas trata as tabelas temporais entregues pela fonte e é usado pelos testes controlados.
- A consulta online precisa de internet e depende da disponibilidade do Yahoo Finance/brapi. Cadastro manual, cálculos, persistência local, exemplo e testes controlados não precisam de conta nem de serviço pago.

## Instalar e executar

No Windows, abra o terminal na pasta extraída:

```powershell
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r requirements.txt
py app.py
```

Também é possível abrir `app.py` no IDLE e pressionar F5, após instalar as dependências. Se `tkinter` não estiver disponível, instale uma distribuição Python que o inclua.

## Reproduzir um cenário sem internet

```powershell
py exemplo.py
```

O ativo `DEMO3` é inteiramente fictício. Com preço R$ 10,00, proventos anuais de R$ 0,60, R$ 0,75 e R$ 0,90, LPA R$ 1,20 e VPA R$ 8,00, a configuração inicial calcula Graham R$ 14,70, Bazin R$ 12,50, Gordon R$ 13,24 e Projeção R$ 11,53. A média é R$ 12,99 e a mediana R$ 12,87. São saídas do cenário ilustrativo, não dados de mercado.

## Executar os testes

```powershell
py -m unittest discover -s tests -v
```

Os testes usam dados controlados e simulam o provedor; não precisam acessar a internet. O exemplo acima verifica também um fluxo completo da lógica sem interface gráfica.

## Estrutura

```text
Valora/
├── app.py                 # Interface Tkinter; entrada da aplicação
├── api.py                 # Integração opcional com Yahoo/brapi e normalização
├── calculadora.py         # Ativos, contrato dos modelos, cálculos e carteira JSON
├── exemplo.py             # Cenário didático reproduzível offline
├── requirements.txt       # Dependências Python
├── README.md
└── tests/
    ├── test_api.py        # Coleta simulada, normalização e casos de falha
    └── test_calculadora.py # Modelos, contrato, persistência e cenários
```

## Organização do código

- `Ativo` contém os dados do instrumento. `Resultado` registra o valor calculado (quando disponível), o preço de referência e uma nota explicativa.
- `Modelo` é uma classe abstrata com o contrato `calcular(ativo) -> Resultado`. Graham, Bazin, Gordon, ProjeçãoDividendos, ETFPatrimonio, ETFHistorico e ETFCenario implementam esse contrato; `Calculadora` percorre a coleção de modelos e os chama por meio da mesma operação, demonstrando polimorfismo.
- `Calculadora` compõe os modelos habilitados e concentra a seleção e o consenso. `Carteira` lê e grava os ativos em JSON. `app.py` apresenta controles e resultados; `api.py` concentra a integração externa.

## Uso e dados

Na aba **Cadastro**, consulte ou informe os campos e confirme o salvamento. **Carteira** lista os ativos persistidos. **Análise** mostra estimativas por modelo e gráficos; **Comparar** apresenta métricas da carteira. Em **Configuração**, as premissas são editáveis e os resultados têm prévia. Consultas online não gravam alterações na carteira até confirmação explícita. `carteira.json` e `parametros.json` são criados localmente; não compartilhe carteira com dados pessoais.

A coleta é opcional. O módulo usa yfinance para buscar preço, histórico, indicadores e demonstrativos estruturados e tenta brapi como alternativa para cotação básica. As fontes podem omitir ou alterar campos e podem falhar; o aplicativo informa indisponibilidades em vez de inventar valores. Os demonstrativos do Yahoo não são documentos oficiais. Confira dados relevantes em fontes oficiais da CVM e das empresas.

Graham é aplicado a ações; Bazin e Gordon são modelos de proventos configuráveis. Projeção desconta fluxos estimados e valor terminal. ETFs usam referências distintas: NAV em reais (se existir ou for informado), percentil histórico de fechamentos ou cenário de preço futuro digitado/projetado. CAGR histórico refere-se somente à variação de preço, sem distribuições; cenários são hipóteses, não previsões. Comparação base 100 exige meses comuns aos ativos e não soma dividendos.

## Limitações conhecidas

- A interface foi desenvolvida em Tkinter e a coleta de dados depende de provedores públicos sem garantia de disponibilidade ou estabilidade.
- A cotação não é em tempo real. A classe de ativo pode exigir confirmação, sobretudo para tickers terminados em 11.
- Dados e relatórios podem estar incompletos; NAV, crescimento e preço futuro podem precisar de entrada ou revisão manual.
- A validação automatizada cobre regras de domínio e adaptadores simulados. A coleta real depende de rede e ainda deve ser repetida em outro computador antes da entrega final.
- A execução da GUI e a exportação de gráficos precisam ser confirmadas no computador Windows que será usado na demonstração/entrega.

## Referências de software e dados

- Python: https://docs.python.org/3/
- Tkinter: https://docs.python.org/3/library/tkinter.html
- Matplotlib: https://matplotlib.org/stable/
- yfinance: https://github.com/ranaroussi/yfinance
- brapi: https://brapi.dev/docs
- CVM Dados Abertos: https://dados.cvm.gov.br/

O uso de yfinance é feito por uma biblioteca não oficial. Consulte os termos das fontes antes de redistribuir dados coletados. Nenhum dado coletado deve ser tratado como recomendação de investimento.
