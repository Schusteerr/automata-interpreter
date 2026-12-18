"""Modo interativo (requisito do enunciado): perguntas, validação a cada resposta e salvar."""

import tempfile
import unittest
from pathlib import Path

from automata_interpreter.entrada.formato_txt import ler_arquivo
from automata_interpreter.entrada.interativo import criar_automato, oferecer_salvar
from automata_interpreter.nucleo.afd import AFD
from automata_interpreter.nucleo.afn import AFN
from automata_interpreter.nucleo.ap import AP, ModoAceitacao
from testes.usuario_simulado import UsuarioSimulado

EXEMPLOS = Path(__file__).resolve().parent.parent / "exemplos"

TRANSICOES_AFD_AB = ["q0 a q1", "q0 b q0", "q1 a q1", "q1 b q2", "q2 a q1", "q2 b q0"]
TRANSICOES_AP_ANBN = [
    "q0 a Z -> q0 AZ",
    "q0 a A -> q0 AA",
    "q0 ε Z -> q2 Z",
    "q0 b A -> q1 ε",
    "q1 b A -> q1 ε",
    "q1 ε Z -> q2 Z",
]


class TestFluxoDoEnunciado(unittest.TestCase):
    def test_afd_de_ponta_a_ponta(self):
        usuario = UsuarioSimulado("AFD", "q0 q1 q2", "a b", "q0", "q2", "6", *TRANSICOES_AFD_AB)
        M = criar_automato(usuario.conversa())
        self.assertIsInstance(M, AFD)
        self.assertEqual(M, ler_arquivo(EXEMPLOS / "afd_termina_em_ab.txt"))
        self.assertEqual(M.transicoes[0].origem, "q0")
        # cada transição aparece em notação δ logo depois de digitada
        self.assertIn("Transição 1 de 6: q0 a q1\n  → δ(q0, a) = q1", usuario.texto)
        # no fim: definição formal e tabela δ
        self.assertIn("M = (Q, Σ, δ, q0, F)", usuario.texto)
        self.assertIn("→ q0 │ q1 │ q0", usuario.texto)
        self.assertTrue(M.aceita("aab"))

    def test_afn_com_epsilon(self):
        usuario = UsuarioSimulado("afn", "q0 q1", "a", "q0", "q1", "2", "q0 eps q1", "q1 a q1")
        M = criar_automato(usuario.conversa())
        self.assertIsInstance(M, AFN)
        self.assertIn("→ δ(q0, ε) ∋ q1", usuario.texto)
        self.assertTrue(M.aceita(""))

    def test_ap_de_ponta_a_ponta(self):
        # Γ sem Z: o programa oferece incluir o Z0 padrão em Γ (Enter = sim)
        usuario = UsuarioSimulado("AP", "q0 q1 q2", "a b", "A", "", "", "", "q0", "q2", "6", *TRANSICOES_AP_ANBN)
        M = criar_automato(usuario.conversa())
        self.assertIsInstance(M, AP)
        self.assertEqual(M.gamma, {"A", "Z"})
        self.assertEqual(M.modo_aceitacao, ModoAceitacao.ESTADO_FINAL)
        self.assertEqual(M, ler_arquivo(EXEMPLOS / "ap_anbn.txt"))
        self.assertIn("→ δ(q0, a, Z) ∋ (q0, AZ)", usuario.texto)

    def test_ap_com_modo_pilha_vazia(self):
        usuario = UsuarioSimulado("AP", "q0", "a", "Z", "Z", "pilha_vazia", "q0", "", "1", "q0 a Z -> q0 ε")
        M = criar_automato(usuario.conversa())
        self.assertEqual(M.modo_aceitacao, ModoAceitacao.PILHA_VAZIA)
        self.assertIn("(ignorado no modo pilha_vazia)", usuario.texto)
        self.assertTrue(M.aceita("a"))

    def test_zero_transicoes(self):
        M = criar_automato(UsuarioSimulado("AFD", "q0", "a", "q0", "q0", "0").conversa())
        self.assertEqual(M.transicoes, [])
        self.assertTrue(M.aceita(""))
        self.assertFalse(M.aceita("a"))


