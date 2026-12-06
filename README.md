# Sistema de Controle de Estoque

Sistema em Python, orientado a objetos, para controle de estoque de
pequenos comércios. Possui **interface gráfica (tkinter)**, **banco de
dados SQLite**, cadastro de produtos perecíveis e não perecíveis,
controle de entradas e saídas, fornecedores, relatórios e gráficos.

## Como executar

```bash
# 1. Instalar dependências
pip install -r requirements.txt

# 2. (opcional) popular o banco com dados de exemplo
python popular_exemplo.py

# 3. Abrir a interface gráfica
python main.py

# ou, para usar a versão de terminal:
python main.py --cli
```

> `tkinter` e `sqlite3` já vêm instalados com o Python no Windows e no macOS.
> No Linux (Ubuntu/Debian), se faltar o tkinter: `sudo apt install python3-tk`.

## Como rodar os testes

```bash
python -m unittest discover -s tests -v
```

## Estrutura do repositório

```
controle_estoque/
├── main.py                       # Ponto de entrada (GUI por padrão, --cli para terminal)
├── popular_exemplo.py            # Popula o banco com dados de exemplo
├── requirements.txt
├── README.md
├── docs/
│   ├── diagrama_classes.md       # Diagrama de classes e modelo do banco (Mermaid)
│   └── relatorio_projeto.docx    # Relatório do projeto
├── data/                         # Gerada em uso (banco SQLite e gráficos)
├── src/
│   ├── gui.py                    # Interface gráfica (tkinter)
│   ├── cli.py                    # Interface de terminal (menu de texto)
│   ├── repositorio.py            # Persistência em SQLite (RepositorioSQLite)
│   ├── validacao.py              # Conversão/validação dos dados dos formulários
│   ├── relatorio.py              # Relatórios e gráficos (matplotlib)
│   ├── exceptions.py             # Exceções customizadas do domínio
│   └── models/
│       ├── produto.py            # Produto, ProdutoPerecivel, ProdutoNaoPerecivel
│       ├── fornecedor.py         # Fornecedor
│       ├── movimentacao.py       # MovimentacaoEstoque, TipoMovimentacao (Enum)
│       └── estoque.py            # Estoque (núcleo das regras de negócio)
└── tests/
    ├── test_produto.py
    ├── test_estoque.py
    ├── test_relatorio.py
    ├── test_repositorio.py
    └── test_validacao.py
```

## Funcionalidades

- Interface gráfica com abas: Produtos, Fornecedores, Movimentações e Relatórios
- Cadastro de produtos perecíveis (validade) e não perecíveis (garantia)
- Entradas e saídas de estoque, com histórico completo
- Busca de produtos e destaque por cores (estoque baixo, vencendo, vencido)
- Cadastro de fornecedores e vínculo com os produtos que fornecem
- Relatórios: produtos em falta, próximos do vencimento e valor total
- Gráficos: estoque atual e entradas x saídas
- Persistência em banco de dados SQLite, gravada a cada operação
- Backup em JSON pelo menu Arquivo
- Tratamento de erros com exceções customizadas e avisos na tela
- Testes automatizados (unittest)

## Tecnologias e bibliotecas

- **Python 3.10+**
- `tkinter` (biblioteca padrão): interface gráfica
- `sqlite3` (biblioteca padrão): banco de dados
- `matplotlib` (externa): gráficos
- `json`, `unittest`, `enum`, `datetime` (biblioteca padrão)

Veja o relatório completo em `docs/relatorio_projeto.docx`.
