"""Importação de .jff do JFLAP.

Os arquivos de testes/dados/ foram escritos à mão no formato do JFLAP 7.1
(inclusive com os &#13; que ele grava no Windows) e descrevem os mesmos
autômatos de exemplos/, para conferir que a importação produz um autômato igual.
"""

import unittest
from pathlib import Path

from automata_interpreter.entrada.formato_txt import ErroFormato, ler_arquivo
from automata_interpreter.entrada.jff import ler_arquivo_jff, ler_jff
from automata_interpreter.nucleo.afd import AFD
from automata_interpreter.nucleo.afn import AFN
from automata_interpreter.nucleo.ap import AP, ModoAceitacao

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "testes" / "dados"
EXEMPLOS = RAIZ / "exemplos"


def fa(estados: str, transicoes: str, tipo: str = "fa") -> str:
    """Monta um .jff mínimo."""
    return f"<structure><type>{tipo}</type><automaton>{estados}{transicoes}</automaton></structure>"


ESTADOS_Q0_Q1 = (
    '<state id="0" name="q0"><x>0</x><y>0</y><initial/></state>'
    '<state id="1" name="q1"><x>1</x><y>1</y><final/></state>'
)


class TestArquivosDoJFLAP(unittest.TestCase):
    def test_afd_igual_ao_exemplo_txt(self):
        M = ler_arquivo_jff(DADOS / "afd_termina_em_ab.jff")
        self.assertIsInstance(M, AFD)
        self.assertEqual(M, ler_arquivo(EXEMPLOS / "afd_termina_em_ab.txt"))

    def test_pda_igual_ao_exemplo_txt(self):
        M = ler_arquivo_jff(DADOS / "pda_anbn.jff")
        self.assertIsInstance(M, AP)
        self.assertEqual(M.Z0, "Z")
        self.assertEqual(M.modo_aceitacao, ModoAceitacao.ESTADO_FINAL)
        self.assertEqual(M.gamma, {"A", "Z"})  # inferido dos símbolos usados
        self.assertEqual(M, ler_arquivo(EXEMPLOS / "ap_anbn.txt"))
        self.assertTrue(M.aceita("aabb"))
        self.assertFalse(M.aceita("aab"))

    def test_pda_com_padroes_trocados(self):
        M = ler_arquivo_jff(DADOS / "pda_anbn.jff", Z0="#", modo_aceitacao=ModoAceitacao.PILHA_VAZIA)
        self.assertEqual(M.Z0, "#")
        self.assertEqual(M.modo_aceitacao, ModoAceitacao.PILHA_VAZIA)
        self.assertIn("#", M.gamma)


class TestConversao(unittest.TestCase):
    def test_fa_com_lambda_vira_afn(self):
        M = ler_jff(fa(ESTADOS_Q0_Q1, "<transition><from>0</from><to>1</to><read/></transition>"))
        self.assertIsInstance(M, AFN)
        self.assertTrue(M.aceita(""))

    def test_fa_nao_deterministico_vira_afn(self):
        transicoes = (
            "<transition><from>0</from><to>0</to><read>a</read></transition>"
            "<transition><from>0</from><to>1</to><read>a</read></transition>"
        )
        M = ler_jff(fa(ESTADOS_Q0_Q1, transicoes))
        self.assertIsInstance(M, AFN)
        self.assertEqual(M.sigma, {"a"})
        self.assertTrue(M.aceita("aaa"))

    def test_formato_antigo_sem_automaton(self):
        texto = (
            "<structure><type>fa</type>" + ESTADOS_Q0_Q1
            + "<transition><from>0</from><to>1</to><read>x</read></transition></structure>"
        )
        M = ler_jff(texto)
        self.assertIsInstance(M, AFD)
        self.assertTrue(M.aceita("x"))

    def test_estado_sem_nome_usa_o_id(self):
        M = ler_jff(fa('<state id="7"><initial/><final/></state>', ""))
        self.assertEqual(M.Q, {"q7"})


class TestErros(unittest.TestCase):
    def assertErro(self, texto: str, trecho: str):
        with self.assertRaises(ErroFormato) as contexto:
            ler_jff(texto)
        self.assertIn(trecho, str(contexto.exception))

    def test_tipo_nao_suportado(self):
        self.assertErro(fa(ESTADOS_Q0_Q1, "", tipo="turing"), "tipo 'turing' não suportado")

    def test_sem_estado_inicial(self):
        self.assertErro(fa('<state id="0" name="q0"/>', ""), "nenhum estado inicial")

    def test_leitura_de_varios_simbolos(self):
        transicao = "<transition><from>0</from><to>1</to><read>ab</read></transition>"
        self.assertErro(fa(ESTADOS_Q0_Q1, transicao), "lê 'ab' de uma vez")

    def test_estado_inexistente(self):
        transicao = "<transition><from>0</from><to>9</to><read>a</read></transition>"
        self.assertErro(fa(ESTADOS_Q0_Q1, transicao), "estado de id '9', que não existe")

    def test_xml_invalido(self):
        self.assertErro("<structure><type>fa</type>", "não é um XML válido")

    def test_nao_e_do_jflap(self):
        self.assertErro("<html></html>", "falta a raiz <structure>")


if __name__ == "__main__":
    unittest.main()