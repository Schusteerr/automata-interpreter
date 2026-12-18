"""Modo interativo: o usuário define o autômato respondendo perguntas no terminal.

Ordem das perguntas (seção 10 da arquitetura). Cada resposta é validada na hora
e, em caso de erro, a mesma pergunta é repetida:

 1. tipo (AFD / AFN / AP)
 2. estados
 3. alfabeto Σ
 4. (AP) alfabeto da pilha Γ, símbolo inicial Z0 (padrão Z) e modo de aceitação
 5. estado inicial
 6. estados finais
 7. quantidade x de transições
 8. transição i de x, mostrada em notação δ antes de seguir
 9. validação completa: definição formal e tabela δ
10. oferta para salvar em arquivo

As funções recebem ``perguntar`` (no lugar de ``input``) e ``mostrar`` (no lugar
de ``print``), para que os testes possam simular um usuário.
"""

from pathlib import Path

from automata_interpreter.cli import exibicao
from automata_interpreter.entrada.formato_txt import (
    COMENTARIO,
    FORMA_TRANSICAO_FINITA,
    FORMA_TRANSICAO_PILHA,
    MODOS_DE_ACEITACAO,
    ErroFormato,
    analisar_transicao,
    salvar_arquivo,
)
from automata_interpreter.nucleo.afd import AFD
from automata_interpreter.nucleo.afn import AFN
from automata_interpreter.nucleo.ap import AP, SIMBOLO_INICIAL_PADRAO, ModoAceitacao
from automata_interpreter.nucleo.automato import Automato, AutomatoInvalido, validar_alfabeto
from automata_interpreter.nucleo.simbolos import formatar_conjunto, normalizar_simbolo

TIPOS = {"AFD": AFD, "AFN": AFN, "AP": AP}
RESPOSTAS_SIM = {"s", "sim", "y", "yes"}
RESPOSTAS_NAO = {"n", "nao", "não", "no"}


class Conversa:
    """As duas pontas da conversa com o usuário: perguntar (entrada) e mostrar (saída)."""

    def __init__(self, perguntar=None, mostrar=None):
        # resolvidos na hora da chamada, para os testes poderem trocar input/print
        self.perguntar = perguntar or (lambda texto: input(texto))
        self.mostrar = mostrar or print

    def ate_ser_valida(self, pergunta: str, converter):
        """Repete a pergunta até ``converter(resposta)`` aceitar (não lançar ValueError)."""
        while True:
            resposta = self.perguntar(pergunta).strip()
            try:
                return converter(resposta)
            except ValueError as erro:
                self.mostrar(f"  erro: {erro}")

    def confirmar(self, pergunta: str, padrao: bool) -> bool:
        """Pergunta de sim/não; Enter vazio escolhe o padrão (mostrado em maiúscula)."""
        opcoes = "[S/n]" if padrao else "[s/N]"

        def converter(resposta: str) -> bool:
            resposta = resposta.lower()
            if not resposta:
                return padrao
            if resposta in RESPOSTAS_SIM:
                return True
            if resposta in RESPOSTAS_NAO:
                return False
            raise ValueError("responda s (sim) ou n (não)")

        return self.ate_ser_valida(f"{pergunta} {opcoes} ", converter)


# ====================================================================== perguntas


