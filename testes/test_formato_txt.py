"""Formato .txt do projeto: leitura, escrita, ida e volta e mensagens de erro com linha."""

import textwrap
import unittest
from pathlib import Path

from automata_interpreter.entrada.formato_txt import ErroFormato, escrever, ler, ler_arquivo
from automata_interpreter.nucleo.afd import AFD
from automata_interpreter.nucleo.transicao import TransicaoFinita as T

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"


def texto(conteudo: str) -> str:
    return textwrap.dedent(conteudo).lstrip("\n")


class TestLeitura(unittest.TestCase):
    def test_le_o_exemplo_do_afd(self):
        M = ler_arquivo(EXEMPLOS / "afd_termina_em_ab.txt")
        self.assertIsInstance(M, AFD)
        self.assertEqual(M.Q, {"q0", "q1", "q2"})
        self.assertEqual(M.sigma, {"a", "b"})
        self.assertEqual(M.q0, "q0")
        self.assertEqual(M.F, {"q2"})
        self.assertEqual(len(M.transicoes), 6)
        self.assertEqual(M.transicoes[0], T("q0", "a", "q1"))  # ordem digitada preservada

    def test_comentarios_linhas_vazias_e_chaves_flexiveis(self):
        M = ler(
            texto(
                """
                # comentário de linha inteira

                Tipo: AFD            # comentário no fim da linha
                estados: q0 q1
                alfabeto: a
                inicial: q0
                finais: q1
                transições:
                q0 a q1   # chave com acento e maiúscula também vale
                """
            )
        )
        self.assertEqual(M.transicoes, [T("q0", "a", "q1")])

    def test_finais_pode_ser_vazio(self):
        M = ler("tipo: AFD\nestados: q0\nalfabeto: a\ninicial: q0\nfinais:\ntransicoes:\n")
        self.assertEqual(M.F, frozenset())
        self.assertEqual(M.transicoes, [])


class TestIdaEVolta(unittest.TestCase):
    """ler → escrever → ler produz um autômato igual, e o texto vira um ponto fixo."""

    def verificar(self, M):
        escrito = escrever(M)
        relido = ler(escrito)
        self.assertEqual(relido, M)
        self.assertEqual(relido.transicoes, M.transicoes)  # inclusive a ordem
        self.assertEqual(escrever(relido), escrito)

    def test_exemplos(self):
        for arquivo in sorted(EXEMPLOS.glob("*.txt")):
            with self.subTest(arquivo=arquivo.name):
                self.verificar(ler_arquivo(arquivo))

    def test_automato_construido_no_codigo(self):
        self.verificar(
            AFD(Q={"q10", "q2", "q1"}, sigma={"0", "1"}, transicoes=[T("q1", "0", "q10")], q0="q2", F=set())
        )

    def test_formato_escrito(self):
        M = AFD(Q={"q0", "q1"}, sigma={"b", "a"}, transicoes=[T("q0", "b", "q1")], q0="q0", F={"q1"})
        self.assertEqual(
            escrever(M),
            "tipo: AFD\nestados: q0 q1\nalfabeto: a b\ninicial: q0\nfinais: q1\ntransicoes:\nq0 b q1\n",
        )

    def test_escrever_recusa_nomes_que_o_formato_nao_representa(self):
        for estado in ("q 1", "q#1"):
            with self.subTest(estado=estado):
                M = AFD(Q={"q0", estado}, sigma={"a"}, transicoes=[], q0="q0", F=set())
                with self.assertRaises(ErroFormato):
                    escrever(M)


class TestErros(unittest.TestCase):
    VALIDO = texto(
        """
        tipo: AFD
        estados: q0 q1
        alfabeto: a b
        inicial: q0
        finais: q1
        transicoes:
        q0 a q1
        q1 b q0
        """
    )

    def mensagens(self, conteudo: str) -> list[str]:
        with self.assertRaises(ErroFormato) as contexto:
            ler(conteudo)
        return contexto.exception.mensagens

    def test_valido_le_sem_erro(self):
        ler(self.VALIDO)

    def test_falta_chave(self):
        self.assertEqual(self.mensagens(self.VALIDO.replace("inicial: q0\n", "")), ["falta a chave 'inicial:'"])

    def test_falta_secao_de_transicoes(self):
        conteudo = self.VALIDO.split("transicoes:")[0]
        self.assertIn("falta a seção 'transicoes:'", self.mensagens(conteudo)[0])

    def test_chave_desconhecida(self):
        conteudo = self.VALIDO.replace("finais: q1", "finais: q1\ncor: azul")
        self.assertEqual(self.mensagens(conteudo), ["linha 6: chave desconhecida 'cor'"])

    def test_chave_repetida(self):
        conteudo = self.VALIDO.replace("finais: q1", "finais: q1\nestados: q2")
        self.assertEqual(self.mensagens(conteudo), ["linha 6: chave 'estados' repetida (já aparece na linha 2)"])

    def test_linha_sem_dois_pontos_no_cabecalho(self):
        conteudo = self.VALIDO.replace("inicial: q0", "inicial q0")
        self.assertEqual(self.mensagens(conteudo), ["linha 4: esperado 'chave: valor', encontrado 'inicial q0'"])

    def test_tipo_nao_suportado(self):
        conteudo = self.VALIDO.replace("tipo: AFD", "tipo: MT")
        self.assertIn("linha 1: tipo 'MT' não suportado", self.mensagens(conteudo)[0])

    def test_inicial_com_dois_estados(self):
        conteudo = self.VALIDO.replace("inicial: q0", "inicial: q0 q1")
        self.assertEqual(
            self.mensagens(conteudo), ["linha 4: 'inicial' deve ter exatamente um estado, encontrado 'q0 q1'"]
        )

    def test_transicao_malformada(self):
        conteudo = self.VALIDO.replace("q1 b q0", "q1 b")
        self.assertEqual(
            self.mensagens(conteudo),
            ["linha 8: a transição deve ter a forma 'origem símbolo destino', encontrado 'q1 b'"],
        )

    def test_transicoes_deve_ser_a_ultima_secao(self):
        conteudo = self.VALIDO + "finais: q0\n"
        self.assertIn("linha 9: 'transicoes:' deve ser a última seção", self.mensagens(conteudo)[0])

    def test_erro_semantico_indica_a_linha_da_transicao(self):
        conteudo = self.VALIDO.replace("q1 b q0", "q1 b q7")
        self.assertEqual(self.mensagens(conteudo), ["linha 8: transição 2 (δ(q1, b) = q7): destino q7 ∉ Q"])

    def test_erro_semantico_do_cabecalho(self):
        conteudo = self.VALIDO.replace("inicial: q0", "inicial: q9")
        self.assertEqual(self.mensagens(conteudo), ["estado inicial q9 ∉ Q"])

    def test_varios_erros_numa_leitura(self):
        conteudo = self.VALIDO.replace("q0 a q1", "q0 a").replace("q1 b q0", "q1")
        self.assertEqual(len(self.mensagens(conteudo)), 2)


if __name__ == "__main__":
    unittest.main()