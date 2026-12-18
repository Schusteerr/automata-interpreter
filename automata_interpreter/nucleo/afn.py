"""Autômato finito não determinístico com transições ε (AFN-ε)."""

from automata_interpreter.nucleo.automato import Automato
from automata_interpreter.nucleo.configuracao import ConfigConjunto
from automata_interpreter.nucleo.resultado import Resultado
from automata_interpreter.nucleo.simbolos import EPSILON, formatar_conjunto, ordenar
from automata_interpreter.nucleo.transicao import TransicaoFinita


class AFN(Automato):
    """AFN com transições ε: M = (Q, Σ, δ, q0, F), com δ: Q × (Σ ∪ {ε}) → P(Q).

    δ(q, a) é um CONJUNTO de estados (possivelmente vazio) e δ(q, ε) diz para onde
    a máquina pode ir sem ler nada. A simulação é "em paralelo": em vez de
    escolher um caminho, acompanhamos o conjunto de TODOS os estados possíveis.
    """

    tipo = "AFN"

    def notacao(self, t: TransicaoFinita) -> str:
        return t.notacao(deterministica=False)

    def _construir_delta(self) -> dict[tuple[str, str], frozenset[str]]:
        """δ como dicionário (q, a) ↦ {p1, p2, ...}, com a = "" para ε. Par ausente = ∅."""
        delta: dict[tuple[str, str], set[str]] = {}
        for t in self.transicoes:
            delta.setdefault((t.origem, t.simbolo), set()).add(t.destino)
        return {chave: frozenset(destinos) for chave, destinos in delta.items()}

    def fecho_epsilon(self, conjunto) -> frozenset[str]:
        """E(S): os estados alcançáveis a partir de S usando SÓ transições ε
        (inclui os próprios estados de S, alcançados por zero transições).

        Definição: E(S) é o menor conjunto que contém S e satisfaz
            q ∈ E(S)  e  p ∈ δ(q, ε)   ⇒   p ∈ E(S).

        Busca em profundidade com pilha explícita. O conjunto de visitados
        garante o término mesmo com ciclos ε (q0 →ε q1 →ε q0).
        """
        visitados = set(conjunto)
        pilha = list(conjunto)
        while pilha:
            q = pilha.pop()
            for p in self.delta.get((q, EPSILON), frozenset()):
                if p not in visitados:
                    visitados.add(p)
                    pilha.append(p)
        return frozenset(visitados)

    def mover(self, conjunto, a: str) -> frozenset[str]:
        """mover(S, a) = ∪ δ(q, a) para q ∈ S: aonde S chega lendo exatamente o símbolo a."""
        destinos: set[str] = set()
        for q in conjunto:
            destinos |= self.delta.get((q, a), frozenset())
        return frozenset(destinos)

    def passo(self, config: ConfigConjunto) -> ConfigConjunto:
        """Relação de passo da simulação:   (S, aw) ⊢ (E(mover(S, a)), w)."""
        a = config.restante[0]
        return ConfigConjunto(self.fecho_epsilon(self.mover(config.estados, a)), config.restante[1:])

    def executar(self, palavra: str) -> Resultado:
        """Simula o AFN acompanhando o conjunto de estados ativos:

            atual ← E({q0})
            para cada símbolo a de w:  atual ← E(mover(atual, a))
            aceita  ⇔  atual ∩ F ≠ ∅

        Se o conjunto ficar vazio, nenhum caminho sobreviveu: rejeita cedo.
        """
        invalido = self.simbolo_fora_de_sigma(palavra)
        if invalido is not None:
            return Resultado(False, [], f"símbolo '{invalido}' ∉ Σ")

        config = ConfigConjunto(self.fecho_epsilon({self.q0}), palavra)
        rastro = [config]
        while config.restante:
            a = config.restante[0]
            config = self.passo(config)
            rastro.append(config)
            if not config.estados:
                lidos = len(palavra) - len(config.restante)
                return Resultado(False, rastro, f"nenhum estado ativo após ler '{a}' ({lidos}º símbolo)")

        finais = config.estados & self.F
        conjunto = formatar_conjunto(config.estados)
        if finais:
            return Resultado(True, rastro, f"terminou em {conjunto}, que contém {', '.join(ordenar(finais))} ∈ F")
        return Resultado(False, rastro, f"terminou em {conjunto}, nenhum deles ∈ F")