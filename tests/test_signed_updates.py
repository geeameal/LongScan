import base64
import hashlib
import json
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from longscan import release_trust as trust, updates as u


class SignedUpdateTests(TestCase):
    def setUp(self):
        self.key=Ed25519PrivateKey.generate()
        self.pub=self.key.public_key().public_bytes_raw().hex()
        self.version="0.2.3"
        self.current="0.2.2"
        self.digest=hashlib.sha256(b"mock update").hexdigest()
        self.base=f"{u.RELEASES}/download/v{self.version}/"
        self.payload={"schema":1,"version":self.version,"minimum_supported_version":self.version,
                      "asset":u.ZIP_NAME,"size":11,"sha256":self.digest}
        self.metadata={"tag_name":"v"+self.version,"draft":False,"prerelease":False,
              "assets":[{"name":u.ZIP_NAME,"browser_download_url":self.base+u.ZIP_NAME,
                         "size":11,"digest":"sha256:"+self.digest},
                        {"name":u.HASH_NAME,"browser_download_url":self.base+u.HASH_NAME},
                        {"name":trust.MANIFEST_NAME,"browser_download_url":self.base+trust.MANIFEST_NAME}]}

    def manifest(self,payload=None,key=None):
        payload=self.payload if payload is None else payload
        key=self.key if key is None else key
        signature=base64.b64encode(key.sign(trust.canonical(payload))).decode()
        return json.dumps({"payload":payload,"signature":signature}).encode()

    def check(self,raw,metadata=None,rules=None):
        metadata=self.metadata if metadata is None else metadata
        with patch.object(trust,"PUBLISHER_PUBLIC_KEY",self.pub), patch.object(u,"_small_download",side_effect=[json.dumps(metadata).encode(),raw]):
            return u.check_update(self.current,rules=rules or u.Policy())

    def test_verified_mandatory_and_optional(self):
        release=self.check(self.manifest())
        self.assertTrue(release.signed)
        self.assertTrue(release.required)
        self.assertEqual(release.digest,self.digest)
        optional=self.check(self.manifest(dict(self.payload,minimum_supported_version=self.current)))
        self.assertTrue(optional.signed)
        self.assertFalse(optional.required)

    def test_tampered_manifest_and_forged_signature_rejected(self):
        doc=json.loads(self.manifest())
        doc["payload"]["minimum_supported_version"]="0.2.1"
        with self.assertRaisesRegex(ValueError,"publisher|Publisher"):
            self.check(json.dumps(doc).encode())
        with self.assertRaisesRegex(ValueError,"publisher|Publisher"):
            self.check(self.manifest(key=Ed25519PrivateKey.generate()))

    def test_version_size_digest_and_minimum_must_match(self):
        for field,value in [("version","0.2.4"),("size",13),("sha256","0"*64),
                            ("minimum_supported_version","0.2.9"),("minimum_supported_version","bogus")]:
            with self.subTest(field=field,value=value):
                with self.assertRaises(ValueError):
                    self.check(self.manifest(dict(self.payload,**{field:value})))

    def test_absent_manifest_is_not_a_mandatory_release(self):
        metadata=dict(self.metadata,assets=self.metadata["assets"][:2])
        with self.assertRaisesRegex(ValueError,"no trusted"):
            self.check(b"",metadata)

    def test_org_policy_prevents_unapproved_required_release(self):
        self.assertIsNone(self.check(b"",rules=u.Policy("disabled")))
        self.assertIsNone(self.check(b"",rules=u.Policy("manual",self.current)))

    def test_unsigned_release_cannot_install(self):
        release=u.parse_release(self.metadata,self.current)
        with TemporaryDirectory() as td, patch.object(u,"policy",return_value=u.Policy()):
            with self.assertRaisesRegex(ValueError,"publisher signature"):
                u.install_and_launch(release,self.current,Path(td)/"LongScan.exe",Path(td)/"state")

    def test_unconfigured_public_key_cannot_verify(self):
        with self.assertRaisesRegex(ValueError,"not configured"):
            trust.verify_manifest(self.manifest(),self.version,11,self.digest,public_key="")