def criar_automato(conversa: Conversa) -> Automato:
    """Conduz as perguntas 1 a 9 e devolve o autômato (sempre válido)."""
    mostrar = conversa.mostrar
    mostrar("\n--- Criar autômato (Ctrl+C cancela) ---")

    tipo = conversa.ate_ser_valida("Tipo do autômato (AFD, AFN ou AP): ", _tipo)
    Q = conversa.ate_ser_valida("Estados, separados por espaço (ex.: q0 q1 q2): ", _estados)
    sigma = conversa.ate_ser_valida(
        "Alfabeto Σ, símbolos de 1 caractere separados por espaço (ex.: a b): ",
        lambda resposta: _alfabeto(resposta, "Σ"),
    )

    extras = {}
    if tipo == "AP":
        extras = _perguntas_do_ap(conversa)

    q0 = conversa.ate_ser_valida(
        f"Estado inicial ({' '.join(Q)}): ", lambda resposta: _um_estado(resposta, Q)
    )
    aviso = " (ignorado no modo pilha_vazia)" if extras.get("modo_aceitacao") == ModoAceitacao.PILHA_VAZIA else ""
    F = conversa.ate_ser_valida(
        f"Estados finais{aviso}, separados por espaço (Enter para nenhum): ",
        lambda resposta: _varios_estados(resposta, Q),
    )
    x = conversa.ate_ser_valida("Quantidade x de transições: ", _quantidade)

    def construir(transicoes: list) -> Automato:
        return TIPOS[tipo](Q=Q, sigma=sigma, transicoes=transicoes, q0=q0, F=F, **extras)

    transicoes = _perguntar_transicoes(conversa, tipo, x, construir)

    M = construir(transicoes)  # 9. validação completa (já garantida passo a passo)
    mostrar("\nAutômato válido.\n")
    mostrar(exibicao.descrever(M))
    return M


def _perguntas_do_ap(conversa: Conversa) -> dict:
    """Pergunta 4: Γ, Z0 (padrão Z, oferecendo incluí-lo em Γ) e o modo de aceitação."""
    gamma = conversa.ate_ser_valida(
        "Alfabeto da pilha Γ, símbolos de 1 caractere separados por espaço (ex.: A Z): ",
        lambda resposta: _alfabeto(resposta, "Γ"),
    )
    while True:
        Z0 = conversa.ate_ser_valida(
            f"Símbolo inicial da pilha Z0 [{SIMBOLO_INICIAL_PADRAO}]: ", simbolo_inicial
        )
        if Z0 in gamma:
            break
        if conversa.confirmar(f"Z0 = {Z0} ∉ Γ. Incluir {Z0} em Γ?", padrao=True):
            gamma.append(Z0)
            break
    modo = conversa.ate_ser_valida(
        f"Modo de aceitação ({' | '.join(MODOS_DE_ACEITACAO)}) [{ModoAceitacao.ESTADO_FINAL.value}]: ",
        modo_de_aceitacao,
    )
    return {"gamma": gamma, "Z0": Z0, "modo_aceitacao": modo}


def _perguntar_transicoes(conversa: Conversa, tipo: str, x: int, construir) -> list:
    """Pergunta 8: lê as x transições, validando cada uma junto com as anteriores.

    A validação reaproveita o ``validar()`` do próprio núcleo: monta o autômato
    com as transições digitadas até aqui. Como estados, Σ, q0 e F já foram
    conferidos, qualquer erro só pode vir da transição nova.
    """
    forma = FORMA_TRANSICAO_PILHA if tipo == "AP" else FORMA_TRANSICAO_FINITA
    if x:
        conversa.mostrar(f"Digite cada transição na forma: {forma}   (ε pode ser ε, eps ou λ)")
    transicoes: list = []
    for i in range(1, x + 1):

        def converter(resposta: str):
            t = analisar_transicao(tipo, resposta)
            try:
                parcial = construir(transicoes + [t])
            except AutomatoInvalido as erro:
                raise ValueError("\n         ".join(erro.erros)) from None
            return t, parcial.notacao(t)

        t, notacao = conversa.ate_ser_valida(f"Transição {i} de {x}: ", converter)
        transicoes.append(t)
        conversa.mostrar(f"  → {notacao}")
    return transicoes


# ============================================================ conversões/validações


def _tipo(resposta: str) -> str:
    tipo = resposta.upper()
    if tipo not in TIPOS:
        raise ValueError("o tipo deve ser AFD, AFN ou AP")
    return tipo


