"""Importação de arquivos .jff do JFLAP (seção 9 da arquitetura), com ``xml.etree``.

Estrutura de um .jff (JFLAP 7)::

    <structure>
      <type>fa</type>                       fa → AFD ou AFN;  pda → AP
      <automaton>
        <state id="0" name="q0"> <x>..</x> <y>..</y> <initial/> </state>
        <state id="1" name="q1"> ... <final/> </state>
        <transition>
          <from>0</from> <to>1</to> <read>a</read>
          <pop>Z</pop> <push>AZ</push>     (só no pda)
        </transition>
      </automaton>
    </structure>

- O nome do estado é o atributo ``name``; as transições citam o ``id``.
- Tag vazia (``<read/>``, ``<pop/>``, ``<push/>``) significa ε (λ no JFLAP).
- O .jff não declara alfabetos: Σ e Γ são inferidos dos símbolos usados.
- fa vira AFD se for determinístico (sem ε e sem dois destinos para o mesmo
  (q, a)); senão, AFN.
- pda: o JFLAP começa com Z na pilha e aceita por estado final; esses são os
  padrões aqui, e o menu permite trocá-los.
- Coordenadas ``<x>``/``<y>`` são ignoradas.
"""

import xml.etree.ElementTree as ET
from pathlib import Path

from automata_interpreter.entrada.formato_txt import ErroFormato
from automata_interpreter.nucleo.afd import AFD, conflitos_de_determinismo
from automata_interpreter.nucleo.afn import AFN
from automata_interpreter.nucleo.ap import AP, SIMBOLO_INICIAL_PADRAO, ModoAceitacao
from automata_interpreter.nucleo.automato import Automato, AutomatoInvalido
from automata_interpreter.nucleo.simbolos import EPSILON
from automata_interpreter.nucleo.transicao import TransicaoFinita, TransicaoPilha

TIPOS_SUPORTADOS = ("fa", "pda")


def ler_arquivo_jff(
    caminho: str | Path,
    Z0: str = SIMBOLO_INICIAL_PADRAO,
    modo_aceitacao: ModoAceitacao = ModoAceitacao.ESTADO_FINAL,
) -> Automato:
    """Lê um arquivo .jff. ``Z0`` e ``modo_aceitacao`` só valem para pda."""
    try:
        raiz = ET.parse(caminho).getroot()
    except ET.ParseError as erro:
        raise ErroFormato(f"o arquivo não é um XML válido ({erro})") from None
    return converter(raiz, Z0, modo_aceitacao)


def ler_jff(
    texto: str,
    Z0: str = SIMBOLO_INICIAL_PADRAO,
    modo_aceitacao: ModoAceitacao = ModoAceitacao.ESTADO_FINAL,
) -> Automato:
    """Como ``ler_arquivo_jff``, mas a partir do conteúdo XML."""
    try:
        raiz = ET.fromstring(texto)
    except ET.ParseError as erro:
        raise ErroFormato(f"o conteúdo não é um XML válido ({erro})") from None
    return converter(raiz, Z0, modo_aceitacao)


def converter(raiz: ET.Element, Z0: str, modo_aceitacao: ModoAceitacao) -> Automato:
    """Converte a árvore XML do JFLAP num autômato nosso."""
    if raiz.tag != "structure":
        raise ErroFormato("não parece um arquivo do JFLAP (falta a raiz <structure>)")
    tipo = (raiz.findtext("type") or "").strip()
    if tipo not in TIPOS_SUPORTADOS:
        raise ErroFormato(
            f"tipo '{tipo}' não suportado: o automata-interpreter importa só autômatos finitos (fa) e com pilha (pda)"
        )
    corpo = raiz.find("automaton")
    if corpo is None:  # arquivos antigos do JFLAP não têm <automaton>
        corpo = raiz

    nomes, inicial, finais = _ler_estados(corpo)
    transicoes = _ler_transicoes(corpo, nomes, eh_pda=(tipo == "pda"))
    Q = list(nomes.values())
    sigma = {t.simbolo for t in transicoes if t.simbolo != EPSILON}

    try:
        if tipo == "pda":
            gamma = {t.desempilha for t in transicoes if t.desempilha != EPSILON}
            gamma |= {X for t in transicoes for X in t.empilha} | {Z0}
            return AP(Q=Q, sigma=sigma, gamma=gamma, transicoes=transicoes, q0=inicial, Z0=Z0, F=finais,
                      modo_aceitacao=modo_aceitacao)
        if eh_deterministico(transicoes):
            return AFD(Q=Q, sigma=sigma, transicoes=transicoes, q0=inicial, F=finais)
        return AFN(Q=Q, sigma=sigma, transicoes=transicoes, q0=inicial, F=finais)
    except AutomatoInvalido as erro:
        raise ErroFormato(erro.erros) from None


