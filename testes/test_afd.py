"""Motor do AFD: casos escritos à mão com a resposta esperada (não dependem do oráculo)."""

import itertools
import unittest
from pathlib import Path

from automata_interpreter.entrada.formato_txt import ler_arquivo
from automata_interpreter.nucleo.afd import AFD
from automata_interpreter.nucleo.automato import AutomatoInvalido
from automata_interpreter.nucleo.configuracao import ConfigFinita
from automata_interpreter.nucleo.transicao import TransicaoFinita as T

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"


def palavras_ate(sigma: str, n: int):
    """Todas as palavras sobre ``sigma`` com comprimento de 0 a n."""
    for k in range(n + 1):
        for tupla in itertools.product(sigma, repeat=k):
            yield "".join(tupla)


class TestAFDTerminaEmAB(unittest.TestCase):
    def setUp(self):
        self.M = ler_arquivo(EXEMPLOS / "afd_termina_em_ab.txt")

    def test_aceita(self):
        for w in ("ab", "aab", "bab"):
            with self.subTest(w=w):
                self.assertTrue(self.M.aceita(w))

    def test_rejeita(self):
        for w in ("", "a", "ba", "abb"):
            with self.subTest(w=w):
                self.assertFalse(self.M.aceita(w))

    def test_simbolo_fora_do_alfabeto(self):
        r = self.M.executar("abc")
        self.assertFalse(r.aceita)
        self.assertEqual(r.motivo, "símbolo 'c' ∉ Σ")
        self.assertEqual(r.rastro, [])

    def test_rastro_e_motivo(self):
        r = self.M.executar("aab")
        self.assertEqual([str(c) for c in r.rastro], ["(q0, aab)", "(q1, ab)", "(q1, b)", "(q2, ε)"])
        self.assertEqual(r.motivo, "terminou em q2 ∈ F")
        self.assertEqual(r.veredito, "ACEITA")

    def test_rejeicao_explica_estado_final(self):
        r = self.M.executar("abb")
        self.assertEqual(r.motivo, "terminou em q0 ∉ F")
        self.assertEqual(r.veredito, "REJEITA")

    def test_passo(self):
        self.assertEqual(self.M.passo(ConfigFinita("q1", "ba")), ConfigFinita("q2", "a"))

    def test_linguagem_ate_comprimento_7(self):
        """L(M) = palavras que terminam em ab (conferido contra a definição da linguagem)."""
        for w in palavras_ate("ab", 7):
            with self.subTest(w=w):
                self.assertEqual(self.M.aceita(w), w.endswith("ab"))

    def test_delta_estendida_concorda_com_executar(self):
        for w in palavras_ate("ab", 5):
            with self.subTest(w=w):
                final = self.M.delta_estendida(self.M.q0, w)
                self.assertEqual(final, self.M.executar(w).rastro[-1].estado)
                self.assertEqual(final in self.M.F, self.M.aceita(w))


class TestAFDNumeroParDeA(unittest.TestCase):
    def setUp(self):
        self.M = ler_arquivo(EXEMPLOS / "afd_numero_par_de_a.txt")

    def test_aceita(self):
        for w in ("", "aa", "baba"):
            with self.subTest(w=w):
                self.assertTrue(self.M.aceita(w))

    def test_rejeita(self):
        for w in ("a", "aaa"):
            with self.subTest(w=w):
                self.assertFalse(self.M.aceita(w))

    def test_estados_com_nomes_longos(self):
        self.assertEqual(self.M.Q, {"par", "impar"})
        self.assertEqual(str(self.M.executar("ab").rastro[-1]), "(impar, ε)")

    def test_linguagem_ate_comprimento_7(self):
        for w in palavras_ate("ab", 7):
            with self.subTest(w=w):
                self.assertEqual(self.M.aceita(w), w.count("a") % 2 == 0)


class TestAFDParcial(unittest.TestCase):
    """δ parcial: o que não foi definido vai para um estado morto implícito."""

    def setUp(self):
        self.M = AFD(Q={"q0", "q1"}, sigma={"a", "b"}, transicoes=[T("q0", "a", "q1")], q0="q0", F={"q1"})

    def test_aceita_o_caminho_definido(self):
        self.assertTrue(self.M.aceita("a"))

    def test_transicao_indefinida_rejeita(self):
        r = self.M.executar("ab")
        self.assertFalse(r.aceita)
        self.assertEqual(r.motivo, "sem transição δ(q1, b) (estado morto implícito)")
        self.assertEqual([str(c) for c in r.rastro], ["(q0, ab)", "(q1, b)"])

    def test_passo_e_delta_estendida_indefinidos(self):
        self.assertIsNone(self.M.passo(ConfigFinita("q0", "b")))
        self.assertIsNone(self.M.delta_estendida("q0", "ab"))


