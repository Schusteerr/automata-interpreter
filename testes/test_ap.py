"""Motor do AP: relação ⊢, BFS, limites e modos de aceitação (casos escritos à mão)."""

import time
import unittest
from pathlib import Path

from automata_interpreter.entrada.formato_txt import ler, ler_arquivo
from automata_interpreter.nucleo.ap import AP, ModoAceitacao, limite_pilha
from automata_interpreter.nucleo.automato import AutomatoInvalido
from automata_interpreter.nucleo.configuracao import ConfigPilha
from automata_interpreter.nucleo.transicao import TransicaoPilha as T
from testes.test_afd import palavras_ate

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"


def eh_anbn(w: str) -> bool:
    n = len(w) // 2
    return w == "a" * n + "b" * n


class TestAnBn(unittest.TestCase):
    def setUp(self):
        self.M = ler_arquivo(EXEMPLOS / "ap_anbn.txt")

    def test_aceita(self):
        for w in ("", "ab", "aabb", "aaabbb"):
            with self.subTest(w=w):
                self.assertTrue(self.M.aceita(w))

    def test_rejeita(self):
        for w in ("a", "aab", "abb", "ba", "abab"):
            with self.subTest(w=w):
                r = self.M.executar(w)
                self.assertFalse(r.aceita)
                self.assertFalse(r.indeterminado)  # rejeição definitiva, não "não sei"

    def test_linguagem_ate_comprimento_8(self):
        for w in palavras_ate("ab", 8):
            with self.subTest(w=w):
                self.assertEqual(self.M.aceita(w), eh_anbn(w))

    def test_rastro_de_aceitacao(self):
        r = self.M.executar("aabb")
        self.assertEqual(
            [(str(c), t.rotulo() if t else None) for c, t in r.rastro],
            [
                ("(q0, aabb, Z)", None),
                ("(q0, abb, AZ)", "a,Z/AZ"),
                ("(q0, bb, AAZ)", "a,A/AA"),
                ("(q1, b, AZ)", "b,A/ε"),
                ("(q1, ε, Z)", "b,A/ε"),
                ("(q2, ε, Z)", "ε,Z/Z"),
            ],
        )
        self.assertEqual(r.motivo, "palavra toda lida e q2 ∈ F (aceitação por estado final)")

    def test_rejeicao_traz_dados_para_depurar(self):
        r = self.M.executar("aab")
        self.assertEqual(r.veredito, "REJEITA")
        self.assertTrue(r.motivo.startswith("nenhum ramo aceitou"))
        self.assertGreater(r.exploradas, 0)
        self.assertEqual([str(c) for c in r.mais_profundas], ["(q1, ε, AZ)"])
        self.assertEqual(str(r.rastro[-1][0]), "(q1, ε, AZ)")  # caminho até a mais avançada

    def test_simbolo_fora_do_alfabeto(self):
        self.assertEqual(self.M.executar("abc").motivo, "símbolo 'c' ∉ Σ")


class TestPassos(unittest.TestCase):
    """A relação ⊢ isolada: (q, aw, Xβ) ⊢ (p, w, γβ) se (p, γ) ∈ δ(q, a, X)."""

    def test_le_e_troca_o_topo(self):
        M = ler_arquivo(EXEMPLOS / "ap_anbn.txt")
        sucessores = M.passos(ConfigPilha("q0", "ab", ("Z",)))
        self.assertEqual(
            sucessores,
            [
                (ConfigPilha("q2", "ab", ("Z",)), T("q0", "", "Z", "q2", "Z")),  # ε: não lê
                (ConfigPilha("q0", "b", ("A", "Z")), T("q0", "a", "Z", "q0", "AZ")),  # lê a
            ],
        )

    def test_desempilha_epsilon_nao_mexe_no_topo_e_dispara_com_pilha_vazia(self):
        M = AP(Q={"q0"}, sigma={"a"}, gamma={"A", "Z"}, transicoes=[T("q0", "a", "", "q0", "A")], q0="q0")
        self.assertEqual(M.passos(ConfigPilha("q0", "a", ("Z",))),
                         [(ConfigPilha("q0", "", ("A", "Z")), T("q0", "a", "", "q0", "A"))])
        self.assertEqual(M.passos(ConfigPilha("q0", "a", ())),
                         [(ConfigPilha("q0", "", ("A",)), T("q0", "a", "", "q0", "A"))])

    def test_empilhar_cadeia_deixa_o_primeiro_simbolo_no_topo(self):
        M = AP(Q={"q0"}, sigma={"a"}, gamma={"A", "B", "Z"}, transicoes=[T("q0", "a", "Z", "q0", "AB")], q0="q0")
        [(nova, _)] = M.passos(ConfigPilha("q0", "a", ("Z",)))
        self.assertEqual(nova.pilha, ("A", "B"))
        self.assertEqual(str(nova), "(q0, ε, AB)")


