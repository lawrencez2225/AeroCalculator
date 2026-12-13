"""Strip integration using each strip's own lift, chord, and normalized section."""
from __future__ import annotations

import math
import numpy as np
from xfoil_mac.naca import parse_naca
from .aero import Points, section_point, section_profile
from .config import defaults
from .core import digest


def strip_section(surface, reflected, strip):
    """Interpolate in the YZ plane, including vertical tails and mirrored panels."""
    y = strip["Yle"] * (-1 if reflected else 1)
    z = strip["Zle"]
    sections = surface["sections"]
    nearest = None
    for a, b in zip(sections, sections[1:]):
        dy, dz = b["y"] - a["y"], b["z"] - a["z"]
        length2 = dy*dy + dz*dz
        if length2 <= 0:
            raise ValueError("Degenerate section interval")
        t = ((y-a["y"])*dy + (z-a["z"])*dz) / length2
        t = max(0., min(1., t))
        distance = math.hypot(y-(a["y"]+t*dy), z-(a["z"]+t*dz))
        if nearest is None or distance < nearest[0]:
            nearest = (distance, a, b, t)
    if nearest is None or nearest[0] > 0.0002:
        raise ValueError("Strip outside section interpolation range")
    _, a, b, t = nearest
    if "naca" in a and a["naca"] == b.get("naca"):
        return {"naca": str(a["naca"])}
    if "coordinates" in a and np.array_equal(a["coordinates"], b.get("coordinates")):
        return {"coordinates": a["coordinates"]}
    # Use corresponding mean-line stations, even when only one section has
    # a sharp, logarithmic 6-series tail and the other comes from a DAT.
    sections = [parse_naca(str(s["naca"])) for s in (a,b) if "naca" in s]
    singular = any(s.singular_tail for s in sections)
    samples = 201 if any(s.family != "4" for s in sections) else 81
    start,end = (section_profile(s, samples, singular_tail=singular) for s in (a,b))
    return {"coordinates": ((1-t)*start + t*end).tolist()}


def section_drag(exe, folder, p, reynolds, mach, target, run):
    def solve(subdir, cl):
        location = folder / subdir
        location.mkdir()
        return section_point(exe, location, p, 0., reynolds, mach, cl, run)["row"]

    try:
        row = solve("target", target)
        return dict(row, method="direct")
    except ValueError as exc:
        if str(exc) != "NO_CONVERGED_POLAR":
            raise
    # Only a missing polar point may be bridged, only between two
    # unflagged nearby solutions on an increasing lift branch.
    sides = []
    for sign, name in ((-1, "lower"), (1, "upper")):
        for step in (.01, .02):
            try:
                row = solve(f"{name}-{int(step*100)}", target + sign*step)
            except ValueError as exc:
                if str(exc) != "NO_CONVERGED_POLAR":
                    raise
                continue
            if row["status"] != "ok":
                raise ValueError("FLAGGED_SECTION_NEIGHBOR")
            sides.append(row)
            break
        else:
            raise ValueError("NO_CONVERGED_BRACKET")
    a, b = sides
    if not (a["CL"] < target < b["CL"] and 0 < b["alpha"] - a["alpha"] <= 1):
        raise ValueError("AMBIGUOUS_SECTION_BRANCH")
    fraction = (target - a["CL"]) / (b["CL"] - a["CL"])
    return dict(CD=a["CD"] + fraction*(b["CD"] - a["CD"]), status="ok",
                method="interpolated", bracket=[a["CL"], b["CL"]])


def integrate(config, re_ref, cases, loads, run):
    """Never sum a subset of strips as if it covered the entire surface."""
    surfaces = [(s, reflected) for s in config["surfaces"]
                for reflected in ([False, True] if s["mirror"] else [False])]
    ref = config["reference"]
    strips_per_case = sum(surface["span_panels"] for surface, _ in surfaces)
    avl_hash = run.result.get("solvers",{}).get("avl")
    work = Points(run, "xfoil", [config, re_ref, avl_hash, defaults("airfoil")], prefix="strip")
    cache = {}
    for i, strip in enumerate(loads):
        run.progress(.12 + .87*i/len(loads), f"XFOIL   {i+1} / {len(loads)}")
        strip["Re"] = re_ref * strip["Chord"] / ref["chord"]
        strip["cd_section"] = None
        try:
            section = strip_section(*surfaces[int(strip["surface"].split()[0])-1], strip)
            if abs(strip["cl"]) > 5 or not 1 <= strip["Re"] <= 1.e10:
                raise ValueError("Section outside XFOIL input range")
            key = digest([section, strip["Re"], strip["cl"]])
            if key not in cache:
                p = defaults("airfoil") | section
                # Failed AVL cases have no rows in loads. Their absence must
                # never shift the identity of a later section on resume.
                index = (strip["point"]-1)*strips_per_case + int(strip["j"])-1
                cache[key] = work.get(index, lambda exe, folder: section_drag(
                    exe, folder, p, strip["Re"], config["mach"], strip["cl"], run), request=key)
            row = cache[key]
            strip["section_status"] = row["status"]
            strip["section_method"] = row["method"]
            if row.get("bracket"):
                strip["cl_low"], strip["cl_high"] = row["bracket"]
            if row["status"] == "ok":
                strip["cd_section"] = row["CD"]
            else:
                strip["section_status"] += " " + row["reason"]
        except (ValueError, OSError, TimeoutError) as exc:
            strip["section_status"] = str(exc)
    for case in cases:
        if case["status"] != "ok":
            continue
        group = [s for s in loads if s["point"] == case["point"]]
        used = [s for s in group if s["cd_section"] is not None]
        n = sum(s.get("section_method") == "interpolated" for s in used)
        if n:
            run.note(f"#{case['point']} 有 {n} 个条带在相邻收敛点间做了 Cl 插值，详见条带表。|"
                     f"#{case['point']} Interpolated {n} strips between converged Cl neighbors. See strip table.")
        case["section_coverage"] = math.fsum(s["Area"] for s in used) / math.fsum(s["Area"] for s in group)
        case["CD_profile"] = case["CD_total"] = None
        if len(used) < len(group):
            run.warn(f"#{case['point']} 仅 {len(used)}/{len(group)} 条带通过诊断，不汇总型阻。|"
                     f"#{case['point']} Only {len(used)}/{len(group)} strips passed. Profile drag omitted.")
        else:
            case["CD_profile"] = math.fsum(s["Area"]*s["cd_section"] for s in group) / ref["area"]
            case["CD_total"] = case["CDind"] + case["CD_profile"]
    run.note("逐条带用局部弦长换算 Re，按 AVL 截面 Cl 求 XFOIL 二维阻力并按面积积分。"
             "总阻力 CD_total 只加一次型阻，忽略三维黏性干扰，原始 CDtot 保留 AVL 值。|"
             "Section Re follows local chord. XFOIL solves each AVL section Cl. Area-integrated profile "
             "drag is added once in CD_total. CDtot is raw AVL. Three-dimensional viscous interactions are neglected.")
    return work.reused
