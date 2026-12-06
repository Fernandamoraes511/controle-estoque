import unittest
from datetime import date, timedelta

from src.models import ProdutoPerecivel, ProdutoNaoPerecivel
from src.exceptions import PrecoInvalidoError, QuantidadeInvalidaError
from src.validacao import (
    texto_para_float, texto_para_int, validar_data, produto_a_partir_de_formulario,
)


def formulario(**alteracoes):
    valores = {
        "tipo": "Não perecível", "codigo": "P001", "nome": "Caderno",
        "preco": "12,50", "quantidade": "3", "categoria": "",
        "validade": "", "garantia": "",
    }
    valores.update(alteracoes)
    return valores


class TestConversores(unittest.TestCase):

    def test_float_aceita_virgula_e_ponto(self):
        self.assertEqual(texto_para_float("4,50", "preço"), 4.5)
        self.assertEqual(texto_para_float(" 4.50 ", "preço"), 4.5)

    def test_float_invalido_gera_mensagem_clara(self):
        with self.assertRaises(ValueError) as contexto:
            texto_para_float("abc", "preço")
        self.assertIn("preço", str(contexto.exception))

    def test_int_valido_e_invalido(self):
        self.assertEqual(texto_para_int(" 10 ", "quantidade"), 10)
        with self.assertRaises(ValueError):
            texto_para_int("3.5", "quantidade")

    def test_data_valida_e_invalida(self):
        self.assertEqual(validar_data("2026-12-31"), "2026-12-31")
        with self.assertRaises(ValueError):
            validar_data("31/12/2026")


class TestProdutoAPartirDeFormulario(unittest.TestCase):

    def test_cria_nao_perecivel(self):
        produto = produto_a_partir_de_formulario(formulario(garantia="6"))
        self.assertIsInstance(produto, ProdutoNaoPerecivel)
        self.assertEqual(produto.garantia_meses, 6)
        self.assertEqual(produto.preco, 12.5)

    def test_garantia_vazia_vira_zero(self):
        produto = produto_a_partir_de_formulario(formulario(garantia=""))
        self.assertEqual(produto.garantia_meses, 0)

    def test_cria_perecivel(self):
        validade = (date.today() + timedelta(days=5)).isoformat()
        produto = produto_a_partir_de_formulario(
            formulario(tipo="Perecível", validade=validade))
        self.assertIsInstance(produto, ProdutoPerecivel)
        self.assertEqual(produto.dias_para_vencer(), 5)

    def test_perecivel_com_data_invalida(self):
        with self.assertRaises(ValueError):
            produto_a_partir_de_formulario(formulario(tipo="Perecível", validade="amanhã"))

    def test_codigo_e_nome_obrigatorios(self):
        with self.assertRaises(ValueError):
            produto_a_partir_de_formulario(formulario(codigo=""))
        with self.assertRaises(ValueError):
            produto_a_partir_de_formulario(formulario(nome="  "))

    def test_categoria_padrao_quando_vazia(self):
        produto = produto_a_partir_de_formulario(formulario())
        self.assertEqual(produto.categoria, "Não perecível")

    def test_preco_negativo_usa_excecao_do_dominio(self):
        with self.assertRaises(PrecoInvalidoError):
            produto_a_partir_de_formulario(formulario(preco="-1"))

    def test_quantidade_negativa_usa_excecao_do_dominio(self):
        with self.assertRaises(QuantidadeInvalidaError):
            produto_a_partir_de_formulario(formulario(quantidade="-2"))

    def test_garantia_negativa(self):
        with self.assertRaises(ValueError):
            produto_a_partir_de_formulario(formulario(garantia="-1"))


if __name__ == "__main__":
    unittest.main()
