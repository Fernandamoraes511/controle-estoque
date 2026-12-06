"""
Conversão e validação dos textos digitados pelo usuário.

A interface gráfica só recebe strings (o que o usuário digitou). Este
módulo transforma essas strings em tipos Python e em objetos de domínio,
lançando mensagens de erro claras quando algo está errado.

Ficou separado da interface (gui.py) de propósito: assim essas regras
podem ser testadas automaticamente, sem precisar abrir nenhuma janela.
"""

from __future__ import annotations
from datetime import datetime

from src.models import Produto, ProdutoPerecivel, ProdutoNaoPerecivel


def texto_para_float(texto: str, campo: str) -> float:
    """Converte '4,50' ou '4.50' em 4.5."""
    try:
        return float(texto.strip().replace(",", "."))
    except ValueError:
        raise ValueError(
            f"Valor inválido para {campo}: '{texto}'. Digite um número (ex.: 4.50)."
        ) from None


def texto_para_int(texto: str, campo: str) -> int:
    """Converte '10' em 10."""
    try:
        return int(texto.strip())
    except ValueError:
        raise ValueError(
            f"Valor inválido para {campo}: '{texto}'. Digite um número inteiro."
        ) from None


def validar_data(texto: str, campo: str = "data de validade") -> str:
    """Garante o formato AAAA-MM-DD e devolve o texto limpo."""
    texto = texto.strip()
    try:
        datetime.strptime(texto, "%Y-%m-%d")
    except ValueError:
        raise ValueError(
            f"Valor inválido para {campo}: '{texto}'. Use o formato AAAA-MM-DD "
            f"(ex.: 2026-12-31)."
        ) from None
    return texto


def produto_a_partir_de_formulario(valores: dict) -> Produto:
    """
    Cria um ProdutoPerecivel ou ProdutoNaoPerecivel a partir dos campos do formulário.

    Chaves esperadas em `valores`: tipo, codigo, nome, preco, quantidade,
    categoria, validade (perecível) e garantia (não perecível).
    """
    codigo = valores.get("codigo", "").strip()
    nome = valores.get("nome", "").strip()
    if not codigo or not nome:
        raise ValueError("Código e nome do produto são obrigatórios.")

    preco = texto_para_float(valores.get("preco", ""), "preço")
    quantidade = texto_para_int(valores.get("quantidade", ""), "quantidade")
    categoria = valores.get("categoria", "").strip()

    if valores.get("tipo") == "Perecível":
        validade = validar_data(valores.get("validade", ""))
        return ProdutoPerecivel(codigo, nome, preco, quantidade, validade,
                                categoria or "Perecível")

    garantia = texto_para_int(valores.get("garantia", "").strip() or "0",
                              "garantia (meses)")
    if garantia < 0:
        raise ValueError("A garantia não pode ser negativa.")
    return ProdutoNaoPerecivel(codigo, nome, preco, quantidade, garantia,
                               categoria or "Não perecível")
