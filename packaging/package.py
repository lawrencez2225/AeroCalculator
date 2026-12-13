"""Freeze the desktop into a directory. Executed exclusively on hosted runners."""
from __future__ import annotations
from importlib.metadata import distribution, PackageNotFoundError
from pathlib import Path
import os
import platform
import plistlib
import re
import shutil
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/"build"
DIST=ROOT/"dist"
OUT=ROOT/"release"
WIN=sys.platform=="win32"
sys.path.insert(0,str(ROOT/"src"))
from aerocalc import __build__, __version__


def run(*args):
    print("+",*args,flush=True)
    subprocess.run(list(map(str,args)),cwd=ROOT,check=True)


def notices():
    dst=BUILD/"licenses"
    shutil.copytree(ROOT/"licenses",dst,dirs_exist_ok=True)
    for src in (ROOT/"LICENSE",ROOT/"native/GPL-2.0.txt",ROOT/"native/Library-GPL-2.0.txt",
                ROOT/"docs/SOURCES.md",ROOT/"native/README.md"):
        shutil.copyfile(src,dst/src.name)
    for name in ("LICENSE.txt","LICENSE","lib/python3.12/LICENSE.txt","Lib/LICENSE.txt"):
        p=Path(sys.base_prefix)/name
        if p.is_file():
            shutil.copyfile(p,dst/"CPython.txt")
            break
    else:
        from _sitebuiltins import _Printer
        license._Printer__setup()
        (dst/"CPython.txt").write_text("\n".join(license._Printer__lines),encoding="utf-8")
    packages="""cantera colorama contourpy CoolProp cycler fonttools kiwisolver matplotlib narwhals
        numpy packaging pandas pillow plotly pyparsing PySide6-Essentials python-dateutil
        ruamel.yaml shiboken6 tqdm typing_extensions tzdata pyinstaller""".split()
    lines=["Python "+platform.python_version()]
    for name in packages:
        try:
            d=distribution(name)
        except PackageNotFoundError:
            if name in ("tzdata","colorama","typing_extensions"):
                continue
            raise
        lines.append(f"{d.name} {d.version}    https://pypi.org/project/{d.name}/{d.version}/")
        for p in d.files or []:
            if re.search(r"licen[cs]e|copying|notice(?:\.txt)?$|copyright",p.name,re.I):
                if p.suffix in (".py",".pyi",".pyc",".pyd") or "Commercial" in p.name:
                    continue
                actual=Path(d.locate_file(p))
                if actual.is_file() and actual.stat().st_size < 8*1024**2:
                    target=dst/name/("-".join(part for part in p.parts if part not in (".","..")))
                    target.parent.mkdir(exist_ok=True)
                    shutil.copyfile(actual,target)
    (dst/"installed-versions.txt").write_text("\n".join(lines)+"\n",encoding="utf-8")
    shutil.copyfile(ROOT/"Third-Party-Notices.txt",dst/"Third-Party-Notices.txt")
    return dst


def make_icon():
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
    from PySide6.QtWidgets import QApplication
    from aerocalc.art import logo
    app=QApplication([])
    from PIL import Image
    src=BUILD/"icon.png"
    if not logo(1024).save(str(src)):
        raise RuntimeError("Qt icon rendering failed")
    target=BUILD/("AeroCalculator.ico" if WIN else "AeroCalculator.icns")
    with Image.open(src) as image:
        image.save(target)
    return target


