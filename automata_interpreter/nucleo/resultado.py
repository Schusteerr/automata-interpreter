"""Resultado da execução de uma palavra num autômato."""

from dataclasses import dataclass, field

ACEITA = "ACEITA"
REJEITA = "REJEITA"
INDETERMINADO = "INDETERMINADO"


@dataclass
class Resultado:
    """O que a simulação devolve para uma palavra w.

    aceita         w ∈ L(M)?
    rastro         a sequência de configurações percorrida (C0 ⊢ C1 ⊢ ...).
    motivo         explicação curta: "terminou em q2 ∈ F", "símbolo 'c' ∉ Σ",
                   "sem transição δ(q1, b)", "limite de busca atingido"...
    indeterminado  True só no AP, quando a busca estoura um limite antes de decidir;
                   nesse caso a resposta não é "rejeita", é "não sei".

    Só o AP preenche os campos abaixo, que ajudam a depurar a busca:
    exploradas     quantas configurações a busca visitou;
    mais_profundas (quando não aceita) as configurações que mais avançaram na palavra.
    """

    aceita: bool
    rastro: list
    motivo: str
    indeterminado: bool = False
    exploradas: int = 0
    mais_profundas: list = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.indeterminado and self.aceita:
            raise ValueError("um resultado indeterminado não pode ser de aceitação")

    @property
    def veredito(self) -> str:
        """``ACEITA``, ``REJEITA`` ou ``INDETERMINADO``, como a CLI mostra."""
        if self.indeterminado:
            return INDETERMINADO
        return ACEITA if self.aceita else REJEITA