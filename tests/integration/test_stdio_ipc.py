from __future__ import annotations

from codelock.ipc.client import StdioClient
from tests.helpers import write_policy


def test_stdio_subprocess_round_trip(project, data_dir) -> None:
    write_policy(
        project,
        "version: 1\nrules:\n  - path: src/database/migrations/**\n    mode: block\n",
    )
    client = StdioClient.spawn(extra_env={"CODELOCK_DATA_DIR": str(data_dir)})
    try:
        ping = client.call("ping")
        assert ping["ok"] is True
        result = client.call(
            "evaluate",
            {
                "project_root": str(project),
                "path": "src/database/migrations/001.sql",
                "source": "cli",
            },
        )
        assert result["decision"] == "block"
    finally:
        client.close()
