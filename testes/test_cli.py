"""Linha de comando: modo direto (automata-interpreter ARQUIVO palavras... --rastro)."""

import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from automata_interpreter.cli.menu import main

RAIZ = Path(__file__).resolve().parent.parent
AFD_AB = str(RAIZ / "exemplos" / "afd_termina_em_ab.txt")


def rodar(*argv: str) -> tuple[int, str, str]:
    saida, erros = io.StringIO(), io.StringIO()
    with redirect_stdout(saida), redirect_stderr(erros):
        codigo = main(list(argv))
    return codigo, saida.getvalue(), erros.getvalue()


class TestModoDireto(unittest.TestCase):
    def test_um_veredito_por_palavra(self):
        codigo, saida, _ = rodar(AFD_AB, "ab", "abb", '""', "ε")
        self.assertEqual(codigo, 0)
        self.assertIn("(AFD, 3 estados, 6 transições)", saida)
        linhas = saida.splitlines()
        self.assertIn("ab   ACEITA         terminou em q2 ∈ F", linhas)
        self.assertIn("abb  REJEITA        terminou em q0 ∉ F", linhas)
        self.assertEqual(sum(linha.startswith("ε    REJEITA") for linha in linhas), 2)

    def test_rastro(self):
        _, saida, _ = rodar(AFD_AB, "ab", "--rastro")
        self.assertIn("      (q0, ab)", saida)
        self.assertIn("    ⊢ (q1, b)   δ(q0, a) = q1", saida)
        self.assertIn("    ⊢ (q2, ε)   δ(q1, b) = q2", saida)

    def test_rastro_pode_vir_antes_das_palavras(self):
        _, saida, _ = rodar(AFD_AB, "--rastro", "ab", "ba")
        self.assertIn("ba  REJEITA", saida)
        self.assertIn("⊢ (q1, ε)", saida)

    def test_simbolo_fora_do_alfabeto(self):
        _, saida, _ = rodar(AFD_AB, "abc")
        self.assertIn("abc  REJEITA        símbolo 'c' ∉ Σ", saida)

    def test_arquivo_jff_no_modo_direto(self):
        codigo, saida, _ = rodar(str(RAIZ / "testes" / "dados" / "pda_anbn.jff"), "aabb", "aab")
        self.assertEqual(codigo, 0)
        self.assertIn("(AP, 3 estados, 6 transições)", saida)
        self.assertIn("aabb  ACEITA", saida)
        self.assertIn("aab   REJEITA", saida)

    def test_arquivo_inexistente(self):
        codigo, _, erros = rodar("nao_existe.txt", "a")
        self.assertEqual(codigo, 1)
        self.assertIn("arquivo não encontrado", erros)

    def test_arquivo_invalido_mostra_a_linha(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "invalido.txt"
            caminho.write_text(
                "tipo: AFD\nestados: q0\nalfabeto: a\ninicial: q0\nfinais:\ntransicoes:\nq0 a\n", encoding="utf-8"
            )
            codigo, _, erros = rodar(str(caminho), "a")
        self.assertEqual(codigo, 1)
        self.assertIn("linha 7:", erros)


class TestExecucaoReal(unittest.TestCase):
    """Roda ``python -m automata_interpreter`` de verdade, com a saída redirecionada (pipe).

    Sem PYTHONIOENCODING: confere que o próprio programa passa a saída para
    UTF-8, senão o Windows tentaria imprimir ε e ⊢ em cp1252 e quebraria.
    """

    def test_python_m_automata_interpreter(self):
        processo = subprocess.run(
            [sys.executable, "-m", "automata_interpreter", "exemplos/afd_termina_em_ab.txt", "aab", "--rastro"],
            cwd=RAIZ,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(processo.returncode, 0, processo.stderr.decode("utf-8", "replace"))
        saida = processo.stdout.decode("utf-8")
        self.assertIn("aab  ACEITA", saida)
        self.assertIn("⊢ (q2, ε)", saida)


if __name__ == "__main__":
    unittest.main()