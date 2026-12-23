"""Publisher-signed release policy. The pinned public key contains no secret.

A manifest binds the minimum supported version to the exact release ZIP bytes.
The signing key is held outside the repository in a protected Actions secret.
"""
import base64
import hashlib
import json
import re

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

# The publisher supplies this public key before the signed bridge release.
PUBLISHER_PUBLIC_KEY = "09bf73262b1260ad014ff17f06ccc3fa644b46de4e3d6a6a20287759c0088e19"
MANIFEST_NAME = "LongScan-update.json"
SCHEMA = 1
SHA = re.compile(r"[0-9a-f]{64}")
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})")


def canonical(payload):
    return json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")


def verify_manifest(raw, version, size, digest, public_key=None):
    """Reject malformed or untrusted metadata before a scanning gate is applied."""
    key=PUBLISHER_PUBLIC_KEY if public_key is None else public_key
    if not SHA.fullmatch(key or ""):
        raise ValueError("A publisher public key is not configured.")
    try:
        doc=json.loads(raw)
        if type(doc) is not dict or set(doc)!={"payload","signature"}:
            raise ValueError("Unexpected signed manifest structure.")
        payload=doc["payload"]
        if type(payload) is not dict or set(payload)!={"schema","version","minimum_supported_version","asset","size","sha256"}:
            raise ValueError("Unexpected signed manifest payload.")
        signature=base64.b64decode(doc["signature"],validate=True)
        Ed25519PublicKey.from_public_bytes(bytes.fromhex(key)).verify(signature,canonical(payload))
        minimum=payload["minimum_supported_version"]
        if (type(payload["schema"]) is not int or payload["schema"]!=SCHEMA or
            payload["version"]!=version or payload["asset"]!="LongScan-Windows.zip" or
            type(payload["size"]) is not int or payload["size"]!=size or
            not isinstance(payload["sha256"],str) or not SHA.fullmatch(payload["sha256"]) or
            (digest is not None and digest!=payload["sha256"])):
            raise ValueError("Signed manifest does not match the release ZIP.")
        if not isinstance(minimum,str) or not VERSION.fullmatch(minimum) or not VERSION.fullmatch(version):
            raise ValueError("Invalid minimum supported version.")
        if tuple(map(int,minimum.split(".")))>tuple(map(int,version.split("."))):
            raise ValueError("Required version exceeds the release version.")
        return payload
    except (KeyError,TypeError,InvalidSignature,UnicodeError,ValueError) as exc:
        raise ValueError("Publisher signature or release policy could not be verified.") from exc
