# Calculadora de Preço Teto

Aplicativo desktop em Python para cadastrar ativos, executar modelos de preço-teto e comparar resultados em gráficos.

## Executar

Requer Python 3.10 ou superior.

Windows (PowerShell):
```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Linux/macOS:
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

A interface usa Tkinter (incluído nas distribuições comuns do Python) e Matplotlib para os gráficos.

## Organização atual

- `calculadora.py`: classes de ativos, modelos, cálculos e armazenamento JSON.
- `app.py`: interface gráfica desktop.
- `requirements.txt`: dependências externas.
- `carteira.json`: criado automaticamente ao salvar o primeiro ativo.

## Funcionalidades da interface

- Cadastrar, editar e remover ativos.
- Guardar dados localmente em JSON.
- Analisar um ativo pelos modelos disponíveis.
- Visualizar preço atual contra os preços-teto calculados.
- Comparar ativos pela mediana dos tetos válidos.

## Observações

Os cálculos dependem dos dados informados manualmente e das premissas dos modelos existentes em `calculadora.py`. Um preço-teto não é previsão nem recomendação automática de compra. Confira os dados, as premissas e a adequação de cada modelo ao tipo de ativo.

## Próximas etapas técnicas

1. Separar modelos, domínio, persistência e interface em módulos independentes.
2. Criar testes automatizados para cada fórmula e regra de elegibilidade.
3. Guardar histórico de cotações e premissas sem perder dados anteriores.
4. Desenvolver o coletor de dados como componente separado da interface e dos cálculos.
