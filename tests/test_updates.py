import hashlib
from dataclasses import replace
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from longscan import updates as u

VERSION = "0.1.6"
BASE = f"{u.RELEASES}/download/v{VERSION}/"

def metadata(size=100,digest=None):
    return {"tag_name":f"v{VERSION}","draft":False,"prerelease":False,
        "assets":[{"name":u.ZIP_NAME,"browser_download_url":BASE+u.ZIP_NAME,
                   "size":size,"digest":digest},
                  {"name":u.HASH_NAME,"browser_download_url":BASE+u.HASH_NAME,"size":90}]}

def archive(path, extra=None):
    with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("LongScan/LongScan.exe", b"example exe")
        z.writestr("LongScan/_internal/test.dll", b"library")
        if extra:
            z.writestr(extra,b"untrusted")
    return path

class Response(io.BytesIO):
    def __init__(self,data,url):
        super().__init__(data);self.url=url
    def geturl(self):return self.url

class UpdateTests(unittest.TestCase):
    def test_stable_numeric_versions(self):
        self.assertGreater(u.version_key("0.1.10"), u.version_key("0.1.9"))
        for bad in ("v0.1.5","0.1.5-beta","../0.1.5","0.01.5","0.1.5/evil",None):
            with self.assertRaises(ValueError):u.version_key(bad)
        self.assertIsNone(u.parse_release(metadata(),"0.1.6"))
        self.assertIsNone(u.parse_release(metadata(),"0.1.7"))
        data=metadata();data["prerelease"]=True
        self.assertIsNone(u.parse_release(data,"0.1.5"))

    def test_release_requires_exact_official_assets(self):
        data=metadata()
        self.assertEqual(u.parse_release(data,"0.1.5").version,VERSION)
        data["assets"][0]["browser_download_url"]="https://example.com/LongScan-Windows.zip"
        with self.assertRaisesRegex(ValueError,"required update asset"):
            u.parse_release(data,"0.1.5")
        for bad in ("http://github.com","https://evil.test","https://github.com.evil.test","https://github.com:123"):
            with self.assertRaises(ValueError): u._safe_url(bad)

    def test_administrator_policy(self):
        self.assertIsNone(u.parse_release(metadata(),"0.1.5",u.Policy("disabled")))
        self.assertIsNone(u.parse_release(metadata(),"0.1.5",u.Policy("manual","0.1.5")))
        self.assertEqual(u.parse_release(metadata(),"0.1.5",u.Policy("manual","0.1.6")).version,VERSION)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"policy.json"
            self.assertEqual(u.policy(p),u.Policy())
            p.write_text('{"mode":"manual","max_version":"0.1.6"}')
            self.assertEqual(u.policy(p),u.Policy("manual","0.1.6"))
            p.write_text("not json")
            self.assertEqual(u.policy(p).mode,"disabled")

    def test_download_accepts_correct_hash_and_rejects_corruption(self):
        payload=b"sample ZIP"
        digest=hashlib.sha256(payload).hexdigest()
        release=u.parse_release(metadata(len(payload),"sha256:"+digest),"0.1.5")
        checksum=(digest+"  "+u.ZIP_NAME+"\n").encode()
        with tempfile.TemporaryDirectory() as td:
            target=Path(td)/"test.zip"
            def download(url):
                return Response(checksum if url.endswith(".sha256") else payload,url)
            with patch.object(u,"_open",side_effect=download):
                self.assertEqual(u.download(release,target),digest)
            self.assertEqual(target.read_bytes(),payload)
            def corrupt(url):
                return Response(checksum if url.endswith(".sha256") else b"sample ZAP",url)
            with patch.object(u,"_open",side_effect=corrupt):
                with self.assertRaisesRegex(ValueError,"verification"):
                    u.download(release,Path(td)/"corrupt.zip")

    def test_archive_and_traversal_validation(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            source=archive(root/"good.zip")
            out=u.extract_portable(source,root/"extract")
            self.assertEqual((out/"LongScan.exe").read_bytes(),b"example exe")
            for i,bad in enumerate(("../escape","LongScan/../../escape","LongScan/_internal/evil:stream",
                                    "LongScan/_internal/CON.txt","LongScan\\..\\escape",
                                    "LongScan/_internal/Test.dll")):
                data=archive(root/f"bad{i}.zip",bad)
                with self.assertRaises(ValueError):
                    u.extract_portable(data,root/f"bad{i}")
            self.assertFalse((root/"escape").exists())

    def test_install_preserves_original_and_redirects(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/"state"
            original=Path(td)/"external"
            (original/"_internal").mkdir(parents=True)
            exe=original/"LongScan.exe";exe.write_bytes(b"original executable")
            (original/"_internal"/"data.dll").write_bytes(b"old library")
            (original/"important.pdf").write_bytes(b"my document")
            release=replace(u.parse_release(metadata(),"0.1.5"),signed=True,digest="0"*64)
            with patch.object(u,"download",side_effect=lambda release,dest:archive(dest)), \
                 patch.object(u,"smoke") as smoke, patch.object(u,"launch") as launch, \
                 patch.object(u,"policy",return_value=u.Policy()):
                u.install_and_launch(release,"0.1.5",exe,root)
                smoke.assert_called_once()
                self.assertEqual(u.active_state(root),{"active":VERSION,"previous":"0.1.5"})
                self.assertEqual(exe.read_bytes(),b"original executable")
                self.assertEqual((original/"important.pdf").read_bytes(),b"my document")
                self.assertFalse((u.version_folder(root,"0.1.5")/"important.pdf").exists())
                self.assertTrue(u.redirect_if_needed("0.1.5",exe,root))
                self.assertFalse(u.redirect_if_needed(VERSION,u.installed_exe(root,VERSION),root))
                self.assertEqual(launch.call_count,2)

    def test_failed_launch_preserves_active_state(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/"state"
            original=Path(td)/"external";(original/"_internal").mkdir(parents=True)
            exe=original/"LongScan.exe";exe.write_bytes(b"old")
            release=replace(u.parse_release(metadata(),"0.1.5"),signed=True,digest="0"*64)
            with patch.object(u,"download",side_effect=lambda r,dest:archive(dest)), \
                 patch.object(u,"smoke"),patch.object(u,"launch",side_effect=RuntimeError("closed")), \
                 patch.object(u,"policy",return_value=u.Policy()):
                with self.assertRaisesRegex(RuntimeError,"closed"):
                    u.install_and_launch(release,"0.1.5",exe,root)
                self.assertEqual(u.active_state(root),{})
                self.assertEqual(exe.read_bytes(),b"old")

    def test_failed_smoke_never_activates(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/"state"
            r=replace(u.parse_release(metadata(),"0.1.5"),signed=True,digest="0"*64)
            with patch.object(u,"download",side_effect=lambda r,dest:archive(dest)), \
                 patch.object(u,"smoke",side_effect=RuntimeError("bad executable")), \
                 patch.object(u,"launch") as launch,patch.object(u,"policy",return_value=u.Policy()):
                with self.assertRaisesRegex(RuntimeError,"bad executable"):
                    u.install_and_launch(r,"0.1.5",Path(td)/"old.exe",root)
                self.assertFalse(u.version_folder(root,VERSION).exists())
                self.assertEqual(u.active_state(root),{})
                launch.assert_not_called()

    def test_daily_check_settings(self):
        with tempfile.TemporaryDirectory() as td, patch.object(u,"policy",return_value=u.Policy()):
            u.update_settings(td,last_check=100)
            self.assertFalse(u.auto_due(td,now=200))
            self.assertTrue(u.auto_due(td,now=200,startup=True))
            self.assertTrue(u.auto_due(td,now=86501))
            u.update_settings(td,auto_check=False)
            # Legacy persisted preference is ignored in 0.2.2.
            self.assertTrue(u.auto_due(td,now=999999))
            self.assertTrue(u.auto_due(td,now=999999,startup=True))
            u.update_settings(td,auto_check=True)
            with patch.object(u,"policy",return_value=u.Policy("manual")):
                self.assertFalse(u.auto_due(td,now=999999,startup=True))

if __name__=="__main__":
    unittest.main()
