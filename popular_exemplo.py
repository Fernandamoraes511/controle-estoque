"""
Popula o banco (data/estoque.db) com dados de exemplo.

Útil para tirar prints de evidência e para a demonstração na apresentação.

    python popular_exemplo.py            -> só popula se o banco estiver vazio
    python popular_exemplo.py --forcar   -> apaga o que existe e popula de novo
"""

import sys
from datetime import date, timedelta

from src.models import (
    Estoque, ProdutoPerecivel, ProdutoNaoPerecivel, Fornecedor,
)
from src.repositorio import RepositorioSQLite


def em_dias(dias: int) -> str:
    return (date.today() + timedelta(days=dias)).isoformat()


def montar_estoque_exemplo() -> Estoque:
    estoque = Estoque()
    estoque.adicionar_produto(ProdutoPerecivel("P001", "Leite Integral 1L", 4.50, 24, em_dias(20), "Laticínios"))
    estoque.adicionar_produto(ProdutoPerecivel("P002", "Iogurte Natural", 3.20, 3, em_dias(4), "Laticínios"))
    estoque.adicionar_produto(ProdutoPerecivel("P003", "Pão de Forma", 7.90, 12, em_dias(2), "Padaria"))
    estoque.adicionar_produto(ProdutoPerecivel("P004", "Queijo Mussarela 500g", 21.00, 8, em_dias(-1), "Laticínios"))
    estoque.adicionar_produto(ProdutoNaoPerecivel("P005", "Detergente 500ml", 2.80, 50, 0, "Limpeza"))
    estoque.adicionar_produto(ProdutoNaoPerecivel("P006", "Liquidificador", 189.90, 5, 12, "Eletro"))
    estoque.adicionar_produto(ProdutoNaoPerecivel("P007", "Pilha AA (par)", 6.50, 12, 0, "Diversos"))

    estoque.adicionar_fornecedor(Fornecedor("F001", "Distribuidora Alimentos SA", "contato@dalimentos.com"))
    estoque.adicionar_fornecedor(Fornecedor("F002", "Eletro Supply Ltda", "vendas@eletrosupply.com"))
    for fornecedor, produtos in {"F001": ["P001", "P002", "P003", "P004"],
                                 "F002": ["P006", "P007"]}.items():
        for produto in produtos:
            estoque.vincular_produto_fornecedor(fornecedor, produto)

    estoque.entrada_estoque("P001", 20, "Compra mensal")
    estoque.entrada_estoque("P005", 10, "Reposição")
    estoque.saida_estoque("P001", 5, "Venda balcão")
    estoque.saida_estoque("P003", 3, "Venda balcão")
    estoque.saida_estoque("P006", 1, "Venda")
    estoque.saida_estoque("P007", 8, "Venda")
    return estoque


if __name__ == "__main__":
    repositorio = RepositorioSQLite("data/estoque.db")
    existente = repositorio.carregar()
    if existente.produtos and "--forcar" not in sys.argv:
        print("O banco já tem dados. Use --forcar para apagar e popular de novo.")
    else:
        repositorio.salvar(montar_estoque_exemplo())
        print("Banco populado com dados de exemplo (data/estoque.db).")
