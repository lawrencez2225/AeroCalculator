"""Opt-in resource lifecycle with verified, staged, app-owned installations."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from gas_turbine_cycle.mechanisms import HYCHEM_SHA256, HYCHEM_SOURCE_URL, default_mechanism_directory
from xfoil_mac.airfoils import DATABASE_SHA256, DATABASE_SOURCE, database_dir
from .core import file_hash, home, read, write


@dataclass(frozen=True)
class Asset:
    name: str
    about: str
    source: str
    sha: str


ASSETS = {
    "uiuc": Asset("UIUC Airfoil Coordinates",
                  "伊利诺伊大学 Michael S. Selig 的翼型坐标库。下载后可从库中导入 DAT。|"
                  "Airfoil coordinates curated by Michael S. Selig at UIUC. Import local DAT files after download.",
                  DATABASE_SOURCE, DATABASE_SHA256),
    "hychem": Asset("Stanford HyChem · Jet-A",
                    "A2 高温骨架机理，含 NOx。请阅读来源页的使用条款。应用已内置不含 NOx 的正十二烷机理。|"
                    "High-temperature A2 chemistry including NOx. Review the source terms. "
                    "The app includes n-dodecane chemistry without NOx.",
                    HYCHEM_SOURCE_URL, HYCHEM_SHA256)
}
MARKER = ".aerocalculator-install.json"


def directory(key, root=None):
    root = root or home()
    return {"uiuc": database_dir, "hychem": default_mechanism_directory}[key](root)


def _checked(key):
    root = directory(key)
    for d in (root, root.parent):
        if d.is_symlink() or d.is_junction():
            raise ValueError("拒绝链接目录 · Linked directories are unsupported")
    if not root.resolve().is_relative_to(home().resolve()):
        raise ValueError("Resource path outside application data")
    return root


def _files(root):
    hashes = {}
    for p in root.iterdir():
        if p.is_symlink() or p.is_junction() or not p.is_file():
            raise ValueError("Unexpected entry in resource folder")
        if p.name != MARKER:
            hashes[p.name] = file_hash(p)
    return hashes


def install(key):
    root = _checked(key)
    if root.exists():
        raise FileExistsError("目录已存在，未覆盖 · Existing folder preserved")
    root.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=root.parent, prefix="resource-") as temp:
        stage = Path(temp)
        if key == "uiuc":
            from xfoil_mac.airfoils import install_database
            install_database(stage)
        else:
            from gas_turbine_cycle.install_hychem import install_hychem
            install_hychem(stage)
        folder = directory(key, stage)
        write(folder/MARKER, {"owner": "AeroCalculator", "key":key,
                              "source_sha256": ASSETS[key].sha, "files":_files(folder)})
        if root.exists():
            raise FileExistsError(root)
        folder.rename(root)
    return root


def verify(key):
    root = _checked(key)
    marker = root / MARKER
    if marker.is_symlink() or not marker.is_file():
        raise ValueError("缺少安装记录，文件保留。|No ownership record. Files preserved.")
    data = read(marker)
    actual = _files(root)
    if (data.get("owner") != "AeroCalculator" or data.get("key") != key
        or data.get("source_sha256") != ASSETS[key].sha
        or data.get("files") != actual or not actual):
        raise ValueError("资源有改动，请检查目录。|Resource files changed. Inspect the folder.")
    return tuple(root / k for k in actual)


def remove(key):
    files = verify(key)
    root = _checked(key)
    for p in files:
        p.unlink()
    (root / MARKER).unlink()
    root.rmdir()
