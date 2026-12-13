"""Run only the distributed packages on a hosted runner with developer paths removed."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"release"
TEST=Path(tempfile.mkdtemp(prefix="ac-check-"))
WINDOWS=sys.platform=="win32"
sys.path.insert(0,str(ROOT/"src"))
from aerocalc import __build__, __version__


def run(*args,**kwargs):
    print("+",*args,flush=True)
    subprocess.run(list(map(str,args)),check=True,timeout=1250,**kwargs)


def check(test, reason):
    if not test:
        raise RuntimeError(reason)


def exercise(exe,name,portable=False,deep=False):
    out=TEST/("测试 "+name)
    env=dict(os.environ)
    for k in list(env):
        if k.startswith(("PYTHON","CONDA","AEROCALCULATOR","QT_","DYLD_","MPL","UV_","_PYI","VIRTUAL_ENV")):
            env.pop(k,None)
    env["PATH"]=(os.environ["SystemRoot"]+r"\System32;"+os.environ["SystemRoot"] if WINDOWS else "/usr/bin:/bin")
    env["QT_QPA_PLATFORM"]="offscreen"
    env["AEROCALCULATOR_TEST_OFFLINE"]="1"
    if not portable:
        env["AEROCALCULATOR_HOME"]=str(TEST/("独立数据 "+name))
    args=[exe,"--self-test",out]
    if portable:
        args.append("--portable")
    if deep:
        args.append("--deep")
    try:
        run(*args,cwd=TEST,env=env)
    finally:
        if (out/"smoke.json").exists():
            report=json.loads((out/"smoke.json").read_text(encoding="utf-8"))
            print(report,flush=True)
            evidence=ROOT/"build"/"proof"/name
            evidence.mkdir(parents=True,exist_ok=True)
            for f in out.glob("*.png"):
                shutil.copyfile(f,evidence/f.name)
            shutil.copyfile(out/"smoke.json",evidence/"smoke.json")
        for failure in ("desktop.log","failure.log"):
            for path in TEST.rglob(failure):
                print(path.read_text(encoding="utf-8")[-5500:],flush=True)
    check(report["ok"] and report["frozen"],"Packaged smoke tests failed")
    check(report["version"]==__version__, "Wrong packaged application version")
    check(Path(report["solvers"]).resolve().is_relative_to(
          exe.parent.resolve() if WINDOWS else exe.parents[2].resolve()),"External solver directory")
    return out


def test_windows():
    import winreg
    key=r"Software\Microsoft\Windows\CurrentVersion\Uninstall\AeroCalculator"
    portable=TEST/"便携 app"
    with zipfile.ZipFile(OUT/"AeroCalculator-Windows-x64-Portable.zip") as z:
        check(z.testzip() is None,"CRC failure")
        z.extractall(portable)
    base=portable/"AeroCalculator"
    exercise(base/"AeroCalculator.exe","portable",True,True)
    check((base/"AeroData/library.sqlite3").is_file(),"Missing portable database")
    check((base/"AeroData/preferences.json").is_file(),"Missing portable preferences")
    setup=OUT/"AeroCalculator-Windows-x64-Setup.exe"
    destination=TEST/"用户程序 App"
    # NSIS consumes the entire unquoted remainder following /D=, including
    # spaces. Pass a Windows command line directly to CreateProcess, no shell.
    subprocess.run(f'"{setup}" /S /D={destination}',executable=str(setup),
                   check=True,shell=False,timeout=240)
    exe=destination/"AeroCalculator.exe"
    check(exe.is_file() and not (destination/"portable.flag").exists(),"Custom installation failed")
    check((destination/"_internal/licenses/Third-Party-Notices.txt").is_file(),"Notices missing")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key,0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as k:
        check(Path(winreg.QueryValueEx(k,"InstallLocation")[0])==destination,"Uninstall registration missing")
        check(winreg.QueryValueEx(k,"DisplayVersion")[0]==__version__,"Wrong installed Windows version")
    project=exercise(exe,"setup")/"中文 case.aero"
    before=hashlib.sha256(project.read_bytes()).hexdigest()
    personal=destination/"personal.aero"
    shutil.copyfile(project,personal)
    run(setup,"/S")
    check(exe.is_file(),"In-place reinstall failed")
    check(hashlib.sha256(personal.read_bytes()).hexdigest()==before,"In-place upgrade touched a project")
    run(destination/"Uninstall.exe","/S")
    for _ in range(100):
        if not exe.exists() and not (destination/"_internal").exists() and not (destination/"Uninstall.exe").exists():
            break
        time.sleep(.5)
    check(not exe.exists() and not (destination/"_internal").exists()
          and not (destination/"Uninstall.exe").exists(),"Uninstall did not remove program files")
    for f in (project,personal):
        check(hashlib.sha256(f.read_bytes()).hexdigest()==before,"Uninstall touched a project")
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key,0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY):
            raise RuntimeError("Uninstall key remains")
    except FileNotFoundError:
        pass
    print("Install, custom path, reinstall, uninstall and project preservation passed")


def test_macos():
    dmg=OUT/"AeroCalculator-macOS-arm64.dmg"
    run("hdiutil","verify",dmg)
    mount=TEST/"Mounted"
    run("hdiutil","attach",dmg,"-readonly","-nobrowse","-mountpoint",mount)
    app=TEST/"中文 Applications/AeroCalculator.app"
    try:
        check(os.readlink(mount/"Applications")=="/Applications","Missing Applications link")
        app.parent.mkdir()
        run("ditto",mount/app.name,app)
    finally:
        run("hdiutil","detach",mount)
    run("codesign","--verify","--deep","--strict",app)
    info=plistlib.loads((app/"Contents/Info.plist").read_bytes())
    check(info["CFBundleShortVersionString"]==__version__.split("-")[0] and
          info["CFBundleVersion"]==str(__build__),"Wrong Mac bundle version")
    check((app/"Contents/Resources/licenses/Third-Party-Notices.txt").is_file(),"Notices missing")
    project=exercise(app/"Contents/MacOS/AeroCalculator","macOS",deep=True)/"中文 case.aero"
    before=hashlib.sha256(project.read_bytes()).hexdigest()
    previous=TEST/"previous.app"
    app.rename(previous)
    run("ditto",ROOT/"dist"/app.name,app)
    run("codesign","--verify","--deep","--strict",app)
    check(app.resolve().is_relative_to(TEST.resolve()) and app.name=="AeroCalculator.app","Invalid app path")
    shutil.rmtree(app)
    check(not app.exists() and hashlib.sha256(project.read_bytes()).hexdigest()==before,"User data not preserved")
    print("Mounted, copied, verified, replaced and removed the arm64 app")


if __name__=="__main__":
    (test_windows if WINDOWS else test_macos)()
