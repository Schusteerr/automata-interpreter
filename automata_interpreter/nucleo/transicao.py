"""Transições: cada objeto é UMA linha da função de transição δ, como o usuário digita.

O motor não percorre esta lista ao simular: cada autômato constrói, uma vez só
(no ``__init__``), um dicionário δ indexado. A lista original é guardada para
exibir e salvar as transições na ordem em que foram digitadas.
"""

from dataclasses import dataclass

from automata_interpreter.nucleo.simbolos import exibir


@dataclass(frozen=True)
class TransicaoFinita:
    """Uma linha de δ para AFD/AFN: δ(origem, simbolo) ∋ destino.

    ``simbolo == ""`` (ε) é uma transição ε, que só o AFN aceita.
    """

    origem: str
    simbolo: str  # "" = ε
    destino: str

    def notacao(self, deterministica: bool = False) -> str:
        """A transição na notação da aula.

        No AFD, δ(q, a) É um estado:               ``δ(q0, a) = q1``.
        No AFN, δ(q, a) é um conjunto que CONTÉM o destino: ``δ(q0, a) ∋ q1``.
        """
        relacao = "=" if deterministica else "∋"
        return f"δ({self.origem}, {exibir(self.simbolo)}) {relacao} {self.destino}"


@dataclass(frozen=True)
class TransicaoPilha:
    """Uma linha de δ para AP: δ(origem, simbolo, desempilha) ∋ (destino, empilha).

    Lida como: "em ``origem``, lendo ``simbolo`` e com ``desempilha`` no topo,
    vai para ``destino`` trocando esse topo por ``empilha``".
    """

    origem: str
    simbolo: str  # "" = não lê nada da palavra (ε)
    desempilha: str  # "" = não consulta nem remove o topo (ε)
    destino: str
    empilha: str  # cadeia de Γ*; o primeiro caractere vira o novo topo; "" = não empilha

    def notacao(self) -> str:
        """Notação da aula: ``δ(q0, a, Z) ∋ (q0, AZ)``."""
        return (
            f"δ({self.origem}, {exibir(self.simbolo)}, {exibir(self.desempilha)}) "
            f"∋ ({self.destino}, {exibir(self.empilha)})"
        )

    def rotulo(self) -> str:
        """Rótulo curto, como na aresta do JFLAP: ``a,Z/AZ`` (lê a, desempilha Z, empilha AZ)."""
        return f"{exibir(self.simbolo)},{exibir(self.desempilha)}/{exibir(self.empilha)}"