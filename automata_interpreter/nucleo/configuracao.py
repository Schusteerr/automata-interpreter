"""Configurações (descrições instantâneas).

Uma configuração é uma "fotografia" completa da máquina num instante: tudo o
que é preciso saber para continuar a computação. A relação de passo ⊢ liga uma
configuração à seguinte, e uma computação é uma sequência C0 ⊢ C1 ⊢ ... ⊢ Cn.
O ``__str__`` de cada classe imprime a notação usada em aula, com ε quando vazio.
"""

from dataclasses import dataclass

from automata_interpreter.nucleo.simbolos import exibir, formatar_conjunto


@dataclass(frozen=True)
class ConfigFinita:
    """Configuração de um AFD: (q, w) = estado atual e parte ainda não lida da palavra.

    Passo:     (q, aw) ⊢ (p, w)   se δ(q, a) = p.
    Inicial:   (q0, w).    Aceitação: (q, ε) com q ∈ F.
    """

    estado: str
    restante: str  # parte ainda não lida da palavra

    def __str__(self) -> str:
        return f"({self.estado}, {exibir(self.restante)})"


@dataclass(frozen=True)
class ConfigConjunto:
    """Configuração da simulação de um AFN: (S, w) = CONJUNTO de estados ativos e parte não lida.

    Em vez de escolher um caminho, a simulação acompanha todos os estados em que
    o AFN pode estar. É a configuração do "AFD dos subconjuntos" construído sob demanda:

    Passo:     (S, aw) ⊢ (E(mover(S, a)), w).
    Inicial:   (E({q0}), w).    Aceitação: (S, ε) com S ∩ F ≠ ∅.
    """

    estados: frozenset[str]
    restante: str

    def __str__(self) -> str:
        return f"({formatar_conjunto(self.estados)}, {exibir(self.restante)})"


@dataclass(frozen=True)
class ConfigPilha:
    """Configuração de um AP: (q, w, β) = estado, parte não lida e conteúdo da pilha.

    A pilha é uma tupla com o TOPO NO ÍNDICE 0, para ler igual ao quadro:
    a pilha ``AZ`` tem ``A`` no topo e ``Z`` no fundo.

    Passo:     (q, aw, Xβ) ⊢ (p, w, γβ)   se (p, γ) ∈ δ(q, a, X).
    Inicial:   (q0, w, Z0).
    """

    estado: str
    restante: str
    pilha: tuple[str, ...]  # topo no índice 0

    def __str__(self) -> str:
        return f"({self.estado}, {exibir(self.restante)}, {exibir(''.join(self.pilha))})"