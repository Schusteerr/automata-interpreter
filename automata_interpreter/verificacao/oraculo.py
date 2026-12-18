"""Oráculo: converte um Automato NOSSO no objeto equivalente da automata-lib.

A biblioteca nunca recebe a entrada crua do usuário: ela recebe um autômato que
o nosso núcleo já construiu e validou, e serve só para CONFERIR as nossas
respostas. Todos os imports dela ficam dentro das funções (import preguiçoso),
para o programa funcionar com a biblioteca desinstalada.

API conferida na versão instalada (automata-lib 9.2.0):

- ``DFA(states=, input_symbols=, transitions={q: {a: p}}, initial_state=,
  final_states=, allow_partial=True)``. Todo estado precisa aparecer como chave
  em ``transitions``, mesmo sem transições.
- ``NFA(states=, input_symbols=, transitions={q: {a ou "": {p, ...}}},
  initial_state=, final_states=)``. A biblioteca também usa "" para ε, como nós.
- ``NPDA(states=, input_symbols=, stack_symbols=, transitions={q: {a ou "":
  {X: {(p, empilha), ...}}}}, initial_state=, initial_stack_symbol=,
  final_states=, acceptance_mode=)``. ``empilha`` é str ou tupla, com o
  primeiro símbolo virando o topo (como no nosso AP); "" desempilha sem empilhar.
  Diferenças que a conversão precisa contornar (ver ``npda_da_biblioteca``):
  toda transição exige um topo X ∈ Γ (nada dispara com a pilha vazia), e
  ``acceptance_mode="both"`` aceita com estado final OU pilha vazia.
  A busca dela também não guarda visitados, então pode não terminar em laços ε.
"""

from automata_interpreter.nucleo.afd import AFD
from automata_interpreter.nucleo.afn import AFN
from automata_interpreter.nucleo.ap import AP, ModoAceitacao
from automata_interpreter.nucleo.automato import Automato
from automata_interpreter.nucleo.simbolos import EPSILON

LIMITE_DE_NIVEIS_DA_BIBLIOTECA = 200
"""Níveis da busca da NPDA da biblioteca, além de 4·|w|, antes de desistir."""

LIMITE_DE_CONFIGURACOES_POR_NIVEL = 100_000


def disponivel() -> bool:
    """True se a automata-lib está instalada."""
    try:
        import automata  # noqa: F401
    except ImportError:
        return False
    return True


def versao() -> str | None:
    """Versão instalada da automata-lib (ou None)."""
    from importlib import metadata

    try:
        return metadata.version("automata-lib")
    except metadata.PackageNotFoundError:
        return None


def verificar_definicao(M: Automato):
    """Confere a DEFINIÇÃO de M na biblioteca.

    M só existe se o nosso ``validar()`` aceitou a definição; aqui vemos se a
    biblioteca, que também se autovalida no construtor, concorda.
    Devolve ``(objeto da biblioteca, "")`` ou ``(None, mensagem de erro dela)``.
    """
    from automata.base.exceptions import AutomatonException

    try:
        return para_biblioteca(M), ""
    except AutomatonException as erro:
        return None, f"{type(erro).__name__}: {erro}"


def para_biblioteca(M: Automato):
    """Constrói o objeto da automata-lib equivalente a M. A biblioteca valida a
    definição no construtor e lança uma exceção se discordar dela."""
    if isinstance(M, AFD):
        return dfa_da_biblioteca(M.Q, M.sigma, M.transicoes, M.q0, M.F)
    if isinstance(M, AFN):
        return nfa_da_biblioteca(M.Q, M.sigma, M.transicoes, M.q0, M.F)
    if isinstance(M, AP):
        return npda_da_biblioteca(M)
    raise TypeError(f"o oráculo não suporta {M.tipo}")


def dfa_da_biblioteca(Q, sigma, transicoes, q0, F):
    """AFD → ``automata.fa.dfa.DFA`` com δ parcial (``allow_partial=True``).

    Recebe os componentes (e não o objeto AFD) para que os testes também possam
    mandar definições INVÁLIDAS e ver se a biblioteca as recusa como nós.
    """
    from automata.fa.dfa import DFA

    delta: dict[str, dict[str, str]] = {q: {} for q in Q}
    for t in transicoes:
        delta.setdefault(t.origem, {})[t.simbolo] = t.destino
    return DFA(
        states=set(Q),
        input_symbols=set(sigma),
        transitions=delta,
        initial_state=q0,
        final_states=set(F),
        allow_partial=True,
    )


def nfa_da_biblioteca(Q, sigma, transicoes, q0, F):
    """AFN-ε → ``automata.fa.nfa.NFA``. δ vira {q: {a: {destinos}}}, com a = "" para ε."""
    from automata.fa.nfa import NFA

    delta: dict[str, dict[str, set[str]]] = {q: {} for q in Q}
    for t in transicoes:
        delta.setdefault(t.origem, {}).setdefault(t.simbolo, set()).add(t.destino)
    return NFA(
        states=set(Q),
        input_symbols=set(sigma),
        transitions=delta,
        initial_state=q0,
        final_states=set(F),
    )


