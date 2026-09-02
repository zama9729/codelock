"""Local JSON-RPC IPC over stdio. No network sockets."""

from __future__ import annotations

from codelock.ipc.protocol import PROTOCOL_NAME, decode_message, encode_error, encode_response
from codelock.ipc.server import EngineServer

__all__ = [
    "PROTOCOL_NAME",
    "EngineServer",
    "decode_message",
    "encode_error",
    "encode_response",
]
