"""In-process and subprocess JSON-RPC clients used by tests and the CLI helper."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from codelock.exceptions import EngineError
from codelock.ipc.protocol import decode_message, encode_request
from codelock.ipc.server import EngineServer


class InProcessClient:
    """Call the engine without spawning a child. Used by unit/integration tests."""

    def __init__(self, server: EngineServer | None = None) -> None:
        self.server = server or EngineServer()
        self._next_id = 1

    def call(self, method: str, params: dict[str, Any] | None = None) -> Any:
        request_id = self._next_id
        self._next_id += 1
        line = encode_request(request_id, method, params)
        response = json.loads(self.server.handle_line(line))
        if "error" in response:
            data = response["error"]
            raise EngineError(data.get("message", "Engine error."), technical_detail=str(data))
        return response.get("result")


class StdioClient:
    """Talk to a live ``python -m codelock.main --stdio`` child process."""

    def __init__(self, process: subprocess.Popen[str]) -> None:
        self._process = process
        self._next_id = 1

    @classmethod
    def spawn(cls, *, extra_env: dict[str, str] | None = None) -> StdioClient:
        import os

        repo_root = Path(__file__).resolve().parents[3]
        core_root = repo_root / "core"
        env = os.environ.copy()
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = str(core_root) + (os.pathsep + existing if existing else "")
        if extra_env:
            env.update(extra_env)
        process = subprocess.Popen(
            [sys.executable, "-m", "codelock.main", "--stdio"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
            cwd=str(repo_root),
        )
        return cls(process)

    def call(self, method: str, params: dict[str, Any] | None = None, timeout: float = 15.0) -> Any:
        if self._process.stdin is None or self._process.stdout is None:
            raise EngineError("Engine process pipes are unavailable.")
        request_id = self._next_id
        self._next_id += 1
        self._process.stdin.write(encode_request(request_id, method, params) + "\n")
        self._process.stdin.flush()
        line = self._process.stdout.readline()
        if not line:
            raise EngineError("Engine process closed the connection.")
        payload = decode_message(line)
        if "error" in payload:
            data = payload["error"]
            raise EngineError(
                data.get("message", "Engine error.") if isinstance(data, dict) else "Engine error.",
                technical_detail=str(data),
            )
        return payload.get("result")

    def close(self) -> None:
        if self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
