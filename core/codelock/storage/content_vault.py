"""Encrypted-at-rest storage for protected file contents.

Plaintext source files are replaced with a stub after successful encryption.
Ciphertext lives under the workspace `.codelock/vault/` directory.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from codelock.exceptions import AuthenticationError, CodeLockError

_STUB_PREFIX = b"---CODELOCK-PROTECTED---\n"
_VAULT_DIR = "vault"
_INDEX_FILE = "content-index.json"
_BLOB_DIR = "blobs"


@dataclass(frozen=True)
class VaultRecord:
    relative_path: str
    vault_id: str
    lock_id: str
    nonce: str
    content_hash: str
    size: int

    def as_dict(self) -> dict[str, object]:
        return {
            "relative_path": self.relative_path,
            "vault_id": self.vault_id,
            "lock_id": self.lock_id,
            "nonce": self.nonce,
            "content_hash": self.content_hash,
            "size": self.size,
        }

    @classmethod
    def from_dict(cls, data: dict[str, object]) -> VaultRecord:
        return cls(
            relative_path=str(data["relative_path"]),
            vault_id=str(data["vault_id"]),
            lock_id=str(data["lock_id"]),
            nonce=str(data["nonce"]),
            content_hash=str(data["content_hash"]),
            size=int(data["size"]),
        )


class ContentVault:
    def __init__(self, project_root: Path) -> None:
        self._root = project_root.resolve()
        self._vault_root = self._root / ".codelock" / _VAULT_DIR
        self._blob_dir = self._vault_root / _BLOB_DIR
        self._index_path = self._vault_root / _INDEX_FILE

    def is_encrypted(self, relative_path: str) -> bool:
        return relative_path.replace("\\", "/") in self._load_index()

    def list_encrypted(self) -> list[VaultRecord]:
        return [VaultRecord.from_dict(item) for item in self._load_index().values()]

    def encrypt_resource(
        self,
        relative_path: str,
        *,
        password: str,
        lock_id: str,
        source_file: Path,
    ) -> VaultRecord:
        rel = relative_path.replace("\\", "/").lstrip("/")
        if not source_file.is_file():
            raise CodeLockError(f"Cannot protect missing file: {rel}")
        plaintext = source_file.read_bytes()
        if plaintext.startswith(_STUB_PREFIX):
            raise CodeLockError(f"File is already protected: {rel}")

        vault_id = secrets.token_hex(16)
        nonce = secrets.token_bytes(12)
        key = _derive_key(password, lock_id, rel)
        aes = AESGCM(key)
        associated = rel.encode("utf-8")
        ciphertext = aes.encrypt(nonce, plaintext, associated)

        roundtrip = aes.decrypt(nonce, ciphertext, associated)
        if roundtrip != plaintext:
            raise CodeLockError("Encryption verification failed. Original file was not modified.")

        digest = hashlib.sha256(plaintext).hexdigest()
        self._blob_dir.mkdir(parents=True, exist_ok=True)
        blob_path = self._blob_dir / f"{vault_id}.bin"
        backup_path = source_file.with_suffix(source_file.suffix + ".codelock-backup")

        try:
            with tempfile.NamedTemporaryFile(dir=self._blob_dir, delete=False) as tmp:
                tmp.write(ciphertext)
                tmp_path = Path(tmp.name)
            tmp_path.replace(blob_path)
            shutil.copy2(source_file, backup_path)
            stub = _STUB_PREFIX + f"vault_id={vault_id}\n".encode("utf-8")
            source_file.write_bytes(stub)
            record = VaultRecord(
                relative_path=rel,
                vault_id=vault_id,
                lock_id=lock_id,
                nonce=nonce.hex(),
                content_hash=digest,
                size=len(plaintext),
            )
            index = self._load_index()
            index[rel] = record.as_dict()
            self._save_index(index)
            if not self._verify_record(record, password):
                raise CodeLockError("Encrypted copy could not be verified.")
            backup_path.unlink(missing_ok=True)
            return record
        except Exception:
            if backup_path.is_file() and source_file.is_file():
                shutil.copy2(backup_path, source_file)
            blob_path.unlink(missing_ok=True)
            backup_path.unlink(missing_ok=True)
            raise

    def decrypt_resource(self, relative_path: str, *, password: str) -> bytes:
        rel = relative_path.replace("\\", "/").lstrip("/")
        record = self._get_record(rel)
        key = derive_content_key(password, record.lock_id, rel)
        return self.decrypt_resource_with_key(rel, record=record, key=key)

    def decrypt_resource_with_key(
        self,
        relative_path: str,
        *,
        key: bytes,
        record: VaultRecord | None = None,
    ) -> bytes:
        rel = relative_path.replace("\\", "/").lstrip("/")
        record = record or self._get_record(rel)
        aes = AESGCM(key)
        blob = (self._blob_dir / f"{record.vault_id}.bin").read_bytes()
        try:
            plaintext = aes.decrypt(bytes.fromhex(record.nonce), blob, rel.encode("utf-8"))
        except InvalidTag as exc:
            raise AuthenticationError("Incorrect password or corrupted protected content.") from exc
        if hashlib.sha256(plaintext).hexdigest() != record.content_hash:
            raise AuthenticationError("Protected content failed integrity verification.")
        return plaintext

    def restore_plaintext(self, relative_path: str, *, password: str, target: Path) -> None:
        rel = relative_path.replace("\\", "/").lstrip("/")
        plaintext = self.decrypt_resource(rel, password=password)
        record = self._get_record(rel)
        target.write_bytes(plaintext)
        (self._blob_dir / f"{record.vault_id}.bin").unlink(missing_ok=True)
        index = self._load_index()
        index.pop(rel, None)
        self._save_index(index)

    def _verify_record(self, record: VaultRecord, password: str) -> bool:
        try:
            plain = self.decrypt_resource(record.relative_path, password=password)
        except Exception:
            return False
        return hashlib.sha256(plain).hexdigest() == record.content_hash

    def _get_record(self, relative_path: str) -> VaultRecord:
        item = self._load_index().get(relative_path)
        if not item:
            raise CodeLockError("No encrypted content found for this resource.")
        return VaultRecord.from_dict(item)

    def _load_index(self) -> dict[str, dict[str, object]]:
        if not self._index_path.is_file():
            return {}
        try:
            data = json.loads(self._index_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(data, dict):
            return {}
        return {str(k): v for k, v in data.items() if isinstance(v, dict)}

    def _save_index(self, data: dict[str, dict[str, object]]) -> None:
        self._vault_root.mkdir(parents=True, exist_ok=True)
        self._index_path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")


def derive_content_key(password: str, lock_id: str, relative_path: str) -> bytes:
    return _derive_key(password, lock_id, relative_path)


def _derive_key(password: str, lock_id: str, relative_path: str) -> bytes:
    salt = hashlib.sha256(f"{lock_id}:{relative_path}".encode("utf-8")).digest()[:16]
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=200_000,
    )
    master = kdf.derive(password.encode("utf-8"))
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=b"codelock-content-v1",
    )
    return hkdf.derive(master)


def is_stub_file(path: Path) -> bool:
    try:
        head = path.read_bytes()[: len(_STUB_PREFIX)]
        return head == _STUB_PREFIX
    except OSError:
        return False
