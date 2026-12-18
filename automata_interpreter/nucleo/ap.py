"""Autômato com pilha (AP) não determinístico."""

from collections import deque
from enum import Enum

from automata_interpreter.nucleo.automato import Automato, validar_alfabeto
from automata_interpreter.nucleo.configuracao import ConfigPilha
from automata_interpreter.nucleo.resultado import Resultado
from automata_interpreter.nucleo.simbolos import EPSILON
from automata_interpreter.nucleo.transicao import TransicaoPilha


class ModoAceitacao(Enum):
    """Quando o AP aceita. Nos três modos a palavra precisa ter sido toda lida."""

    ESTADO_FINAL = "estado_final"  # estado ∈ F (padrão, como no JFLAP)
    PILHA_VAZIA = "pilha_vazia"  # pilha vazia (F é ignorado)
    AMBOS = "ambos"  # estado ∈ F E pilha vazia


SIMBOLO_INICIAL_PADRAO = "Z"
"""Z0 padrão, mesma convenção do JFLAP."""

LIMITE_CONFIGURACOES = 100_000
"""A busca desiste (INDETERMINADO) depois de visitar mais configurações que isso."""

FATOR_PILHA = 2
FOLGA_PILHA = 50
"""LIMITE_PILHA = FATOR_PILHA · |w| + FOLGA_PILHA = 2·|w| + 50."""

MAX_MAIS_PROFUNDAS = 3
"""Quantas configurações "mais avançadas" guardar para depurar uma rejeição."""


def limite_pilha(palavra: str, folga: int = FOLGA_PILHA) -> int:
    """Altura máxima de pilha explorada pela busca para a palavra w: 2·|w| + 50."""
    return FATOR_PILHA * len(palavra) + folga