def freeze():
    expected = "AMD64" if WIN else "arm64"
    if platform.machine().lower()!=expected.lower():
        raise RuntimeError(f"Expected {expected} runner")
    legal=notices()
    icon=make_icon()
    args=[sys.executable,"-m","PyInstaller","--noconfirm","--clean","--onedir",
          "--windowed","--noupx","--name","AeroCalculator","--icon",icon,
          "--paths",ROOT/"src","--specpath",BUILD,"--workpath",BUILD/"freeze",
          "--distpath",DIST,"--add-data",f"{legal}:licenses",
          "--add-data",f"{ROOT/'examples'}:examples",
          "--add-data",f"{ROOT/'resources/illustrations/*.png'}:resources/illustrations",
          "--add-data",f"{ROOT/'docs/USER_GUIDE.md'}:docs",
          "--add-data",f"{ROOT/'docs/ENGLISH.md'}:docs",
          "--collect-data","cantera","--collect-data","plotly",
          "--hidden-import","matplotlib.backends.backend_qtagg",
          "--hidden-import","matplotlib.backends.backend_svg","--hidden-import","matplotlib.backends.backend_pdf",
          "--hidden-import","matplotlib.backends.backend_agg","--hidden-import","matplotlib.backends.backend_mixed",
          "--hidden-import","PySide6.QtOpenGLWidgets","--hidden-import","PySide6.QtOpenGL",
          "--hidden-import","PySide6.QtSvg","--hidden-import","CoolProp.CoolProp"]
    # The compiled _cantera extension imports Python helpers dynamically.
    # In particular, omitting drawnetwork makes the fallback extension loader
    # look for the nonexistent C entry point PyInit_drawnetwork.
    for path in distribution("cantera").files or []:
        if path.parent.as_posix()=="cantera" and path.suffix==".py" and path.stem!="__init__":
            args.extend(["--hidden-import","cantera."+path.stem])
    for pkg in ("cantera","CoolProp","numpy","pandas","matplotlib","plotly","PySide6-Essentials"):
        args.extend(["--copy-metadata",pkg])
    for name in ("pytest","IPython","PySide6.QtWebEngineWidgets","PySide6.QtWebEngineCore","PyQt5",
                 "PyQt6","PySide2","tkinter","scipy","numpy.tests","pandas.tests","cantera.test",
                 "matplotlib.tests","notebook","streamlit"):
        args.extend(["--exclude-module",name])
    for binary in (BUILD/"solvers").iterdir():
        if binary.is_file():
            args.extend(["--add-binary",f"{binary}:solvers"])
    if WIN:
        args.extend(["--version-file",ROOT/"packaging/windows-version.txt"])
    else:
        args.extend(["--target-arch","arm64","--osx-bundle-identifier","org.aerocalculator.desktop"])
    run(*args,ROOT/"packaging/launcher.py")
    package=DIST/("AeroCalculator" if WIN else "AeroCalculator.app")
    compiled=[p.name for p in package.rglob("*") if p.is_file() and
              (p.suffix.lower()==".dll" or p.name.startswith("Qt")) and "qt" in p.name.lower()]
    print("Qt components",sorted(set(compiled))[:100],flush=True)
    if any("WebEngine" in name for name in compiled):
        raise RuntimeError("Unexpected web engine")
    if not (package/("_internal" if WIN else "Contents/Resources")/"licenses/LICENSE").is_file():
        raise RuntimeError("License files missing")
    return package


def windows(package):
    with zipfile.ZipFile(OUT/"AeroCalculator-Windows-x64-Portable.zip","w",
                         compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for f in sorted(package.rglob("*")):
            if f.is_file():
                z.write(f,f.relative_to(DIST).as_posix())
        z.writestr("AeroCalculator/portable.flag","AeroCalculator portable data root: AeroData\n")
    remove=[]
    dirs=[]
    for f in package.rglob("*"):
        # Uninstall only entries shipped in this package. Preserve user-added files.
        path=str(f.relative_to(package)).replace("$","$$")
        if f.is_dir():
            dirs.append(path)
        elif f.is_file():
            remove.append(f'Delete "$INSTDIR\\{path}"')
    for path in sorted(dirs,key=len,reverse=True):
        remove.append(f'RMDir "$INSTDIR\\{path}"')
    (BUILD/"remove.nsh").write_text("\n".join(remove),encoding="utf-8-sig")
    nsis=Path(os.environ["ProgramFiles(x86)"])/"NSIS/makensis.exe"
    if not nsis.is_file():
        nsis=shutil.which("makensis") or Path(os.environ["ProgramFiles"])/"NSIS/makensis.exe"
    run(nsis,"/V2",f"/DVERSION={__version__}",ROOT/"packaging/windows.nsi")


def macos(package):
    plist=package/"Contents/Info.plist"
    info=plistlib.loads(plist.read_bytes())
    info.update(CFBundleShortVersionString=__version__.split("-")[0],
                CFBundleVersion=str(__build__),CFBundleDisplayName="AeroCalculator",
                NSHighResolutionCapable=True,LSApplicationCategoryType="public.app-category.education")
    plist.write_bytes(plistlib.dumps(info))
    run("codesign","--force","--sign","-","--timestamp=none",package)
    run("codesign","--verify","--deep","--strict","--verbose=2",package)
    run("codesign","-dv","--verbose=2",package)
    binary=package/"Contents/MacOS/AeroCalculator"
    for file in [binary, *(package/"Contents/Frameworks/solvers").iterdir()]:
        run("lipo",file,"-verify_arch","arm64")
        deps=subprocess.check_output(["otool","-L",file],text=True)
        print(deps)
        if any(path in deps for path in ("/opt/homebrew","/usr/local","/opt/X11","/Library/Frameworks/Python")):
            raise RuntimeError("Unbundled external library")
    staging=BUILD/"dmg"
    staging.mkdir()
    run("ditto",package,staging/package.name)
    os.symlink("/Applications",staging/"Applications")
    run("hdiutil","create","-volname","AeroCalculator","-srcfolder",staging,
        "-ov","-format","UDZO","-fs","HFS+",OUT/"AeroCalculator-macOS-arm64.dmg")


if __name__=="__main__":
    OUT.mkdir(exist_ok=True)
    bundle=freeze()
    (windows if WIN else macos)(bundle)
    for f in OUT.iterdir():
        print(f.name,f.stat().st_size,"bytes")
