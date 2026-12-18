"""Linha de comando do automata-interpreter.

    automata-interpreter                                   abre o menu
    automata-interpreter ARQUIVO                           abre o menu com o autômato já carregado
    automata-interpreter ARQUIVO palavra1 palavra2 ...     modo direto: uma linha por palavra
    automata-interpreter ARQUIVO aabb ab "" --rastro       idem, com a sequência de configurações
"""

import argparse
import sys
import textwrap
from pathlib import Path

from automata_interpreter.cli import exibicao
from automata_interpreter.entrada import interativo
from automata_interpreter.entrada.formato_txt import ErroFormato, ler_arquivo
from automata_interpreter.entrada.interativo import Conversa
from automata_interpreter.entrada.jff import ler_arquivo_jff
from automata_interpreter.nucleo.afn import AFN
from automata_interpreter.nucleo.ap import AP, SIMBOLO_INICIAL_PADRAO, ModoAceitacao
from automata_interpreter.nucleo.automato import Automato
from automata_interpreter.nucleo.conversao import afn_para_afd
from automata_interpreter.nucleo.resultado import ACEITA, INDETERMINADO, REJEITA, Resultado
from automata_interpreter.nucleo.simbolos import exibir, normalizar_palavra
from automata_interpreter.verificacao.comparar import N_PADRAO, comparar, formatar_relatorio
from automata_interpreter.verificacao.oraculo import disponivel

OPCOES = """\
1. Criar autômato (interativo)
2. Carregar de arquivo (.txt ou .jff)
3. Mostrar definição formal e tabela δ
4. Testar uma palavra (com rastro)
5. Testar várias palavras
6. Salvar autômato
7. Converter AFN → AFD (extra)
8. Verificar com automata-lib (oráculo, se instalada)
0. Sair"""


def main(argv: list[str] | None = None) -> int:
    """Ponto de entrada do comando ``automata-interpreter`` (e de ``python -m automata_interpreter``).
    Devolve o código de saída."""
    _usar_utf8()
    argumentos = _criar_parser().parse_intermixed_args(argv)

    M, origem = None, ""
    if argumentos.arquivo is not None:
        try:
            M = carregar(argumentos.arquivo)
        except (ErroFormato, OSError) as erro:
            print(f"Erro ao carregar {argumentos.arquivo}:\n{mensagem_de_erro(erro)}", file=sys.stderr)
            return 1
        origem = argumentos.arquivo
        if argumentos.palavras:  # modo direto
            print(f"Autômato: {origem} ({exibicao.resumo(M)})\n")
            palavras = [normalizar_palavra(p) for p in argumentos.palavras]
            print(executar_palavras(M, palavras, argumentos.rastro))
            return 0
    return Menu(automato=M, origem=origem).executar()


# ===================================================================== utilidades


def carregar(caminho: str | Path, **opcoes_do_pda) -> Automato:
    """Carrega um autômato: .jff (JFLAP) ou, qualquer outra extensão, o formato .txt do projeto."""
    if Path(caminho).suffix.lower() == ".jff":
        return ler_arquivo_jff(caminho, **opcoes_do_pda)
    return ler_arquivo(caminho)


def executar_palavras(M: Automato, palavras: list[str], com_rastro: bool) -> str:
    """Executa cada palavra e formata: uma linha por palavra e, se pedido, o rastro."""
    return formatar_resultados(M, [(w, M.executar(w)) for w in palavras], com_rastro)


def formatar_resultados(M: Automato, resultados: list[tuple[str, Resultado]], com_rastro: bool) -> str:
    largura = max(len(exibir(w)) for w, _ in resultados)
    blocos = []
    for w, resultado in resultados:
        bloco = exibicao.linha_resultado(w, resultado, largura)
        rastro = exibicao.rastro(M, resultado) if com_rastro else ""
        if rastro:
            bloco += "\n" + textwrap.indent(rastro, "    ")
        blocos.append(bloco)
    return ("\n\n" if com_rastro else "\n").join(blocos)


def mensagem_de_erro(erro: Exception) -> str:
    if isinstance(erro, FileNotFoundError):
        return "  arquivo não encontrado"
    if isinstance(erro, ErroFormato):
        return "\n".join(f"  - {m}" for m in erro.mensagens)
    if isinstance(erro, OSError):
        return f"  {erro.strerror or erro}"
    return f"  {erro}"


# ========================================================================== menu


