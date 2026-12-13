"""Release gate for the five payload files and checksums."""
from pathlib import Path
import hashlib
import sys
import tarfile
import zipfile

NAMES={"AeroCalculator-Windows-x64-Setup.exe","AeroCalculator-Windows-x64-Portable.zip",
       "AeroCalculator-macOS-arm64.dmg","AeroCalculator-Source.tar.gz","Third-Party-Notices.txt"}


def check(folder):
    if {p.name for p in folder.iterdir()} != NAMES:
        raise ValueError("Missing or unexpected release assets")
    hashes=[]
    for file in sorted(folder.iterdir()):
        if file.stat().st_size<1000:
            raise ValueError("Truncated file "+file.name)
        with file.open("rb") as stream:
            hashes.append(hashlib.file_digest(stream,"sha256").hexdigest()+"  "+file.name)
        if file.suffix==".zip":
            with zipfile.ZipFile(file) as archive:
                if archive.testzip() is not None:
                    raise ValueError("Broken portable package")
                files=set(archive.namelist())
                for rel in ("portable.flag","AeroCalculator.exe","_internal/solvers/xfoil.exe",
                            "_internal/solvers/avl.exe","_internal/licenses/LICENSE"):
                    if "AeroCalculator/"+rel not in files:
                        raise ValueError("Portable file missing: "+rel)
                if any("/AeroData/" in name or "coord_seligFmt" in name or "A2NOx_skeletal." in name for name in files):
                    raise ValueError("Unexpected data in portable package")
        if file.name.endswith(".tar.gz"):
            with tarfile.open(file) as tar:
                source=tar.extractfile("AeroCalculator/SOURCE-COMMIT").read().strip().decode()
            if len(sys.argv)>1 and source!=sys.argv[1]:
                raise ValueError("Source revision mismatch")
    (folder/"SHA256SUMS.txt").write_text("\n".join(hashes)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    check(Path("release"))
