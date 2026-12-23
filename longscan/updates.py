"""Opt-in-to-install portable updates from the official LongScan releases.

Updates are installed side by side, not over running files. Existing portable
launchers from v0.1.5 onward follow the active version in LocalAppData.
New releases require an Ed25519-signed manifest binding the ZIP hash and minimum version.
"""
from dataclasses import dataclass, replace
from pathlib import Path
from contextlib import contextmanager
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

from . import release_trust as trust

REPO = "geeameal/LongScan"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES = f"https://github.com/{REPO}/releases"
ZIP_NAME = "LongScan-Windows.zip"
HASH_NAME = ZIP_NAME + ".sha256"
MAX_ZIP = 512 * 1024 * 1024
MAX_EXTRACTED = 2 * 1024 * 1024 * 1024
MAX_ENTRIES = 20000
MAX_METADATA = 1024 * 1024
ALLOWED_HOSTS = {"api.github.com", "github.com", "release-assets.githubusercontent.com",
                 "objects.githubusercontent.com", "github-releases.githubusercontent.com"}
_VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})")
_SHA = re.compile(r"[0-9a-fA-F]{64}")


def version_key(value):
    if not isinstance(value, str) or not _VERSION.fullmatch(value):
        raise ValueError("Invalid stable LongScan version.")
    return tuple(map(int, value.split(".")))


@dataclass(frozen=True)
class Release:
    version: str
    zip_url: str
    checksum_url: str
    size: int
    digest: str | None = None
    required: bool = False
    signed: bool = False


@dataclass(frozen=True)
class Policy:
    mode: str = "notify"  # notify, manual, disabled
    max_version: str | None = None


def portable_available():
    if sys.platform != "win32" or not getattr(sys, "frozen", False):
        return False
    # Do not launch per-user managed binaries from an elevated Windows process.
    try:
        import ctypes
        return not bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def data_root():
    value = os.environ.get("LOCALAPPDATA")
    if not value:
        raise RuntimeError("LOCALAPPDATA is unavailable; use a manually downloaded release.")
    return Path(value) / "LongScan"


def _read_json(path, default):
    try:
        with Path(path).open("r", encoding="utf-8-sig") as source:
            data = json.load(source)
        return data if isinstance(data, dict) else default
    except (OSError, ValueError, TypeError):
        return default


def _write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".state-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            json.dump(data, out, indent=2)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def policy(path=None):
    if path is None:
        base = os.environ.get("ProgramData") or os.environ.get("PROGRAMDATA")
        if not base:
            return Policy()
        path = Path(base) / "LongScan" / "update-policy.json"
    path = Path(path)
    if not path.exists():
        return Policy()
    raw = _read_json(path, None)
    # Fail closed if an administrator's policy exists but is invalid.
    if raw is None or raw.get("mode") not in ("notify", "manual", "disabled"):
        return Policy("disabled")
    maximum = raw.get("max_version")
    if maximum is not None:
        try:
            version_key(maximum)
        except ValueError:
            return Policy("disabled")
    return Policy(raw["mode"], maximum)


def settings(root):
    return _read_json(Path(root) / "update-settings.json", {})


def update_settings(root, **changes):
    data = settings(root)
    data.update(changes)
    _write_json(Path(root) / "update-settings.json", data)


def auto_due(root, now=None, *, startup=False):
    p = policy()
    data = settings(root)
    if p.mode != "notify":
        return False
    if startup:
        return True
    try:
        elapsed = (time.time() if now is None else now) - float(data.get("last_check", 0))
        return elapsed >= 86400 or elapsed < 0
    except (ValueError, TypeError):
        return True


def _safe_url(url):
    p = urllib.parse.urlsplit(url)
    if (p.scheme != "https" or p.hostname not in ALLOWED_HOSTS or p.username or
            p.password or p.port not in (None, 443)):
        raise ValueError("The update server returned an unexpected download address.")
    return url


class _GitHubRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, _safe_url(newurl))


def _open(url):
    req = urllib.request.Request(_safe_url(url), headers={
        "User-Agent": "LongScan-Windows-Updater",
        "Accept": "application/vnd.github+json" if url.startswith("https://api.github.com/") else "*/*"
    })
    return urllib.request.build_opener(_GitHubRedirect()).open(req, timeout=20)


def _small_download(url, maximum):
    with _open(url) as response:
        _safe_url(response.geturl())
        data = response.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError("The update response is unexpectedly large.")
    return data


