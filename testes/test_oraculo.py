"""Oráculo: o nosso motor contra a automata-lib.

Pulado (skip) se a automata-lib não estiver instalada: ela é dependência de
desenvolvimento (``pip install -r requirements-dev.txt``), não de execução.
"""

import itertools
import random
import unittest
from pathlib import Path

from automata_interpreter.entrada.formato_txt import ler_arquivo
from automata_interpreter.nucleo.afd import AFD
from automata_interpreter.nucleo.afn import AFN
from automata_interpreter.nucleo.ap import AP, ModoAceitacao
from automata_interpreter.nucleo.automato import AutomatoInvalido
from automata_interpreter.nucleo.resultado import Resultado
from automata_interpreter.nucleo.transicao import TransicaoFinita as T
from automata_interpreter.nucleo.transicao import TransicaoPilha as P
from automata_interpreter.verificacao.comparar import (
    NAO_COMPARADA_BIBLIOTECA,
    NAO_COMPARADA_NOSSO,
    comparar,
    formatar_relatorio,
    palavras_ate,
)
from automata_interpreter.verificacao.oraculo import dfa_da_biblioteca, disponivel, nfa_da_biblioteca
from testes.aleatorios import afd_aleatorio, afn_aleatorio, ap_aleatorio

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"
N = 8


class TestPalavras(unittest.TestCase):
    """Não depende da biblioteca: só o gerador de palavras."""

    def test_palavras_ate_n(self):
        self.assertEqual(list(palavras_ate({"b", "a"}, 2)), ["", "a", "b", "aa", "ab", "ba", "bb"])
        self.assertEqual(sum(1 for _ in palavras_ate({"a", "b"}, N)), 2 ** (N + 1) - 1)


@unittest.skipUnless(disponivel(), "automata-lib não instalada (pip install -r requirements-dev.txt)")
class TestOraculo(unittest.TestCase):
    def test_exemplos_sem_divergencias(self):
        arquivos = sorted(EXEMPLOS.glob("*.txt"))
        self.assertTrue(arquivos)
        for arquivo in arquivos:
            with self.subTest(arquivo=arquivo.name):
                relatorio = comparar(ler_arquivo(arquivo), n=N)
                self.assertTrue(relatorio.definicao_ok, relatorio.erro_definicao)
                self.assertEqual(relatorio.divergencias, [], formatar_relatorio(relatorio))
                # nenhum exemplo tem laço ε: TODAS as palavras são de fato comparadas
                self.assertEqual(relatorio.nao_comparadas, [])
                self.assertEqual(relatorio.comparadas, 2 ** (N + 1) - 1)

    def test_afd_parcial(self):
        M = AFD(Q={"q0", "q1", "q2"}, sigma={"a", "b"},
                transicoes=[T("q0", "a", "q1"), T("q1", "b", "q2"), T("q2", "a", "q2")], q0="q0", F={"q2"})
        relatorio = comparar(M, n=N)
        self.assertTrue(relatorio.ok, formatar_relatorio(relatorio))
        self.assertEqual(relatorio.comparadas, 2 ** (N + 1) - 1)

    def test_oraculo_pega_um_motor_sabotado(self):
        """Prova de que a comparação não é vazia: se o nosso motor errar, o oráculo acusa."""
        M = ler_arquivo(EXEMPLOS / "afd_termina_em_ab.txt")
        executar_original = M.executar

        def executar_com_defeito(w):
            r = executar_original(w)
            return Resultado(not r.aceita, r.rastro, "defeito proposital") if w == "bab" else r

        M.executar = executar_com_defeito
        relatorio = comparar(M, n=4)
        self.assertEqual([d.palavra for d in relatorio.divergencias], ["bab"])
        self.assertIn("HÁ DIVERGÊNCIAS", formatar_relatorio(relatorio))

    def test_afn_com_ciclo_epsilon(self):
        M = AFN(
            Q={"q0", "q1", "q2"},
            sigma={"a", "b"},
            transicoes=[T("q0", "", "q1"), T("q1", "", "q0"), T("q1", "a", "q2"), T("q2", "b", "q0")],
            q0="q0",
            F={"q2"},
        )
        relatorio = comparar(M, n=N)
        self.assertTrue(relatorio.ok, formatar_relatorio(relatorio))

    def test_ap_nos_tres_modos_com_pilha_vazia(self):
        """Exercita a conversão com o fundo ⊥: a transição com desempilha = ε dispara
        com a pilha vazia (palavra "ba") e cada modo tem uma linguagem diferente."""
        transicoes = [P("q0", "a", "", "q1", ""), P("q0", "b", "Z", "q0", "")]
        for modo in ModoAceitacao:
            with self.subTest(modo=modo.value):
                M = AP(Q={"q0", "q1"}, sigma={"a", "b"}, gamma={"Z"}, transicoes=transicoes, q0="q0",
                       F={"q1"}, modo_aceitacao=modo)
                relatorio = comparar(M, n=N)
                self.assertTrue(relatorio.ok, formatar_relatorio(relatorio))
                self.assertEqual(relatorio.comparadas, relatorio.total)

    def test_both_da_biblioteca_e_ou_e_nao_e(self):
        """Por que o nosso AMBOS NÃO vira acceptance_mode="both": na biblioteca,
        "both" aceita com estado final OU pilha vazia. Aqui "a" termina em estado
        final com a pilha ainda com Z, e mesmo assim "both" aceita."""
        from automata.pda.npda import NPDA

        biblioteca = NPDA(states={"q0", "q1"}, input_symbols={"a"}, stack_symbols={"Z"},
                          transitions={"q0": {"a": {"Z": {("q1", "Z")}}}}, initial_state="q0",
                          initial_stack_symbol="Z", final_states={"q1"}, acceptance_mode="both")
        self.assertTrue(biblioteca.accepts_input("a"))
        nosso = AP(Q={"q0", "q1"}, sigma={"a"}, gamma={"Z"}, transicoes=[P("q0", "a", "Z", "q1", "Z")],
                   q0="q0", F={"q1"}, modo_aceitacao=ModoAceitacao.AMBOS)
        self.assertFalse(nosso.aceita("a"))
        self.assertTrue(comparar(nosso, n=N).ok)  # a nossa conversão respeita o "E"

    def test_laco_epsilon_que_empilha(self):
        M = AP(Q={"q0", "q1"}, sigma={"a"}, gamma={"A", "Z"},
               transicoes=[P("q0", "", "", "q0", "A"), P("q0", "a", "A", "q1", "")], q0="q0", F={"q1"})
        relatorio = comparar(M, n=5)
        self.assertTrue(relatorio.ok, formatar_relatorio(relatorio))
        self.assertEqual(relatorio.comparadas, 1)  # só "a" é decidida (aceita); o resto é INDETERMINADO
        self.assertEqual({por_que for _, por_que in relatorio.nao_comparadas}, {NAO_COMPARADA_NOSSO})

    def test_ciclo_epsilon_sem_crescer_a_pilha_nao_trava_a_biblioteca(self):
        """Nós rejeitamos com certeza (a busca tem visitados); a busca da biblioteca
        giraria para sempre no ciclo, então o limite de níveis a interrompe."""
        M = AP(Q={"q0", "q1"}, sigma={"a"}, gamma={"Z"},
               transicoes=[P("q0", "", "Z", "q1", "Z"), P("q1", "", "Z", "q0", "Z")], q0="q0", F=set())
        self.assertEqual(M.executar("a").veredito, "REJEITA")
        relatorio = comparar(M, n=3)
        self.assertEqual(relatorio.divergencias, [])
        self.assertEqual({por_que for _, por_que in relatorio.nao_comparadas}, {NAO_COMPARADA_BIBLIOTECA})

    def test_definicoes_invalidas_sao_recusadas_pelos_dois(self):
        """Nosso validar() e a autovalidação da biblioteca concordam nos erros clássicos.

        (Não determinismo no AFD não entra: o formato {q: {a: p}} do DFA da
        biblioteca nem consegue representar dois destinos para o mesmo (q, a).)
        """
        from automata.base.exceptions import AutomatonException

        base = dict(Q={"q0", "q1"}, sigma={"a"}, transicoes=[T("q0", "a", "q1")], q0="q0", F={"q1"})
        casos = {
            "q0 ∉ Q": dict(q0="q9"),
            "F ⊄ Q": dict(F={"q7"}),
            "símbolo ∉ Σ": dict(transicoes=[T("q0", "c", "q1")]),
            "destino ∉ Q": dict(transicoes=[T("q0", "a", "q5")]),
        }
        modelos = [(AFD, dfa_da_biblioteca), (AFN, nfa_da_biblioteca)]
        for (nome, alteracao), (nosso, da_biblioteca) in itertools.product(casos.items(), modelos):
            with self.subTest(caso=nome, modelo=nosso.tipo):
                d = {**base, **alteracao}
                with self.assertRaises(AutomatoInvalido):
                    nosso(**d)
                with self.assertRaises(AutomatonException):
                    da_biblioteca(d["Q"], d["sigma"], d["transicoes"], d["q0"], d["F"])

        with self.subTest(caso="ε no AFD"):
            d = {**base, "transicoes": [T("q0", "", "q1")]}
            with self.assertRaises(AutomatoInvalido):
                AFD(**d)
            with self.assertRaises(AutomatonException):
                dfa_da_biblioteca(d["Q"], d["sigma"], d["transicoes"], d["q0"], d["F"])


