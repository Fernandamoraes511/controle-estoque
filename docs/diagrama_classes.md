# Diagrama de Classes — Sistema de Controle de Estoque

> O diagrama abaixo está em sintaxe **Mermaid**. Ele é renderizado
> automaticamente no GitHub, no GitLab, no VS Code (com a extensão
> "Markdown Preview Mermaid Support") e em https://mermaid.live
> (basta colar o bloco de código lá para visualizar/exportar como imagem).

```mermaid
classDiagram
    class Produto {
        -float _preco
        -int _quantidade
        +str codigo
        +str nome
        +str categoria
        +preco: float
        +quantidade: int
        +adicionar_quantidade(quantidade)
        +remover_quantidade(quantidade)
        +valor_total() float
        +esta_em_falta(minimo) bool
        +info_extra() str
        +to_dict() dict
        +from_dict(dados)$ Produto
    }

    class ProdutoPerecivel {
        +date data_validade
        +dias_para_vencer() int
        +esta_vencido() bool
        +esta_proximo_vencimento(dias) bool
        +info_extra() str
    }

    class ProdutoNaoPerecivel {
        +int garantia_meses
        +info_extra() str
    }

    class Fornecedor {
        +str codigo
        +str nome
        +str contato
        +list~str~ produtos_fornecidos
        +vincular_produto(codigo_produto)
        +desvincular_produto(codigo_produto)
        +to_dict() dict
        +from_dict(dados)$ Fornecedor
    }

    class TipoMovimentacao {
        <<enumeration>>
        ENTRADA
        SAIDA
    }

    class MovimentacaoEstoque {
        +int id
        +str produto_codigo
        +TipoMovimentacao tipo
        +int quantidade
        +str motivo
        +str data
        +to_dict() dict
        +from_dict(dados)$ MovimentacaoEstoque
    }

    class Estoque {
        -dict~str,Produto~ produtos
        -dict~str,Fornecedor~ fornecedores
        -list~MovimentacaoEstoque~ movimentacoes
        +adicionar_produto(produto)
        +buscar_produto(codigo) Produto
        +remover_produto(codigo)
        +entrada_estoque(codigo, quantidade, motivo)
        +saida_estoque(codigo, quantidade, motivo)
        +adicionar_fornecedor(fornecedor)
        +remover_fornecedor(codigo)
        +vincular_produto_fornecedor(cod_fornecedor, cod_produto)
        +valor_total_estoque() float
        +produtos_em_falta(minimo) list
        +produtos_proximos_vencimento(dias) list
        +salvar(caminho) JSON
        +carregar(caminho)$ Estoque
    }

    class RepositorioSQLite {
        -str caminho
        -_conectar() Connection
        -_criar_tabelas()
        +salvar(estoque)
        +carregar() Estoque
    }

    class Relatorio {
        -Estoque estoque
        +texto_produtos_em_falta(minimo) str
        +texto_proximos_vencimento(dias) str
        +texto_valor_total() str
        +totais_por_produto() dict
        +gerar_grafico_estoque_atual(caminho) str
        +gerar_grafico_movimentacoes(caminho) str
    }

    class Validacao {
        <<módulo>>
        +texto_para_float(texto, campo) float
        +texto_para_int(texto, campo) int
        +validar_data(texto) str
        +produto_a_partir_de_formulario(valores) Produto
    }

    class AppEstoque {
        <<interface gráfica>>
        -Estoque estoque
        -RepositorioSQLite repo
        -Relatorio relatorio
        -_montar_aba_produtos()
        -_montar_aba_fornecedores()
        -_montar_aba_movimentacoes()
        -_montar_aba_relatorios()
        -_abrir_formulario(titulo, campos, ao_confirmar)
        -_persistir_e_atualizar()
    }

    class EstoqueError {
        <<exception>>
    }
    class ProdutoNaoEncontradoError
    class ProdutoJaExisteError
    class QuantidadeInvalidaError
    class PrecoInvalidoError
    class EstoqueInsuficienteError
    class FornecedorNaoEncontradoError
    class FornecedorJaExisteError

    Produto <|-- ProdutoPerecivel : herda
    Produto <|-- ProdutoNaoPerecivel : herda
    EstoqueError <|-- ProdutoNaoEncontradoError
    EstoqueError <|-- ProdutoJaExisteError
    EstoqueError <|-- QuantidadeInvalidaError
    EstoqueError <|-- PrecoInvalidoError
    EstoqueError <|-- EstoqueInsuficienteError
    EstoqueError <|-- FornecedorNaoEncontradoError
    EstoqueError <|-- FornecedorJaExisteError

    Estoque "1" o-- "*" Produto : compõe
    Estoque "1" o-- "*" Fornecedor : compõe
    Estoque "1" o-- "*" MovimentacaoEstoque : compõe
    Fornecedor "*" .. "*" Produto : fornece (por código)
    MovimentacaoEstoque --> TipoMovimentacao : usa
    Relatorio --> Estoque : consulta
    RepositorioSQLite ..> Estoque : grava e reconstrói
    AppEstoque --> Estoque : usa
    AppEstoque --> RepositorioSQLite : persiste em
    AppEstoque --> Relatorio : gera relatórios
    AppEstoque ..> Validacao : valida entradas
    Validacao ..> Produto : cria
```