class TestRespostasInvalidasRepetemAPergunta(unittest.TestCase):
    def test_cada_pergunta_valida_a_resposta(self):
        usuario = UsuarioSimulado(
            "MT", "AFD",  # tipo inexistente
            "", "q0 q1 q2",  # nenhum estado
            "a bc", "a ε", "a b",  # símbolo com 2 caracteres; ε em Σ
            "q9", "q0 q1", "q0",  # inicial fora de Q; dois iniciais
            "q2 q7", "q2",  # final fora de Q
            "dois", "-1", "6",  # quantidade inválida
            "q0 a", "q0 c q1", "q0 a q1",  # forma errada; símbolo ∉ Σ
            "q0 a q2", "q0 ε q2", "q0 b q0",  # não determinismo; ε no AFD
            *TRANSICOES_AFD_AB[2:],
        )
        M = criar_automato(usuario.conversa())
        self.assertEqual(M, ler_arquivo(EXEMPLOS / "afd_termina_em_ab.txt"))
        erros = [linha for linha in usuario.linhas if linha.startswith("  erro:")]
        self.assertEqual(len(erros), 13)  # uma mensagem por resposta inválida acima
        self.assertIn("o tipo deve ser AFD, AFN ou AP", usuario.texto)
        self.assertIn("o símbolo 'bc' de Σ deve ter exatamente 1 caractere", usuario.texto)
        self.assertIn("ε não pode pertencer a Σ", usuario.texto)
        self.assertIn("q9 ∉ Q = {q0, q1, q2}", usuario.texto)
        self.assertIn("símbolo 'c' ∉ Σ ∪ {ε}", usuario.texto)
        self.assertIn("AFD não determinístico, δ(q0, a) já foi definida na transição 1", usuario.texto)
        self.assertIn("AFD não pode ter transição com ε", usuario.texto)

    def test_ap_recusa_desempilhar_fora_de_gamma(self):
        usuario = UsuarioSimulado("AP", "q0", "a", "A Z", "", "", "q0", "q0", "1", "q0 a X -> q0 A", "q0 a Z -> q0 AZ")
        criar_automato(usuario.conversa())
        self.assertIn("desempilha 'X' ∉ Γ ∪ {ε}", usuario.texto)

    def test_z0_fora_de_gamma_sem_incluir_pergunta_de_novo(self):
        usuario = UsuarioSimulado("AP", "q0", "a", "A", "Z", "n", "A", "", "q0", "", "0")
        M = criar_automato(usuario.conversa())
        self.assertEqual(M.Z0, "A")
        self.assertEqual(M.gamma, {"A"})


class TestSalvar(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self.pasta.cleanup)
        self.M = ler_arquivo(EXEMPLOS / "ap_anbn.txt")

    def test_salva_e_relê_igual(self):
        caminho = Path(self.pasta.name) / "meu_ap"
        usuario = UsuarioSimulado("s", str(caminho))
        salvo = oferecer_salvar(self.M, usuario.conversa())
        self.assertEqual(salvo, caminho.with_suffix(".txt"))  # .txt acrescentado
        self.assertEqual(ler_arquivo(salvo), self.M)

    def test_nao_salvar(self):
        self.assertIsNone(oferecer_salvar(self.M, UsuarioSimulado("").conversa()))  # Enter = não

    def test_pergunta_antes_de_sobrescrever(self):
        existente = Path(self.pasta.name) / "existe.txt"
        existente.write_text("conteúdo antigo", encoding="utf-8")
        outro = Path(self.pasta.name) / "outro.txt"
        usuario = UsuarioSimulado("s", str(existente), "n", str(outro))
        self.assertEqual(oferecer_salvar(self.M, usuario.conversa()), outro)
        self.assertEqual(existente.read_text(encoding="utf-8"), "conteúdo antigo")


if __name__ == "__main__":
    unittest.main()