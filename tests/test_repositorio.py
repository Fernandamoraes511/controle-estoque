import os
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta

from src.models import (
    Estoque, Produto, ProdutoPerecivel, ProdutoNaoPerecivel,
    Fornecedor, MovimentacaoEstoque, TipoMovimentacao,
)
from src.repositorio import RepositorioSQLite


class TestRepositorioSQLite(unittest.TestCase):

    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.caminho = os.path.join(self.pasta.name, "teste.db")
        self.repo = RepositorioSQLite(self.caminho)

        validade = (date.today() + timedelta(days=10)).isoformat()
        self.estoque = Estoque()
        self.estoque.adicionar_produto(ProdutoPerecivel("P001", "Leite", 4.5, 10, validade, "Alimentos"))
        self.estoque.adicionar_produto(ProdutoNaoPerecivel("P002", "Liquidificador", 189.9, 4, 12))
        self.estoque.adicionar_produto(Produto("P003", "Caneta", 2.0, 50))
        self.estoque.adicionar_fornecedor(Fornecedor("F001", "Distribuidora XYZ", "contato@xyz.com"))
        self.estoque.vincular_produto_fornecedor("F001", "P001")
        self.estoque.entrada_estoque("P001", 5, "Compra")
        self.estoque.saida_estoque("P002", 1, "Venda")

    def tearDown(self):
        self.pasta.cleanup()

    def test_banco_novo_gera_estoque_vazio(self):
        carregado = self.repo.carregar()
        self.assertEqual(len(carregado.produtos), 0)
        self.assertEqual(len(carregado.movimentacoes), 0)

    def test_cria_as_quatro_tabelas(self):
        conexao = sqlite3.connect(self.caminho)
        tabelas = {l[0] for l in conexao.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        conexao.close()
        for esperada in ("produtos", "fornecedores", "fornecedor_produto", "movimentacoes"):
            self.assertIn(esperada, tabelas)

    def test_salvar_e_carregar_preserva_produtos(self):
        self.repo.salvar(self.estoque)
        carregado = self.repo.carregar()
        self.assertEqual(set(carregado.produtos), {"P001", "P002", "P003"})
        self.assertEqual(carregado.buscar_produto("P001").quantidade, 15)
        self.assertEqual(carregado.buscar_produto("P002").quantidade, 3)
        self.assertEqual(carregado.buscar_produto("P001").categoria, "Alimentos")

    def test_carregar_recria_a_subclasse_correta(self):
        self.repo.salvar(self.estoque)
        carregado = self.repo.carregar()
        self.assertIsInstance(carregado.buscar_produto("P001"), ProdutoPerecivel)
        self.assertIsInstance(carregado.buscar_produto("P002"), ProdutoNaoPerecivel)
        self.assertEqual(carregado.buscar_produto("P002").garantia_meses, 12)
        self.assertNotIsInstance(carregado.buscar_produto("P003"),
                                 (ProdutoPerecivel, ProdutoNaoPerecivel))

    def test_preserva_validade_do_perecivel(self):
        self.repo.salvar(self.estoque)
        original = self.estoque.buscar_produto("P001")
        carregado = self.repo.carregar().buscar_produto("P001")
        self.assertEqual(carregado.data_validade, original.data_validade)

    def test_preserva_fornecedor_e_vinculo_com_produto(self):
        self.repo.salvar(self.estoque)
        carregado = self.repo.carregar()
        fornecedor = carregado.buscar_fornecedor("F001")
        self.assertEqual(fornecedor.contato, "contato@xyz.com")
        self.assertEqual(fornecedor.produtos_fornecidos, ["P001"])

    def test_preserva_historico_de_movimentacoes(self):
        self.repo.salvar(self.estoque)
        carregado = self.repo.carregar()
        self.assertEqual(len(carregado.movimentacoes), 2)
        tipos = [m.tipo for m in carregado.movimentacoes]
        self.assertEqual(tipos, [TipoMovimentacao.ENTRADA, TipoMovimentacao.SAIDA])
        self.assertEqual(carregado.movimentacoes[0].motivo, "Compra")

    def test_salvar_duas_vezes_nao_duplica_registros(self):
        self.repo.salvar(self.estoque)
        self.repo.salvar(self.estoque)
        carregado = self.repo.carregar()
        self.assertEqual(len(carregado.produtos), 3)
        self.assertEqual(len(carregado.movimentacoes), 2)

    def test_produto_removido_some_do_banco_mas_historico_permanece(self):
        self.repo.salvar(self.estoque)
        self.estoque.remover_produto("P002")
        self.repo.salvar(self.estoque)
        carregado = self.repo.carregar()
        self.assertNotIn("P002", carregado.produtos)
        codigos_historico = [m.produto_codigo for m in carregado.movimentacoes]
        self.assertIn("P002", codigos_historico)

    def test_novos_ids_de_movimentacao_nao_colidem_apos_carregar(self):
        self.repo.salvar(self.estoque)
        carregado = self.repo.carregar()
        maior_id = max(m.id for m in carregado.movimentacoes)
        nova = carregado.entrada_estoque("P001", 1, "Teste")
        self.assertGreater(nova.id, maior_id)

    def test_banco_rejeita_quantidade_negativa(self):
        """As restrições CHECK do banco são uma segunda barreira de segurança."""
        conexao = sqlite3.connect(self.caminho)
        with self.assertRaises(sqlite3.IntegrityError):
            conexao.execute(
                "INSERT INTO produtos (codigo, tipo, nome, preco, quantidade) "
                "VALUES ('X', 'Produto', 'Ruim', 1.0, -5)")
        conexao.close()

    def test_falha_durante_salvar_nao_corrompe_dados_anteriores(self):
        """A gravação é uma transação: se falhar, o estado anterior continua intacto."""
        self.repo.salvar(self.estoque)

        estoque_ruim = Estoque()
        estoque_ruim.adicionar_produto(Produto("A", "Bom", 1.0, 1))
        estoque_ruim.movimentacoes.append(
            MovimentacaoEstoque("A", TipoMovimentacao.ENTRADA, 1, "ok", id_mov=1))
        estoque_ruim.movimentacoes.append(  # mesmo id -> viola a chave primária
            MovimentacaoEstoque("A", TipoMovimentacao.ENTRADA, 1, "duplicado", id_mov=1))

        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.salvar(estoque_ruim)

        carregado = self.repo.carregar()
        self.assertEqual(set(carregado.produtos), {"P001", "P002", "P003"})


if __name__ == "__main__":
    unittest.main()
