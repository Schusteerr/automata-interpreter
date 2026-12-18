"""Compara o nosso motor com a automata-lib (oráculo) em lotes de palavras.

1. Definição: o nosso ``validar()`` já aceitou M (senão M nem existiria); a
   biblioteca, que se autovalida, precisa aceitar a definição convertida.
2. Lógica: TODAS as palavras sobre Σ até comprimento N (``itertools.product``)
   rodam nos dois; cada resposta diferente é uma divergência, reportada com o
   nosso rastro para depuração.

3. AFN: as mesmas palavras também rodam na NOSSA conversão AFN → AFD, e a
   biblioteca decide se a conversão é exatamente equivalente ao AFN.

Palavras em que o nosso AP responde INDETERMINADO (ou em que a biblioteca não
chega a uma resposta) entram como "não comparadas", nunca como divergência.
"""

import itertools
from dataclasses import dataclass, field

from automata_interpreter.nucleo.afn import AFN
from automata_interpreter.nucleo.automato import Automato
from automata_interpreter.nucleo.conversao import afn_para_afd
from automata_interpreter.nucleo.resultado import ACEITA, REJEITA
from automata_interpreter.nucleo.simbolos import exibir
from automata_interpreter.verificacao import oraculo

N_PADRAO = 6
MAX_DIVERGENCIAS_EXIBIDAS = 10
NAO_COMPARADA_NOSSO = "INDETERMINADO no nosso AP"
NAO_COMPARADA_BIBLIOTECA = "a biblioteca não decidiu dentro do limite"
REFERENCIA_CONVERSAO = "a nossa conversão AFN → AFD"


def palavras_ate(sigma, n: int):
    """Gera Σ⁰ ∪ Σ¹ ∪ ... ∪ Σⁿ: por comprimento e, dentro dele, em ordem lexicográfica."""
    simbolos = sorted(sigma)
    for k in range(n + 1):
        for tupla in itertools.product(simbolos, repeat=k):
            yield "".join(tupla)


@dataclass
class Divergencia:
    """Uma palavra em que o nosso motor e a referência discordam."""

    palavra: str
    nossa: str  # veredito do nosso motor
    referencia: bool  # resposta da referência
    rastro: list  # o nosso rastro, para depurar
    referencia_nome: str = "automata-lib"


@dataclass
class Relatorio:
    tipo: str
    n: int
    versao_biblioteca: str | None
    definicao_ok: bool = True
    erro_definicao: str = ""
    total: int = 0
    comparadas: int = 0
    nao_comparadas: list[tuple[str, str]] = field(default_factory=list)  # (palavra, por quê)
    divergencias: list[Divergencia] = field(default_factory=list)
    conversao_equivalente: bool | None = None  # só AFN: AFD convertido ≡ AFN (exato)?

    @property
    def ok(self) -> bool:
        return self.definicao_ok and not self.divergencias and self.conversao_equivalente is not False


def comparar(M: Automato, n: int = N_PADRAO) -> Relatorio:
    """Roda todas as palavras w ∈ Σ* com |w| ≤ n no nosso M e na biblioteca."""
    relatorio = Relatorio(tipo=M.tipo, n=n, versao_biblioteca=oraculo.versao())
    biblioteca, erro = oraculo.verificar_definicao(M)
    if biblioteca is None:
        relatorio.definicao_ok = False
        relatorio.erro_definicao = erro
        return relatorio

    convertido = afn_para_afd(M) if isinstance(M, AFN) else None
    for w in palavras_ate(M.sigma, n):
        relatorio.total += 1
        nosso = M.executar(w)
        if nosso.indeterminado:
            relatorio.nao_comparadas.append((w, NAO_COMPARADA_NOSSO))
            continue
        resposta = oraculo.aceita_na_biblioteca(biblioteca, w)
        if resposta is None:
            relatorio.nao_comparadas.append((w, NAO_COMPARADA_BIBLIOTECA))
            continue
        relatorio.comparadas += 1
        if resposta != nosso.aceita:
            relatorio.divergencias.append(Divergencia(w, nosso.veredito, resposta, nosso.rastro))
        if convertido is not None and convertido.aceita(w) != nosso.aceita:
            relatorio.divergencias.append(
                Divergencia(w, nosso.veredito, convertido.aceita(w), nosso.rastro, REFERENCIA_CONVERSAO)
            )
    if convertido is not None:
        relatorio.conversao_equivalente = oraculo.conversao_equivalente(M, convertido)
    return relatorio


def formatar_relatorio(relatorio: Relatorio) -> str:
    """Texto do relatório para o terminal."""
    versao = relatorio.versao_biblioteca or "?"
    linhas = [f"Verificação com automata-lib {versao}: {relatorio.tipo}, palavras com até {relatorio.n} símbolos"]
    if not relatorio.definicao_ok:
        linhas.append("  Definição: DIVERGÊNCIA. O nosso validar() aceitou a definição, mas a biblioteca recusou:")
        linhas.append(f"    {relatorio.erro_definicao}")
        return "\n".join(linhas)

    linhas.append("  Definição: ok (a biblioteca também aceitou a definição)")
    linhas.append(
        f"  Palavras: {relatorio.total} testadas, {relatorio.comparadas} comparadas, "
        f"{len(relatorio.nao_comparadas)} não comparadas"
    )
    for motivo in (NAO_COMPARADA_NOSSO, NAO_COMPARADA_BIBLIOTECA):
        palavras = [w for w, por_que in relatorio.nao_comparadas if por_que == motivo]
        if palavras:
            amostra = ", ".join(exibir(w) for w in palavras[:8]) + (" ..." if len(palavras) > 8 else "")
            linhas.append(f"    {len(palavras)} não comparada(s), {motivo}: {amostra}")
    linhas.append(f"  Divergências: {len(relatorio.divergencias)}")
    for d in relatorio.divergencias[:MAX_DIVERGENCIAS_EXIBIDAS]:
        referencia = ACEITA if d.referencia else REJEITA
        linhas.append(f"    w = {exibir(d.palavra)}: nosso {d.nossa}, {d.referencia_nome} {referencia}")
        if d.rastro:
            # no AP cada item do rastro é (configuração, transição usada)
            configuracoes = [item[0] if isinstance(item, tuple) else item for item in d.rastro]
            linhas.append("      nosso rastro: " + " ⊢ ".join(str(c) for c in configuracoes))
    if len(relatorio.divergencias) > MAX_DIVERGENCIAS_EXIBIDAS:
        linhas.append(f"    ... e mais {len(relatorio.divergencias) - MAX_DIVERGENCIAS_EXIBIDAS}")
    if relatorio.conversao_equivalente is not None:
        veredito = "equivalente" if relatorio.conversao_equivalente else "NÃO equivalente"
        linhas.append(
            f"  Conversão AFN → AFD: {veredito} ao AFN (equivalência exata de linguagens "
            "decidida pela biblioteca, não só até N)"
        )
    linhas.append("  Resultado: " + ("OK, nenhuma divergência" if relatorio.ok else "HÁ DIVERGÊNCIAS"))
    return "\n".join(linhas)