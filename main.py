"""
Ponto de entrada do sistema de controle de estoque.

    python main.py          -> abre a interface gráfica (tkinter)
    python main.py --cli    -> abre a versão de terminal (menu de texto)
"""

import sys


def main():
    if "--cli" in sys.argv:
        from src.cli import executar
    else:
        try:
            from src.gui import executar
        except ImportError:  # tkinter não instalado nesta máquina
            print("tkinter não está disponível; iniciando a versão de terminal.")
            from src.cli import executar
    executar()


if __name__ == "__main__":
    main()