class Menu:
    """Menu principal. Guarda o autômato atual e de onde ele veio."""

    def __init__(self, automato: Automato | None = None, origem: str = "", conversa: Conversa | None = None):
        self.automato = automato
        self.origem = origem
        self.conversa = conversa or Conversa()
        self.acoes = {
            "1": self.criar,
            "2": self.carregar,
            "3": self.mostrar_definicao,
            "4": self.testar_uma_palavra,
            "5": self.testar_varias_palavras,
            "6": self.salvar,
            "7": self.converter_afn_para_afd,
            "8": self.verificar_com_oraculo,
        }

    def mostrar(self, texto: str = "") -> None:
        self.conversa.mostrar(texto)

    def perguntar(self, texto: str) -> str:
        return self.conversa.perguntar(texto)

    def executar(self) -> int:
        """Laço do menu. Ctrl+C cancela a operação em andamento; no prompt principal, sai."""
        while True:
            self.mostrar(self._cabecalho())
            try:
                opcao = self.perguntar("Opção: ").strip()
            except (EOFError, KeyboardInterrupt):
                self.mostrar("\nAté mais!")
                return 0
            if opcao == "0":
                self.mostrar("Até mais!")
                return 0
            acao = self.acoes.get(opcao)
            if acao is None:
                self.mostrar("Opção inválida: digite um número de 0 a 8.")
                continue
            try:
                acao()
            except KeyboardInterrupt:
                self.mostrar("\n(operação cancelada)")
            except EOFError:
                self.mostrar("\nAté mais!")
                return 0

    def _cabecalho(self) -> str:
        atual = f"{self.origem} ({exibicao.resumo(self.automato)})" if self.automato else "nenhum"
        return f"\n=== automata-interpreter ===\nAutômato atual: {atual}\n\n{OPCOES}"

    def _tem_automato(self) -> bool:
        if self.automato is None:
            self.mostrar("Nenhum autômato carregado: use a opção 1 (criar) ou 2 (carregar) primeiro.")
            return False
        return True

    # ------------------------------------------------------------------ opções

    def criar(self) -> None:
        """1. Modo interativo do enunciado, terminando com a oferta de salvar."""
        M = interativo.criar_automato(self.conversa)
        self.automato, self.origem = M, "criado no modo interativo"
        caminho = interativo.oferecer_salvar(M, self.conversa)
        if caminho is not None:
            self.origem = str(caminho)

    def carregar(self) -> None:
        """2. Carrega .txt (formato do projeto) ou .jff (JFLAP)."""
        caminho = self.perguntar("Caminho do arquivo (.txt ou .jff): ").strip().strip('"')
        if not caminho:
            return
        try:
            M = carregar(caminho)
            if isinstance(M, AP) and Path(caminho).suffix.lower() == ".jff":
                M = self._ajustar_pda_do_jflap(caminho, M)
        except (ErroFormato, OSError) as erro:
            self.mostrar(f"Erro ao carregar {caminho}:\n{mensagem_de_erro(erro)}")
            return
        self.automato, self.origem = M, caminho
        self.mostrar(f"Carregado: {exibicao.resumo(M)}")

    def _ajustar_pda_do_jflap(self, caminho: str, M: AP) -> AP:
        """O .jff não guarda Z0 nem o modo de aceitação: oferece trocar os padrões do JFLAP."""
        self.mostrar(f"PDA do JFLAP: Z0 = {M.Z0} e aceitação {exibicao.DESCRICAO_DO_MODO[M.modo_aceitacao]}.")
        if self.conversa.confirmar("Manter esses padrões do JFLAP?", padrao=True):
            return M
        Z0 = self.conversa.ate_ser_valida(
            f"Símbolo inicial da pilha Z0 [{SIMBOLO_INICIAL_PADRAO}]: ", interativo.simbolo_inicial
        )
        modo = self.conversa.ate_ser_valida(
            f"Modo de aceitação (estado_final | pilha_vazia | ambos) [{ModoAceitacao.ESTADO_FINAL.value}]: ",
            interativo.modo_de_aceitacao,
        )
        return carregar(caminho, Z0=Z0, modo_aceitacao=modo)

    def mostrar_definicao(self) -> None:
        """3. Definição formal e tabela δ (ou lista de transições, no AP)."""
        if self._tem_automato():
            self.mostrar(exibicao.descrever(self.automato))

    def testar_uma_palavra(self) -> None:
        """4. Uma palavra, com o rastro completo."""
        if not self._tem_automato():
            return
        palavra = normalizar_palavra(self.perguntar("Palavra (ε, eps ou só Enter para a palavra vazia): "))
        self.mostrar(executar_palavras(self.automato, [palavra], com_rastro=True))

    def testar_varias_palavras(self) -> None:
        """5. Várias palavras de uma vez: veredito e motivo de cada uma, mais um resumo."""
        if not self._tem_automato():
            return
        texto = self.perguntar("Palavras separadas por espaço (use ε ou eps para a palavra vazia): ")
        palavras = [normalizar_palavra(p) for p in texto.split()]
        if not palavras:
            self.mostrar("Nenhuma palavra informada.")
            return
        resultados = [(w, self.automato.executar(w)) for w in palavras]
        self.mostrar(formatar_resultados(self.automato, resultados, com_rastro=False))
        contagem = {v: sum(r.veredito == v for _, r in resultados) for v in (ACEITA, REJEITA, INDETERMINADO)}
        resumo = f"{contagem[ACEITA]} aceita(s), {contagem[REJEITA]} rejeitada(s)"
        if contagem[INDETERMINADO]:
            resumo += f", {contagem[INDETERMINADO]} indeterminada(s)"
        self.mostrar(f"\nResumo: {resumo}")

    def salvar(self) -> None:
        """6. Grava o autômato atual no formato .txt do projeto."""
        if not self._tem_automato():
            return
        sugestao = self.origem if self.origem.lower().endswith(".txt") else ""
        caminho = interativo.salvar(self.automato, self.conversa, sugestao)
        if caminho is not None:
            self.origem = str(caminho)

    def converter_afn_para_afd(self) -> None:
        """7. (Extra) Construção de subconjuntos; oferece usar o AFD como autômato atual."""
        if not self._tem_automato():
            return
        if not isinstance(self.automato, AFN):
            self.mostrar(f"A conversão parte de um AFN, e o autômato atual é {self.automato.tipo}.")
            return
        afd = afn_para_afd(self.automato)
        self.mostrar("AFD equivalente pela construção de subconjuntos (cada estado é um conjunto de estados do AFN):\n")
        self.mostrar(exibicao.descrever(afd))
        if self.conversa.confirmar("\nUsar este AFD como autômato atual?", padrao=False):
            self.automato, self.origem = afd, f"AFD convertido de {self.origem}"

    def verificar_com_oraculo(self) -> None:
        """8. Compara o nosso motor com a automata-lib, se ela estiver instalada."""
        if not self._tem_automato():
            return
        if not disponivel():
            self.mostrar(
                "A automata-lib não está instalada. Ela é opcional, só para desenvolvimento:\n"
                "  pip install -r requirements-dev.txt"
            )
            return
        n = self.conversa.ate_ser_valida(f"Comprimento máximo N das palavras [{N_PADRAO}]: ", _comprimento)
        self.mostrar("Comparando...")
        self.mostrar(formatar_relatorio(comparar(self.automato, n)))


