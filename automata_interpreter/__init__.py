"""automata-interpreter: interpretador de autômatos (AFD, AFN-ε e AP) no terminal.

Organização do pacote:

- ``nucleo/``      representação, validação e simulação dos autômatos.
                   Usa SOMENTE a biblioteca padrão do Python.
- ``entrada/``     formato de arquivo do projeto, importação de .jff e modo interativo.
- ``cli/``         menu e exibição no terminal.
- ``verificacao/`` oráculo com a automata-lib: ÚNICO lugar onde ela pode aparecer,
                   e só para conferir as respostas do nosso motor.
"""

__version__ = "1.0.0"