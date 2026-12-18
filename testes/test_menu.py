"""Menu principal, de ponta a ponta, com um usuário simulado."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

from automata_interpreter.cli.menu import Menu, main
from automata_interpreter.entrada.formato_txt import ler_arquivo
from automata_interpreter.nucleo.ap import ModoAceitacao
from automata_interpreter.verificacao.oraculo import disponivel
from testes.test_interativo import TRANSICOES_AFD_AB
from testes.usuario_simulado import UsuarioSimulado

RAIZ = Path(__file__).resolve().parent.parent
AFD_AB = str(RAIZ / "exemplos" / "afd_termina_em_ab.txt")
PDA_JFF = str(RAIZ / "testes" / "dados" / "pda_anbn.jff")


def rodar_menu(*respostas: str, automato=None, origem="") -> tuple[Menu, UsuarioSimulado, int]:
    usuario = UsuarioSimulado(*respostas)
    menu = Menu(automato=automato, origem=origem, conversa=usuario.conversa())
    codigo = menu.executar()
    return menu, usuario, codigo


class TestMenu(unittest.TestCase):
    def test_carregar_mostrar_e_testar(self):
        menu, usuario, codigo = rodar_menu("2", AFD_AB, "3", "4", "aab", "5", "ab ba ε abc", "0")
        self.assertEqual(codigo, 0)
        self.assertIn("Carregado: AFD, 3 estados, 6 transições", usuario.texto)
        self.assertIn(f"Autômato atual: {AFD_AB} (AFD, 3 estados, 6 transições)", usuario.texto)
        self.assertIn("M = (Q, Σ, δ, q0, F)", usuario.texto)  # opção 3
        self.assertIn("⊢ (q2, ε)    δ(q1, b) = q2", usuario.texto)  # opção 4, com rastro
        self.assertIn("ba   REJEITA", usuario.texto)  # opção 5
        self.assertIn("Resumo: 1 aceita(s), 3 rejeitada(s)", usuario.texto)
        self.assertIn("Até mais!", usuario.texto)

    def test_palavra_vazia_com_enter(self):
        _, usuario, _ = rodar_menu("2", AFD_AB, "4", "", "0")
        self.assertIn("ε  REJEITA        terminou em q0 ∉ F", usuario.texto)

    def test_criar_salvar_e_recarregar(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = str(Path(pasta) / "novo.txt")
            menu, usuario, _ = rodar_menu(
                "1", "AFD", "q0 q1 q2", "a b", "q0", "q2", "6", *TRANSICOES_AFD_AB, "s", caminho, "0"
            )
            self.assertEqual(menu.origem, caminho)
            self.assertEqual(ler_arquivo(caminho), ler_arquivo(AFD_AB))
        self.assertIn(f"Salvo em {caminho}", usuario.texto)

    def test_converter_afn_para_afd(self):
        afn = str(RAIZ / "exemplos" / "afn_eps_contem_aa_ou_bb.txt")
        menu, usuario, _ = rodar_menu("2", afn, "7", "s", "4", "abba", "0")
        self.assertIn("AFD equivalente pela construção de subconjuntos", usuario.texto)
        self.assertIn("→ {q0,q1,q3}", usuario.texto)  # estado inicial = E({q0})
        self.assertEqual(menu.automato.tipo, "AFD")
        self.assertEqual(menu.origem, f"AFD convertido de {afn}")
        self.assertIn("abba  ACEITA", usuario.texto)

    def test_converter_exige_afn(self):
        _, usuario, _ = rodar_menu("2", AFD_AB, "7", "0")
        self.assertIn("A conversão parte de um AFN, e o autômato atual é AFD.", usuario.texto)

    def test_opcoes_que_exigem_automato(self):
        _, usuario, _ = rodar_menu("3", "4", "0")
        self.assertEqual(usuario.texto.count("Nenhum autômato carregado"), 2)

    def test_opcao_invalida(self):
        _, usuario, _ = rodar_menu("9", "0")
        self.assertIn("Opção inválida", usuario.texto)

    def test_erro_ao_carregar_volta_ao_menu(self):
        _, usuario, codigo = rodar_menu("2", "nao_existe.txt", "0")
        self.assertEqual(codigo, 0)
        self.assertIn("arquivo não encontrado", usuario.texto)

    def test_importar_pda_do_jflap_mantendo_os_padroes(self):
        menu, usuario, _ = rodar_menu("2", PDA_JFF, "", "0")
        self.assertIn("PDA do JFLAP: Z0 = Z", usuario.texto)
        self.assertEqual(menu.automato.modo_aceitacao, ModoAceitacao.ESTADO_FINAL)

    def test_importar_pda_do_jflap_trocando_o_modo(self):
        menu, _, _ = rodar_menu("2", PDA_JFF, "n", "", "pilha_vazia", "0")
        self.assertEqual(menu.automato.modo_aceitacao, ModoAceitacao.PILHA_VAZIA)
        self.assertEqual(menu.automato.Z0, "Z")

    def test_ctrl_c_cancela_a_operacao_e_volta_ao_menu(self):
        usuario = UsuarioSimulado("1", "AFD", "0")
        respostas = iter(["1", "AFD", KeyboardInterrupt, "0"])

        def perguntar(texto):
            resposta = next(respostas)
            if resposta is KeyboardInterrupt:
                raise KeyboardInterrupt
            return resposta

        menu = Menu(conversa=usuario.conversa())
        menu.conversa.perguntar = perguntar
        self.assertEqual(menu.executar(), 0)
        self.assertIn("(operação cancelada)", usuario.texto)
        self.assertIsNone(menu.automato)

    def test_fim_da_entrada_sai_sem_erro(self):
        _, usuario, codigo = rodar_menu()  # nenhuma resposta: EOF logo no começo
        self.assertEqual(codigo, 0)
        self.assertIn("Até mais!", usuario.texto)

    def test_oraculo_ausente_avisa_e_volta(self):
        with mock.patch("automata_interpreter.cli.menu.disponivel", return_value=False):
            _, usuario, _ = rodar_menu("2", AFD_AB, "8", "0")
        self.assertIn("A automata-lib não está instalada", usuario.texto)

    @unittest.skipUnless(disponivel(), "automata-lib não instalada")
    def test_oraculo_pelo_menu(self):
        _, usuario, _ = rodar_menu("2", AFD_AB, "8", "", "0")
        self.assertIn("Palavras: 127 testadas", usuario.texto)  # N padrão = 6 → 2⁷ − 1 palavras
        self.assertIn("OK, nenhuma divergência", usuario.texto)


class TestMainAbreOMenu(unittest.TestCase):
    def test_arquivo_sem_palavras_abre_o_menu_ja_carregado(self):
        saida = io.StringIO()
        with mock.patch("builtins.input", side_effect=["3", "0"]), redirect_stdout(saida):
            codigo = main([AFD_AB])
        self.assertEqual(codigo, 0)
        self.assertIn(f"Autômato atual: {AFD_AB} (AFD", saida.getvalue())
        self.assertIn("M = (Q, Σ, δ, q0, F)", saida.getvalue())

    def test_sem_argumentos_abre_o_menu_vazio(self):
        saida = io.StringIO()
        with mock.patch("builtins.input", side_effect=["0"]), redirect_stdout(saida):
            self.assertEqual(main([]), 0)
        self.assertIn("Autômato atual: nenhum", saida.getvalue())


if __name__ == "__main__":
    unittest.main()