class TestValidacaoAFD(unittest.TestCase):
    BASE = dict(Q={"q0", "q1"}, sigma={"a", "b"}, transicoes=[T("q0", "a", "q1")], q0="q0", F={"q1"})

    def erros(self, **alteracoes) -> list[str]:
        with self.assertRaises(AutomatoInvalido) as contexto:
            AFD(**{**self.BASE, **alteracoes})
        return contexto.exception.erros

    def test_base_e_valida(self):
        AFD(**self.BASE)

    def test_estado_inicial_fora_de_Q(self):
        self.assertEqual(self.erros(q0="q9"), ["estado inicial q9 ∉ Q"])

    def test_F_nao_contido_em_Q(self):
        self.assertEqual(self.erros(F={"q1", "q7"}), ["F ⊄ Q: {q7} não está(ão) em Q"])

    def test_Q_vazio(self):
        self.assertIn("Q não pode ser vazio", self.erros(Q=set(), transicoes=[], F=set()))

    def test_nao_determinismo_cita_as_duas_transicoes(self):
        erros = self.erros(transicoes=[T("q0", "a", "q1"), T("q0", "a", "q0")])
        self.assertEqual(
            erros,
            [
                "transição 2 (δ(q0, a) = q0): AFD não determinístico, "
                "δ(q0, a) já foi definida na transição 1 (δ(q0, a) = q1)"
            ],
        )

    def test_transicao_repetida_igual_nao_e_conflito(self):
        AFD(**{**self.BASE, "transicoes": [T("q0", "a", "q1"), T("q0", "a", "q1")]})

    def test_simbolo_da_transicao_fora_de_sigma(self):
        self.assertEqual(
            self.erros(transicoes=[T("q0", "c", "q1")]),
            ["transição 1 (δ(q0, c) = q1): símbolo 'c' ∉ Σ ∪ {ε}"],
        )

    def test_origem_e_destino_fora_de_Q(self):
        erros = self.erros(transicoes=[T("q5", "a", "q6")])
        self.assertEqual(
            erros,
            ["transição 1 (δ(q5, a) = q6): origem q5 ∉ Q", "transição 1 (δ(q5, a) = q6): destino q6 ∉ Q"],
        )

    def test_afd_nao_aceita_transicao_epsilon(self):
        self.assertEqual(
            self.erros(transicoes=[T("q0", "", "q1")]),
            ["transição 1 (δ(q0, ε) = q1): AFD não pode ter transição com ε"],
        )

    def test_epsilon_no_alfabeto(self):
        self.assertIn("ε não pode pertencer a Σ", self.erros(sigma={"a", ""}))
        self.assertIn("ε não pode pertencer a Σ", self.erros(sigma={"a", "λ"}))

    def test_simbolo_com_mais_de_um_caractere(self):
        self.assertIn("o símbolo 'ab' de Σ deve ter exatamente 1 caractere", self.erros(sigma={"a", "ab"}))

    def test_varios_erros_de_uma_vez(self):
        erros = self.erros(q0="x", F={"y"}, transicoes=[T("q0", "c", "q1")])
        self.assertEqual(len(erros), 3)


class TestIgualdade(unittest.TestCase):
    def test_ordem_das_transicoes_nao_importa(self):
        t1, t2 = T("q0", "a", "q1"), T("q1", "a", "q0")
        M1 = AFD(Q={"q0", "q1"}, sigma={"a"}, transicoes=[t1, t2], q0="q0", F={"q0"})
        M2 = AFD(Q={"q1", "q0"}, sigma={"a"}, transicoes=[t2, t1], q0="q0", F={"q0"})
        self.assertEqual(M1, M2)
        M3 = AFD(Q={"q0", "q1"}, sigma={"a"}, transicoes=[t1, t2], q0="q0", F={"q1"})
        self.assertNotEqual(M1, M3)


if __name__ == "__main__":
    unittest.main()