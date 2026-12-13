"""Compare the two new batch solvers to the original Apple Silicon executables."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import urllib.request

from aerocalc.config import defaults
from aerocalc.core import Run, calculate
from aerocalc.aero import section_point, wing_point, wing_config, validate_wing


def main():
    runtime = Path(sys.argv[1]).resolve()
    avl = runtime / "bin/avl-reference"
    payload = urllib.request.urlopen(
        "https://web.mit.edu/drela/Public/web/avl/avl3.40_execs/DARWINM1/avl",
        timeout=90).read(10*1024**2)
    if hashlib.sha256(payload).hexdigest() != "b893039ccd7d322d1c997ae7e694a854ff36b149ce45d8209d8a394b68ec0033":
        raise ValueError("AVL baseline checksum mismatch")
    avl.write_bytes(payload)
    avl.chmod(0o755)
    xfoil = runtime / "bin/xfoil"
    xfoil.chmod(0o755)
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        air = defaults("airfoil") | {"start": 0., "end": 0.}
        wing = defaults("wing") | {"study": "cl", "profile_drag": 0.}
        xf = calculate("airfoil", air, Run(root/"new-xf"))
        av = calculate("wing", wing, Run(root/"new-avl"))
        os.environ["DYLD_LIBRARY_PATH"] = str(runtime/"runtime/lib")
        os.environ["XLOCALEDIR"] = str(runtime/"runtime/share/X11/locale")
        os.environ["XCMSDB"] = str(runtime/"runtime/share/X11/Xcms.txt")
        check = Run(root/"old-xf")
        section = section_point(xfoil, check.root, air, 0., 1e6, .1, None, check)
        model = validate_wing(wing_config(wing))
        check = Run(root/"old-avl")
        original = wing_point(avl, check.root, model, model["cases"][0], check)
        for key, tol in (("CL", .0001), ("CD", .00001), ("CM", .0001)):
            a, b = section["row"][key], xf["tables"]["polar"][0][key]
            print(key, a, b)
            assert abs(a-b) <= tol + 1.e-12
        difference = max(abs(a[1]-b["Cp"]) for a,b in zip(section["cp"],xf["tables"]["pressure"],strict=True))
        print("Maximum |ΔCp|", difference)
        assert difference <= .0001
        for key,tol in (("CLtot", 1.e-4), ("CDind", 1.e-5), ("Alpha", 1.e-3), ("Cmtot", .0001)):
            a,b = original["row"][key], av["tables"]["wing"][0][key]
            print(key,a,b)
            assert abs(a-b) <= tol
        print("Checked all panels against original Apple Silicon binaries")


if __name__ == "__main__":
    main()
