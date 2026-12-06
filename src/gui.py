"""
Interface gráfica (tkinter) do sistema de controle de estoque.

A janela não contém regra de negócio: ela apenas lê o que o usuário
digitou, chama as classes de domínio (Estoque, Produto, ...) e mostra o
resultado. Depois de cada alteração, o estado é gravado no banco SQLite,
então nenhum dado se perde se o programa fechar de repente.
"""

from __future__ import annotations
import functools
import os
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

from src.exceptions import EstoqueError
from src.models import Estoque, Fornecedor, ProdutoPerecivel, ProdutoNaoPerecivel
from src.relatorio import Relatorio
from src.repositorio import RepositorioSQLite
from src.validacao import produto_a_partir_de_formulario, texto_para_int

CAMINHO_BANCO = "data/estoque.db"
ESTOQUE_MINIMO_PADRAO = "5"
DIAS_VENCIMENTO_PADRAO = "7"

COR_FALTA = "#fde0dc"      # estoque baixo
COR_VENCENDO = "#fff3c4"   # vence em breve
COR_VENCIDO = "#f4b6b0"    # já vencido
COR_ENTRADA = "#e3f4e1"
COR_SAIDA = "#fde0dc"


def _tratar_erros(metodo):
    """Mostra uma janela de aviso em vez de deixar o programa quebrar."""
    @functools.wraps(metodo)
    def interno(self, *args, **kwargs):
        try:
            return metodo(self, *args, **kwargs)
        except (EstoqueError, ValueError) as erro:
            messagebox.showerror("Atenção", str(erro), parent=self.root)
    return interno


