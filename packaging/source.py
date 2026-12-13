"""Produce a corresponding-source archive directly from the checked-out commit."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]
BUILD=ROOT/"build"
OUT=ROOT/"release"
PREFIX="AeroCalculator/"


def download(record):
    url=record["url"]
    name=url.rsplit("/",1)[-1]
    local=BUILD/name
    for base in ("https://download.qt.io/", "https://mirrors.dotsrc.org/qtproject/",
                 "https://qt.mirror.constant.com/", "https://download.qt.io/"):
        source=url.replace("https://download.qt.io/",base)
        try:
            with urllib.request.urlopen(source,timeout=110) as resp,local.open("wb") as stream:
                shutil.copyfileobj(resp,stream)
            with local.open("rb") as stream:
                if hashlib.file_digest(stream,"sha256").hexdigest()!=record["sha256"]:
                    raise ValueError("source checksum mismatch")
            print("Verified",name,flush=True)
            return local
        except (ValueError,OSError) as exc:
            print(source,exc,flush=True)
            time.sleep(1)
    raise RuntimeError("Could not fetch matching Qt source: "+name)


def main():
    BUILD.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)
    archive=BUILD/"repo.tar"
    subprocess.run(["git","archive","--format=tar","--prefix="+PREFIX,
                    "-o",str(archive),"HEAD"],cwd=ROOT,check=True)
    index=json.loads((ROOT/"packaging/qt-sources.json").read_text())
    with ThreadPoolExecutor(max_workers=4) as pool:
        libraries=list(pool.map(download,index.values()))
    with tarfile.open(archive) as git, tarfile.open(OUT/"AeroCalculator-Source.tar.gz","w:gz",compresslevel=2) as dest:
        for m in git:
            if any(p in Path(m.name).parts for p in (".local-dev","UserProjects",".git","AeroData")):
                raise RuntimeError("Unexpected private path in source tree")
            dest.addfile(m,git.extractfile(m) if m.isfile() else None)
        for file in libraries:
            dest.add(file,arcname=PREFIX+"corresponding-source/"+file.name,recursive=False)
        data=(subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT).strip()+b"\n")
        member=tarfile.TarInfo(PREFIX+"SOURCE-COMMIT")
        member.size=len(data)
        dest.addfile(member,BytesIO(data))
    shutil.copyfile(ROOT/"Third-Party-Notices.txt",OUT/"Third-Party-Notices.txt")
    with tarfile.open(OUT/"AeroCalculator-Source.tar.gz") as check:
        names=set(check.getnames())
        for f in ("LICENSE","native/headless.c","src/aerocalc/app.py","packaging/package.py","tools/build_native.py"):
            assert PREFIX+f in names
        assert sum("/corresponding-source/" in name for name in names)==len(index)


if __name__=="__main__":
    main()