def _nomes(resposta: str, descricao: str) -> list[str]:
    nomes = list(dict.fromkeys(resposta.split()))  # sem repetidos, na ordem digitada
    for nome in nomes:
        if COMENTARIO in nome:
            raise ValueError(f"'{nome}': o caractere '#' é reservado para comentários no arquivo .txt")
    if not nomes:
        raise ValueError(f"informe pelo menos um {descricao}")
    return nomes


def _estados(resposta: str) -> list[str]:
    return _nomes(resposta, "estado")


def _alfabeto(resposta: str, nome: str) -> list[str]:
    simbolos = [normalizar_simbolo(s) for s in _nomes(resposta, "símbolo")]
    erros = validar_alfabeto(simbolos, nome)
    if erros:
        raise ValueError("; ".join(erros))
    return simbolos


def simbolo_inicial(resposta: str) -> str:
    """Z0 digitado (Enter = Z). Também usado pelo menu ao importar PDA do JFLAP."""
    if not resposta:
        return SIMBOLO_INICIAL_PADRAO
    simbolo = normalizar_simbolo(resposta)
    if len(simbolo) != 1 or COMENTARIO in simbolo:
        raise ValueError("Z0 deve ser um único símbolo de 1 caractere (diferente de ε e de #)")
    return simbolo


def modo_de_aceitacao(resposta: str) -> ModoAceitacao:
    """Modo digitado (Enter = estado_final). Também usado pelo menu ao importar PDA do JFLAP."""
    valor = resposta.lower().replace(" ", "_") or ModoAceitacao.ESTADO_FINAL.value
    if valor not in MODOS_DE_ACEITACAO:
        raise ValueError(f"use {', '.join(MODOS_DE_ACEITACAO)}")
    return ModoAceitacao(valor)


def _um_estado(resposta: str, Q: list[str]) -> str:
    partes = resposta.split()
    if len(partes) != 1:
        raise ValueError("informe exatamente um estado")
    if partes[0] not in Q:
        raise ValueError(f"{partes[0]} ∉ Q = {formatar_conjunto(Q)}")
    return partes[0]


def _varios_estados(resposta: str, Q: list[str]) -> list[str]:
    estados = list(dict.fromkeys(resposta.split()))
    fora = [q for q in estados if q not in Q]
    if fora:
        raise ValueError(f"{', '.join(fora)} ∉ Q = {formatar_conjunto(Q)}")
    return estados


def _quantidade(resposta: str) -> int:
    try:
        x = int(resposta)
    except ValueError:
        raise ValueError("digite um número inteiro (0 ou mais)") from None
    if x < 0:
        raise ValueError("a quantidade não pode ser negativa")
    return x


# ========================================================================= salvar


def oferecer_salvar(M: Automato, conversa: Conversa) -> Path | None:
    """Pergunta 10: oferece salvar M num arquivo .txt."""
    if not conversa.confirmar("\nSalvar em arquivo?", padrao=False):
        return None
    return salvar(M, conversa)


def salvar(M: Automato, conversa: Conversa, sugestao: str = "") -> Path | None:
    """Pergunta o nome do arquivo (confirmando antes de sobrescrever) e grava no formato .txt."""
    sugestao = sugestao or f"{M.tipo.lower()}_novo.txt"
    while True:
        nome = conversa.perguntar(f"Nome do arquivo [{sugestao}]: ").strip() or sugestao
        caminho = Path(nome)
        if not caminho.suffix:
            caminho = caminho.with_suffix(".txt")
        if caminho.suffix.lower() == ".jff":
            conversa.mostrar("  erro: o automata-interpreter só importa .jff; salve no formato .txt do projeto")
            continue
        if caminho.exists() and not conversa.confirmar(f"{caminho} já existe. Sobrescrever?", padrao=False):
            continue
        try:
            salvar_arquivo(M, caminho)
        except ErroFormato as erro:
            conversa.mostrar("  erro: " + "; ".join(erro.mensagens))
            return None
        except OSError as erro:
            conversa.mostrar(f"  erro ao gravar {caminho}: {erro.strerror or erro}")
            continue
        conversa.mostrar(f"Salvo em {caminho}")
        return caminho