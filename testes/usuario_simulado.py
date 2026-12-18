"""Um "usuário" para os testes do modo interativo e do menu."""

from automata_interpreter.entrada.interativo import Conversa


class UsuarioSimulado:
    """Responde às perguntas com as respostas dadas, na ordem, e guarda tudo o que
    o programa mostrou. Quando as respostas acabam, simula o fim da entrada (EOF),
    como um Ctrl+Z/Ctrl+D no terminal."""

    def __init__(self, *respostas: str):
        self.respostas = list(respostas)
        self.linhas: list[str] = []

    def perguntar(self, texto: str) -> str:
        if not self.respostas:
            raise EOFError
        resposta = self.respostas.pop(0)
        self.linhas.append(f"{texto}{resposta}")
        return resposta

    def mostrar(self, texto: str = "") -> None:
        self.linhas.append(str(texto))

    def conversa(self) -> Conversa:
        return Conversa(self.perguntar, self.mostrar)

    @property
    def texto(self) -> str:
        return "\n".join(self.linhas)