def npda_da_biblioteca(M: AP):
    """AP → ``automata.pda.npda.NPDA`` preservando EXATAMENTE a nossa semântica.

    1. Transições com desempilha = ε: a biblioteca exige um topo em toda
       transição, então cada uma vira uma transição por símbolo Y possível no
       topo: desempilha Y e empilha γY (o topo volta para o lugar).
    2. Pilha vazia: no nosso AP, uma transição com desempilha = ε dispara mesmo
       com a pilha vazia; na biblioteca nada dispara. Por isso colocamos um
       símbolo de fundo ⊥ ∉ Γ embaixo de Z0: um estado inicial novo faz
       (q_ini, ε, ⊥) → (q0, Z0⊥). A nossa pilha vazia corresponde à pilha "só ⊥"
       da biblioteca, e o passo 1 também expande para Y = ⊥.
    3. Modos de aceitação:
       - estado_final → ``final_state`` com os mesmos F;
       - pilha_vazia  → ``empty_stack``, com (q, ε, ⊥) → (q_fim, ε) para todo q ∈ Q;
       - ambos        → ``empty_stack``, com (q, ε, ⊥) → (q_fim, ε) só para q ∈ F.
       (O ``"both"`` da biblioteca aceita com estado final OU pilha vazia; o nosso
       AMBOS exige os dois, por isso não é usado.)
    """
    from automata.pda.npda import NPDA

    fundo = _nome_novo("⊥", M.gamma | M.sigma)
    q_ini = _nome_novo("q_ini", M.Q)
    q_fim = _nome_novo("q_fim", M.Q | {q_ini})
    estados = set(M.Q) | {q_ini}
    delta: dict = {q: {} for q in estados}

    def acrescentar(q, a, X, p, empilha: tuple[str, ...]):
        destinos = delta.setdefault(q, {}).setdefault(a, {}).setdefault(X, set())
        destinos.add((p, empilha if empilha else ""))  # "" = só desempilha

    acrescentar(q_ini, EPSILON, fundo, M.q0, (M.Z0, fundo))
    for t in M.transicoes:
        if t.desempilha != EPSILON:
            acrescentar(t.origem, t.simbolo, t.desempilha, t.destino, tuple(t.empilha))
        else:
            for Y in [*sorted(M.gamma), fundo]:
                acrescentar(t.origem, t.simbolo, Y, t.destino, tuple(t.empilha) + (Y,))

    if M.modo_aceitacao == ModoAceitacao.ESTADO_FINAL:
        modo, finais = "final_state", set(M.F)
    else:
        estados.add(q_fim)
        delta[q_fim] = {}
        origens = M.Q if M.modo_aceitacao == ModoAceitacao.PILHA_VAZIA else M.F
        for q in origens:
            acrescentar(q, EPSILON, fundo, q_fim, ())
        modo, finais = "empty_stack", set()

    return NPDA(
        states=estados,
        input_symbols=set(M.sigma),
        stack_symbols=set(M.gamma) | {fundo},
        transitions=delta,
        initial_state=q_ini,
        initial_stack_symbol=fundo,
        final_states=finais,
        acceptance_mode=modo,
    )


def _nome_novo(base: str, usados) -> str:
    """Um nome que não colide com os já usados (acrescenta ' até ficar livre)."""
    nome = base
    while nome in usados:
        nome += "'"
    return nome


def conversao_equivalente(afn: AFN, afd: AFD) -> bool:
    """Equivalência EXATA de linguagens, decidida pela biblioteca (Hopcroft–Karp):
    o nosso AFD convertido reconhece a mesma linguagem que o AFN?

    Compara o DFA da biblioteca montado a partir do nosso AFD com o DFA que a
    própria biblioteca obtém do AFN (``DFA.from_nfa``). Não depende de N.
    """
    from automata.fa.dfa import DFA

    nosso = dfa_da_biblioteca(afd.Q, afd.sigma, afd.transicoes, afd.q0, afd.F)
    referencia = DFA.from_nfa(nfa_da_biblioteca(afn.Q, afn.sigma, afn.transicoes, afn.q0, afn.F))
    return nosso == referencia


def aceita_na_biblioteca(objeto, palavra: str) -> bool | None:
    """Resposta da biblioteca para a palavra (None = a biblioteca não decidiu).

    DFA e NFA sempre terminam, então basta ``accepts_input``. A busca da NPDA
    não guarda configurações visitadas e pode rodar para sempre em laços ε;
    por isso consumimos ``read_input_stepwise`` (um conjunto de configurações por
    nível) com um limite de níveis e de tamanho de nível.
    """
    from automata.base.exceptions import RejectionException
    from automata.pda.npda import NPDA

    if not isinstance(objeto, NPDA):
        return objeto.accepts_input(palavra)
    limite_de_niveis = 4 * len(palavra) + LIMITE_DE_NIVEIS_DA_BIBLIOTECA
    try:
        for nivel, configuracoes in enumerate(objeto.read_input_stepwise(palavra)):
            if nivel > limite_de_niveis or len(configuracoes) > LIMITE_DE_CONFIGURACOES_POR_NIVEL:
                return None
    except RejectionException:
        return False
    return True  # o gerador terminou sem exceção: achou uma configuração de aceitação