class TestPalindromoPar(unittest.TestCase):
    """Não determinístico: o AP precisa "chutar" onde fica o meio da palavra."""

    def setUp(self):
        self.M = ler_arquivo(EXEMPLOS / "ap_palindromo_par.txt")

    def test_aceita(self):
        for w in ("", "aa", "abba", "baab", "abbbba"):
            with self.subTest(w=w):
                self.assertTrue(self.M.aceita(w))

    def test_rejeita(self):
        for w in ("ab", "aba", "abab", "a"):
            with self.subTest(w=w):
                r = self.M.executar(w)
                self.assertFalse(r.aceita)
                self.assertFalse(r.indeterminado)

    def test_linguagem_ate_comprimento_8(self):
        for w in palavras_ate("ab", 8):
            with self.subTest(w=w):
                self.assertEqual(self.M.aceita(w), len(w) % 2 == 0 and w == w[::-1])


class TestLimites(unittest.TestCase):
    def setUp(self):
        # q0 ε ε → q0 A: empilha A sem ler nada, para sempre. Só "a" é aceita.
        self.M = AP(
            Q={"q0", "q1"},
            sigma={"a"},
            gamma={"A", "Z"},
            transicoes=[T("q0", "", "", "q0", "A"), T("q0", "a", "A", "q1", "")],
            q0="q0",
            F={"q1"},
        )

    def test_laco_epsilon_que_empilha_termina_indeterminado(self):
        inicio = time.perf_counter()
        r = self.M.executar("aa")
        self.assertLess(time.perf_counter() - inicio, 10)
        self.assertTrue(r.indeterminado)
        self.assertFalse(r.aceita)
        self.assertEqual(r.veredito, "INDETERMINADO")
        self.assertEqual(r.motivo, f"limite de busca atingido: a pilha passaria de {limite_pilha('aa')} símbolos")

    def test_aceitacao_e_encontrada_mesmo_com_o_laco(self):
        r = self.M.executar("a")
        self.assertTrue(r.aceita)
        self.assertFalse(r.indeterminado)

    def test_limite_de_configuracoes(self):
        M = ler_arquivo(EXEMPLOS / "ap_palindromo_par.txt")
        pequeno = AP(Q=M.Q, sigma=M.sigma, gamma=M.gamma, transicoes=M.transicoes, q0=M.q0, Z0=M.Z0, F=M.F,
                     limite_configuracoes=10)
        r = pequeno.executar("abababba")
        self.assertTrue(r.indeterminado)
        self.assertEqual(r.motivo, "limite de busca atingido: mais de 10 configurações")

    def test_limite_de_pilha_e_2n_mais_50(self):
        self.assertEqual(limite_pilha(""), 50)
        self.assertEqual(limite_pilha("abc"), 56)


