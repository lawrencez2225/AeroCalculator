"""Desktop analyses around the original independent thermodynamic models."""
from __future__ import annotations
from dataclasses import asdict, fields, replace
from time import sleep

import numpy as np

from .config import MODELS, LABELS
from .core import Cancelled, digest, read, write, __version__

NET = "净推力|Net thrust"
THERMAL = "热效率|Thermal efficiency"
TEMP = "站位温度|Station temperatures"
PRESS = "站位压力|Station pressures"


def inputs(module, p):
    cls = MODELS[module]
    return cls(**{f.name: p[f.name] for f in fields(cls)})


def station_charts(run, stations):
    stations = list(stations)
    labels = [s.label for s in stations]
    for title, y, values in [(TEMP, "T (K)", [s.temperature_k for s in stations]),
                             (PRESS, "p (kPa)", [s.pressure_pa / 1000 for s in stations])]:
        run.lines(title, "站位|Station", y, [y, labels, values], bars=True)


def cycle_map(p, base, run):
    import CoolProp
    from gas_turbine_cycle.cycle import solve_cycle
    from gas_turbine_cycle.thermodynamics import AirProperties
    backend = AirProperties()
    grid = p["grid"]
    ratios = np.linspace(2, 60, grid)
    temps = np.linspace(1000, 1800, grid)
    key = digest([__version__, CoolProp.__version__, p])
    root = run.root / ("brayton-" + key[:16])
    eff, work, rows = [], [], []
    run.result["resumed"] = 0
    for i, temp in enumerate(temps):
        run.progress(i / grid, f"Brayton   {i+1} / {grid}")
        path = root / f"{i}.json"
        line = None
        if path.exists():
            try:
                saved = read(path)
                if (len(saved["points"]) == grid
                        and saved["digest"] == digest([key, i, saved["points"]])):
                    line = saved["points"]
                    run.result["resumed"] += len(line)
            except (KeyError, ValueError, OSError, TypeError):
                pass
            if line is None:
                run.warn("已重算损坏的循环断点。|Recomputed a damaged cycle checkpoint.")
        if line is None:
            line = []
            for ratio in ratios:
                run.check()
                value = solve_cycle(replace(base, pressure_ratio=ratio, turbine_inlet_temperature_k=temp), backend)
                line.append(dict(pressure_ratio=ratio, TIT_K=temp, valid=value.valid,
                                 issues=" ".join(value.issues),
                                 efficiency_pct=100*value.thermal_efficiency if value.valid else None,
                                 work_kJ_kg=value.net_work_j_per_kg/1000 if value.valid else None))
            write(path, {"points":line,"digest":digest([key, i, line])})
        eff.append([v["efficiency_pct"] for v in line])
        work.append([v["work_kJ_kg"] for v in line])
        rows.extend(line)
    run.table("cycle_map", rows)
    failed = sum(not row["valid"] for row in rows)
    if not run.result["metrics"]:
        run.metric("有效工况|Valid points",f"{len(rows)-failed} / {len(rows)}")
    if failed:
        run.warn(f"{failed} 个工况无效，热图中留空。|{failed} invalid points are blank in the map.")
    for title, z, unit in (("热效率分布|Efficiency map", eff, "%"), ("净比功分布|Net work map", work, "kJ/kg")):
        run.heat(title, "压比|Pressure ratio", "TIT (K)", ratios, temps, z, unit)


