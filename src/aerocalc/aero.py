"""Batch aerodynamics. Preserve the raw solver files for every point."""
from __future__ import annotations

import copy
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from uuid import uuid4

import numpy as np
from xfoil_mac import avl, data, geometry
from xfoil_mac.analysis import trust
from xfoil_mac.analysis.boundary_layer import read_boundary_layer
from xfoil_mac.execution import solver_commands
from xfoil_mac.solver_settings import SolverSettings
from xfoil_mac.wing_geometry import section_profile
from xfoil_mac.naca import parse_naca, profile

from .core import Cancelled, Run, digest, file_hash, read, solver, write, __version__


def import_section(path):
    if path.stat().st_size > 2_000_000:
        raise ValueError("DAT file too large")
    points = geometry.load_coordinates(path)
    return checked_section(points)


def checked_section(points):
    if len(points) > 2000:
        raise ValueError("Maximum 2000 airfoil coordinates")
    report, clean = geometry.inspect_points([tuple(point) for point in points])
    if not report["valid"]:
        raise ValueError(str(report["issues"]))
    return [list(pair) for pair in clean]


def section_text(points):
    return "AeroCalculator\n" + "".join(f"{x:.12g} {y:.12g}\n" for x, y in points)


def executable_run(exe, folder, commands, run, timeout=75):
    script = "\n".join(commands) + "\n"
    (folder / "commands.txt").write_text(script, encoding="ascii")
    env = dict(os.environ)
    env.pop("OSMAP", None)
    with (folder / "solver.log").open("wb") as log:
        with subprocess.Popen([str(exe)], cwd=folder, stdin=subprocess.PIPE,
                              stdout=log, stderr=subprocess.STDOUT, env=env,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
            started = time.monotonic()
            payload = script.encode("ascii")
            try:
                while True:
                    run.check()
                    try:
                        proc.communicate(payload, timeout=0.2)
                        break
                    except subprocess.TimeoutExpired:
                        payload = None
                        if time.monotonic() - started > timeout:
                            raise TimeoutError("SOLVER_TIMEOUT")
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.communicate()
    if proc.returncode:
        raise ValueError(f"{exe.name} exit {proc.returncode}. See solver.log")


class Points:
    """Resume only confirmed results with matching binary, input and file hashes."""
    def __init__(self, run, name, config, prefix="point"):
        self.run = run
        self.exe = solver(name)
        identity = {"solver": name, "sha256": file_hash(self.exe)}
        run.result.setdefault("solvers", {})[name] = identity["sha256"]
        self.key = digest([__version__, identity, config])
        self.reused = 0
        self.prefix = prefix

    def get(self, index, compute, *, request=None):
        self.run.check()
        # Bind the manifest to its point as well as the batch. A valid
        # directory copied to another position must not pass verification.
        identity = digest([self.key, index, request])
        base = self.run.root / f"{self.prefix}-{index:04d}"
        marker = base / "complete.json"
        if marker.is_file():
            try:
                record = read(marker)
            except (OSError, ValueError):
                record = {}
            if not isinstance(record, dict) or not isinstance(record.get("hashes"), dict):
                record = {}
            folder = record.get("folder", "")
            if (record.get("key") == identity and isinstance(folder,str) and re.fullmatch(r"[0-9a-f]{12}", folder)
                and "point.json" in record.get("hashes", {}) and all(
                    not Path(k).is_absolute() and ".." not in Path(k).parts and (base / folder / k).is_file()
                    and (base / folder / k).resolve().is_relative_to(base.resolve())
                    and file_hash(base / folder / k) == v for k, v in record["hashes"].items())):
                self.reused += 1
                return read(base / folder / "point.json")
        case = base / uuid4().hex[:12]
        case.mkdir(parents=True)
        # GNU Fortran on Windows can silently fail to open AFILE when
        # CWD + section filename reaches MAX_PATH. Keep all I/O together
        # in a short app-owned scratch folder, including nested strip solves.
        if os.name == "nt" and len(str(case.absolute()).encode("utf-16-le")) // 2 >= 218:
            with tempfile.TemporaryDirectory(prefix="ac-") as temp:
                scratch = Path(temp)
                if len(temp.encode("utf-16-le")) // 2 >= 218:
                    raise ValueError("求解器临时路径过长，请将应用移至较短路径。|Solver scratch path is too long.")
                try:
                    output = compute(self.exe, scratch)
                finally:
                    shutil.copytree(scratch, case, dirs_exist_ok=True)
        else:
            output = compute(self.exe, case)
        write(case / "point.json", output)
        write(marker, {"key": identity, "folder": case.name,
                       "hashes": {p.relative_to(case).as_posix(): file_hash(p)
                                  for p in case.rglob("*") if p.is_file()}})
        return output


def section_point(exe, folder, params, angle, reynolds, mach, target, run):
    cfg = {"input": {"kind": "naca", "naca": params["naca"]},
           "re": reynolds, "mach": mach, "iterations": params["iterations"],
           "boundary_layer": True, "solver_settings": SolverSettings(**{
               k: params[k] for k in ("panels", "ncrit", "xtr_top", "xtr_bottom")}).to_dict()}
    coords = params.get("coordinates")
    if coords is None and not geometry.valid_naca4(params["naca"]):
        # Includes viscous AVL strips. Never feed an extended code to NACA4.
        coords = profile(params["naca"], for_xfoil=True)
    if coords is not None:
        (folder / "airfoil_input.dat").write_text(section_text(coords), encoding="ascii")
        cfg["input"] = {"kind": "file"}
    commands = solver_commands(cfg, [angle])
    if target is not None:
        count = max(1, math.ceil(abs(target) / 0.15))
        commands = commands[:commands.index("PACC")] + ["ALFA 0"]
        commands += [f"CL {target * i / count:.10g}" for i in range(1, count)]
        commands += ["PACC", "polar.txt", "", f"CL {target:.10g}", "CPWR cp_sequence_0001.txt",
                     "DUMP bl_sequence_0001.txt", "PACC", "", "QUIT"]
    executable_run(exe, folder, commands, run)
    rows = data.parse_polar_file(folder / "polar.txt")
    if len(rows) != 1 or (abs(rows[0]["CL"] - target) > 0.00015 if target is not None
                          else not data.row_for_alpha(rows, angle)):
        raise ValueError("NO_CONVERGED_POLAR")
    panels = data.read_pairs(folder / "geometry.dat")
    cp = data.parse_cp_file(folder / "cp_sequence_0001.txt")
    if len(cp) != len(panels) or len(cp) < 5 or any(
        abs(a[0]-b[0]) > 2e-5 for a, b in zip(cp, panels)
    ):
        raise ValueError("PRESSURE_PANEL_MISMATCH")
    bl = read_boundary_layer(folder / "bl_sequence_0001.txt", panels)
    evidence = [trust.surface_evidence(surface) for surface in trust.split_surfaces(bl)]
    checks = [trust.point_verdict(evidence=v) for v in evidence]
    verdict = max((v for v, _ in checks), key=("ok","unchecked","suspect","invalid").index)
    reasons = [f"{side}: {reason}" for side, (_, why) in zip(("upper", "lower"), checks)
               for reason in why]
    row = rows[0]
    if row["CD"] <= 0 or not all(math.isfinite(row[k]) for k in ("alpha", "CL", "CD", "CM")):
        raise ValueError("INVALID_POLAR_COEFFICIENT")
    row.update(Re=reynolds, Mach=mach, **{"L/D": row["CL"]/row["CD"] if row["CD"] > 0 else None},
               status=verdict, reason=", ".join(reasons),
               upper_separated=evidence[0]["separated_fraction"],
               lower_separated=evidence[1]["separated_fraction"])
    return {"row": row, "cp": cp, "bl": bl, "panels": panels}


def section_notes(run, codes, *, viscous=True, for_wing=False):
    sections = [parse_naca(code, thin=True) for code in sorted(set(codes))]
    if viscous and any(s.family.startswith("6") for s in sections):
        run.note("NACA 6 系列的低阻区对转捩敏感。核对 Re、表面状态与 Ncrit，并加密面板复算。|"
                 "NACA 6-series drag depends on transition. Check Re, surface condition and Ncrit, then refine the panels.")
    singular_tail = any(s.singular_tail for s in sections)
    if for_wing and singular_tail:
        run.note("a=1 的 6 系列翼型在后缘附近斜率变化很快。请同时加密弦向和展向网格，比较攻角、力矩和诱导阻力。|"
                 "The 6-series a=1 mean line turns sharply near the trailing edge. Refine both grid directions "
                 "and compare incidence, moment and induced drag.")
    if viscous and singular_tail:
        run.note("a=1 中弧线在尖后缘的斜率发散。XFOIL 输入在 98% 弦长后只取后缘端点，沿样条重新分布面板。|"
                 "For a=1 the mean-line slope is singular at the sharp edge. XFOIL fits a spline from the 98% station "
                 "to the trailing edge and repanels the entire profile.")
    if any(s.bucket for s in sections):
        run.note("括号内为名义低阻范围标记，不额外改变厚度分布。|"
                 "The parenthesized low-drag range is a designation. It does not rescale the thickness distribution.")
    if any(s.family.endswith("A") for s in sections):
        run.note("6A 采用修正 a=0.8 中弧线，厚度在 95% 弦长后沿切线延伸。|"
                 "6A uses the modified a=0.8 mean line and tangent continuation of thickness past 95% chord.")


def panel_sensitivity(p, rows, points, target, run):
    """Keep the main polar unchanged, even if a repeat fails or is suspect."""
    panels = p["panels"]
    other = round(panels*1.5) if panels <= 333 else round(panels/1.5)
    config = dict(p, panels=other)
    work = Points(run, "xfoil", config, prefix="mesh")
    report = []
    passed = []
    # Keep the swept variable and differences visible without scrolling.
    # Fix the column order even when the first operating point failed.
    swept = {"alpha":"alpha", "cl":"CL", "re":"Re", "mach":"Mach"}[p["study"]]
    response = "delta_alpha" if target is not None else "delta_CL"
    first = ("point", swept, "panels", "check_panels", "delta_CD_pct", response, "delta_CD",
             "delta_CM", "status", "check_status", "reason")
    for i, row in enumerate(rows):
        run.check()
        run.progress(.5+.5*i/len(rows), f"XFOIL  {other}   {i+1} / {len(rows)}")
        record = dict.fromkeys(first)
        record.update(point=i+1, panels=panels, check_panels=other, status=row["status"],
                      alpha=row["alpha"], Re=row["Re"], Mach=row["Mach"], reason=row["reason"])
        report.append(record)
        if "CL" not in row:
            record["check_status"] = "unchecked"
            continue
        for key in ("alpha","CL","CD","CM"):
            record[key] = row[key]
        # Reynolds/Mach sweeps and angular sweeps hold incidence fixed.
        # Pass the requested angle rather than the rounded polar output.
        angle = points[i] if p["study"]=="alpha" else p["start"]
        try:
            repeat = work.get(i,lambda exe,folder: section_point(
                exe,folder,config,angle if target is None else 0.,row["Re"],row["Mach"],target,run))["row"]
        except (ValueError, TimeoutError, OSError) as exc:
            record.update(check_status="invalid", reason=" / ".join(filter(None,(record["reason"],str(exc)))))
            continue
        record["check_status"] = repeat["status"]
        record["reason"] = " / ".join(filter(None,(record["reason"],repeat["reason"])))
        for key in ("alpha","CL","CD","CM"):
            record["check_"+key] = repeat[key]
            # Polar coefficients contain at most five decimal places.
            record["delta_"+key] = round(repeat[key]-row[key], 10)
        record["delta_CD_pct"] = 100*record["delta_CD"]/row["CD"]
        if repeat["status"]==row["status"]=="ok":
            passed.append(abs(record["delta_CD_pct"]))
    run.table("sensitivity",report)
    run.note(f"面板敏感性检查 {panels} → {other}。差值为复算减原值，指定 CL 时比较攻角。"
             "两套面板只检验数值敏感性。|"
             f"Panels {panels} → {other}. Differences are check minus original. Compare angles at fixed CL. "
             "Two grids only measure numerical sensitivity.")
    if passed:
        run.note(f"两次均通过诊断的工况中，CD 最大相对变化为 {max(passed):.3g}%。|"
                 f"Maximum absolute CD change among pairs passing diagnostics is {max(passed):.3g}%.")
    if len(passed)<len(rows):
        run.warn(f"仅 {len(passed)}/{len(rows)} 个工况在两套面板下均通过诊断，请查看面板敏感性表。|"
                 f"Only {len(passed)}/{len(rows)} pairs passed both diagnostics. See Panel sensitivity.")
    return work.reused


def airfoil(p, run):
    p = dict(p)
    if "coordinates" in p:
        p["coordinates"] = checked_section(p["coordinates"])
    elif not geometry.valid_naca4(p["naca"]):
        section_notes(run, [p["naca"]])
        p["coordinates"] = profile(p["naca"], for_xfoil=True).tolist()
    kind = p["study"]
    target = p["cl"] if kind == "cl" else None
    if kind == "alpha":
        points = data.validated_alphas(p["start"], p["end"], p["step"])
    elif kind in ("mach", "re"):
        points = np.linspace(p[kind], p[kind+"_end"], p["count"]).tolist()
    else:
        points = [target]
    if len(points) > 400:
        raise ValueError("每次最多 400 点 · Maximum 400 points per study")
    work = Points(run, "xfoil", p)
    rows, pressures, boundary = [], [], []
    run.note("边界层诊断只反映数值可信度，不能据此直接判断真实失速。|Boundary-layer flags indicate numerical uncertainty, not measured stall.")
    for i, x in enumerate(points):
        run.progress(i / len(points) * (.5 if p["panel_check"] else 1.), f"XFOIL   {i+1} / {len(points)}")
        a = x if kind == "alpha" else (0 if target is not None else p["start"])
        re_value = x if kind == "re" else p["re"]
        mach = x if kind == "mach" else p["mach"]
        try:
            point = work.get(i, lambda exe, folder: section_point(
                exe, folder, p, a, re_value, mach, target, run))
        except (ValueError, TimeoutError, OSError) as exc:
            run.warn(f"#{i+1}   {exc}")
            rows.append({"point":i+1, "alpha": a if target is None else None, "Re": re_value,
                         "Mach": mach, "status": "invalid", "reason": str(exc)})
            continue
        row = point["row"]
        if row["status"] != "ok":
            run.warn(f"#{i+1}   α={row['alpha']:.3f}°   {row['reason']}")
        rows.append({"point":i+1, **row})
        base = {"point": i+1, "alpha": row["alpha"], "Re": re_value, "Mach": mach}
        boundary.extend({**base, **v} for v in point["bl"])
        pressures.extend({**base, "x": x, "y": xy[1], "Cp": cp}
                         for (x, cp), xy in zip(point["cp"], point["panels"]))
    valid = [r for r in rows if "CL" in r]
    if not valid:
        raise ValueError("XFOIL 无有效结果 · No valid points. " + " / ".join(run.result["warnings"][:2]))
    run.result["resumed"] = work.reused
    run.table("polar", rows)
    run.table("pressure", pressures)
    run.table("boundary_layer", boundary)
    if "coordinates" in p:
        run.table("contour", [{"x": x, "y": y} for x,y in p["coordinates"]])
    if p["panel_check"]:
        run.result["resumed"] += panel_sensitivity(p, rows, points, target, run)
    reliable = [r for r in valid if r["status"] == "ok"]
    selected = max(reliable, key=lambda r: r["L/D"]) if reliable else valid[0]
    run.result["summary_point"] = rows.index(selected) + 1
    run.metric("收敛点|Converged", f"{len(valid)} / {len(rows)}")
    run.metric("升力系数|Lift coefficient", selected["CL"], "CL")
    run.metric("阻力系数|Drag coefficient", selected["CD"], "CD")
    run.metric("升阻比|Lift / drag", selected["L/D"])
    if not reliable:
        run.warn("所有收敛点均有诊断警告，摘要仅展示首个收敛点。|All solved points are flagged. Summary shows the first one for inspection.")
    elif len(valid) > 1:
        run.note(f"摘要取诊断通过点中升阻比最高的一点，α = {selected['alpha']}°。|Summary uses the highest L/D among unflagged points at α = {selected['alpha']}°.")
    key = {"mach": "Mach", "re": "Re"}.get(kind, "alpha")
    xlabel = "α (°)" if key == "alpha" else key
    for field, title in (("CL", "升力曲线|Lift curve"), ("CD", "阻力曲线|Drag curve"),
                         ("CM", "俯仰力矩|Pitching moment"), ("L/D", "升阻比|Lift / drag")):
        run.lines(title, xlabel, field, [field, [r[key] for r in rows], [r.get(field) for r in rows]])
    run.lines("阻力极曲线|Drag polar", "CD", "CL",
              ["Polar", [r.get("CD") for r in rows], [r.get("CL") for r in rows]])
    for table, field, title in ((pressures, "Cp", "压力分布|Pressure distribution"),
                                (boundary, "Cf", "壁面摩擦|Skin friction"),
                                (boundary, "H", "形状因子|Shape factor")):
        series = []
        groups = {}
        for row in table:
            if row.get("surface") != "wake":
                groups.setdefault(row["point"], []).append(row)
        splits = []
        for i, entries in groups.items():
            case = entries[0]
            tag = {"re": f"Re {case['Re']:.5g}", "mach": f"M {case['Mach']:.5g}"}.get(kind, f"α {case['alpha']}°")
            series.append([f"#{i}  {tag}",
                           [v["x"] for v in entries], [v[field] for v in entries]])
            if field == "Cp":
                splits.append(min(range(len(entries)),key=lambda j:entries[j]["x"]))
            else:
                splits.append(next((j for j,s in enumerate(entries) if s["surface"]=="lower"),0))
        run.lines(title, "x/c", field, *series, invert=field == "Cp", profiles=True,
                  points=list(groups), splits=splits, preferred=run.result["summary_point"])


def wing_config(p):
    if "wing_data" in p:
        return copy.deepcopy(p["wing_data"])
    half = p["span"] / 2
    chord = (p["root"] + p["tip"]) / 2
    cases = ([{"cl": p["cl"], "beta": p["beta"]}] if p["study"] == "cl" else
             [{"alpha": a, "beta": p["beta"]} for a in data.validated_alphas(p["start"], p["end"], p["step"])])
    return {"name": "AeroCalculator wing", "mach": p["mach"], "profile_drag": p["profile_drag"],
            "reference": {"area": p["span"]*chord, "chord": chord, "span": p["span"],
                          "point": [p["root"]*0.25, 0, 0]},
            "surfaces": [{"name": "Wing", "mirror": True, "chord_panels": p["nx"], "span_panels": p["ny"],
                          "sections": [
                              {"x": 0, "y": 0, "z": 0, "chord": p["root"], "twist": 0, "naca": p["naca"]},
                              {"x": half*math.tan(math.radians(p["sweep"])), "y": half,
                               "z": half*math.tan(math.radians(p["dihedral"])), "chord": p["tip"],
                               "twist": p["twist"], "naca": p["naca"]}]}], "cases": cases}


def import_wing(path):
    if path.stat().st_size > 4_000_000:
        raise ValueError("Wing configuration too large")
    config = avl.load_wing(path)
    for surface in config["surfaces"]:
        for section in surface["sections"]:
            section.pop("airfoil_sha256", None)
            section.pop("airfoil", None)
    return config


def validate_wing(config):
    return avl.check_wing(copy.deepcopy(config))


def wing_point(exe, folder, config, case, run):
    text = avl.geometry_text(config, folder)
    (folder / "wing.avl").write_text(text, encoding="utf-8")
    executable_run(exe, folder, avl.wing_commands(config, case), run)
    log = (folder/"solver.log").read_text(errors="replace").lower()
    if "array overflow" in log:
        raise ValueError("AVL 网格超出求解器上限，请减少面板数。|AVL grid exceeds solver limits. Reduce panel counts.")
    if "using default zero-camber airfoil" in log:
        raise ValueError("AVL_SECTION_NOT_LOADED")
    if "sinvrt: spline inversion failed" in log or "lefind: leading edge not found" in log:
        raise ValueError("AVL 无法还原截面中弧线，请检查翼型坐标。|AVL could not recover the mean line. Check section coordinates.")
    totals = avl.parse_values((folder/"totals.txt").read_text(errors="replace"))
    stability = avl.parse_values((folder/"stability.txt").read_text(errors="replace"))
    strips = avl.parse_strips((folder/"strips.txt").read_text(errors="replace"), config)
    if not {"Alpha","CLtot","CDind","CDtot","CDvis","Cmtot","Mach"} <= totals.keys() or not strips:
        raise ValueError("AVL_INCOMPLETE_OUTPUT")
    for key, printed, expected, tol in (("Mach","Mach",config["mach"],.00051),
                                        ("target","CLtot" if "cl" in case else "Alpha",
                                         case.get("cl", case.get("alpha")), .00015),
                                        ("beta","Beta",case["beta"],.00015)):
        if abs(totals.get(printed, math.inf) - expected) > tol:
            raise ValueError(f"AVL {key} mismatch")
    return {"row": totals, "stability": stability, "strips": strips}


def span_series(stations):
    """Use a one-to-one span axis without changing AVL's surface connectivity."""
    y = [s["Yle"] for s in stations]
    z = [s["Zle"] for s in stations]
    loads = [s["c_cl"] for s in stations]
    # An aircraft may have both horizontal lifting surfaces and a fin.
    # Sort whole segments only. Sorting individual strips can reconnect a
    # folded surface in the wrong order and collapse all strips of a fin.
    axes = [("y",y),("z",z)]
    for axis,x in sorted(axes, key=lambda pair: max(pair[1])-min(pair[1]), reverse=True):
        if all(a<b for a,b in zip(x,x[1:])):
            return axis,x,loads
        if all(a>b for a,b in zip(x,x[1:])):
            return axis,x[::-1],loads[::-1]
    distance = [0.]
    for i in range(1,len(stations)):
        distance.append(distance[-1]+math.hypot(y[i]-y[i-1],z[i]-z[i-1]))
    return "path",distance,loads


def wing(p, run):
    config = validate_wing(wing_config(p))
    codes = {s["naca"] for surf in config["surfaces"] for s in surf["sections"] if "naca" in s}
    section_notes(run, codes, viscous=p["viscous"], for_wing=True)
    if p["viscous"]:
        config["profile_drag"] = 0.0
    work = Points(run, "avl", config)
    cases, derivatives, loads = [], [], []
    series = {"y":[], "z":[], "path":[]}
    for i, case in enumerate(config["cases"]):
        run.progress((.12 if p["viscous"] else 1.)*i/len(config["cases"]),
                     f"AVL   {i+1} / {len(config['cases'])}")
        try:
            point = work.get(i, lambda exe, folder: wing_point(exe, folder, config, case, run))
        except (ValueError, OSError, TimeoutError) as exc:
            run.warn(f"#{i+1}   {exc}")
            cases.append({"point": i+1, "status": "invalid", "reason": str(exc)})
            continue
        row = point["row"]
        cases.append({"point":i+1,"status":"ok",
                      **{key:row[key] for key in ("Alpha","CLtot","CDind","CDvis","CDtot","Cmtot")},
                      **row})
        derivatives.append(dict(point=i+1, **point["stability"]))
        strips = point["strips"]
        loads.extend({"point": i+1, **s} for s in strips)
        for surface in dict.fromkeys(s["surface"] for s in strips):
            stations = [s for s in strips if s["surface"]==surface]
            axis,positions,values = span_series(stations)
            series[axis].append([f"#{i+1} {surface}",positions,values])
    valid = [r for r in cases if r["status"] == "ok"]
    if not valid:
        raise ValueError("AVL 无有效结果 · No valid points. " + " / ".join(run.result["warnings"][:2]))
    summary = valid[-1]
    run.result["resumed"] = work.reused
    run.metric("升力系数|Lift coefficient", summary["CLtot"], "CL")
    run.metric("诱导阻力|Induced drag", summary["CDind"], "CDi")
    run.note(f"摘要为第 {summary['point']} 个工况。AVL 薄升力面模型不预测失速。|Case {summary['point']} shown. AVL does not predict stall.")
    if p["viscous"]:
        from .viscous import integrate
        run.result["resumed"] += integrate(config, p["re_ref"], cases, loads, run)
        total, profile = "CD_total", "CD_profile"
    else:
        total, profile = "CDtot", "CDvis"
        run.note("型阻使用指定的参考面积系数。|Profile drag uses the prescribed reference-area coefficient.")
    run.metric("型阻估算|Profile estimate", summary[profile], "CDv")
    run.metric("总阻力|Total drag", summary[total], "CD")
    run.table("wing", cases)
    run.table("strips", loads)
    run.table("derivatives", derivatives)
    for axis,title,xlabel in (
            ("y","展向载荷|Spanwise load","y (m)"),
            ("z","垂向载荷分布|Load by height","z (m)"),
            ("path","折面载荷分布|Load along folded surface","y–z 条带中心折线距离 (m)|Strip path in y–z (m)")):
        if series[axis]:
            run.lines(title,xlabel,"c · Cl (m)",*series[axis])
    for label, columns in (("升力系数|Lift coefficient", ["CLtot"]),
                           ("阻力分解|Drag components", [total, "CDind", profile])):
        run.lines(label, "α (°)", columns[0], *[[c, [r.get("Alpha") for r in cases],
                  [r.get(c) for r in cases]] for c in columns])
