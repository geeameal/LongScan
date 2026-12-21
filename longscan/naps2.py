"""Optional adapter to a separately installed NAPS2 Windows CLI.

LongScan doesn't ship, install, or update NAPS2. The user may opt into it
when the built-in WIA or eSCL backend cannot drive a scanner.
"""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
from contextlib import contextmanager

from PIL import Image, ImageOps
from .scanners import Scanner

DRIVERS = {"TWAIN": "twain", "WIA": "wia", "eSCL": "escl"}
AREAS = {
    "A4 (210 × 297 mm)": "a4",
    "8.5 × 11.7 in": "8.5x11.7in",
    "Letter (8.5 × 11 in)": "letter",
    "Legal (8.5 × 14 in)": "legal",
}
EXE_NAME = "NAPS2.Console.exe"

def validate_console(path):
    p = Path(path).expanduser().resolve()
    if p.name.casefold() != EXE_NAME.casefold() or not p.is_file():
        raise ValueError("Choose NAPS2.Console.exe from a trusted, installed NAPS2 folder.")
    return p

def find_console():
    """Only check conventional installed locations, not the current directory."""
    if sys.platform != "win32":
        return None
    for var in ("ProgramW6432", "ProgramFiles", "ProgramFiles(x86)"):
        parent = os.environ.get(var)
        if parent:
            candidate = Path(parent) / "NAPS2" / EXE_NAME
            if candidate.is_file():
                return candidate.resolve()
    local = os.environ.get("LOCALAPPDATA")
    if local:
        for folder in ("Programs/NAPS2", "NAPS2"):
            candidate = Path(local) / folder / EXE_NAME
            if candidate.is_file():
                return candidate.resolve()
    return None

@contextmanager
def _external_dll_context():
    """Do not make the frozen LongScan DLL directory inherited by NAPS2."""
    frozen_root = getattr(sys, "_MEIPASS", None)
    if sys.platform == "win32" and frozen_root:
        import ctypes
        kernel = ctypes.windll.kernel32
        kernel.SetDllDirectoryW.argtypes = [ctypes.c_wchar_p]
        if not kernel.SetDllDirectoryW(None):
            raise OSError("Could not prepare Windows DLL search path for the scanner bridge.")
        try:
            yield
        finally:
            kernel.SetDllDirectoryW(str(frozen_root))
    else:
        yield

def _run(path, arguments, timeout):
    console = validate_console(path)
    env = os.environ.copy()
    frozen_root = getattr(sys, "_MEIPASS", None)
    if frozen_root:
        root = os.path.normcase(os.path.abspath(frozen_root))
        candidates = env.get("PATH", "").split(os.pathsep)
        def outside(entry):
            value = os.path.normcase(os.path.abspath(entry.strip('"')))
            return value != root and not value.startswith(root + os.sep)
        env["PATH"] = os.pathsep.join(entry for entry in candidates if entry and outside(entry))
    # Never use a shell or concatenate a scanner name into a command string.
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    try:
        with _external_dll_context():
            result = subprocess.run(
                [str(console), *arguments], cwd=str(console.parent),
                env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8", errors="replace",
                timeout=timeout, creationflags=flags, shell=False
            )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("NAPS2 did not finish in time. Check its scanner driver and try importing a saved scan instead.") from exc
    if result.returncode:
        details = (result.stderr or result.stdout or "No error details returned.").strip()[-800:]
        raise RuntimeError(f"NAPS2 returned exit code {result.returncode}: {details}")
    return result.stdout

def discover(console, driver):
    if driver not in DRIVERS:
        raise ValueError("Select an available NAPS2 driver.")
    text = _run(console, ["--listdevices", "--driver", DRIVERS[driver]], timeout=30)
    names = []
    for line in text.splitlines():
        name = line.strip().lstrip("\ufeff")
        if name and name not in names:
            names.append(name)
    return [Scanner(name, f"NAPS2 {driver} (beta)", name) for name in names]

def scan(console, scanner, dpi, area):
    driver = next((key for key in DRIVERS if scanner.provider == f"NAPS2 {key} (beta)"), None)
    if driver is None or area not in AREAS:
        raise ValueError("Choose a valid NAPS2 scanner and flatbed scan area.")
    if int(dpi) not in (150, 200, 300, 400, 600):
        raise ValueError("Select a supported scan resolution.")
    with tempfile.TemporaryDirectory(prefix="longscan-naps2-") as td:
        path = Path(td) / "scan.png"
        _run(console, [
            "-o", str(path), "--noprofile", "--driver", DRIVERS[driver],
            "--device", scanner.identifier, "--source", "glass",
            "--dpi", str(int(dpi)), "--pagesize", AREAS[area], "--bitdepth", "color",
            "-n", "1", "--progress"
        ], timeout=180)
        # Accept one image only. Some CLI versions number the image output.
        images = sorted(Path(td).glob("*.png"))
        if len(images) != 1:
            raise RuntimeError("NAPS2 did not return exactly one scan. Select the flatbed and try again, or import a saved image.")
        with Image.open(images[0]) as image:
            return ImageOps.exif_transpose(image).convert("RGB")