def brayton(p, run):
    from gas_turbine_cycle.cycle import solve_cycle
    from gas_turbine_cycle.paths import process_paths
    base = inputs("cycle", p)
    real, ideal = (solve_cycle(base, ideal=flag) for flag in (False, True))
    if not real.valid or not ideal.valid:
        why = " · ".join(dict.fromkeys(real.issues + ideal.issues))
        if not p["map"]:
            raise ValueError(why)
        run.warn(f"单点无解，仅显示扫描。{why}|Invalid reference point. Map only. {why}")
        cycle_map(p, base, run)
        return
    run.metric(THERMAL, real.thermal_efficiency*100, "%")
    run.metric("理想热效率|Ideal efficiency", ideal.thermal_efficiency*100, "%")
    run.metric("净比功|Specific net work", real.net_work_j_per_kg/1000, "kJ/kg")
    run.metric("背功比|Back work ratio", real.back_work_ratio*100, "%")
    run.table("cycle", [dict(mode=c.mode, **asdict(c.metrics)) for c in (real, ideal)])
    run.table("stations", [dict(mode=c.mode, **asdict(s)) for c in (real, ideal) for s in c.states.values()])
    paths = [process_paths(c) for c in (real, ideal)]
    run.table("paths", [row for frame in paths for row in frame.to_dict("records")])
    run.lines("温熵图|Temperature–entropy", "s (kJ/kg·K)", "T (K)",
              *[[title, frame.entropy_kj_per_kg_k.values, frame.temperature_k.values]
                for title, frame in zip(["实际|Actual", "理想|Ideal"], paths)])
    run.lines("比功对比|Specific work", "循环|Cycle", "kJ/kg",
              *[[label, ["压气机|Compressor", "涡轮|Turbine", "净功|Net"],
                 [c.compressor_work_j_per_kg/1000, c.turbine_work_j_per_kg/1000, c.net_work_j_per_kg/1000]]
                for label, c in zip(["实际|Actual", "理想|Ideal"], (real, ideal))], bars=True)
    run.note("空气标准循环。实际过程的中间路径仅作示意，曲线面积不能直接视为净功。|Air-standard cycle. Intermediate temperature–entropy paths are illustrative, not a work integral.")
    if p["map"]:
        cycle_map(p, base, run)


def basic(module, p, run):
    from gas_turbine_cycle.aet import PerfectAir, total_from_static, solve_nozzle, nondimensional_flow
    if module == "flow":
        air = PerfectAir(p["gamma"])
        def evaluate(m):
            t, pressure, speed = total_from_static(p["temp"], p["pressure"], m, air)
            return dict(Mach=m, T0_K=t, p0_Pa=pressure, speed_m_s=speed,
                        flow_parameter=nondimensional_flow(m, air))
        r = evaluate(p["mach"])
        run.metric("总温|Stagnation temperature", r["T0_K"], "K")
        run.metric("总压|Stagnation pressure", r["p0_Pa"]/1000, "kPa")
        run.metric("速度|Speed", r["speed_m_s"], "m/s")
        run.table("flow", [r])
        points = [evaluate(m) for m in np.linspace(0, max(2, p["mach"]), 101)]
        run.table("flow_sweep", points)
        for name, field, unit in (("无量纲流量|Flow parameter", "flow_parameter", "ṁ√(cpT₀) / Ap₀"),
                                  ("总温|Stagnation temperature", "T0_K", "T₀ (K)"),
                                  ("总压|Stagnation pressure", "p0_Pa", "p₀ (Pa)")):
            run.lines(name, "Mach", unit, [field, [s["Mach"] for s in points], [s[field] for s in points]])
        run.note("定比热完全气体，按等熵关系从静态转换至滞止态。|Calorically perfect gas with isentropic stagnation relations.")
    else:
        def nozzle(back):
            return solve_nozzle(p["temp"], p["pressure"], back, p["mass"], p["mode"])
        r = nozzle(p["ambient"])
        run.metric("出口马赫数|Exit Mach", r.mach)
        run.metric("出口速度|Exit speed", r.velocity_m_s, "m/s")
        run.metric("出口面积|Exit area", r.area_m2, "m²")
        run.metric("堵塞|Choked", "是|Yes" if r.choked else "否|No")
        run.table("nozzle", [asdict(r)])
        points = [dict(back_Pa=b, **asdict(nozzle(b))) for b in np.linspace(p["pressure"]*0.05, p["pressure"]*0.99, 70)]
        run.table("nozzle_sweep", points)
        for title, k, unit in (("出口速度|Exit speed","velocity_m_s","m/s"), ("压力推力|Pressure thrust", "pressure_thrust_n", "N")):
            run.lines(title, "背压 (kPa)|Back pressure (kPa)", unit,
                      [title, [s["back_Pa"]/1000 for s in points], [s[k] for s in points]])
        run.note("定比热、绝热理想喷管。完全膨胀与收敛喷管假设应分开比较。|Ideal adiabatic nozzle. Fully expanded and converging exits use different assumptions.")