class TestModosDeAceitacao(unittest.TestCase):
    """O mesmo AP nos três modos de aceitação."""

    def construir(self, transicoes, modo, F=frozenset({"q1"})):
        return AP(Q={"q0", "q1"}, sigma={"a", "b"}, gamma={"Z"}, transicoes=transicoes, q0="q0", F=F,
                  modo_aceitacao=modo)

    def test_estado_final_pilha_vazia_e_ambos_dao_linguagens_diferentes(self):
        # q0 a ε → q1 ε : lê a sem mexer na pilha (vai para o final com Z ainda lá)
        # q0 b Z → q0 ε : lê b e desempilha Z (pilha vazia, estado não final)
        transicoes = [T("q0", "a", "", "q1", ""), T("q0", "b", "Z", "q0", "")]
        esperado = {
            ModoAceitacao.ESTADO_FINAL: {"a", "ba"},
            ModoAceitacao.PILHA_VAZIA: {"b", "ba"},
            ModoAceitacao.AMBOS: {"ba"},
        }
        for modo, linguagem in esperado.items():
            with self.subTest(modo=modo.value):
                M = self.construir(transicoes, modo)
                aceitas = {w for w in palavras_ate("ab", 4) if M.aceita(w)}
                self.assertEqual(aceitas, linguagem)

    def test_anbn_desempilhando_z_vale_nos_tres_modos(self):
        texto = ler_arquivo(EXEMPLOS / "ap_anbn.txt")
        transicoes = [
            T(t.origem, t.simbolo, t.desempilha, t.destino, "" if t.destino == "q2" else t.empilha)
            for t in texto.transicoes
        ]  # chegar em q2 agora desempilha Z: a pilha esvazia junto com a aceitação
        for modo in ModoAceitacao:
            with self.subTest(modo=modo.value):
                M = AP(Q=texto.Q, sigma=texto.sigma, gamma=texto.gamma, transicoes=transicoes, q0="q0",
                       F={"q2"}, modo_aceitacao=modo)
                for w in palavras_ate("ab", 6):
                    self.assertEqual(M.aceita(w), eh_anbn(w), w)

    def test_pilha_vazia_ignora_F(self):
        M = self.construir([T("q0", "b", "Z", "q0", "")], ModoAceitacao.PILHA_VAZIA, F=set())
        self.assertTrue(M.aceita("b"))
        self.assertEqual(M.executar("b").motivo, "palavra toda lida e pilha vazia em q0 (aceitação por pilha vazia)")


class TestValidacaoAP(unittest.TestCase):
    BASE = dict(Q={"q0"}, sigma={"a"}, gamma={"A", "Z"}, transicoes=[T("q0", "a", "Z", "q0", "AZ")], q0="q0")

    def erros(self, **alteracoes) -> list[str]:
        with self.assertRaises(AutomatoInvalido) as contexto:
            AP(**{**self.BASE, **alteracoes})
        return contexto.exception.erros

    def test_base_e_valida(self):
        AP(**self.BASE)

    def test_Z0_fora_de_gamma(self):
        self.assertEqual(self.erros(Z0="X"), ["símbolo inicial da pilha Z0 = X ∉ Γ"])

    def test_epsilon_em_gamma(self):
        self.assertIn("ε não pode pertencer a Γ", self.erros(gamma={"A", "Z", ""}))

    def test_simbolo_de_gamma_com_dois_caracteres(self):
        self.assertIn("o símbolo 'AB' de Γ deve ter exatamente 1 caractere", self.erros(gamma={"AB", "Z"}))

    def test_desempilha_fora_de_gamma(self):
        self.assertEqual(
            self.erros(transicoes=[T("q0", "a", "X", "q0", "")]),
            ["transição 1 (δ(q0, a, X) ∋ (q0, ε)): desempilha 'X' ∉ Γ ∪ {ε}"],
        )

    def test_empilha_fora_de_gamma(self):
        self.assertEqual(
            self.erros(transicoes=[T("q0", "a", "Z", "q0", "XYZ")]),
            ["transição 1 (δ(q0, a, Z) ∋ (q0, XYZ)): empilha 'XYZ', mas X, Y ∉ Γ"],
        )

    def test_regras_comuns_continuam_valendo(self):
        self.assertEqual(
            self.erros(transicoes=[T("q0", "b", "Z", "q9", "")]),
            ["transição 1 (δ(q0, b, Z) ∋ (q9, ε)): destino q9 ∉ Q",
             "transição 1 (δ(q0, b, Z) ∋ (q9, ε)): símbolo 'b' ∉ Σ ∪ {ε}"],
        )


class TestFormatoAP(unittest.TestCase):
    def test_padroes_de_Z0_e_aceitacao(self):
        M = ler("tipo: AP\nestados: q0\nalfabeto: a\nalfabeto_pilha: Z\ninicial: q0\nfinais:\ntransicoes:\n")
        self.assertEqual(M.Z0, "Z")
        self.assertEqual(M.modo_aceitacao, ModoAceitacao.ESTADO_FINAL)

    def test_transicao_com_sinonimos_de_epsilon(self):
        M = ler(
            "tipo: AP\nestados: q0 q1\nalfabeto: a\nalfabeto_pilha: Z\ninicial: q0\nfinais: q1\n"
            "aceitacao: ambos\ntransicoes:\nq0 eps λ -> q1 ε\n"
        )
        self.assertEqual(M.transicoes, [T("q0", "", "", "q1", "")])
        self.assertEqual(M.modo_aceitacao, ModoAceitacao.AMBOS)


if __name__ == "__main__":
    unittest.main()