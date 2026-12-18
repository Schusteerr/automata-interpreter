"""Exibição no terminal: definição formal, tabela δ, resultados e rastros.

Todas as funções devolvem texto (str); quem imprime é o menu. Assim a exibição
pode ser testada sem terminal.
"""

from automata_interpreter.nucleo.ap import ModoAceitacao
from automata_interpreter.nucleo.automato import Automato
from automata_interpreter.nucleo.resultado import INDETERMINADO, Resultado
from automata_interpreter.nucleo.simbolos import EPSILON, exibir, formatar_conjunto, ordenar

NOMES_DOS_MODELOS = {
    "AFD": "autômato finito determinístico",
    "AFN": "autômato finito não determinístico com transições ε",
    "AP": "autômato com pilha não determinístico",
}

ASSINATURA_DE_DELTA = {
    "AFD": "δ: Q × Σ → Q  (parcial: o que falta vai para um estado morto implícito)",
    "AFN": "δ: Q × (Σ ∪ {ε}) → P(Q)",
    "AP": "δ: Q × (Σ ∪ {ε}) × (Γ ∪ {ε}) → P(Q × Γ*)",
}

DESCRICAO_DO_MODO = {
    ModoAceitacao.ESTADO_FINAL: "por estado final (palavra toda lida e estado ∈ F)",
    ModoAceitacao.PILHA_VAZIA: "por pilha vazia (palavra toda lida e pilha vazia; F é ignorado)",
    ModoAceitacao.AMBOS: "por estado final E pilha vazia (palavra toda lida, estado ∈ F e pilha vazia)",
}

LEGENDA = {
    "AFD": "→ inicial   * final   — sem transição: estado morto implícito (rejeita)",
    "AFN": "→ inicial   * final   ∅ nenhuma transição",
}


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def resumo(M: Automato) -> str:
    """Ex.: ``AFD, 3 estados, 6 transições``."""
    estados = _plural(len(M.Q), "estado", "estados")
    transicoes = _plural(len(M.transicoes), "transição", "transições")
    return f"{M.tipo}, {estados}, {transicoes}"


# ===================================================================== definição


def definicao_formal(M: Automato) -> str:
    """A tupla M = (Q, Σ, δ, q0, F), ou (Q, Σ, Γ, δ, q0, Z0, F) no AP, por extenso."""
    if M.tipo == "AP":
        return "\n".join(
            [
                f"M = (Q, Σ, Γ, δ, q0, Z0, F): {NOMES_DOS_MODELOS['AP']}",
                f"  Q  = {formatar_conjunto(M.Q)}",
                f"  Σ  = {formatar_conjunto(M.sigma)}",
                f"  Γ  = {formatar_conjunto(M.gamma)}",
                f"  {ASSINATURA_DE_DELTA['AP']}",
                f"  q0 = {M.q0}",
                f"  Z0 = {M.Z0}",
                f"  F  = {formatar_conjunto(M.F)}",
                f"  aceitação {DESCRICAO_DO_MODO[M.modo_aceitacao]}",
            ]
        )
    linhas = [
        f"M = (Q, Σ, δ, q0, F): {NOMES_DOS_MODELOS[M.tipo]}",
        f"  Q  = {formatar_conjunto(M.Q)}",
        f"  Σ  = {formatar_conjunto(M.sigma)}",
        f"  {ASSINATURA_DE_DELTA[M.tipo]}",
        f"  q0 = {M.q0}",
        f"  F  = {formatar_conjunto(M.F)}",
    ]
    return "\n".join(linhas)


def tabela_delta(M: Automato) -> str:
    """Tabela de transição: linhas = estados (→ inicial, * final), colunas = símbolos
    (mais a coluna ε, se o AFN tiver transições ε)."""
    colunas = ordenar(M.sigma)
    if any(t.simbolo == EPSILON for t in M.transicoes):
        colunas.append(EPSILON)
    # estado inicial primeiro, depois os demais em ordem natural
    estados = [M.q0] + [q for q in ordenar(M.Q) if q != M.q0]

    cabecalho = ["δ"] + [exibir(a) for a in colunas]
    linhas = []
    for q in estados:
        marcador = ("→" if q == M.q0 else " ") + ("*" if q in M.F else " ")
        linhas.append([marcador + q] + [_celula(M, q, a) for a in colunas])
    return _desenhar_tabela(cabecalho, linhas) + "\n  " + LEGENDA[M.tipo]


def _celula(M: Automato, q: str, a: str) -> str:
    """Conteúdo da célula δ(q, a): um estado (AFD) ou um conjunto de estados (AFN)."""
    if M.tipo == "AFD":
        return M.delta.get((q, a), "—")
    return formatar_conjunto(M.delta.get((q, a), frozenset()))