def simple(module, p, run):
    from gas_turbine_cycle.aet import solve_turbojet
    from gas_turbine_cycle.aet_turbofan import solve_turbofan
    base = inputs(module, p)
    r = (solve_turbojet if module == "jet" else solve_turbofan)(base)
    run.metric(NET, r.net_thrust_n/1000, "kN")
    run.metric("TSFC", r.tsfc_kg_n_s*3.6e6 if r.tsfc_kg_n_s is not None else None, "kg/(kN·h)")
    run.metric("燃油流量|Fuel flow", r.fuel_mass_flow_kg_s, "kg/s")
    run.metric("总效率|Overall efficiency", None if r.overall_efficiency is None else 100*r.overall_efficiency, "%")
    run.table("performance", [{k:v for k,v in asdict(r).items() if not isinstance(v,(tuple,dict,list))}])
    run.table("stations", [asdict(s) for s in r.stations])
    run.table("nozzles", [dict(stream=k, **asdict(getattr(r,k))) for k in
              (["nozzle"] if module == "jet" else ["core_nozzle", "bypass_nozzle"]) if getattr(r,k) is not None])
    station_charts(run, r.stations)
    run.lines("推力分解|Thrust balance", "分量|Component", "kN",
              ["推力|Thrust", ["总推力|Gross", "冲压阻力|Ram drag", NET],
               [r.gross_thrust_n/1000,-r.ram_drag_n/1000,r.net_thrust_n/1000]], bars=True)
    run.note("定比热教学模型。效率分解仅在适用时给出，空值表示不适用。|Constant heat capacity teaching model. Undefined efficiency components remain blank.")
    if module == "fan" and p["sweep"]:
        rows = []
        for i, bpr in enumerate(np.linspace(0, p["bpr_max"], 41)):
            run.progress(i/41, f"BPR  {bpr:g}")
            try:
                s = solve_turbofan(replace(base, bypass_ratio=bpr))
                rows.append(dict(bypass_ratio=bpr, net_kN=s.net_thrust_n/1000,
                                 core_kN=s.core_net_thrust_n/1000, bypass_kN=s.bypass_net_thrust_n/1000,
                                 TSFC=s.tsfc_kg_n_s*3.6e6 if s.tsfc_kg_n_s is not None else None,
                                 core_velocity_m_s=s.core_nozzle.velocity_m_s,
                                 bypass_velocity_m_s=s.bypass_nozzle.velocity_m_s if s.bypass_nozzle else None))
            except ValueError as exc:
                rows.append(dict(bypass_ratio=bpr, issue=str(exc)))
        if any("issue" in row for row in rows):
            run.warn("部分扫描点无解，原因见扫描表。|Some sweep points failed. See sweep table.")
        run.table("bypass_sweep", rows)
        for title, unit, fields_ in (("涵道比与推力|Bypass ratio and thrust", "kN", ("net_kN","core_kN","bypass_kN")),
                                     ("涵道比与耗油率|Bypass ratio and TSFC", "kg/(kN·h)", ("TSFC",))):
            run.lines(title, "BPR", unit, *[[k, [s["bypass_ratio"] for s in rows], [s.get(k) for s in rows]] for k in fields_])


