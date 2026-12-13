"""One numerical and persistence contract for both desktop modes."""
from __future__ import annotations

from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
import socket
import tempfile
import time
from typing import Callable

from . import __version__


def home() -> Path:
    if custom := os.environ.get("AEROCALCULATOR_HOME"):
        return Path(custom).resolve()
    binary = Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False) and (binary / "portable.flag").is_file():
        return binary / "AeroData"
    if sys.platform == "darwin":
        return Path.home() / "Library/Application Support/AeroCalculator"
    return Path(os.getenv("LOCALAPPDATA", Path.home())) / "AeroCalculator"


def setup_environment() -> Path:
    # Must run before Qt, matplotlib, subprocess workers and the mechanism loader.
    if os.environ.get("AEROCALCULATOR_TEST_OFFLINE")=="1":
        def block_network(event,args):
            if (event=="socket.connect" and args[0].family in (socket.AF_INET,socket.AF_INET6)
                    or event in ("socket.getaddrinfo","urllib.Request")):
                raise RuntimeError("Unexpected network access during the offline acceptance run")
        sys.addaudithook(block_network)
    path = home()
    path.mkdir(exist_ok=True, parents=True)
    os.environ["AEROCALCULATOR_HOME"] = str(path)
    for key, name in (("MPLCONFIGDIR", "cache/mpl"), ("XDG_CACHE_HOME", "cache"),
                      ("TEMP", "cache/tmp"), ("TMP", "cache/tmp"), ("TMPDIR", "cache/tmp")):
        folder = path / name
        folder.mkdir(exist_ok=True, parents=True)
        os.environ[key] = str(folder)
    tempfile.tempdir = os.environ["TMP"]
    os.environ["QT_DISABLE_SHADER_DISK_CACHE"] = "1"
    os.environ["QML_DISABLE_DISK_CACHE"] = "1"
    for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[key] = "1"
    return path


def assets() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parents[2]


def solvers() -> Path:
    if getattr(sys, "frozen", False):
        return assets() / "solvers"
    if "AEROCALCULATOR_SOLVERS" in os.environ:
        return Path(os.environ["AEROCALCULATOR_SOLVERS"]).resolve()
    if "AERO_DEV" in os.environ:
        return Path(os.environ["AERO_DEV"]) / "build/solvers"
    return Path(__file__).resolve().parents[2] / "build/solvers"


def solver(name: str) -> Path:
    exe = solvers() / (name + (".exe" if os.name == "nt" else ""))
    if not exe.is_file():
        raise FileNotFoundError(f"找不到求解器，请检查程序包 · Missing solver: {exe.name}")
    return exe


def plain(value):
    """Convert numpy scalars, NaNs, and dataclasses to strict inert JSON."""
    if is_dataclass(value):
        return plain(asdict(value))
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if hasattr(value, "tolist"):
        return plain(value.tolist())
    return value


def encode(value) -> str:
    return json.dumps(plain(value), ensure_ascii=False, allow_nan=False,
                      separators=(",", ":"), sort_keys=True)


def digest(value) -> str:
    return hashlib.sha256(encode(value).encode()).hexdigest()


def file_hash(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def write(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(encode(value).encode())
            f.flush()
            os.fsync(f.fileno())
            f.close()
            for attempt in range(5):
                try:
                    tmp.replace(path)
                    return
                except PermissionError:
                    if attempt == 4:
                        raise
                    time.sleep(0.04 * (attempt + 1))
        finally:
            f.close()
            tmp.unlink(missing_ok=True)


def read(path: Path, max_bytes=128 * 1024**2):
    if path.stat().st_size > max_bytes:
        raise ValueError("文件过大 · File too large")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def inside(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if (Path(relative).is_absolute() or not path.is_relative_to(root.resolve())
            or path == root.resolve()):
        raise ValueError("工程路径越界 · Path outside project")
    return path


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def tr(s, lang):
    if not isinstance(s, str) or "|" not in s or s.startswith("|"):
        return s
    return s.split("|", 1)[int(lang == "en")]


class Cancelled(Exception):
    pass


class Run:
    """Progress and checkpoint boundary. The worker owns only its run directory."""

    def __init__(self, root: Path, progress: Callable | None = None, event=None):
        self.root, self.send, self.event = root, progress, event
        self.root.mkdir(parents=True, exist_ok=True)
        self.result = {"version": __version__, "metrics": [], "charts": [],
                       "tables": {}, "notices": [], "warnings": []}
        self.last = 0

    def check(self):
        if self.event is not None and self.event.is_set():
            raise Cancelled()

    def progress(self, fraction, text):
        self.check()
        if self.send and (time.monotonic() - self.last > 0.12 or fraction >= 1):
            self.send(min(100, max(0, round(fraction * 100))), text)
            self.last = time.monotonic()

    def metric(self, name, value, unit=""):
        self.result["metrics"].append([name, value, unit])

    def lines(self, name, x, y, *series, **options):
        self.result["charts"].append({"name": name, "x": x, "y": y,
                                      "series": list(series), **options})

    def heat(self, name, x, y, xs, ys, z, unit):
        self.result["charts"].append(dict(name=name, x=x, y=y, xs=xs, ys=ys, z=z, unit=unit))

    def table(self, name, rows):
        self.result["tables"][name] = rows
        # Stable JSON hashes sort object keys. Keep the physical column
        # order separately so reopened tables still start with the case.
        self.result.setdefault("columns", {})[name] = list(dict.fromkeys(
            key for row in rows for key in row
        ))

    def warn(self, message):
        if message not in self.result["warnings"]:
            self.result["warnings"].append(message)

    def note(self, message):
        self.result["notices"].append(message)


def calculate(module, params, run):
    from .config import validate
    params = validate(module, params)
    run.result.update(module=module, inputs=params, created=now())
    run.progress(0, "准备计算|Preparing calculation")
    if module in ("airfoil", "wing"):
        from .aero import airfoil, wing
        (airfoil if module == "airfoil" else wing)(params, run)
    else:
        from .power import compute
        compute(module, params, run)
    run.check()
    result = plain(run.result)
    write(run.root / "result.json", result)
    run.progress(1, "计算完成|Complete")
    return result