@unittest.skipUnless(disponivel(), "automata-lib não instalada (pip install -r requirements-dev.txt)")
class TestAleatoriosContraOOraculo(unittest.TestCase):
    """Centenas de autômatos que ninguém escreveu à mão, todos contra a biblioteca.

    Além de exigir zero divergências, cada lote exige um volume mínimo de palavras
    comparadas e ACEITAS: um teste em que tudo é rejeitado (ou nada é comparado)
    passaria sem provar nada.
    """

    def conferir(self, gerador, quantidade: int, minimo_comparadas: int, minimo_aceitas: int, n: int = 5):
        rng = random.Random(2026)
        comparadas = aceitas = 0
        for i in range(quantidade):
            M = gerador(rng)
            relatorio = comparar(M, n=n)
            with self.subTest(i=i):
                self.assertTrue(relatorio.ok, f"{M.tipo} aleatório nº {i}:\n{formatar_relatorio(relatorio)}")
            comparadas += relatorio.comparadas
            aceitas += sum(M.aceita(w) for w in palavras_ate(M.sigma, n))
        self.assertGreaterEqual(comparadas, minimo_comparadas)
        self.assertGreaterEqual(aceitas, minimo_aceitas)

    def test_afds_aleatorios(self):
        self.conferir(afd_aleatorio, quantidade=60, minimo_comparadas=3000, minimo_aceitas=400)

    def test_afns_aleatorios_e_a_conversao(self):
        self.conferir(afn_aleatorio, quantidade=60, minimo_comparadas=3000, minimo_aceitas=300)

    def test_aps_aleatorios_nos_tres_modos(self):
        self.conferir(ap_aleatorio, quantidade=120, minimo_comparadas=4000, minimo_aceitas=500)


if __name__ == "__main__":
    unittest.main()