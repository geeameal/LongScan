"""Generate the signed manifest from the actual tested release ZIP.

Run only in the protected publishing job. The raw Ed25519 private key is
received through a masked GitHub Actions secret; never print or persist it.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import sys

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from longscan import __version__, release_trust as trust


def main():
    root=Path(sys.argv[1])
    zip_path=root/"LongScan-Windows.zip"
    policy=json.loads(Path("release-policy.json").read_text(encoding="utf-8"))
    minimum=policy["minimum_supported_version"]
    secret=os.environ.get("LONGSCAN_SIGNING_PRIVATE_KEY","").strip()
    if not secret or not trust.PUBLISHER_PUBLIC_KEY:
        raise RuntimeError("Publisher signing key and pinned public key must be configured before publishing.")
    key=Ed25519PrivateKey.from_private_bytes(bytes.fromhex(secret))
    if key.public_key().public_bytes_raw().hex()!=trust.PUBLISHER_PUBLIC_KEY:
        raise RuntimeError("Signing key does not match the pinned publisher public key.")
    with zip_path.open("rb") as stream:
        digest=hashlib.file_digest(stream,"sha256").hexdigest()
    payload={"schema":trust.SCHEMA,"version":__version__,"minimum_supported_version":minimum,
             "asset":zip_path.name,"size":zip_path.stat().st_size,"sha256":digest}
    signature=base64.b64encode(key.sign(trust.canonical(payload))).decode("ascii")
    raw=json.dumps({"payload":payload,"signature":signature},indent=2).encode("utf-8")
    trust.verify_manifest(raw,__version__,zip_path.stat().st_size,digest)
    (root/trust.MANIFEST_NAME).write_bytes(raw)
    print("Publisher-signed release manifest verified.")


if __name__=="__main__":
    main()
