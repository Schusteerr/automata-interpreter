"""Regra inegociável: a automata-lib só pode aparecer em ``automata_interpreter/verificacao/``.

Os testes leem o código-fonte com o módulo ``ast`` (sem executá-lo) e falham se
algum ``import``/``from ... import`` fora de ``verificacao/`` usar o pacote ``automata``
(a automata-lib). O nosso próprio pacote, ``automata_interpreter``, não conta.
Também conferem que, dentro de ``verificacao/``, o import é preguiçoso (só dentro
de funções) e que o programa inteiro roda com a biblioteca "desinstalada".
"""

import ast
import os
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PACOTE = RAIZ / "automata_interpreter"
PASTAS_SEM_AUTOMATA = ("nucleo", "entrada", "cli")


def _nome_chamado(no: ast.Call) -> str:
    """Nome da função chamada: ``__import__`` ou ``import_module`` (de importlib)."""
    if isinstance(no.func, ast.Name):
        return no.func.id
    if isinstance(no.func, ast.Attribute):
        return no.func.attr
    return ""


def _importacoes(no: ast.AST) -> list[tuple[int, str]]:
    """(linha, nome) de cada import do nó: ``import x``, ``from x import y``,
    ``__import__("x")`` e ``importlib.import_module("x")``."""
    if isinstance(no, ast.Import):
        return [(no.lineno, apelido.name) for apelido in no.names]
    if isinstance(no, ast.ImportFrom):
        modulo = no.module or ""
        return [(no.lineno, f"{modulo}.{apelido.name}") for apelido in no.names]
    if (
        isinstance(no, ast.Call)
        and _nome_chamado(no) in ("__import__", "import_module")
        and no.args
        and isinstance(no.args[0], ast.Constant)
        and isinstance(no.args[0].value, str)
    ):
        return [(no.lineno, no.args[0].value)]
    return []


class _ImportsNoNivelDoModulo(ast.NodeVisitor):
    """Coleta imports executados ao importar o módulo, ou seja, fora de funções."""

    def __init__(self) -> None:
        self.encontrados: list[tuple[int, str]] = []

    def visit_FunctionDef(self, no: ast.AST) -> None:
        pass  # não desce: import dentro de função só roda quando a função é chamada

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_Lambda = visit_FunctionDef

    def generic_visit(self, no: ast.AST) -> None:
        self.encontrados.extend(_importacoes(no))
        super().generic_visit(no)


def _arquivos_de_execucao() -> list[Path]:
    """Todo .py que roda no fluxo normal: raiz do pacote + nucleo/, entrada/, cli/."""
    arquivos = list(PACOTE.glob("*.py"))
    for pasta in PASTAS_SEM_AUTOMATA:
        arquivos.extend((PACOTE / pasta).rglob("*.py"))
    return sorted(arquivos)


def eh_automata_lib(nome: str) -> bool:
    """O import é da automata-lib? Compara o pacote de topo (``automata.fa.dfa`` → ``automata``),
    e não o começo do nome, para não confundir com ``automata_interpreter``."""
    return nome.split(".")[0] == "automata"


def _ler_ast(arquivo: Path) -> ast.AST:
    return ast.parse(arquivo.read_text(encoding="utf-8"), filename=str(arquivo))


class TestIsolamento(unittest.TestCase):
    def test_pastas_do_nucleo_existem(self):
        for pasta in (*PASTAS_SEM_AUTOMATA, "verificacao"):
            self.assertTrue((PACOTE / pasta / "__init__.py").is_file(), pasta)

    def test_reconhece_so_a_automata_lib(self):
        """Garante que o filtro não é vazio nem amplo demais."""
        for nome in ("automata", "automata.fa.dfa.DFA", "automata.pda.npda"):
            self.assertTrue(eh_automata_lib(nome), nome)
        for nome in ("automata_interpreter", "automata_interpreter.nucleo.afd.AFD", "jflap.automata"):
            self.assertFalse(eh_automata_lib(nome), nome)

    def test_nucleo_entrada_e_cli_nao_importam_automata(self):
        arquivos = _arquivos_de_execucao()
        self.assertGreater(len(arquivos), 5)
        violacoes = [
            f"{arquivo.relative_to(RAIZ)}:{linha}: {nome}"
            for arquivo in arquivos
            for no in ast.walk(_ler_ast(arquivo))
            for linha, nome in _importacoes(no)
            if eh_automata_lib(nome)
        ]
        self.assertEqual(violacoes, [], "automata-lib importada fora de automata_interpreter/verificacao/")

    def test_verificacao_so_importa_automata_dentro_de_funcoes(self):
        violacoes = []
        for arquivo in sorted((PACOTE / "verificacao").rglob("*.py")):
            visitante = _ImportsNoNivelDoModulo()
            visitante.visit(_ler_ast(arquivo))
            violacoes += [
                f"{arquivo.relative_to(RAIZ)}:{linha}: {nome}"
                for linha, nome in visitante.encontrados
                if eh_automata_lib(nome)
            ]
        self.assertEqual(violacoes, [], "o import da automata-lib deve ser preguiçoso")

    def test_todos_os_modulos_importam_sem_automata_lib(self):
        """Simula a biblioteca desinstalada (sys.modules["automata"] = None faz
        qualquer ``import automata`` falhar) e importa todos os módulos do pacote."""
        codigo = (
            "import sys, pkgutil, importlib\n"
            "sys.modules['automata'] = None\n"
            "import automata_interpreter\n"
            "for info in pkgutil.walk_packages(automata_interpreter.__path__, 'automata_interpreter.'):\n"
            "    if not info.name.endswith('__main__'):\n"
            "        importlib.import_module(info.name)\n"
            "print('ok')\n"
        )
        saida = _rodar_python(["-c", codigo])
        self.assertEqual(saida.returncode, 0, saida.stderr)
        self.assertIn("ok", saida.stdout)

    def test_programa_roda_sem_automata_lib(self):
        """Com a biblioteca bloqueada, a CLI carrega um exemplo e decide as palavras."""
        codigo = (
            "import sys\n"
            "sys.modules['automata'] = None\n"
            "from automata_interpreter.cli.menu import main\n"
            "sys.exit(main(['exemplos/afd_termina_em_ab.txt', 'ab', 'ba', '--rastro']))\n"
        )
        saida = _rodar_python(["-c", codigo])
        self.assertEqual(saida.returncode, 0, saida.stderr)
        self.assertIn("ACEITA", saida.stdout)
        self.assertIn("REJEITA", saida.stdout)


def _rodar_python(argumentos: list[str]) -> subprocess.CompletedProcess:
    """Roda o mesmo interpretador dos testes, a partir da raiz do projeto."""
    ambiente = dict(os.environ, PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, *argumentos],
        cwd=RAIZ,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=ambiente,
        timeout=120,
    )


if __name__ == "__main__":
    unittest.main()