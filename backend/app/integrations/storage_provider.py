from pathlib import Path
from typing import Protocol
from uuid import uuid4


class StorageProvider(Protocol):
    def save(self, filename: str, content: bytes) -> str: ...

    def delete(self, storage_path: str) -> None: ...


class LocalStorageProvider:
    """Development storage implementation; replace with an S3 provider in deployment."""

    def __init__(self, root_dir: str) -> None:
        self.root_dir = Path(root_dir).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def save(self, filename: str, content: bytes) -> str:
        safe_name = Path(filename).name
        if not safe_name:
            raise ValueError("Filename is required.")
        destination = self.root_dir / f"{uuid4()}_{safe_name}"
        destination.write_bytes(content)
        return str(destination)

    def delete(self, storage_path: str) -> None:
        path = Path(storage_path).resolve()
        if self.root_dir not in path.parents:
            raise ValueError("Refusing to delete outside the configured storage directory.")
        if path.exists():
            path.unlink()