def parse_release(data, current, rules=Policy()):
    version_key(current)
    if rules.mode == "disabled" or data.get("draft") or data.get("prerelease"):
        return None
    tag = data.get("tag_name", "")
    if not isinstance(tag, str) or not tag.startswith("v"):
        return None
    version = tag[1:]
    try:
        key = version_key(version)
    except ValueError:
        return None
    if key <= version_key(current) or (rules.max_version and key > version_key(rules.max_version)):
        return None
    assets = data.get("assets", [])
    if not isinstance(assets, list):
        raise ValueError("Invalid release assets.")
    def asset(name):
        matches = [a for a in assets if isinstance(a, dict) and a.get("name") == name]
        expected = f"{RELEASES}/download/{tag}/{name}"
        if len(matches) != 1 or matches[0].get("browser_download_url") != expected:
            raise ValueError("The official release is missing a required update asset.")
        return matches[0]
    z, h = asset(ZIP_NAME), asset(HASH_NAME)
    size = z.get("size")
    if type(size) is not int or not 0 < size <= MAX_ZIP:
        raise ValueError("Unexpected update package size.")
    digest = z.get("digest")
    if digest is not None:
        if not isinstance(digest, str) or not digest.startswith("sha256:") or not _SHA.fullmatch(digest[7:]):
            raise ValueError("Invalid GitHub asset digest.")
        digest = digest[7:].lower()
    return Release(version, z["browser_download_url"], h["browser_download_url"], size, digest)


def check_update(current, rules=None):
    rules = rules or policy()
    if rules.mode == "disabled":
        return None
    metadata=json.loads(_small_download(API, MAX_METADATA))
    release=parse_release(metadata,current,rules)
    if release is None:
        return None
    # Only the pinned publisher key authorizes future downloads and mandatory
    # policy. A missing/invalid manifest is a failed check, not a scan lock.
    manifest_url=f"{RELEASES}/download/v{release.version}/{trust.MANIFEST_NAME}"
    matches=[a for a in metadata.get("assets",[]) if isinstance(a,dict)
             and a.get("name")==trust.MANIFEST_NAME]
    if len(matches)!=1 or matches[0].get("browser_download_url")!=manifest_url:
        raise ValueError("This release has no trusted publisher-signed manifest.")
    payload=trust.verify_manifest(_small_download(manifest_url,16384),release.version,release.size,release.digest)
    required=version_key(current)<version_key(payload["minimum_supported_version"])
    return replace(release,digest=payload["sha256"],required=required,signed=True)


def download(release, target):
    # Reconstruct and validate the exact URLs: never execute arbitrary links.
    version_key(release.version)
    base = f"{RELEASES}/download/v{release.version}/"
    if release.zip_url != base + ZIP_NAME or release.checksum_url != base + HASH_NAME:
        raise ValueError("Not an official LongScan release.")
    checksum = _small_download(release.checksum_url, 4096).decode("ascii").strip()
    match = re.fullmatch(r"([0-9a-fA-F]{64})[ \t]+\*?LongScan-Windows\.zip", checksum)
    if not match:
        raise ValueError("The release checksum is missing or invalid.")
    expected = match.group(1).lower()
    if release.digest and release.digest != expected:
        raise ValueError("GitHub asset digest and published checksum disagree.")
    total, hasher = 0, hashlib.sha256()
    with _open(release.zip_url) as response, Path(target).open("xb") as out:
        _safe_url(response.geturl())
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > release.size or total > MAX_ZIP:
                raise ValueError("The download exceeds its published size.")
            hasher.update(chunk)
            out.write(chunk)
    if total != release.size or hasher.hexdigest() != expected:
        raise ValueError("The update download failed its SHA-256 or size verification.")
    return expected


_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1,10)),
             *(f"LPT{i}" for i in range(1,10))}


def _archive_parts(name):
    if "\\" in name or name.startswith("/") or ":" in name or "\x00" in name:
        raise ValueError("Unsafe path in the update ZIP.")
    parts = name.rstrip("/").split("/")
    if not parts or parts[0] != "LongScan":
        raise ValueError("Unexpected update ZIP folder layout.")
    for part in parts:
        if (part in ("", ".", "..") or part.rstrip(" .") != part or
                part.split(".")[0].upper() in _RESERVED or any(c in part for c in '<>"|?*') or
                any(ord(c) < 32 for c in part)):
            raise ValueError("Unsafe path in the update ZIP.")
    return parts


def extract_portable(archive, destination):
    """Extract only regular files and directories inside the LongScan folder."""
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        if len(entries) > MAX_ENTRIES or sum(i.file_size for i in entries) > MAX_EXTRACTED:
            raise ValueError("The update archive exceeds its extraction limits.")
        seen = set()
        for info in entries:
            parts = _archive_parts(info.filename)
            key = "/".join(p.casefold() for p in parts)
            if key in seen:
                raise ValueError("Duplicate path in the update ZIP.")
            seen.add(key)
            kind = stat.S_IFMT(info.external_attr >> 16)
            if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
                raise ValueError("Links and special files are not allowed in updates.")
            target = destination.joinpath(*parts)
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as source, target.open("xb") as dest:
                    shutil.copyfileobj(source, dest, length=1024 * 1024)
    folder = destination / "LongScan"
    if not (folder / "LongScan.exe").is_file() or not (folder / "_internal").is_dir():
        raise ValueError("The update is missing the portable application files.")
    return folder


def version_folder(root, version):
    version_key(version)
    return Path(root) / "versions" / version


def installed_exe(root, version):
    try:
        folder = version_folder(root, version)
    except ValueError:
        return None
    exe = folder / "LongScan.exe"
    if folder.is_symlink() or exe.is_symlink() or not exe.is_file() or not (folder / "_internal").is_dir():
        return None
    return exe


def active_state(root):
    return _read_json(Path(root) / "active-version.json", {})


