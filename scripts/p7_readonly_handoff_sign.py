"""Sign one ADR-0074 read-only handoff payload using an operator-held Ed25519 seed."""

from __future__ import annotations

import argparse
import base64
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from app.preparation.handoff import (
    HandoffPayload,
    append_signed_entry,
    read_manifest,
    sign_payload,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payload", required=True, type=Path)
    parser.add_argument("--private-key-file", required=True, type=Path)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()

    private_key_b64 = args.private_key_file.read_text(encoding="ascii").strip()
    seed = base64.b64decode(private_key_b64, validate=True)
    private_key = Ed25519PrivateKey.from_private_bytes(seed)
    public_key = private_key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    public_key_b64 = base64.b64encode(public_key).decode("ascii")

    payload = HandoffPayload.model_validate_json(args.payload.read_bytes())
    if args.manifest.exists():
        read_manifest(args.manifest, public_key_b64)
    entry = sign_payload(payload, private_key_b64)
    append_signed_entry(args.manifest, entry, public_key_b64)
    print(f"已签发只读交接条目：preparation_id={payload.preparation_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