class AP(Automato):
    """Autômato com pilha não determinístico M = (Q, Σ, Γ, δ, q0, Z0, F), com

        δ: Q × (Σ ∪ {ε}) × (Γ ∪ {ε}) → P(Q × Γ*)   (subconjuntos finitos).

    Atributos além dos do Automato:
        gamma           alfabeto da pilha Γ
        Z0              símbolo inicial da pilha (padrão Z), Z0 ∈ Γ
        modo_aceitacao  ESTADO_FINAL (padrão), PILHA_VAZIA ou AMBOS
    """

    tipo = "AP"

    def __init__(
        self,
        Q,
        sigma,
        gamma,
        transicoes,
        q0: str,
        Z0: str = SIMBOLO_INICIAL_PADRAO,
        F=(),
        modo_aceitacao: ModoAceitacao | str = ModoAceitacao.ESTADO_FINAL,
        limite_configuracoes: int = LIMITE_CONFIGURACOES,
        folga_pilha: int = FOLGA_PILHA,
    ):
        # atributos usados por validar(), que o construtor da base chama
        self.gamma = frozenset(gamma)
        self.Z0 = Z0
        self.modo_aceitacao = ModoAceitacao(modo_aceitacao)
        self.limite_configuracoes = limite_configuracoes
        self.folga_pilha = folga_pilha
        super().__init__(Q, sigma, transicoes, q0, F)

    # ------------------------------------------------------------------ definição

    def validar(self) -> list[str]:
        """Regras comuns + as do AP: ε ∉ Γ, símbolos de Γ com 1 caractere, Z0 ∈ Γ,
        desempilha ∈ Γ ∪ {ε} e todo símbolo de ``empilha`` ∈ Γ."""
        erros = super().validar()
        erros += validar_alfabeto(self.gamma, "Γ")
        if self.Z0 not in self.gamma:
            erros.append(f"símbolo inicial da pilha Z0 = {self.Z0 or 'ε'} ∉ Γ")
        for i, t in enumerate(self.transicoes, start=1):
            if t.desempilha != EPSILON and t.desempilha not in self.gamma:
                erros.append(f"transição {i} ({self.notacao(t)}): desempilha '{t.desempilha}' ∉ Γ ∪ {{ε}}")
            fora_de_gamma = sorted(set(X for X in t.empilha if X not in self.gamma))
            if fora_de_gamma:
                erros.append(
                    f"transição {i} ({self.notacao(t)}): empilha '{t.empilha}', "
                    f"mas {', '.join(fora_de_gamma)} ∉ Γ"
                )
        return erros

    def notacao(self, t: TransicaoPilha) -> str:
        return t.notacao()

    def _construir_delta(self) -> dict[tuple[str, str, str], frozenset[tuple[str, str]]]:
        """δ como dicionário (q, a, X) ↦ {(p, γ), ...}; a = "" e X = "" representam ε."""
        delta: dict[tuple[str, str, str], set[tuple[str, str]]] = {}
        for t in self.transicoes:
            delta.setdefault((t.origem, t.simbolo, t.desempilha), set()).add((t.destino, t.empilha))
        return {chave: frozenset(pares) for chave, pares in delta.items()}

    def definicao(self) -> tuple:
        return super().definicao() + (self.gamma, self.Z0, self.modo_aceitacao)

    # ------------------------------------------------------------------ simulação

    def passos(self, config: ConfigPilha) -> list[tuple[ConfigPilha, TransicaoPilha]]:
        """Relação de passo ⊢: todas as configurações alcançáveis em UM movimento,
        cada uma com a transição usada.

            (q, aw, Xβ) ⊢ (p, w, γβ)   se (p, γ) ∈ δ(q, a, X)

        - a ∈ Σ ∪ {ε}: com a = ε a transição não lê nada da palavra;
        - X ∈ Γ ∪ {ε}: com X = ε ela não consulta nem remove o topo, por isso
          pode disparar até com a pilha vazia.
        """
        leituras = [EPSILON] + ([config.restante[0]] if config.restante else [])
        topos = [EPSILON] + ([config.pilha[0]] if config.pilha else [])
        sucessores = []
        for a in leituras:
            for X in topos:
                for p, gama in sorted(self.delta.get((config.estado, a, X), ())):
                    resto_da_pilha = config.pilha[1:] if X != EPSILON else config.pilha
                    novo_restante = config.restante[1:] if a != EPSILON else config.restante
                    nova = ConfigPilha(p, novo_restante, tuple(gama) + resto_da_pilha)
                    sucessores.append((nova, TransicaoPilha(config.estado, a, X, p, gama)))
        return sucessores

    def eh_aceitacao(self, config: ConfigPilha) -> bool:
        """A configuração é de aceitação? A palavra tem de estar toda lida, e então:
        ESTADO_FINAL: q ∈ F;  PILHA_VAZIA: pilha = ε;  AMBOS: q ∈ F e pilha = ε."""
        if config.restante:
            return False
        match self.modo_aceitacao:
            case ModoAceitacao.ESTADO_FINAL:
                return config.estado in self.F
            case ModoAceitacao.PILHA_VAZIA:
                return not config.pilha
            case ModoAceitacao.AMBOS:
                return config.estado in self.F and not config.pilha
        raise ValueError(self.modo_aceitacao)

    def executar(self, palavra: str) -> Resultado:
        """Busca em largura (BFS) sobre o grafo de configurações, a partir de (q0, w, Z0).

        Por que BFS: acha o ramo de aceitação mais curto e não fica preso num ramo
        infinito (o que poderia acontecer numa busca em profundidade).
        Por que limites: transições ε que só empilham geram infinitas configurações.
        A busca ignora pilhas mais altas que 2·|w| + 50 e desiste depois de
        ``limite_configuracoes`` configurações. Se algum limite cortou a busca e
        nenhum ramo aceitou, a resposta é INDETERMINADO (não sabemos), e não REJEITA.
        """
        invalido = self.simbolo_fora_de_sigma(palavra)
        if invalido is not None:
            return Resultado(False, [], f"símbolo '{invalido}' ∉ Σ")

        altura_maxima = limite_pilha(palavra, self.folga_pilha)
        inicial = ConfigPilha(self.q0, palavra, (self.Z0,))
        fila = deque([inicial])
        # pai[c] = (configuração anterior, transição usada), para reconstruir o rastro.
        pai: dict[ConfigPilha, tuple[ConfigPilha, TransicaoPilha] | None] = {inicial: None}
        visitados = pai.keys()  # as chaves de pai SÃO o conjunto de visitados (visão sempre atualizada)
        cortou_pilha = False

        while fila:
            c = fila.popleft()
            if self.eh_aceitacao(c):
                return Resultado(
                    True, self._caminho_ate(c, pai), self._motivo_da_aceitacao(c), exploradas=len(visitados)
                )
            for proxima, transicao in self.passos(c):
                if proxima in visitados:
                    continue
                if len(proxima.pilha) > altura_maxima:
                    cortou_pilha = True
                    continue
                pai[proxima] = (c, transicao)  # marca como visitada e guarda de onde veio
                fila.append(proxima)
            if len(visitados) > self.limite_configuracoes:
                return self._sem_aceitacao(
                    pai, f"limite de busca atingido: mais de {self.limite_configuracoes} configurações", True
                )

        if cortou_pilha:
            return self._sem_aceitacao(
                pai, f"limite de busca atingido: a pilha passaria de {altura_maxima} símbolos", True
            )
        return self._sem_aceitacao(pai, f"nenhum ramo aceitou ({len(visitados)} configurações exploradas)", False)

    # ------------------------------------------------------------------ auxiliares

    @staticmethod
    def _caminho_ate(c: ConfigPilha, pai: dict) -> list[tuple[ConfigPilha, TransicaoPilha | None]]:
        """Reconstrói C0 ⊢ C1 ⊢ ... ⊢ c seguindo ``pai`` de trás para a frente.
        Cada item é (configuração, transição usada para chegar nela); C0 vem com None."""
        caminho = []
        while pai[c] is not None:
            anterior, transicao = pai[c]
            caminho.append((c, transicao))
            c = anterior
        caminho.append((c, None))
        caminho.reverse()
        return caminho

    def _motivo_da_aceitacao(self, c: ConfigPilha) -> str:
        match self.modo_aceitacao:
            case ModoAceitacao.ESTADO_FINAL:
                return f"palavra toda lida e {c.estado} ∈ F (aceitação por estado final)"
            case ModoAceitacao.PILHA_VAZIA:
                return f"palavra toda lida e pilha vazia em {c.estado} (aceitação por pilha vazia)"
            case _:
                return f"palavra toda lida, {c.estado} ∈ F e pilha vazia (aceitação por estado final e pilha vazia)"

    def _sem_aceitacao(self, pai: dict, motivo: str, indeterminado: bool) -> Resultado:
        """Rejeição (ou indeterminação) com dados para depurar: quantas configurações
        foram exploradas, as que mais avançaram na palavra e o caminho até a primeira delas."""
        menor_restante = min(len(c.restante) for c in pai)
        mais_profundas = [c for c in pai if len(c.restante) == menor_restante][:MAX_MAIS_PROFUNDAS]
        return Resultado(
            aceita=False,
            rastro=self._caminho_ate(mais_profundas[0], pai),
            motivo=motivo,
            indeterminado=indeterminado,
            exploradas=len(pai),
            mais_profundas=mais_profundas,
        )