def engine_scan(p, base, run, backend):
    from gas_turbine_cycle.scans import ScanJob, make_spec
    from gas_turbine_cycle.turbofan_ui import map_table
    spec = make_spec(base, p["mechanism"], p["study"], p["grid"])
    options=dict(workers=p["workers"],directory=run.root/"checkpoints")
    try:
        job=ScanJob(spec,**options)
    except ValueError:
        run.warn("断点不完整，已重新进行扫描。|Invalid checkpoint. Recomputed the map.")
        job=ScanJob(spec,resume=False,**options)
    job.start()
    try:
        while job.snapshot()["status"] == "running":
            info = job.snapshot()
            n = len(info["rows"])
            run.progress(n/info["total"], f"Cantera   {n} / {info['total']}")
            sleep(.12)
    except Cancelled:
        job.cancel()
        while job.snapshot()["status"] == "running":
            sleep(.05)
        raise
    if job.status != "complete":
        raise ValueError(job.error or job.status)
    grid = job.result()
    if not run.result["metrics"]:
        run.metric("有效工况|Valid points", f"{np.count_nonzero(grid.valid_mask)} / {spec.total}")
    if p["study"]=="altitude_mach":
        run.note("高度扫描统一采用标准大气。|Altitude sweeps use the standard atmosphere.")
    run.result["resumed"] = job.resumed_points
    rows = map_table(grid).to_dict("records")
    outside = 0
    # Keep the inlet used by each worker. Altitude and OPR can place the
    # compressed air outside a species fit even for a valid reference case.
    for point in job.snapshot()["rows"]:
        row = rows[point["index"]]
        temperature = point.get("burner_inlet_K")
        row["burner_inlet_K"] = temperature
        limits = backend.temperature_extrapolations(temperature,"air") if temperature is not None else []
        row["air_extrapolation"] = ", ".join(f"{name} [{lo:g}, {hi:g}] K" for name,lo,hi in limits)
        outside += bool(limits)
    if outside:
        run.warn(f"{outside} 个扫描点超出进口空气热力学拟合范围，详见发动机热图数据表。|"
                 f"{outside} points use extrapolated inlet air properties. See the engine map table.")
    run.table("engine_map", rows)
    if grid.issue_counts:
        counts = ", ".join(f"{code} × {n}" for code,n in grid.issue_counts)
        run.warn(f"无效点在热图中留空。{counts}|Invalid points are blank in the map. {counts}")
    def axis(name):
        unit = {"altitude_m":"m", "turbine_inlet_temperature_k":"K"}.get(name)
        return "|".join(f"{text} ({unit})" for text in LABELS[name].split("|")) if unit else LABELS[name]

    for title, z, unit in (("净推力分布|Thrust map",grid.net_thrust_kn,"kN"),
                           ("耗油率分布|TSFC map",grid.tsfc_kg_per_kn_h,"kg/(kN·h)")):
        run.heat(title, axis(grid.x_name), axis(grid.y_name), grid.x_values, grid.y_values, z, unit)


def check_temperature_ranges(backend, run, states):
    """Keep converged values and show precisely which fits were extrapolated."""
    rows = []
    for stage, temperature, stream in states:
        groups = {}
        for species, low, high in backend.temperature_extrapolations(temperature,stream):
            rows.append(dict(chemistry_stage=stage, species=species, temperature_K=temperature,
                             fit_min_K=low, fit_max_K=high))
            groups.setdefault((low,high),[]).append(species)
        for (low,high),names in groups.items():
            label = {"fuel":("燃料","Fuel"), "inlet":("燃烧室进口","Burner inlet"),
                     "equilibrium":("燃烧室出口","Burner outlet"), "primary":("主燃区","Primary zone"),
                     "diluted":("掺混后","After dilution")}[stage]
            names_text = ", ".join(names[:5])+(" …" if len(names)>5 else "")
            run.warn(f"{label[0]} {temperature:.1f} K 超出 {names_text} 的热力学拟合范围 "
                     f"{low:g}–{high:g} K。涉及这些组分的结果使用了外推值。|"
                     f"{label[1]} at {temperature:.1f} K is outside the {low:g}–{high:g} K "
                     f"thermodynamic range of {names_text}. Their properties are extrapolated.")
    if rows:
        run.table("thermo_limits",rows)


