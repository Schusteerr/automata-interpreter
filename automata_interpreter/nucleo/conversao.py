"""(Extra) AFN-ε → AFD pela construção de subconjuntos.

Usa o ``fecho_epsilon`` e o ``mover`` do próprio AFN. O AFD resultante é
exatamente o "AFD dos subconjuntos" que a simulação do AFN percorre sob demanda
(compare ``AFN.passo`` com a δ_D abaixo).
"""

from collections import deque

from automata_interpreter.nucleo.afd import AFD
from automata_interpreter.nucleo.afn import AFN
from automata_interpreter.nucleo.simbolos import ordenar
from automata_interpreter.nucleo.transicao import TransicaoFinita


def nome_do_conjunto(estados) -> str:
    """Nome do estado do AFD que representa um conjunto de estados do AFN: ``{q0,q2}``.
    Sem espaços, para que o AFD convertido possa ser salvo no formato .txt."""
    return "{" + ",".join(ordenar(estados)) + "}"


def afn_para_afd(afn: AFN) -> AFD:
    """Construção de subconjuntos com fecho-ε:

        estado inicial:  E({q0})
        δ_D(S, a)     =  E(mover(S, a))
        F_D           =  { S  |  S ∩ F ≠ ∅ }

    Só gera os subconjuntos ALCANÇÁVEIS a partir de E({q0}), com uma busca em
    largura. O conjunto vazio ∅ não vira estado: a δ do AFD fica parcial, e o
    par que levaria a ∅ cai no estado morto implícito do nosso AFD, o que
    reconhece a mesma linguagem.
    """
    inicial = afn.fecho_epsilon({afn.q0})
    descobertos = [inicial]  # na ordem em que a busca os encontra
    vistos = {inicial}
    fila = deque([inicial])
    arestas: list[tuple[frozenset, str, frozenset]] = []  # (S, a, δ_D(S, a))

    while fila:
        S = fila.popleft()
        for a in ordenar(afn.sigma):
            T = afn.fecho_epsilon(afn.mover(S, a))
            if not T:
                continue  # ∅: estado morto implícito
            arestas.append((S, a, T))
            if T not in vistos:
                vistos.add(T)
                descobertos.append(T)
                fila.append(T)

    nomes = {S: nome_do_conjunto(S) for S in descobertos}
    if len(set(nomes.values())) < len(nomes):
        # só acontece se nomes de estados do AFN tiverem ',' ou chaves; aí numeramos
        nomes = {S: f"D{i}" for i, S in enumerate(descobertos)}

    return AFD(
        Q=[nomes[S] for S in descobertos],
        sigma=afn.sigma,
        transicoes=[TransicaoFinita(nomes[S], a, nomes[T]) for S, a, T in arestas],
        q0=nomes[inicial],
        F=[nomes[S] for S in descobertos if S & afn.F],
    )