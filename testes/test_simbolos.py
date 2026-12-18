"""Convenções de símbolos: ε como string vazia, sinônimos e ordem natural."""

import unittest

from automata_interpreter.nucleo.simbolos import (
    EPSILON,
    eh_epsilon,
    exibir,
    formatar_conjunto,
    normalizar_palavra,
    normalizar_simbolo,
    ordenar,
)


class TestSimbolos(unittest.TestCase):
    def test_epsilon_e_a_string_vazia(self):
        self.assertEqual(EPSILON, "")
        self.assertEqual(len(EPSILON), 0)
        self.assertEqual(EPSILON + "ab" + EPSILON, "ab")  # εw = wε = w

    def test_sinonimos_de_epsilon(self):
        for grafia in ("", "ε", "eps", "λ"):
            self.assertTrue(eh_epsilon(grafia), grafia)
            self.assertEqual(normalizar_simbolo(grafia), EPSILON)
        self.assertFalse(eh_epsilon("a"))
        self.assertEqual(normalizar_simbolo("a"), "a")

    def test_palavra_vazia_na_entrada(self):
        for grafia in ("", "ε", "eps", "λ", '""', "  ε  "):
            self.assertEqual(normalizar_palavra(grafia), EPSILON, grafia)
        self.assertEqual(normalizar_palavra("aabb"), "aabb")

    def test_exibicao_troca_vazio_por_epsilon(self):
        self.assertEqual(exibir(""), "ε")
        self.assertEqual(exibir("AZ"), "AZ")

    def test_ordem_natural_dos_estados(self):
        self.assertEqual(ordenar({"q10", "q2", "q1", "q0"}), ["q0", "q1", "q2", "q10"])
        self.assertEqual(formatar_conjunto({"q2", "q10", "q0"}), "{q0, q2, q10}")
        self.assertEqual(formatar_conjunto(set()), "∅")


if __name__ == "__main__":
    unittest.main()