def _activate(root, active, previous):
    version_key(active)
    if previous is not None:
        version_key(previous)
    _write_json(Path(root) / "active-version.json", {"active": active, "previous": previous})


@contextmanager
def _external_context():
    """Prevent PyInstaller's bundled DLL directory being inherited by a new version."""
    from .naps2 import _external_dll_context
    with _external_dll_context():
        yield


def _clean_env():
    env = os.environ.copy()
    frozen = getattr(sys, "_MEIPASS", None)
    if frozen:
        root = os.path.normcase(os.path.abspath(frozen))
        env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep)
            if p and not (os.path.normcase(os.path.abspath(p.strip('"'))) == root or
                         os.path.normcase(os.path.abspath(p.strip('"'))).startswith(root + os.sep)))
    # Tell a frozen child to use its own application runtime.
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


def smoke(exe, version):
    with _external_context():
        result = subprocess.run([str(exe), "--self-test", "--expected-version", version],
                                cwd=str(exe.parent), env=_clean_env(), timeout=90,
                                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, shell=False)
    if result.returncode:
        raise RuntimeError("The downloaded LongScan version failed its startup self-test.")


def launch(exe, bypass=False):
    args = [str(exe)]
    if bypass:
        args.append("--ignore-managed")
    with _external_context():
        process = subprocess.Popen(args, cwd=str(exe.parent), env=_clean_env(), shell=False,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL)
    # Immediate loader/process failures should not replace the working version.
    time.sleep(2)
    if process.poll() is not None:
        raise RuntimeError("The selected LongScan version closed during startup.")
    return process


def _baseline(root, current, current_exe):
    if installed_exe(root, current):
        return
    src = Path(current_exe).resolve()
    if src.name.lower() != "longscan.exe" or not src.is_file() or not (src.parent / "_internal").is_dir():
        raise ValueError("The running app is not a complete portable LongScan package.")
    versions = Path(root) / "versions"
    versions.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".baseline-", dir=versions) as td:
        stage = Path(td) / "LongScan"
        stage.mkdir()
        shutil.copy2(src, stage / "LongScan.exe")
        shutil.copytree(src.parent / "_internal", stage / "_internal")
        stage.rename(version_folder(root, current))


def _same_tree(a, b):
    def files(root):
        return {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()}
    aa, bb = files(a), files(b)
    if aa.keys() != bb.keys():
        return False
    for key in aa:
        if aa[key].stat().st_size != bb[key].stat().st_size:
            return False
        with aa[key].open("rb") as x, bb[key].open("rb") as y:
            if hashlib.file_digest(x, "sha256").digest() != hashlib.file_digest(y, "sha256").digest():
                return False
    return True


@contextmanager
def _installation_lock(root):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    # Windows file locks release on process exit, including a crash.
    if sys.platform == "win32":
        import msvcrt
        with (root / "update.lock").open("a+b") as handle:
            handle.seek(0, 2)
            if not handle.tell():
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError("Another LongScan update is in progress.") from exc
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
    else:
        yield


def install_and_launch(release, current, current_exe, root):
    rules = policy()
    if rules.mode == "disabled" or (rules.max_version and version_key(release.version) > version_key(rules.max_version)):
        raise RuntimeError("This update is restricted by the administrator's policy.")
    if not release.signed or not release.digest:
        raise ValueError("The release must have a verified publisher signature before installation.")
    if version_key(release.version) <= version_key(current):
        raise ValueError("Only a newer stable release can be installed.")
    with _installation_lock(root):
        versions = Path(root) / "versions"
        versions.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".update-", dir=versions) as td:
            td = Path(td)
            zip_path = td / ZIP_NAME
            download(release, zip_path)
            extracted = extract_portable(zip_path, td / "package")
            smoke(extracted / "LongScan.exe", release.version)
            target = version_folder(root, release.version)
            if target.exists():
                if not _same_tree(extracted, target):
                    raise RuntimeError("An existing version folder differs from the verified release. Contact your administrator.")
            else:
                extracted.rename(target)
            _baseline(root, current, current_exe)
        old = active_state(root)
        _activate(root, release.version, current)
        try:
            launch(installed_exe(root, release.version))
        except Exception:
            _write_json(Path(root) / "active-version.json", old)
            raise


def redirect_if_needed(current, current_exe, root):
    """Old updater-aware shortcuts follow the active release; manual newer copies don't downgrade."""
    rules = policy()
    if rules.mode == "disabled":
        return False
    old = active_state(root)
    active = old.get("active")
    exe = installed_exe(root, active)
    if exe is None or Path(current_exe).resolve() == exe.resolve():
        return False
    if rules.max_version and version_key(active) > version_key(rules.max_version):
        return False
    managed = Path(current_exe).resolve().parent.parent == (Path(root) / "versions").resolve()
    if not managed and version_key(active) <= version_key(current):
        return False
    try:
        launch(exe)
        return True
    except (OSError, RuntimeError):
        # The original portable copy remains usable if a new version fails.
        # Stop the redirect loop and keep all folders for manual recovery.
        _write_json(Path(root) / "active-version.json", {})
        return False