class AppEstoque:
    """Janela principal do sistema."""

    def __init__(self, root, estoque: Estoque, repositorio: RepositorioSQLite):
        self.root = root
        self.estoque = estoque
        self.repo = repositorio
        self.relatorio = Relatorio(estoque)

        root.title("Controle de Estoque")
        root.geometry("1050x640")
        root.minsize(900, 520)

        self._criar_menu()
        self._criar_barra_status()  # antes das abas, para ficar fixa embaixo
        self.abas = ttk.Notebook(root)
        self.abas.pack(fill="both", expand=True, padx=8, pady=(8, 0))
        self._montar_aba_produtos()
        self._montar_aba_fornecedores()
        self._montar_aba_movimentacoes()
        self._montar_aba_relatorios()
        self._atualizar_tudo()

    # ------------------------------------------------------------ estrutura
    def _criar_menu(self):
        menu = tk.Menu(self.root)
        arquivo = tk.Menu(menu, tearoff=0)
        arquivo.add_command(label="Exportar backup (JSON)...", command=self._exportar_json)
        arquivo.add_separator()
        arquivo.add_command(label="Sair", command=self.root.destroy)
        menu.add_cascade(label="Arquivo", menu=arquivo)
        self.root.config(menu=menu)

    def _criar_barra_status(self):
        self.var_status = tk.StringVar()
        ttk.Label(self.root, textvariable=self.var_status, relief="sunken",
                  anchor="w", padding=(8, 3)).pack(side="bottom", fill="x")

    def _criar_tabela(self, pai, colunas):
        """colunas: lista de (id, título, largura, alinhamento)."""
        quadro = ttk.Frame(pai)
        tabela = ttk.Treeview(quadro, columns=[c[0] for c in colunas],
                              show="headings", selectmode="browse")
        for id_coluna, titulo, largura, ancora in colunas:
            tabela.heading(id_coluna, text=titulo)
            tabela.column(id_coluna, width=largura, anchor=ancora)
        barra = ttk.Scrollbar(quadro, orient="vertical", command=tabela.yview)
        tabela.configure(yscrollcommand=barra.set)
        tabela.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")
        return quadro, tabela

    def _limpar_tabela(self, tabela):
        for item in tabela.get_children():
            tabela.delete(item)

    # ------------------------------------------------------- aba: produtos
    def _montar_aba_produtos(self):
        aba = ttk.Frame(self.abas)
        self.abas.add(aba, text="Produtos")

        barra = ttk.Frame(aba)
        barra.pack(fill="x", padx=8, pady=8)
        ttk.Label(barra, text="Buscar:").pack(side="left")
        self.var_busca = tk.StringVar()
        self.var_busca.trace_add("write", lambda *_: self._atualizar_produtos())
        ttk.Entry(barra, textvariable=self.var_busca, width=25).pack(side="left", padx=(4, 16))
        for texto, comando in [("Novo produto", self._novo_produto),
                               ("Registrar entrada", self._entrada),
                               ("Registrar saída", self._saida),
                               ("Remover", self._remover_produto)]:
            ttk.Button(barra, text=texto, command=comando).pack(side="left", padx=2)

        colunas = [("codigo", "Código", 80, "w"), ("nome", "Nome", 220, "w"),
                   ("tipo", "Tipo", 110, "w"), ("categoria", "Categoria", 110, "w"),
                   ("preco", "Preço (R$)", 90, "e"), ("quantidade", "Qtd", 60, "e"),
                   ("detalhe", "Validade / Garantia", 190, "w")]
        quadro, self.tab_produtos = self._criar_tabela(aba, colunas)
        quadro.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        self.tab_produtos.tag_configure("falta", background=COR_FALTA)
        self.tab_produtos.tag_configure("vencendo", background=COR_VENCENDO)
        self.tab_produtos.tag_configure("vencido", background=COR_VENCIDO)

        ttk.Label(aba, text="Cores:  rosa = estoque baixo   |   amarelo = vence em até 7 dias   "
                            "|   vermelho = vencido").pack(anchor="w", padx=8, pady=(0, 6))

    def _atualizar_produtos(self):
        self._limpar_tabela(self.tab_produtos)
        termo = self.var_busca.get().strip().lower()
        for p in self.estoque.listar_produtos():
            if termo and termo not in p.nome.lower() and termo not in p.codigo.lower():
                continue
            if isinstance(p, ProdutoPerecivel):
                tipo = "Perecível"
            elif isinstance(p, ProdutoNaoPerecivel):
                tipo = "Não perecível"
            else:
                tipo = "Geral"
            tags = []
            if p.esta_em_falta(int(ESTOQUE_MINIMO_PADRAO)):
                tags.append("falta")
            if isinstance(p, ProdutoPerecivel):
                if p.esta_vencido():
                    tags.append("vencido")
                elif p.esta_proximo_vencimento(int(DIAS_VENCIMENTO_PADRAO)):
                    tags.append("vencendo")
            self.tab_produtos.insert(
                "", "end", iid=p.codigo, tags=tuple(tags),
                values=(p.codigo, p.nome, tipo, p.categoria, f"{p.preco:.2f}",
                        p.quantidade, p.info_extra()),
            )

    def _codigo_selecionado(self, tabela, mensagem: str) -> str:
        selecao = tabela.selection()
        if not selecao:
            raise ValueError(mensagem)
        return selecao[0]  # o iid de cada linha é o código

    @_tratar_erros
    def _novo_produto(self):
        campos = [
            {"nome": "tipo", "rotulo": "Tipo", "opcoes": ["Perecível", "Não perecível"]},
            {"nome": "codigo", "rotulo": "Código"},
            {"nome": "nome", "rotulo": "Nome"},
            {"nome": "preco", "rotulo": "Preço (R$)"},
            {"nome": "quantidade", "rotulo": "Quantidade inicial", "padrao": "0"},
            {"nome": "categoria", "rotulo": "Categoria (opcional)"},
            {"nome": "validade", "rotulo": "Validade AAAA-MM-DD (só perecível)"},
            {"nome": "garantia", "rotulo": "Garantia em meses (só não perecível)", "padrao": "0"},
        ]
        self._abrir_formulario("Novo produto", campos, self._acao_novo_produto)

    def _acao_novo_produto(self, valores: dict):
        produto = produto_a_partir_de_formulario(valores)
        self.estoque.adicionar_produto(produto)
        self._persistir_e_atualizar()

    @_tratar_erros
    def _entrada(self):
        self._movimentar("Registrar entrada", self.estoque.entrada_estoque, "Reposição")

    @_tratar_erros
    def _saida(self):
        self._movimentar("Registrar saída", self.estoque.saida_estoque, "Venda")

    def _movimentar(self, titulo: str, operacao, motivo_padrao: str):
        codigo = self._codigo_selecionado(self.tab_produtos, "Selecione um produto na lista.")
        produto = self.estoque.buscar_produto(codigo)
        campos = [
            {"nome": "quantidade", "rotulo": "Quantidade", "padrao": "1"},
            {"nome": "motivo", "rotulo": "Motivo", "padrao": motivo_padrao},
        ]

        def confirmar(valores: dict):
            quantidade = texto_para_int(valores["quantidade"], "quantidade")
            operacao(codigo, quantidade, valores["motivo"] or motivo_padrao)
            self._persistir_e_atualizar()

        self._abrir_formulario(f"{titulo}: {produto.nome} (atual: {produto.quantidade})",
                               campos, confirmar)

    @_tratar_erros
    def _remover_produto(self):
        codigo = self._codigo_selecionado(self.tab_produtos, "Selecione um produto na lista.")
        produto = self.estoque.buscar_produto(codigo)
        if messagebox.askyesno(
            "Confirmar remoção",
            f"Remover '{produto.nome}' do estoque?\nO histórico de movimentações será mantido.",
            parent=self.root,
        ):
            self.estoque.remover_produto(codigo)
            self._persistir_e_atualizar()

    # --------------------------------------------------- aba: fornecedores
    def _montar_aba_fornecedores(self):
        aba = ttk.Frame(self.abas)
        self.abas.add(aba, text="Fornecedores")

        barra = ttk.Frame(aba)
        barra.pack(fill="x", padx=8, pady=8)
        for texto, comando in [("Novo fornecedor", self._novo_fornecedor),
                               ("Vincular produto", self._vincular_produto),
                               ("Remover", self._remover_fornecedor)]:
            ttk.Button(barra, text=texto, command=comando).pack(side="left", padx=2)

        colunas = [("codigo", "Código", 80, "w"), ("nome", "Nome", 220, "w"),
                   ("contato", "Contato", 220, "w"), ("produtos", "Produtos fornecidos", 380, "w")]
        quadro, self.tab_fornecedores = self._criar_tabela(aba, colunas)
        quadro.pack(fill="both", expand=True, padx=8, pady=(0, 8))

    def _atualizar_fornecedores(self):
        self._limpar_tabela(self.tab_fornecedores)
        for f in self.estoque.listar_fornecedores():
            nomes = [self.estoque.produtos[c].nome for c in f.produtos_fornecidos
                     if c in self.estoque.produtos]
            self.tab_fornecedores.insert(
                "", "end", iid=f.codigo,
                values=(f.codigo, f.nome, f.contato, ", ".join(nomes) or "-"),
            )

    @_tratar_erros
    def _novo_fornecedor(self):
        campos = [
            {"nome": "codigo", "rotulo": "Código"},
            {"nome": "nome", "rotulo": "Nome"},
            {"nome": "contato", "rotulo": "Contato (telefone / e-mail)"},
        ]
        self._abrir_formulario("Novo fornecedor", campos, self._acao_novo_fornecedor)

    def _acao_novo_fornecedor(self, valores: dict):
        if not valores["codigo"] or not valores["nome"]:
            raise ValueError("Código e nome do fornecedor são obrigatórios.")
        self.estoque.adicionar_fornecedor(
            Fornecedor(valores["codigo"], valores["nome"], valores["contato"])
        )
        self._persistir_e_atualizar()

    @_tratar_erros
    def _vincular_produto(self):
        codigo = self._codigo_selecionado(self.tab_fornecedores,
                                          "Selecione um fornecedor na lista.")
        if not self.estoque.produtos:
            raise ValueError("Cadastre ao menos um produto antes de vincular.")
        opcoes = [f"{p.codigo} - {p.nome}" for p in self.estoque.listar_produtos()]
        campos = [{"nome": "produto", "rotulo": "Produto fornecido", "opcoes": opcoes}]

        def confirmar(valores: dict):
            codigo_produto = valores["produto"].split(" - ", 1)[0]
            self.estoque.vincular_produto_fornecedor(codigo, codigo_produto)
            self._persistir_e_atualizar()

        fornecedor = self.estoque.buscar_fornecedor(codigo)
        self._abrir_formulario(f"Vincular produto a {fornecedor.nome}", campos, confirmar)

    @_tratar_erros
    def _remover_fornecedor(self):
        codigo = self._codigo_selecionado(self.tab_fornecedores,
                                          "Selecione um fornecedor na lista.")
        fornecedor = self.estoque.buscar_fornecedor(codigo)
        if messagebox.askyesno("Confirmar remoção",
                               f"Remover o fornecedor '{fornecedor.nome}'?",
                               parent=self.root):
            self.estoque.remover_fornecedor(codigo)
            self._persistir_e_atualizar()

    # ------------------------------------------------ aba: movimentações
    def _montar_aba_movimentacoes(self):
        aba = ttk.Frame(self.abas)
        self.abas.add(aba, text="Movimentações")
        colunas = [("id", "Nº", 50, "e"), ("data", "Data / hora", 150, "w"),
                   ("tipo", "Tipo", 80, "w"), ("produto", "Produto", 250, "w"),
                   ("quantidade", "Qtd", 70, "e"), ("motivo", "Motivo", 300, "w")]
        quadro, self.tab_movimentacoes = self._criar_tabela(aba, colunas)
        quadro.pack(fill="both", expand=True, padx=8, pady=8)
        self.tab_movimentacoes.tag_configure("ENTRADA", background=COR_ENTRADA)
        self.tab_movimentacoes.tag_configure("SAIDA", background=COR_SAIDA)

    def _atualizar_movimentacoes(self):
        self._limpar_tabela(self.tab_movimentacoes)
        for mov in reversed(self.estoque.movimentacoes):  # mais recentes primeiro
            produto = self.estoque.produtos.get(mov.produto_codigo)
            nome = f"{mov.produto_codigo} - {produto.nome}" if produto \
                else f"{mov.produto_codigo} (removido)"
            self.tab_movimentacoes.insert(
                "", "end", iid=str(mov.id), tags=(mov.tipo.value,),
                values=(mov.id, mov.data, mov.tipo.value, nome, mov.quantidade, mov.motivo),
            )

    # ----------------------------------------------------- aba: relatórios
    def _montar_aba_relatorios(self):
        aba = ttk.Frame(self.abas)
        self.abas.add(aba, text="Relatórios")

        parametros = ttk.Frame(aba)
        parametros.pack(fill="x", padx=8, pady=(8, 2))
        ttk.Label(parametros, text="Estoque mínimo:").pack(side="left")
        self.var_minimo = tk.StringVar(value=ESTOQUE_MINIMO_PADRAO)
        ttk.Spinbox(parametros, from_=0, to=10000, width=6,
                    textvariable=self.var_minimo).pack(side="left", padx=(4, 16))
        ttk.Label(parametros, text="Dias para vencer:").pack(side="left")
        self.var_dias = tk.StringVar(value=DIAS_VENCIMENTO_PADRAO)
        ttk.Spinbox(parametros, from_=0, to=3650, width=6,
                    textvariable=self.var_dias).pack(side="left", padx=4)

        botoes = ttk.Frame(aba)
        botoes.pack(fill="x", padx=8, pady=6)
        for texto, comando in [("Produtos em falta", self._rel_em_falta),
                               ("Próximos do vencimento", self._rel_vencimento),
                               ("Valor total em estoque", self._rel_valor_total),
                               ("Gráfico: estoque atual", self._grafico_estoque),
                               ("Gráfico: entradas x saídas", self._grafico_movimentacoes)]:
            ttk.Button(botoes, text=texto, command=comando).pack(side="left", padx=2)

        quadro = ttk.Frame(aba)
        quadro.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.texto_relatorio = tk.Text(quadro, wrap="word", height=10, state="disabled",
                                       font="TkFixedFont")
        barra = ttk.Scrollbar(quadro, orient="vertical", command=self.texto_relatorio.yview)
        self.texto_relatorio.configure(yscrollcommand=barra.set)
        self.texto_relatorio.pack(side="left", fill="both", expand=True)
        barra.pack(side="right", fill="y")

    def _mostrar_texto(self, conteudo: str):
        self.texto_relatorio.configure(state="normal")
        self.texto_relatorio.delete("1.0", "end")
        self.texto_relatorio.insert("1.0", conteudo)
        self.texto_relatorio.configure(state="disabled")

    @_tratar_erros
    def _rel_em_falta(self):
        minimo = texto_para_int(self.var_minimo.get(), "estoque mínimo")
        self._mostrar_texto(self.relatorio.texto_produtos_em_falta(minimo))

    @_tratar_erros
    def _rel_vencimento(self):
        dias = texto_para_int(self.var_dias.get(), "dias para vencer")
        self._mostrar_texto(self.relatorio.texto_proximos_vencimento(dias))

    @_tratar_erros
    def _rel_valor_total(self):
        self._mostrar_texto(self.relatorio.texto_valor_total())

    @_tratar_erros
    def _grafico_estoque(self):
        caminho = self.relatorio.gerar_grafico_estoque_atual(
            os.path.join("data", "grafico_estoque.png"))
        self._mostrar_imagem(caminho, "Quantidade atual por produto")

    @_tratar_erros
    def _grafico_movimentacoes(self):
        caminho = self.relatorio.gerar_grafico_movimentacoes(
            os.path.join("data", "grafico_movimentacoes.png"))
        self._mostrar_imagem(caminho, "Entradas x saídas por produto")

    def _mostrar_imagem(self, caminho: str, titulo: str):
        janela = tk.Toplevel(self.root)
        janela.title(titulo)
        imagem = tk.PhotoImage(file=caminho)
        rotulo = ttk.Label(janela, image=imagem)
        rotulo.image = imagem  # mantém a referência, senão o Tk apaga a imagem
        rotulo.pack(padx=10, pady=10)

    # ---------------------------------------------------------- utilidades
    def _abrir_formulario(self, titulo: str, campos: list, ao_confirmar):
        """
        Abre uma janela de formulário genérica.

        campos: lista de dicts com "nome", "rotulo" e, opcionalmente,
        "padrao" (texto inicial) ou "opcoes" (vira uma caixa de seleção).
        ao_confirmar(valores): recebe um dict {nome: texto}. Se lançar
        EstoqueError/ValueError, a mensagem aparece e a janela continua aberta.
        """
        janela = tk.Toplevel(self.root)
        janela.title(titulo)
        janela.transient(self.root)
        janela.grab_set()

        widgets = {}
        for linha, campo in enumerate(campos):
            ttk.Label(janela, text=campo["rotulo"]).grid(row=linha, column=0, sticky="w",
                                                         padx=10, pady=4)
            if campo.get("opcoes"):
                widget = ttk.Combobox(janela, values=campo["opcoes"], state="readonly", width=34)
                widget.set(campo.get("padrao", campo["opcoes"][0]))
            else:
                widget = ttk.Entry(janela, width=36)
                widget.insert(0, campo.get("padrao", ""))
            widget.grid(row=linha, column=1, padx=10, pady=4)
            widgets[campo["nome"]] = widget

        def confirmar():
            valores = {nome: w.get().strip() for nome, w in widgets.items()}
            try:
                ao_confirmar(valores)
            except (EstoqueError, ValueError) as erro:
                messagebox.showerror("Atenção", str(erro), parent=janela)
                return
            janela.destroy()

        botoes = ttk.Frame(janela)
        botoes.grid(row=len(campos), column=0, columnspan=2, pady=10)
        ttk.Button(botoes, text="Confirmar", command=confirmar).pack(side="left", padx=4)
        ttk.Button(botoes, text="Cancelar", command=janela.destroy).pack(side="left", padx=4)
        janela.bind("<Return>", lambda _evento: confirmar())

    def _persistir_e_atualizar(self):
        try:
            self.repo.salvar(self.estoque)
        except sqlite3.Error as erro:
            raise ValueError(f"Falha ao gravar no banco de dados: {erro}") from erro
        self._atualizar_tudo()

    def _atualizar_tudo(self):
        self._atualizar_produtos()
        self._atualizar_fornecedores()
        self._atualizar_movimentacoes()
        total = self.estoque.valor_total_estoque()
        em_falta = len(self.estoque.produtos_em_falta(int(ESTOQUE_MINIMO_PADRAO)))
        vencendo = len(self.estoque.produtos_proximos_vencimento(int(DIAS_VENCIMENTO_PADRAO)))
        self.var_status.set(
            f"{len(self.estoque.produtos)} produto(s)   |   "
            f"Valor total em estoque: R$ {total:.2f}   |   "
            f"{em_falta} em falta   |   {vencendo} perto de vencer"
        )

    @_tratar_erros
    def _exportar_json(self):
        caminho = filedialog.asksaveasfilename(
            parent=self.root, defaultextension=".json", initialfile="backup_estoque.json",
            filetypes=[("Arquivo JSON", "*.json")],
        )
        if caminho:
            self.estoque.salvar(caminho)
            messagebox.showinfo("Backup", f"Backup salvo em:\n{caminho}", parent=self.root)


def executar(caminho_banco: str = CAMINHO_BANCO):
    """Abre o banco, carrega o estoque e inicia a janela."""
    try:  # deixa a janela nítida em telas de alta resolução no Windows
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    repositorio = RepositorioSQLite(caminho_banco)
    estoque = repositorio.carregar()
    root = tk.Tk()
    AppEstoque(root, estoque, repositorio)
    root.mainloop()


if __name__ == "__main__":
    executar()
