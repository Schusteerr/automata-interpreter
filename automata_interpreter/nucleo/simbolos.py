"""Convenções de símbolos (seção 5 da arquitetura).

* ε (a palavra vazia, e também o rótulo de uma transição que não lê nada) é
  representado internamente pela string vazia ``""``: a constante ``EPSILON``.
  Isso espelha a teoria: |ε| = 0 e εw = wε = w, exatamente como ``"" + w == w``.
* Na entrada do usuário e nos arquivos aceitamos os sinônimos ``ε``, ``eps`` e ``λ``.
* Na exibição, a cadeia vazia aparece sempre como ``ε``.
* Símbolos de Σ (e de Γ, no autômato com pilha) têm exatamente um caractere,
  para que a palavra e a cadeia a empilhar possam ser lidas caractere a caractere.
  Nomes de estados podem ter vários caracteres (``q0``, ``q10``, ``inicio``).
"""

import re

EPSILON = ""
"""ε: a cadeia vazia. Também marca transições que não leem símbolo (ou não mexem no topo)."""

EPSILON_EXIBICAO = "ε"
"""Como ε aparece na tela."""

SINONIMOS_EPSILON = frozenset({"ε", "eps", "λ"})
"""Grafias de ε aceitas na entrada (digitação e arquivos)."""

PALAVRA_VAZIA_LITERAL = '""'
"""Na linha de comando a palavra vazia também pode chegar como as duas aspas literais."""


def eh_epsilon(texto: str) -> bool:
    """True se ``texto`` é ε: a string vazia ou um dos sinônimos ``ε``, ``eps``, ``λ``."""
    return texto == EPSILON or texto in SINONIMOS_EPSILON


def normalizar_simbolo(texto: str) -> str:
    """Converte qualquer grafia de ε para ``EPSILON``; os outros símbolos ficam iguais."""
    return EPSILON if eh_epsilon(texto) else texto


def normalizar_palavra(texto: str) -> str:
    """Converte a palavra digitada pelo usuário para a representação interna.

    A palavra vazia pode ser digitada como ``ε``, ``eps``, ``λ``, ``""`` ou simplesmente vazia.
    """
    texto = texto.strip()
    if texto == PALAVRA_VAZIA_LITERAL or eh_epsilon(texto):
        return EPSILON
    return texto


def exibir(cadeia: str) -> str:
    """Mostra um símbolo, palavra ou conteúdo de pilha, trocando a cadeia vazia por ε."""
    return cadeia if cadeia else EPSILON_EXIBICAO


def chave_natural(nome: str) -> tuple:
    """Chave de ordenação "natural" para nomes de estados: ``q2`` vem antes de ``q10``.

    Divide o nome em trechos de texto e de dígitos; os trechos de dígitos são
    comparados como números. Ex.: ``"q10"`` → ``("q", 10, "")``.
    """
    partes = re.split(r"(\d+)", nome)
    # índices ímpares são os trechos numéricos capturados pelo grupo (\d+)
    return tuple(int(parte) if i % 2 else parte for i, parte in enumerate(partes))


def ordenar(nomes) -> list[str]:
    """Lista os nomes em ordem natural (usada em toda exibição de conjuntos)."""
    return sorted(nomes, key=chave_natural)


def formatar_conjunto(nomes) -> str:
    """Formata um conjunto como na aula: ``{q0, q1, q2}``; o conjunto vazio vira ``∅``."""
    if not nomes:
        return "∅"
    return "{" + ", ".join(ordenar(nomes)) + "}"