def extended(p, run):
    from gas_turbine_cycle import turbofan_ui as tables
    from gas_turbine_cycle.turbofan import solve_turbofan
    from gas_turbine_cycle.combustion import CanteraCombustionBackend, solve_finite_rate
    from gas_turbine_cycle.mechanisms import resolve_mechanism
    from gas_turbine_cycle.cases import mechanism_fingerprint
    base = inputs("engine", p)
    spec = resolve_mechanism(p["mechanism"])
    run.result["mechanism"] = mechanism_fingerprint(p["mechanism"])
    run.progress(.01, "燃烧平衡|Combustion equilibrium")
    backend = CanteraCombustionBackend(spec)
    result = solve_turbofan(base, combustion=backend)
    states = [("fuel",base.fuel_temperature_k,"fuel")]
    if "3" in result.stations:
        states.append(("inlet",result.stations["3"].temperature_k,"air"))
    if "4" in result.stations:
        states.append(("equilibrium",result.stations["4"].temperature_k,"products"))
    if not result.valid:
        why = " · ".join(result.issues)
        if p["study"] in ("point","finite"):
            raise ValueError(why)
        run.warn(f"单点无解，仅显示扫描。{why}|Invalid reference point. Map only. {why}")
        check_temperature_ranges(backend,run,states)
        engine_scan(p, base, run, backend)
        return
    run.metric(NET, result.thrust.net_thrust_n/1000, "kN")
    run.metric("TSFC", result.metrics.tsfc_kg_per_kn_h, "kg/(kN·h)")
    run.metric("燃油流量|Fuel flow", result.metrics.fuel_mass_flow_kg_s, "kg/s")
    run.metric("总效率|Overall efficiency", 100*result.metrics.overall_efficiency, "%")
    station_charts(run, result.stations.values())
    for name, fn in (("stations",tables.station_table),("spools",tables.spool_table),
                     ("nozzles",tables.nozzle_table),("thrust",tables.thrust_table),
                     ("metrics",tables.metrics_table)):
        run.table(name, fn(result).to_dict("records"))
    run.table("composition", tables.equilibrium_species_table(result.combustion).to_dict("records"))
    run.table("combustion", [{k:v for k,v in asdict(result.combustion).items()
                              if not isinstance(v, (dict, tuple))}])
    run.note("双轴分排设计点，未进行固定几何非设计点匹配。|Two-spool separate-exhaust design point. No fixed-geometry off-design matching.")
    if not p["flight_mach"]:
        run.note("静止工况有推力，推进有用功率 F·V 为零，总效率因此为零。|At rest the engine makes thrust but useful propulsive power F·V and overall efficiency are zero.")
    if not spec.supports_nox:
        run.note("正十二烷回退机理不代表 Jet-A HyChem，不提供 NOx。|Built-in n-dodecane is a fallback fuel with no NOx prediction.")
    else:
        run.note("HyChem A2 · 高温气相反应，不含 NTC 低温化学。|HyChem A2 · high-temperature gas phase without low-temperature NTC chemistry.")
    if p["study"] == "finite":
        run.progress(.2, "有限速率反应器|Finite-rate reactor")
        rate = solve_finite_rate(result.combustion, inlet_air=result.stations["3"],
                                 local_equivalence_ratio=p["phi"], residence_times_s=[p["residence"]/1000])
        if rate.issues:
            run.warn(" · ".join(rate.issues))
        if rate.points:
            run.table("finite_rate", tables.finite_rate_table(rate).to_dict("records"))
            for point in rate.points:
                states.extend([("primary",point.primary_temperature_k,"products"),
                               ("diluted",point.diluted_temperature_k,"products")])
                if point.issues:
                    run.warn(" · ".join(point.issues))
        run.note("均相反应器只表示机理趋势，不能用于排放认证。|Homogeneous reactor trends are not certified emissions.")
    elif p["study"] != "point":
        engine_scan(p, base, run, backend)
    check_temperature_ranges(backend,run,states)


def compute(module, p, run):
    if module == "cycle":
        brayton(p, run)
    elif module in ("nozzle", "flow"):
        basic(module, p, run)
    elif module in ("jet", "fan"):
        simple(module, p, run)
    elif module == "engine":
        extended(p, run)
    elif module == "verify":
        from gas_turbine_cycle.verification import run_benchmarks
        df = run_benchmarks()
        run.table("verification", df.to_dict("records"))
        run.metric("校核通过|Passed", f"{df.passed.sum()} / {len(df)}")
        run.metric("工况|Cases", df.case.nunique())
        run.metric("最大绝对误差|Max absolute error", df.absolute_error.max())
        run.lines("误差与容差比|Error relative to tolerance", "指标编号|Metric index", "|Δ| / tolerance",
                  *[[case, list(range(1,len(part)+1)), (part.absolute_error/part.absolute_tolerance).values]
                    for case,part in df.groupby("case")])
        if not df.passed.all():
            run.warn("未通过独立解析校核。|Analytic verification failed.")
        run.note("校核定比热条件下的公式实现，不能替代发动机实验验证。|Analytic checks use matched constant-property assumptions. No measured engine validation.")
    else:
        raise ValueError("Unsupported study")