def _desenhar_tabela(cabecalho: list[str], linhas: list[list[str]]) -> str:
    larguras = [max(len(linha[i]) for linha in [cabecalho, *linhas]) for i in range(len(cabecalho))]

    def formatar(linha: list[str]) -> str:
        return "  " + " │ ".join(c.ljust(w) for c, w in zip(linha, larguras)).rstrip()

    separador = "  " + "─┼─".join("─" * w for w in larguras)
    return "\n".join([formatar(cabecalho), separador, *(formatar(linha) for linha in linhas)])


def lista_de_transicoes(M: Automato) -> str:
    """Uma transição por linha, na ordem digitada, na notação δ do modelo.
    É como o AP é mostrado: ``δ(q0, a, Z) ∋ (q0, AZ)``."""
    if not M.transicoes:
        return "  (nenhuma transição)"
    largura = len(str(len(M.transicoes)))
    return "\n".join(f"  {str(i).rjust(largura)}. {M.notacao(t)}" for i, t in enumerate(M.transicoes, start=1))


def descrever(M: Automato) -> str:
    """Definição formal seguida da tabela δ (AFD/AFN) ou da lista de transições (AP)."""
    if M.tipo == "AP":
        return definicao_formal(M) + "\n\nTransições:\n" + lista_de_transicoes(M)
    return definicao_formal(M) + "\n\n" + tabela_delta(M)


# ===================================================================== resultados


def linha_resultado(palavra: str, resultado: Resultado, largura_palavra: int = 0) -> str:
    """Ex.: ``aab   ACEITA          terminou em q2 ∈ F``."""
    veredito = resultado.veredito.ljust(len(INDETERMINADO))
    return f"{exibir(palavra).ljust(largura_palavra)}  {veredito}  {resultado.motivo}"


def rastro(M: Automato, resultado: Resultado) -> str:
    """A sequência de configurações C0 ⊢ C1 ⊢ ... percorrida, uma por linha."""
    if not resultado.rastro:
        return ""
    if M.tipo == "AP":
        return "\n".join(_rastro_ap(resultado))
    if M.tipo == "AFN":
        return "\n".join(_rastro_afn(M, resultado.rastro))
    return "\n".join(_rastro_afd(resultado.rastro))


def _rastro_afd(configuracoes: list) -> list[str]:
    """(q0, w) ⊢ (q1, w') ⊢ ..., com a transição δ usada em cada passo."""
    largura = max((len(str(c)) for c in configuracoes[1:]), default=0)
    linhas = [f"  {configuracoes[0]}"]
    for anterior, atual in zip(configuracoes, configuracoes[1:]):
        usada = f"δ({anterior.estado}, {anterior.restante[0]}) = {atual.estado}"
        linhas.append(f"⊢ {str(atual).ljust(largura)}   {usada}")
    return linhas


def _rastro_afn(M: Automato, configuracoes: list) -> list[str]:
    """Conjuntos de estados ativos: {q0, q2} --a--> {q1, q2, q3}.

    À direita aparece mover(S, a), o conjunto ANTES do fecho-ε: a diferença para
    o conjunto da seta são os estados que o fecho E(·) acrescentou.
    """
    inicial = configuracoes[0]
    linhas = [f"E({{{M.q0}}}) = {formatar_conjunto(inicial.estados)}"]
    passos = []
    for anterior, atual in zip(configuracoes, configuracoes[1:]):
        a = anterior.restante[0]
        seta = f"{formatar_conjunto(anterior.estados)} --{a}--> {formatar_conjunto(atual.estados)}"
        movidos = formatar_conjunto(M.mover(anterior.estados, a))
        passos.append((seta, f"mover = {movidos}"))
    largura = max((len(seta) for seta, _ in passos), default=0)
    linhas += [f"{seta.ljust(largura)}   {detalhe}" for seta, detalhe in passos]
    return linhas


def _rastro_ap(resultado: Resultado) -> list[str]:
    """(q0, aabb, Z) ⊢[a,Z/AZ] (q0, abb, AZ) ⊢ ..., uma configuração por linha.

    Na aceitação, é o ramo de aceitação que a busca encontrou (o mais curto).
    Sem aceitação, mostra o tamanho da busca, as configurações que mais avançaram
    na palavra e o caminho até a primeira delas, o que ajuda a depurar o AP.
    """
    linhas = []
    recuo = ""
    if not resultado.aceita:
        if resultado.indeterminado:  # na rejeição, o motivo já traz a contagem
            linhas.append(f"configurações exploradas: {resultado.exploradas}")
        linhas.append(
            "as que mais avançaram na palavra: " + ", ".join(str(c) for c in resultado.mais_profundas)
        )
        linhas.append(f"caminho até {resultado.mais_profundas[0]}:")
        recuo = "  "
    rotulos = [f"⊢[{t.rotulo()}]" if t is not None else "" for _, t in resultado.rastro]
    largura = max(len(r) for r in rotulos)
    for (config, _), rotulo in zip(resultado.rastro, rotulos):
        linhas.append(f"{recuo}{rotulo.ljust(largura)} {config}")
    return linhas