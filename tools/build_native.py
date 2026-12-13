"""Build batch executables for the host. Run only on the build machines."""
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "native"
OUT = ROOT / "build" / "solvers"
MAC = sys.platform == "darwin"
WIN = os.name == "nt"


def run(*args, **options):
    subprocess.run(list(map(str, args)), check=True, **options)


def build(name):
    cc = os.environ.get("CC", "gcc")
    fc = os.environ.get("FC", "gfortran")
    source = SRC / name
    exe = OUT / (name + (".exe" if WIN else ""))
    flags = ["-O1", "-std=legacy", "-fallow-argument-mismatch",
             "-fno-align-commons", "-ffp-contract=off", "-w"]
    if name == "xfoil":
        flags += ["-fdefault-real-8"]
    links = ["-static"] if WIN else ["-static-libgfortran", "-static-libgcc"]
    with tempfile.TemporaryDirectory() as wd:
        files = [SRC / "headless.c", *source.glob("*.c")]
        run(cc, "-DUNDERSCORE", "-c", *files, cwd=wd)
        run(fc, *flags, "-c", *sorted(source.rglob("*.f")), cwd=wd)
        run(fc, *links, "-o", exe, *sorted(Path(wd).glob("*.o")), cwd=wd)
    if MAC:
        # Resolve any residual Homebrew references without requiring Homebrew
        # at runtime. The final app is re-signed by the packaging step.
        fix_links(exe, set())
    return exe


def fix_links(path, seen):
    if path in seen:
        return
    seen.add(path)
    info = subprocess.check_output(["otool", "-L", path], text=True)
    for row in info.splitlines()[1:]:
        dep = row.strip().split(" (")[0]
        if dep.startswith(("/usr/lib/", "/System/", "@loader_path/")):
            continue
        copy = path.parent / Path(dep).name
        if copy == path:
            run("install_name_tool", "-id", "@loader_path/" + copy.name, path)
            continue
        if not copy.exists():
            assert Path(dep).is_file(), dep
            shutil.copyfile(dep, copy)
        run("install_name_tool", "-change", dep, "@loader_path/" + copy.name, path)
        fix_links(copy, seen)
    run("codesign", "--force", "--sign", "-", path)


def smoke(solvers):
    with tempfile.TemporaryDirectory() as directory:
        wd = Path(directory)
        def execute(program, commands):
            completed = subprocess.run([program], cwd=wd, input=commands.encode(),
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                       timeout=60)
            if completed.returncode:
                raise RuntimeError(completed.stdout.decode(errors="replace")[-2000:])
            return completed.stdout

        xf = execute(solvers[0], "PLOP\nG\n\nNACA 2412\nPANE\nOPER\nVISC 1000000\n"
                     "MACH 0.1\nITER 200\nPACC\npolar.txt\n\nCSAV cp_sequence_\n"
                     "ASEQ 0 4 2\nPACC\n\nQUIT\n")
        print((wd / "polar.txt").read_text())
        assert len(list(wd.glob("cp_sequence_*"))) == 3, xf[-2000:]
        (wd / "wing.avl").write_text(
            "Reference\n0.1\n0 0 0\n8 1 8\n0.25 0 0\n0\nSURFACE\nWing\n12 1 24 1\n"
            "YDUPLICATE\n0\nSECTION\n0 0 0 1 0\nNACA\n0012\nSECTION\n0 4 0 1 -1\nNACA\n0012\n")
        av = execute(solvers[1], "LOAD wing.avl\nOPER\nM\nMN 0.1\nCD 0\n\nA C 0.5\nB B 0\n"
                    "X\nFT\ntotals.txt\nFS\nstrips.txt\nST\nstability.txt\n\nQUIT\n")
        totals = (wd / "totals.txt").read_text()
        print(totals)
        assert "CLtot" in totals and "0.5000" in totals, av[-2000:]


if __name__ == "__main__":
    print(platform.platform(), platform.machine(), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    smoke([build(n) for n in ("xfoil", "avl")])