def eh_deterministico(transicoes: list[TransicaoFinita]) -> bool:
    """Sem transições ε e sem dois destinos para o mesmo par (q, a)."""
    return all(t.simbolo != EPSILON for t in transicoes) and not conflitos_de_determinismo(transicoes)


def _ler_estados(corpo: ET.Element) -> tuple[dict[str, str], str, set[str]]:
    """Mapa id → nome, o estado inicial e o conjunto de finais."""
    nomes: dict[str, str] = {}
    iniciais: list[str] = []
    finais: set[str] = set()
    for estado in corpo.findall("state"):
        identificador = (estado.get("id") or "").strip()
        nome = (estado.get("name") or f"q{identificador}").strip()
        if identificador in nomes:
            raise ErroFormato(f"dois estados com o mesmo id '{identificador}'")
        if nome in nomes.values():
            raise ErroFormato(f"dois estados com o mesmo nome '{nome}'")
        nomes[identificador] = nome
        if estado.find("initial") is not None:
            iniciais.append(nome)
        if estado.find("final") is not None:
            finais.add(nome)
    if not iniciais:
        raise ErroFormato("o arquivo não marca nenhum estado inicial")
    if len(iniciais) > 1:
        raise ErroFormato(f"o arquivo marca mais de um estado inicial: {', '.join(iniciais)}")
    return nomes, iniciais[0], finais


def _ler_transicoes(corpo: ET.Element, nomes: dict[str, str], eh_pda: bool) -> list:
    transicoes = []
    for i, elemento in enumerate(corpo.findall("transition"), start=1):
        origem = _estado_citado(elemento, "from", nomes, i)
        destino = _estado_citado(elemento, "to", nomes, i)
        lido = _conteudo(elemento, "read")
        if len(lido) > 1:
            raise ErroFormato(
                f"transição {i} ({origem} → {destino}) lê '{lido}' de uma vez; "
                "o automata-interpreter só aceita um símbolo (ou ε) por transição"
            )
        if not eh_pda:
            transicoes.append(TransicaoFinita(origem, lido, destino))
            continue
        desempilha = _conteudo(elemento, "pop")
        if len(desempilha) > 1:
            raise ErroFormato(
                f"transição {i} ({origem} → {destino}) desempilha '{desempilha}'; "
                "o automata-interpreter só desempilha um símbolo (ou ε) por transição"
            )
        transicoes.append(TransicaoPilha(origem, lido, desempilha, destino, _conteudo(elemento, "push")))
    return transicoes


def _estado_citado(elemento: ET.Element, tag: str, nomes: dict[str, str], i: int) -> str:
    identificador = _conteudo(elemento, tag)
    if identificador not in nomes:
        raise ErroFormato(f"transição {i}: <{tag}> cita o estado de id '{identificador}', que não existe")
    return nomes[identificador]


def _conteudo(elemento: ET.Element, tag: str) -> str:
    """Texto do filho ``tag``; tag vazia ou ausente = ε."""
    filho = elemento.find(tag)
    if filho is None or filho.text is None:
        return EPSILON
    return filho.text.strip()