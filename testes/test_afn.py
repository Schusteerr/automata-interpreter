"""Motor do AFN-ε: fecho-ε, mover e simulação por conjuntos (casos escritos à mão)."""

import unittest
from pathlib import Path

from automata_interpreter.entrada.formato_txt import ler, ler_arquivo
from automata_interpreter.nucleo.afn import AFN
from automata_interpreter.nucleo.automato import AutomatoInvalido
from automata_interpreter.nucleo.configuracao import ConfigConjunto
from automata_interpreter.nucleo.transicao import TransicaoFinita as T
from testes.test_afd import palavras_ate

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"


class TestAFNContemAAouBB(unittest.TestCase):
    def setUp(self):
        self.M = ler_arquivo(EXEMPLOS / "afn_eps_contem_aa_ou_bb.txt")

    def test_e_um_afn(self):
        self.assertIsInstance(self.M, AFN)
        self.assertEqual(self.M.delta[("q0", "")], {"q1", "q3"})  # δ(q0, ε) = {q1, q3}

    def test_aceita(self):
        for w in ("aa", "bb", "abba", "babb", "aab", "abaa"):
            with self.subTest(w=w):
                self.assertTrue(self.M.aceita(w))

    def test_rejeita(self):
        for w in ("", "a", "b", "ab", "ba", "abab", "babab"):
            with self.subTest(w=w):
                self.assertFalse(self.M.aceita(w))

    def test_linguagem_ate_comprimento_8(self):
        for w in palavras_ate("ab", 8):
            with self.subTest(w=w):
                self.assertEqual(self.M.aceita(w), "aa" in w or "bb" in w)

    def test_fecho_epsilon(self):
        self.assertEqual(self.M.fecho_epsilon({"q0"}), {"q0", "q1", "q3"})
        self.assertEqual(self.M.fecho_epsilon({"q2"}), {"q2"})  # sempre contém o próprio estado
        self.assertEqual(self.M.fecho_epsilon(set()), frozenset())

    def test_mover(self):
        self.assertEqual(self.M.mover({"q0", "q1", "q3"}, "a"), {"q0", "q2"})
        self.assertEqual(self.M.mover({"q2"}, "b"), frozenset())

    def test_passo(self):
        anterior = ConfigConjunto(frozenset({"q0", "q1", "q3"}), "ab")
        self.assertEqual(self.M.passo(anterior), ConfigConjunto(frozenset({"q0", "q1", "q2", "q3"}), "b"))

    def test_rastro_de_conjuntos(self):
        r = self.M.executar("aa")
        self.assertEqual(
            [str(c) for c in r.rastro],
            ["({q0, q1, q3}, aa)", "({q0, q1, q2, q3}, a)", "({q0, q1, q2, q3, qf}, ε)"],
        )
        self.assertEqual(r.motivo, "terminou em {q0, q1, q2, q3, qf}, que contém qf ∈ F")

    def test_motivo_da_rejeicao(self):
        self.assertEqual(self.M.executar("ab").motivo, "terminou em {q0, q1, q3, q4}, nenhum deles ∈ F")

    def test_simbolo_fora_do_alfabeto(self):
        self.assertEqual(self.M.executar("ac").motivo, "símbolo 'c' ∉ Σ")


class TestCicloEpsilon(unittest.TestCase):
    """q0 ε q1 e q1 ε q0: o fecho tem que terminar mesmo com o ciclo."""

    def setUp(self):
        self.M = AFN(
            Q={"q0", "q1", "q2"},
            sigma={"a"},
            transicoes=[T("q0", "", "q1"), T("q1", "", "q0"), T("q1", "a", "q2")],
            q0="q0",
            F={"q2"},
        )

    def test_fecho_termina(self):
        self.assertEqual(self.M.fecho_epsilon({"q0"}), {"q0", "q1"})
        self.assertEqual(self.M.fecho_epsilon({"q1"}), {"q0", "q1"})

    def test_resultado(self):
        self.assertTrue(self.M.aceita("a"))
        self.assertFalse(self.M.aceita(""))
        self.assertFalse(self.M.aceita("aa"))

    def test_ciclo_maior(self):
        M = AFN(
            Q={"a0", "a1", "a2", "fim"},
            sigma={"x"},
            transicoes=[T("a0", "", "a1"), T("a1", "", "a2"), T("a2", "", "a0"), T("a2", "", "fim")],
            q0="a1",
            F={"fim"},
        )
        self.assertEqual(M.fecho_epsilon({"a1"}), {"a0", "a1", "a2", "fim"})
        self.assertTrue(M.aceita(""))  # chega em fim só por transições ε


class TestRejeicaoCedo(unittest.TestCase):
    def test_conjunto_vazio_para_a_simulacao(self):
        M = AFN(Q={"q0", "q1"}, sigma={"a", "b"}, transicoes=[T("q0", "a", "q1")], q0="q0", F={"q1"})
        r = M.executar("abaa")
        self.assertFalse(r.aceita)
        self.assertEqual(r.motivo, "nenhum estado ativo após ler 'b' (2º símbolo)")
        self.assertEqual(len(r.rastro), 3)  # parou ali, sem ler o resto
        self.assertEqual(str(r.rastro[-1]), "(∅, aa)")


class TestNaoDeterminismo(unittest.TestCase):
    def test_dois_destinos_para_o_mesmo_par(self):
        # termina em "a": em q0, ao ler a, "chuta" que é o último (q1) ou não (q0)
        M = AFN(Q={"q0", "q1"}, sigma={"a", "b"},
                transicoes=[T("q0", "a", "q0"), T("q0", "b", "q0"), T("q0", "a", "q1")], q0="q0", F={"q1"})
        self.assertEqual(M.delta[("q0", "a")], {"q0", "q1"})
        for w in palavras_ate("ab", 6):
            with self.subTest(w=w):
                self.assertEqual(M.aceita(w), w.endswith("a"))


class TestValidacaoAFN(unittest.TestCase):
    def test_simbolo_fora_de_sigma_continua_proibido(self):
        with self.assertRaises(AutomatoInvalido) as contexto:
            AFN(Q={"q0"}, sigma={"a"}, transicoes=[T("q0", "b", "q0")], q0="q0", F=set())
        self.assertEqual(contexto.exception.erros, ["transição 1 (δ(q0, b) ∋ q0): símbolo 'b' ∉ Σ ∪ {ε}"])

    def test_sinonimos_de_epsilon_no_arquivo(self):
        M = ler(
            "tipo: AFN\nestados: q0 q1 q2 q3\nalfabeto: a\ninicial: q0\nfinais: q3\n"
            "transicoes:\nq0 ε q1\nq1 eps q2\nq2 λ q3\n"
        )
        self.assertEqual({t.simbolo for t in M.transicoes}, {""})
        self.assertTrue(M.aceita(""))


if __name__ == "__main__":
    unittest.main()