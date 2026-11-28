"""Shared integrity check for original-source readers."""

import hashlib
import re


class OriginalSourceDigestError(ValueError):
    """The requested digest is invalid or disagrees with the stored bytes."""


def require_source_digest(data: bytes, source_sha256: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{64}", source_sha256):
        raise OriginalSourceDigestError("original_source_digest_invalid")
    if hashlib.sha256(data).hexdigest() != source_sha256:
        raise OriginalSourceDigestError("original_source_hash_mismatch")
