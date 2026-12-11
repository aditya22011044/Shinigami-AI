from __future__ import annotations

import hashlib
import re
from pathlib import Path
from uuid import uuid4


SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(filename: str, max_length: int = 120) -> str:
    """Sanitize a user-supplied display filename, removing path components."""
    base = Path(filename or "upload.png").name
    cleaned = SAFE_FILENAME_RE.sub("_", base).strip("._")
    if not cleaned:
        cleaned = "upload.png"
    return cleaned[:max_length]


def compute_sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compute_sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def new_id(prefix: str = "") -> str:
    uid = uuid4().hex[:16]
    return f"{prefix}_{uid}" if prefix else uid


def is_path_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def sanitize_untrusted_text(value: str, max_length: int = 512) -> str:
    """Strip control characters and truncate untrusted metadata strings."""
    if not isinstance(value, str):
        value = str(value)
    cleaned = "".join(ch for ch in value if ch == "\n" or ch == "\t" or ord(ch) >= 32)
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length] + "..."
    return cleaned