def _comprimento(resposta: str) -> int:
    if not resposta:
        return N_PADRAO
    if not resposta.isdigit():
        raise ValueError("digite um número inteiro (0 ou mais)")
    return int(resposta)


# ================================================================== argumentos/E-S


def _criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="automata-interpreter",
        description="automata-interpreter: interpretador de AFD, AFN-ε e autômato com pilha no terminal. "
        "Sem argumentos, abre o menu.",
        add_help=False,
    )
    posicionais = parser.add_argument_group("argumentos")
    posicionais.add_argument(
        "arquivo", nargs="?", help="autômato no formato .txt do projeto ou .jff do JFLAP"
    )
    posicionais.add_argument(
        "palavras", nargs="*", help='palavras a testar (modo direto); a palavra vazia pode ser "" ou ε'
    )
    opcoes = parser.add_argument_group("opções")
    opcoes.add_argument(
        "--rastro", action="store_true", help="mostra a sequência de configurações de cada palavra"
    )
    opcoes.add_argument("-h", "--help", action="help", help="mostra esta ajuda e sai")
    return parser


def _usar_utf8() -> None:
    """Garante UTF-8 na entrada e na saída.

    No console do Windows o Python já usa Unicode, mas quando a saída é
    redirecionada (pipe, arquivo) ele cai na codificação local (ex.: cp1252),
    que não tem ε, δ, ⊢... Nesse caso reconfiguramos para UTF-8.
    """
    for fluxo in (sys.stdout, sys.stderr, sys.stdin):
        codificacao = (getattr(fluxo, "encoding", None) or "").lower().replace("-", "")
        if codificacao != "utf8" and hasattr(fluxo, "reconfigure"):
            try:
                fluxo.reconfigure(encoding="utf-8")
            except (ValueError, OSError):
                pass