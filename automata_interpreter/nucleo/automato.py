"""Classe base abstrata de todos os autômatos do projeto.

Um ``Automato`` guarda a definição formal M = (Q, Σ, δ, q0, F) e NUNCA existe
em estado inválido: o construtor chama ``validar()`` e lança
``AutomatoInvalido`` com a lista de erros se encontrar algum problema.
"""

from abc import ABC, abstractmethod

from automata_interpreter.nucleo.resultado import Resultado
from automata_interpreter.nucleo.simbolos import EPSILON, eh_epsilon, formatar_conjunto, ordenar


class AutomatoInvalido(ValueError):
    """A definição viola alguma regra. ``erros`` traz uma mensagem por problema."""

    def __init__(self, erros: list[str]):
        self.erros = list(erros)
        super().__init__("autômato inválido:\n" + "\n".join(f"  - {e}" for e in self.erros))


class Automato(ABC):
    """M = (Q, Σ, δ, q0, F). Os atributos têm os nomes da definição formal:

    Q           conjunto finito de estados
    sigma       alfabeto de entrada Σ
    transicoes  as linhas de δ, na ordem digitada (para exibir e salvar)
    delta       δ indexada num dicionário, construída uma vez no ``__init__``
    q0          estado inicial, q0 ∈ Q
    F           conjunto de estados finais (de aceitação), F ⊆ Q
    """

    tipo: str = "?"  # "AFD" | "AFN" | "AP"

    def __init__(self, Q, sigma, transicoes, q0: str, F):
        self.Q = frozenset(Q)
        self.sigma = frozenset(sigma)
        self.transicoes = list(transicoes)
        self.q0 = q0
        self.F = frozenset(F)
        erros = self.validar()
        if erros:
            raise AutomatoInvalido(erros)
        self.delta = self._construir_delta()

    # ------------------------------------------------------------------ validação

    def validar(self) -> list[str]:
        """Regras comuns a todos os modelos. Devolve a lista de erros (vazia = válido).

        - Q ≠ ∅;  q0 ∈ Q;  F ⊆ Q;
        - ε ∉ Σ e todo símbolo de Σ tem exatamente 1 caractere;
        - toda transição tem origem ∈ Q, destino ∈ Q e símbolo ∈ Σ ∪ {ε}.

        As subclasses chamam este método e acrescentam as próprias regras.
        """
        erros = []
        if not self.Q:
            erros.append("Q não pode ser vazio")
        if self.q0 not in self.Q:
            erros.append(f"estado inicial {self.q0} ∉ Q")
        fora_de_Q = self.F - self.Q
        if fora_de_Q:
            erros.append(f"F ⊄ Q: {formatar_conjunto(fora_de_Q)} não está(ão) em Q")
        erros += validar_alfabeto(self.sigma, "Σ")
        for i, t in enumerate(self.transicoes, start=1):
            for problema in self._problemas_da_transicao(t):
                erros.append(f"transição {i} ({self.notacao(t)}): {problema}")
        return erros

    def _problemas_da_transicao(self, t) -> list[str]:
        """Problemas de UMA transição em relação a Q e Σ (regras comuns)."""
        problemas = []
        if t.origem not in self.Q:
            problemas.append(f"origem {t.origem} ∉ Q")
        if t.destino not in self.Q:
            problemas.append(f"destino {t.destino} ∉ Q")
        if t.simbolo != EPSILON and t.simbolo not in self.sigma:
            problemas.append(f"símbolo '{t.simbolo}' ∉ Σ ∪ {{ε}}")
        return problemas

    # ------------------------------------------------------- partes de cada modelo

    @abstractmethod
    def _construir_delta(self) -> dict:
        """Indexa a lista de transições num dicionário δ (formato depende do modelo)."""

    @abstractmethod
    def notacao(self, t) -> str:
        """Uma transição na notação δ do modelo (ex.: ``δ(q0, a) = q1``)."""

    @abstractmethod
    def executar(self, palavra: str) -> Resultado:
        """Simula M sobre a palavra e devolve aceita/rejeita, motivo e rastro."""

    # ------------------------------------------------------------------ utilidades

    def aceita(self, palavra: str) -> bool:
        """w ∈ L(M)?"""
        return self.executar(palavra).aceita

    def simbolo_fora_de_sigma(self, palavra: str) -> str | None:
        """Primeiro símbolo da palavra que não pertence a Σ, ou None se w ∈ Σ*."""
        for a in palavra:
            if a not in self.sigma:
                return a
        return None

    def definicao(self) -> tuple:
        """A definição formal como tupla, usada para comparar dois autômatos.

        δ entra como conjunto de transições: a ordem em que foram digitadas não
        muda o autômato.
        """
        return (self.tipo, self.Q, self.sigma, frozenset(self.transicoes), self.q0, self.F)

    def __eq__(self, outro: object) -> bool:
        if not isinstance(outro, Automato):
            return NotImplemented
        return self.definicao() == outro.definicao()

    __hash__ = None  # mutável por convenção (lista de transições): não vira chave de dict

    def __repr__(self) -> str:
        return f"<{self.tipo}: {len(self.Q)} estados, {len(self.transicoes)} transições>"


def validar_alfabeto(alfabeto, nome: str) -> list[str]:
    """Regras de um alfabeto (Σ ou Γ): ε não pertence a ele e cada símbolo tem 1 caractere."""
    erros = []
    if any(eh_epsilon(s) for s in alfabeto):
        erros.append(f"ε não pode pertencer a {nome}")
    for s in ordenar(alfabeto):
        if not eh_epsilon(s) and len(s) != 1:
            erros.append(f"o símbolo '{s}' de {nome} deve ter exatamente 1 caractere")
    return erros