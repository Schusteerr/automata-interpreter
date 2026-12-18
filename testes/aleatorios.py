"""Geradores de autômatos aleatórios (com semente fixa nos testes, então reprodutíveis).

Servem para testes em massa: o oráculo (ou a própria definição) confere centenas
de autômatos que ninguém escreveu à mão, o que pega casos de canto.
"""

import random

from automata_interpreter.nucleo.afd import AFD
from automata_interpreter.nucleo.afn import AFN
from automata_interpreter.nucleo.ap import AP, ModoAceitacao
from automata_interpreter.nucleo.transicao import TransicaoFinita, TransicaoPilha

SIGMA = "ab"
GAMMA = "AZ"


def _estados(n: int) -> list[str]:
    return [f"q{i}" for i in range(n)]


def afd_aleatorio(rng: random.Random, n_estados: int = 4) -> AFD:
    """δ parcial: cada par (q, a) tem 80% de chance de ter destino."""
    Q = _estados(n_estados)
    transicoes = [TransicaoFinita(q, a, rng.choice(Q)) for q in Q for a in SIGMA if rng.random() < 0.8]
    F = [q for q in Q if rng.random() < 0.4]
    return AFD(Q=Q, sigma=set(SIGMA), transicoes=transicoes, q0="q0", F=F)


def afn_aleatorio(rng: random.Random, n_estados: int = 4) -> AFN:
    """Transições sorteadas, incluindo ε (e, portanto, possíveis ciclos ε)."""
    Q = _estados(n_estados)
    simbolos = [*SIGMA, ""]
    transicoes = {
        TransicaoFinita(rng.choice(Q), rng.choice(simbolos), rng.choice(Q)) for _ in range(rng.randint(1, 10))
    }
    F = [q for q in Q if rng.random() < 0.4]
    return AFN(Q=Q, sigma=set(SIGMA), transicoes=sorted(transicoes, key=repr), q0="q0", F=F)


def ap_aleatorio(rng: random.Random, n_estados: int = 3) -> AP:
    """Transições sorteadas, num modo de aceitação sorteado.

    Movimentos ε (que não leem nada) nunca aumentam a pilha. Assim a busca é
    finita e a nossa resposta é sempre definitiva (sem INDETERMINADO), o que
    permite comparar todas as palavras. Transições com desempilha = ε aparecem
    com frequência, inclusive disparando com a pilha vazia.
    """
    Q = _estados(n_estados)
    transicoes = set()
    for _ in range(rng.randint(3, 10)):
        simbolo = rng.choice([*SIGMA, ""])
        desempilha = rng.choice(["Z", "A", "", ""])  # Z e ε disparam logo no início
        if simbolo:
            empilha = "".join(rng.choice(GAMMA) for _ in range(rng.randint(0, 2)))
        elif desempilha:
            empilha = rng.choice(["", desempilha, rng.choice(GAMMA)])  # troca o topo por no máximo 1 símbolo
        else:
            empilha = ""  # nem lê nem desempilha: não pode empilhar
        transicoes.add(TransicaoPilha(rng.choice(Q), simbolo, desempilha, rng.choice(Q), empilha))
    F = [q for q in Q if rng.random() < 0.5]
    return AP(Q=Q, sigma=set(SIGMA), gamma=set(GAMMA), transicoes=sorted(transicoes, key=repr), q0="q0",
              Z0="Z", F=F, modo_aceitacao=rng.choice(list(ModoAceitacao)))