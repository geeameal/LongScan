import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image

from longscan import naps2
from longscan.scanners import Scanner


class Naps2BridgeTests(unittest.TestCase):
    def test_discovery_parses_device_names(self):
        with patch.object(naps2, "_run", return_value="\ufeffDemo A\nDemo B\nDemo A\n\n") as run:
            devices = naps2.discover("path", "TWAIN")
        self.assertEqual([d.name for d in devices], ["Demo A", "Demo B"])
        self.assertEqual(devices[0].provider, "NAPS2 TWAIN (beta)")
        run.assert_called_once_with("path", ["--listdevices", "--driver", "twain"], timeout=30)

    def test_scan_uses_single_flatbed_pass_and_preserves_name(self):
        scanner = Scanner("Demo Brand (USB)", "NAPS2 TWAIN (beta)", "Demo Brand (USB)")
        captured = []
        def fake_run(_console, args, timeout):
            captured.append(args)
            Image.new("RGB", (250, 350), (190, 30, 70)).save(Path(args[args.index("-o")+1]))
            return ""
        with patch.object(naps2, "_run", side_effect=fake_run):
            image = naps2.scan("demo", scanner, 300, "8.5 × 11.7 in")
        args = captured[0]
        for flag, value in [("--device", scanner.identifier), ("--driver", "twain"),
                            ("--source", "glass"), ("--pagesize", "8.5x11.7in"),
                            ("--dpi", "300"), ("-n", "1")]:
            self.assertEqual(args[args.index(flag)+1], value)
        self.assertIn("--noprofile", args)
        self.assertEqual(image.getpixel((0,0)), (190,30,70))
        self.assertFalse(Path(args[args.index("-o")+1]).exists())

    def test_no_output_and_multiple_outputs_rejected(self):
        scanner = Scanner("Demo", "NAPS2 WIA (beta)", "Demo")
        with patch.object(naps2, "_run", return_value=""):
            with self.assertRaisesRegex(RuntimeError, "exactly one"):
                naps2.scan("demo",scanner,300,"A4 (210 × 297 mm)")
        def produce_two(_console, args, timeout):
            folder = Path(args[args.index("-o")+1]).parent
            for name in ("scan.1.png","scan.2.png"):
                Image.new("RGB",(10,10),"white").save(folder/name)
        with patch.object(naps2, "_run", side_effect=produce_two):
            with self.assertRaisesRegex(RuntimeError,"exactly one"):
                naps2.scan("demo",scanner,300,"A4 (210 × 297 mm)")

    def test_cli_process_error_and_timeout(self):
        with tempfile.TemporaryDirectory() as td:
            exe=Path(td)/naps2.EXE_NAME
            exe.touch()
            with patch.object(naps2.subprocess, "run", return_value=subprocess.CompletedProcess([],2,"","driver failed")) as runner:
                with self.assertRaisesRegex(RuntimeError,"driver failed"):
                    naps2._run(exe,["--listdevices","--driver","twain"],30)
                self.assertFalse(runner.call_args.kwargs["shell"])
                self.assertEqual(runner.call_args.args[0][0], str(exe.resolve()))
            with patch.object(naps2.subprocess,"run",side_effect=subprocess.TimeoutExpired("fake",30)):
                with self.assertRaisesRegex(RuntimeError,"did not finish"):
                    naps2._run(exe,["--listdevices"],30)

    def test_disallowed_console_path(self):
        with tempfile.TemporaryDirectory() as td:
            exe=Path(td)/"unknown.exe";exe.touch()
            with self.assertRaises(ValueError):
                naps2.validate_console(exe)

if __name__ == "__main__":
    unittest.main()
