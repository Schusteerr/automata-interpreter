"""(Extra) Conversão AFN-ε → AFD pela construção de subconjuntos.

O AFD convertido tem de aceitar EXATAMENTE as mesmas palavras que o AFN; aqui
isso é conferido sem a biblioteca, contra o próprio AFN e contra a linguagem.
"""

import random
import unittest
from pathlib import Path

from automata_interpreter.entrada.formato_txt import escrever, ler, ler_arquivo
from automata_interpreter.nucleo.afd import AFD
from automata_interpreter.nucleo.afn import AFN
from automata_interpreter.nucleo.conversao import afn_para_afd, nome_do_conjunto
from automata_interpreter.nucleo.transicao import TransicaoFinita as T
from testes.aleatorios import afn_aleatorio
from testes.test_afd import palavras_ate

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"


class TestConversaoDoExemplo(unittest.TestCase):
    def setUp(self):
        self.afn = ler_arquivo(EXEMPLOS / "afn_eps_contem_aa_ou_bb.txt")
        self.afd = afn_para_afd(self.afn)

    def test_resultado_e_um_afd_valido(self):
        self.assertIsInstance(self.afd, AFD)
        self.assertEqual(self.afd.sigma, self.afn.sigma)

    def test_estado_inicial_e_o_fecho_de_q0(self):
        self.assertEqual(self.afd.q0, "{q0,q1,q3}")  # E({q0})

    def test_estados_sao_conjuntos_e_finais_contem_qf(self):
        for estado in self.afd.Q:
            self.assertTrue(estado.startswith("{") and estado.endswith("}"))
        self.assertTrue(self.afd.F)
        self.assertTrue(all("qf" in estado for estado in self.afd.F))

    def test_mesma_linguagem_ate_comprimento_8(self):
        for w in palavras_ate("ab", 8):
            with self.subTest(w=w):
                self.assertEqual(self.afd.aceita(w), self.afn.aceita(w))
                self.assertEqual(self.afd.aceita(w), "aa" in w or "bb" in w)

    def test_estados_do_afd_sao_os_conjuntos_da_simulacao(self):
        """O AFD convertido percorre exatamente os conjuntos do rastro do AFN."""
        for w in ("abba", "abab", "bb"):
            conjuntos = [nome_do_conjunto(c.estados) for c in self.afn.executar(w).rastro]
            estados = [c.estado for c in self.afd.executar(w).rastro]
            self.assertEqual(estados, conjuntos)

    def test_convertido_pode_ser_salvo_e_relido(self):
        self.assertEqual(ler(escrever(self.afd)), self.afd)


class TestCasosDeCanto(unittest.TestCase):
    def test_conjunto_vazio_nao_vira_estado(self):
        afn = AFN(Q={"q0", "q1"}, sigma={"a", "b"}, transicoes=[T("q0", "a", "q1")], q0="q0", F={"q1"})
        afd = afn_para_afd(afn)
        self.assertEqual(afd.Q, {"{q0}", "{q1}"})
        self.assertNotIn("{}", afd.Q)
        self.assertEqual(afd.executar("b").motivo, "sem transição δ({q0}, b) (estado morto implícito)")

    def test_ciclo_epsilon(self):
        afn = AFN(Q={"q0", "q1", "q2"}, sigma={"a"},
                  transicoes=[T("q0", "", "q1"), T("q1", "", "q0"), T("q1", "a", "q2")], q0="q0", F={"q2"})
        afd = afn_para_afd(afn)
        self.assertEqual(afd.q0, "{q0,q1}")
        for w in palavras_ate("a", 5):
            self.assertEqual(afd.aceita(w), afn.aceita(w))

    def test_nomes_que_colidiriam_viram_numeros(self):
        # {"a,b"} e {"a", "b"} teriam o mesmo nome "{a,b}"
        afn = AFN(Q={"s", "a,b", "a", "b"}, sigma={"x", "y"},
                  transicoes=[T("s", "x", "a,b"), T("s", "y", "a"), T("s", "y", "b")], q0="s", F={"a"})
        afd = afn_para_afd(afn)
        self.assertEqual(len(afd.Q), 3)
        self.assertTrue(all(q.startswith("D") for q in afd.Q))
        self.assertFalse(afd.aceita("x"))
        self.assertTrue(afd.aceita("y"))

    def test_afns_aleatorios(self):
        rng = random.Random(2026)
        for i in range(150):
            afn = afn_aleatorio(rng)
            afd = afn_para_afd(afn)
            for w in palavras_ate("ab", 6):
                self.assertEqual(afd.aceita(w), afn.aceita(w), f"AFN aleatório nº {i}, w = {w!r}")


if __name__ == "__main__":
    unittest.main()