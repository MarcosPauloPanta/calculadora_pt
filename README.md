# Calculadora de Preço Teto

Aplicativo desktop em Python para estudar ativos da B3, consultar dados online,
estimar preços-teto e comparar resultados. Tkinter + Matplotlib + yfinance + brapi.

## Rodar no Windows / IDLE

1. Baixe a branch `feat/base-calculadora-preco-teto` e extraia o ZIP.
2. Se já cadastrou ativos, copie o seu `carteira.json` antigo para a nova pasta.
3. No Shell do IDLE, execute **uma linha de cada vez**:

   ```python
   import sys, subprocess
   ```
   ```python
   subprocess.check_call([sys.executable, "-m", "pip", "install", "matplotlib", "yfinance"])
   ```

4. Abra `app.py` no IDLE e pressione F5.

Alternativamente, no terminal da pasta: `python -m pip install -r requirements.txt`
e `python app.py`.

## Como usar

- **Cadastro**: digite um ticker brasileiro (ex.: BBDC4, MXRF11 ou IVVB11),
  clique em **Buscar online**, revise os campos, selecione o tipo do ativo
  (especialmente os tickers terminados em 11) e clique em **Salvar ativo**.
- **Carteira**: edite, analise, remova ou busque uma atualização de um ativo salvo.
  Uma consulta não modifica o JSON até o usuário confirmar o salvamento.
- **Análise**: resultados dos modelos e gráfico. **Histórico e indicadores**
  mostra o último preço diário de cada mês, os proventos anuais e os
  indicadores da última consulta.
- **Comparar**: compara as medianas das estimativas válidas.
- **Fórmulas**: permite ativar ou desativar Graham, Bazin e Gordon e alterar a
  constante K, o yield exigido, o retorno exigido e o crescimento. As escolhas
  ficam em `parametros.json`.
- **Ver relatórios** no cadastro: busca Balanço, DRE e Fluxo de Caixa anuais
  disponíveis no Yahoo Finance e permite exportar CSV.

## Arquivos

- `app.py`: interface e interação com a coleta online.
- `api.py`: coleta, normalização e validação de dados. Usa Yahoo Finance e tenta
  a brapi como fallback para cotação e indicadores básicos.
- `calculadora.py`: classes, modelos e persistência.
- `carteira.json`: dados locais, criado automaticamente. Não envie ao GitHub.
- `parametros.json`: premissas escolhidas na aba Fórmulas.
- `tests/`: testes de cálculo, JSON e coleta com dados simulados.

## Fontes e premissas

O [yfinance](https://github.com/ranaroussi/yfinance) é uma biblioteca não
oficial para fins pessoais/educacionais. Não redistribua dados coletados sem
verificar os direitos de uso. Não exige chave. Pode apresentar falhas ou dados
incompletos, principalmente para FIIs. A coleta usa o último preço diário
disponível (não uma cotação em tempo real); a fonte e a data aparecem na GUI.
Quando o Yahoo não responder, a aplicação tenta a [brapi](https://brapi.dev/),
que pode retornar cotação e alguns indicadores, mas não substitui os relatórios
oficiais nem garante dividendos históricos completos.
Os relatórios estruturados do Yahoo Finance **não** são documentos oficiais.
Confira números relevantes no [portal de dados abertos da CVM](https://dados.cvm.gov.br/).

Para os modelos com taxa anual, os proventos informados são **totais de 12 meses
por ação/cota**, não pagamentos individuais. Na consulta, são agregados até
três períodos anuais completos não sobrepostos, terminando na data do último
preço disponível. Valores antigos do JSON permanecem guardados, mas os
modelos de proventos exigem confirmação de periodicidade ao editar/salvar.
Se a fonte não informar um dado, o formulário permite revisão manual.

Graham é aplicado somente a ações; Bazin (yield de 6%) e Gordon (retorno de
10% e crescimento de 3%) são estimativas experimentais de renda de ações e
FIIs, não validação de qualidade financeira. As taxas são premissas fixas
iniciais. ETFs ainda não possuem modelo de valuation próprio. Removemos
limites artificiais vinculados à cotação que distorciam os resultados.
A mediana não é garantia de preço justo nem indicação de compra.

## Testes

```bash
python -m unittest discover -s tests -v
```

Os testes de coleta simulam respostas e não exigem acesso ao Yahoo. A consulta
real depende da conexão e da disponibilidade do provedor.
