"""Engine entry point.

``python -m codelock.main --stdio`` starts the local JSON-RPC server used by
the IDE extension. Any other invocation forwards to the CLI.
"""

from __future__ import annotations

import sys

from codelock.cli.commands import main as cli_main
from codelock.ipc.server import EngineServer
from codelock.logging_config import configure_logging


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    if "--stdio" in args:
        configure_logging(diagnostic="--diagnostic" in args, stream=sys.stderr)
        EngineServer().serve_stdio()
        return
    cli_main(args)


if __name__ == "__main__":
    main()
