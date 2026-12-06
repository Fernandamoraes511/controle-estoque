"""
Camada de persistência em banco de dados SQLite.

O módulo `sqlite3` faz parte da biblioteca padrão do Python, então não
exige instalação nem servidor: o banco é um único arquivo (data/estoque.db).

Padrão adotado (Repository): as classes de domínio (Produto, Estoque, ...)
não sabem nada sobre SQL. Quem traduz objetos <-> tabelas é a classe
`RepositorioSQLite`. Assim, trocar o banco (ou voltar para JSON) não exige
alterar as regras de negócio.

Modelo relacional (4 tabelas):

    produtos (codigo PK, tipo, nome, preco, quantidade, categoria,
              data_validade, garantia_meses)
    fornecedores (codigo PK, nome, contato)
    fornecedor_produto (fornecedor_codigo FK, produto_codigo FK)  -- N:N
    movimentacoes (id PK, produto_codigo, tipo, quantidade, motivo, data)
"""

from __future__ import annotations
import os
import sqlite3
from contextlib import closing

from src.models import (
    Estoque, Produto, Fornecedor, MovimentacaoEstoque,
)

ESQUEMA_SQL = """
CREATE TABLE IF NOT EXISTS produtos (
    codigo          TEXT PRIMARY KEY,
    tipo            TEXT NOT NULL
                    CHECK (tipo IN ('Produto', 'ProdutoPerecivel', 'ProdutoNaoPerecivel')),
    nome            TEXT NOT NULL,
    preco           REAL NOT NULL CHECK (preco >= 0),
    quantidade      INTEGER NOT NULL CHECK (quantidade >= 0),
    categoria       TEXT NOT NULL DEFAULT 'Geral',
    data_validade   TEXT,
    garantia_meses  INTEGER
);

CREATE TABLE IF NOT EXISTS fornecedores (
    codigo   TEXT PRIMARY KEY,
    nome     TEXT NOT NULL,
    contato  TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS fornecedor_produto (
    fornecedor_codigo TEXT NOT NULL
        REFERENCES fornecedores(codigo) ON DELETE CASCADE,
    produto_codigo    TEXT NOT NULL
        REFERENCES produtos(codigo) ON DELETE CASCADE,
    PRIMARY KEY (fornecedor_codigo, produto_codigo)
);

-- Sem chave estrangeira para produtos: o histórico deve sobreviver
-- mesmo que o produto seja removido do estoque.
CREATE TABLE IF NOT EXISTS movimentacoes (
    id              INTEGER PRIMARY KEY,
    produto_codigo  TEXT NOT NULL,
    tipo            TEXT NOT NULL CHECK (tipo IN ('ENTRADA', 'SAIDA')),
    quantidade      INTEGER NOT NULL CHECK (quantidade > 0),
    motivo          TEXT NOT NULL DEFAULT '',
    data            TEXT NOT NULL
);
"""


class RepositorioSQLite:
    """Salva e carrega um objeto `Estoque` em um banco SQLite."""

    def __init__(self, caminho: str = "data/estoque.db"):
        self.caminho = caminho
        pasta = os.path.dirname(caminho)
        if pasta:
            os.makedirs(pasta, exist_ok=True)
        self._criar_tabelas()

    def _conectar(self) -> sqlite3.Connection:
        conexao = sqlite3.connect(self.caminho)
        conexao.row_factory = sqlite3.Row
        conexao.execute("PRAGMA foreign_keys = ON")  # SQLite desliga FKs por padrão
        return conexao

    def _criar_tabelas(self):
        with closing(self._conectar()) as conexao:
            with conexao:
                conexao.executescript(ESQUEMA_SQL)

    # ---------------------------------------------------------------- salvar
    def salvar(self, estoque: Estoque):
        """
        Grava o estado completo do estoque em UMA transação.

        Se qualquer comando falhar, nada é gravado (rollback) e o banco
        continua consistente com o estado anterior.
        """
        with closing(self._conectar()) as conexao:
            with conexao:  # commit se der certo, rollback se der erro
                conexao.execute("DELETE FROM fornecedor_produto")
                conexao.execute("DELETE FROM fornecedores")
                conexao.execute("DELETE FROM produtos")
                conexao.execute("DELETE FROM movimentacoes")

                for produto in estoque.produtos.values():
                    d = produto.to_dict()
                    conexao.execute(
                        "INSERT INTO produtos (codigo, tipo, nome, preco, quantidade, "
                        "categoria, data_validade, garantia_meses) "
                        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (d["codigo"], d["tipo"], d["nome"], d["preco"], d["quantidade"],
                         d["categoria"], d.get("data_validade"), d.get("garantia_meses")),
                    )

                for fornecedor in estoque.fornecedores.values():
                    conexao.execute(
                        "INSERT INTO fornecedores (codigo, nome, contato) VALUES (?, ?, ?)",
                        (fornecedor.codigo, fornecedor.nome, fornecedor.contato),
                    )
                    for codigo_produto in fornecedor.produtos_fornecidos:
                        if codigo_produto in estoque.produtos:
                            conexao.execute(
                                "INSERT INTO fornecedor_produto (fornecedor_codigo, produto_codigo) "
                                "VALUES (?, ?)",
                                (fornecedor.codigo, codigo_produto),
                            )

                for mov in estoque.movimentacoes:
                    conexao.execute(
                        "INSERT INTO movimentacoes (id, produto_codigo, tipo, quantidade, motivo, data) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        (mov.id, mov.produto_codigo, mov.tipo.value, mov.quantidade,
                         mov.motivo, mov.data),
                    )

    # --------------------------------------------------------------- carregar
    def carregar(self) -> Estoque:
        """Lê o banco e reconstrói o objeto Estoque (vazio se o banco for novo)."""
        estoque = Estoque()
        with closing(self._conectar()) as conexao:
            for linha in conexao.execute("SELECT * FROM produtos ORDER BY codigo"):
                # colunas NULL (ex.: garantia de um perecível) não entram no dicionário;
                # o from_dict escolhe a subclasse certa a partir do campo "tipo"
                dados = {k: v for k, v in dict(linha).items() if v is not None}
                produto = Produto.from_dict(dados)
                estoque.produtos[produto.codigo] = produto

            for linha in conexao.execute("SELECT * FROM fornecedores ORDER BY codigo"):
                fornecedor = Fornecedor.from_dict(dict(linha))
                estoque.fornecedores[fornecedor.codigo] = fornecedor

            for linha in conexao.execute(
                "SELECT fornecedor_codigo, produto_codigo FROM fornecedor_produto "
                "ORDER BY fornecedor_codigo, produto_codigo"
            ):
                estoque.fornecedores[linha["fornecedor_codigo"]].vincular_produto(
                    linha["produto_codigo"]
                )

            for linha in conexao.execute("SELECT * FROM movimentacoes ORDER BY id"):
                estoque.movimentacoes.append(MovimentacaoEstoque.from_dict(dict(linha)))

        return estoque
