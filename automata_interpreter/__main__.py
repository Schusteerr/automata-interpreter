"""Permite executar o programa com ``python -m automata_interpreter``."""

import sys

from automata_interpreter.cli.menu import main

if __name__ == "__main__":
    sys.exit(main())