## Modelo da base de dados (SQLite)

```mermaid
erDiagram
    PRODUTOS {
        TEXT codigo PK
        TEXT tipo "Produto | ProdutoPerecivel | ProdutoNaoPerecivel"
        TEXT nome
        REAL preco
        INTEGER quantidade
        TEXT categoria
        TEXT data_validade "só perecíveis"
        INTEGER garantia_meses "só não perecíveis"
    }
    FORNECEDORES {
        TEXT codigo PK
        TEXT nome
        TEXT contato
    }
    FORNECEDOR_PRODUTO {
        TEXT fornecedor_codigo FK
        TEXT produto_codigo FK
    }
    MOVIMENTACOES {
        INTEGER id PK
        TEXT produto_codigo
        TEXT tipo "ENTRADA | SAIDA"
        INTEGER quantidade
        TEXT motivo
        TEXT data
    }
    FORNECEDORES ||--o{ FORNECEDOR_PRODUTO : fornece
    PRODUTOS ||--o{ FORNECEDOR_PRODUTO : "é fornecido por"
    PRODUTOS ||..o{ MOVIMENTACOES : "registra (sem FK)"
```

## Como explicar este diagrama na apresentação

1. **Herança/Polimorfismo:** `Produto` é a superclasse; `ProdutoPerecivel`
   e `ProdutoNaoPerecivel` sobrescrevem `info_extra()`: mesmo método,
   comportamentos diferentes (validade vs. garantia).
2. **Composição:** `Estoque` **é dono** de `Produto`, `Fornecedor` e
   `MovimentacaoEstoque`. Se o objeto `Estoque` deixar de existir, essas
   listas também deixam.
3. **Padrão Repository (`RepositorioSQLite`):** é a única classe que
   conhece SQL. As classes de domínio não sabem que existe um banco, então
   dá para trocar o banco sem mexer nas regras de negócio.
4. **Interface separada da regra de negócio (`AppEstoque`):** a janela só
   lê o que o usuário digitou, chama `Estoque` e mostra o resultado. A
   conversão e a validação dos textos ficam em `Validacao`, que é testável
   sem abrir janela.
5. **Responsabilidade única:** `Relatorio` só lê o `Estoque`; não altera dados.
6. **Hierarquia de exceções:** todas herdam de `EstoqueError`, então a
   interface trata qualquer erro do domínio com um único `except`.
7. **Por que `movimentacoes` não tem chave estrangeira para `produtos`:**
   o histórico deve continuar existindo mesmo se o produto for removido.
   Já `fornecedor_produto` tem FK com `ON DELETE CASCADE`: se o produto ou
   o fornecedor some, o vínculo some junto.
