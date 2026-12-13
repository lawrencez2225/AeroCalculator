"""User-facing model catalogue and validation shared by the UI and workers."""
from __future__ import annotations
from dataclasses import dataclass, fields
from functools import lru_cache
from math import isfinite
from xfoil_mac.naca import parse_naca

from gas_turbine_cycle.aet import TurbojetInputs
from gas_turbine_cycle.aet_turbofan import TurbofanInputs as FanInputs
from gas_turbine_cycle.models import CycleInputs
from gas_turbine_cycle.turbofan_models import TurbofanInputs

MODULES = {
    "airfoil": ("翼型分析|Airfoil analysis", "计算升阻、压力分布和流动分离|Inspect lift, drag, pressure and boundary layers."),
    "wing": ("机翼分析|Wing analysis", "预览三维机翼，计算载荷和阻力|Preview a 3D wing and solve loads and drag."),
    "cycle": ("热力循环|Brayton cycle", "对比理想与实际循环的热效率|Compare ideal and actual cycle efficiency."),
    "flow": ("总静参数|Flow relations", "从静态参数计算滞止状态和速度|Find stagnation conditions and flow speed."),
    "nozzle": ("喷管分析|Nozzle", "计算出口状态与面积，判断堵塞|Size the exit and check for choking."),
    "jet": ("简化涡喷|Turbojet", "分解单轴涡喷的动量与压力推力|Separate momentum and pressure thrust."),
    "fan": ("简化涡扇|Turbofan", "分析涵道比对推力和油耗的影响|Explore bypass ratio, thrust and fuel use."),
    "engine": ("完整发动机|Extended engine", "求解双轴分排涡扇的燃烧与轴功|Solve two-spool power and combustion."),
    "verify": ("模型校核|Verification", "用独立解析解校核三个标准算例|Check three cases against analytic solutions."),
}
GROUPS = (("气动分析|Aerodynamics", ("airfoil", "wing")),
          ("热力与教学|Thermodynamics", ("cycle", "flow", "nozzle")),
          ("航空推进|Propulsion", ("jet", "fan", "engine", "verify")))
MODELS = {"cycle": CycleInputs, "jet": TurbojetInputs, "fan": FanInputs, "engine": TurbofanInputs}
ON_OFF = {False: "关闭|Off", True: "开启|On"}
NOZZLES = {"convergent": "收敛喷管|Convergent", "fully_expanded": "完全膨胀|Fully expanded"}
GRID = {n: f"{n} × {n}" for n in (21, 31, 41, 61)}
LABELS = {
    "ambient_temperature_k": "环境静温|Static temperature",
    "ambient_pressure_pa": "环境静压|Static pressure",
    "inlet_temperature_k": "进口温度|Inlet temperature",
    "inlet_pressure_pa": "进口压力|Inlet pressure",
    "pressure_ratio": "压气机压比|Pressure ratio",
    "turbine_inlet_temperature_k": "涡轮进口温度|Turbine entry temperature",
    "compressor_efficiency": "压气机效率|Compressor efficiency",
    "turbine_efficiency": "涡轮效率|Turbine efficiency",
    "flight_mach": "飞行马赫数|Flight Mach",
    "air_mass_flow_kg_s": "空气流量|Air flow",
    "core_mass_flow_kg_s": "核心流量|Core mass flow",
    "core_air_mass_flow_kg_s": "核心空气流量|Core air flow",
    "bypass_ratio": "涵道比|Bypass ratio",
    "overall_pressure_ratio": "总压比|Overall pressure ratio",
    "fan_pressure_ratio": "风扇压比|Fan pressure ratio",
    "core_fan_pressure_ratio": "内涵风扇压比|Core fan pressure ratio",
    "intake_pressure_recovery": "进气道总压恢复|Intake pressure recovery",
    "inlet_pressure_recovery": "进口总压恢复|Inlet pressure recovery",
    "combustor_pressure_recovery": "燃烧室总压恢复|Combustor pressure recovery",
    "duct_pressure_recovery": "导管总压恢复|Duct pressure recovery",
    "core_duct_pressure_recovery": "内涵总压恢复|Core duct recovery",
    "bypass_duct_pressure_recovery": "外涵总压恢复|Bypass duct recovery",
    "combustion_efficiency": "燃烧效率|Combustion efficiency",
    "mechanical_efficiency": "机械效率|Mechanical efficiency",
    "fan_efficiency": "风扇效率|Fan efficiency",
    "hp_turbine_efficiency": "高压涡轮效率|HP turbine efficiency",
    "lp_turbine_efficiency": "低压涡轮效率|LP turbine efficiency",
    "hpc_efficiency": "高压压气机效率|HPC efficiency",
    "hpt_efficiency": "高压涡轮效率|HPT efficiency",
    "lpt_efficiency": "低压涡轮效率|LPT efficiency",
    "high_spool_mechanical_efficiency": "高压轴机械效率|HP shaft efficiency",
    "low_spool_mechanical_efficiency": "低压轴机械效率|LP shaft efficiency",
    "core_nozzle_efficiency": "核心喷管效率|Core nozzle efficiency",
    "bypass_nozzle_efficiency": "外涵喷管效率|Bypass nozzle efficiency",
    "fuel_lhv_j_kg": "燃料低热值|Fuel heating value",
    "fuel_lhv_j_per_kg": "燃料低热值|Fuel heating value",
    "fuel_temperature_k": "燃油温度|Fuel temperature",
    "include_fuel_mass": "考虑燃油增质|Include fuel mass",
    "nozzle_mode": "喷管形式|Nozzle model",
    "altitude_m": "飞行高度|Altitude",
    "ambient_mode": "大气模型|Atmosphere",
    "manual_ambient_temperature_k": "手动静温|Manual temperature",
    "manual_ambient_pressure_pa": "手动静压|Manual pressure",
}
HINTS = {
    "re": "雷诺数衡量惯性与黏性作用的相对强度。|Ratio of inertial to viscous effects.",
    "mach": "来流速度与当地声速之比。限亚声速。|Freestream speed divided by local sound speed. Subsonic only.",
    "pressure_ratio": "压气机出口总压与进口总压之比。|Ratio of compressor exit to inlet total pressure.",
    "turbine_inlet_temperature_k": "燃烧室出口的总温，影响涡轮可用焓降。|Combustor exit total temperature sets available turbine enthalpy drop.",
    "bypass_ratio": "外涵质量流量与核心质量流量之比。|Bypass mass flow divided by core flow.",
    "ncrit": "转捩放大因子的对数，较低值通常意味着较早转捩。|Log amplification threshold. Lower values favor earlier transition.",
    "profile_drag": "按参考面积归一的型阻系数，将与诱导阻力分列。|Profile drag coefficient referenced to wing area, separate from induced drag.",
    "altitude_m": "采用标准大气时由高度计算环境温压。|The standard atmosphere derives static conditions from altitude.",
    "mechanism": "正十二烷回退机理不预测 NOx。HyChem 需先在资源管理中安装。|The fallback fuel does not predict NOx. Install HyChem in Resources first.",
}


@dataclass(frozen=True)
class Field:
    key: str
    label: str
    default: object
    unit: str = ""
    low: float = -1e12
    high: float = 1e12
    options: dict | None = None
    advanced: bool = False
    allow_thin_plate: bool = False

    def validate(self, value):
        if self.options is not None:
            ok = type(value) is type(self.default) and value in self.options
        elif isinstance(self.default, str):
            return parse_naca(value, thin=self.allow_thin_plate).code
        else:
            ok = (type(value) in (float, int) and self.low <= value <= self.high and isfinite(value)
                  and (not isinstance(self.default, int) or int(value) == value))
        if not ok:
            raise ValueError(f"{self.key}: 无效值 · Invalid value ({value!s:.64})")
        return type(self.default)(value)


def option(key, label, default, options, advanced=False):
    return Field(key, label, default, options=options, advanced=advanced)


def model_field(field, module):
    k, v = field.name, field.default
    if k == "ambient_mode":
        return option(k, LABELS[k], v, {"isa": "标准大气|ISA", "manual": "手动|Manual"})
    if k == "nozzle_mode":
        return option(k, LABELS[k], v, NOZZLES)
    if isinstance(v, bool):
        return option(k, LABELS[k], v, ON_OFF, True)
    unit = next((u for suffix, u in (("_k", "K"), ("_pa", "Pa"), ("_kg_s", "kg/s"),
                 ("_m", "m"), ("_kg", "J/kg")) if k.endswith(suffix)), "")
    advanced = (k.endswith(("efficiency", "recovery")) and module != "cycle") or k.startswith("fuel_")
    bounds = {"altitude_m": (0, 15000), "flight_mach": (0, 5), "bypass_ratio": (0, 20),
              "pressure_ratio": (2, 60), "fan_pressure_ratio": (1, 10),
              "core_fan_pressure_ratio": (1, 10), "overall_pressure_ratio": (2, 60)}
    if module == "cycle":
        bounds.update(inlet_temperature_k=(250, 330), inlet_pressure_pa=(50000, 150000),
                      pressure_ratio=(2, 60), turbine_inlet_temperature_k=(1000, 1800),
                      compressor_efficiency=(.7, 1), turbine_efficiency=(.7, 1))
    elif module == "engine":
        from gas_turbine_cycle.cases import BOUNDS
        bounds.update(BOUNDS)
    default = (1e-9, 1) if k.endswith(("efficiency", "recovery")) else (1e-6, 1e10)
    return Field(k, LABELS[k], v, unit, *bounds.get(k, default), advanced=advanced)


@lru_cache
def schema(module):
    f = Field
    if module in MODELS:
        group = [model_field(v, module) for v in fields(MODELS[module])]
        if module == "cycle":
            group.extend([option("map", "压比与温度热图|Performance map", False, ON_OFF),
                          option("grid", "网格分辨率|Grid", 21, GRID, True)])
        elif module == "fan":
            group += [option("sweep", "涵道比扫描|Bypass sweep", True, ON_OFF),
                      f("bpr_max", "扫描上限|Maximum BPR", 15.0, "", 0.1, 20, advanced=True)]
        elif module == "engine":
            group += [option("mechanism", "燃烧机理|Mechanism", "ndodecane-reitz", {
                "ndodecane-reitz": "正十二烷 · 内置|n-Dodecane · built-in", "hychem-a2-nox": "Jet-A · HyChem"}),
                option("study", "分析项目|Study", "point", {
                    "point": "设计点|Design point", "finite": "有限速率燃烧|Finite-rate chemistry",
                    "bpr_fpr": "涵道比 × 风扇压比|BPR × FPR", "opr_tit": "总压比 × 温度|OPR × TIT",
                    "altitude_mach": "高度 × 马赫数|Altitude × Mach"}),
                option("grid", "扫描网格|Scan grid", 21, GRID, True),
                f("workers", "扫描进程数|Scan workers", 2, "", 1, 4, advanced=True),
                f("phi", "局部当量比|Local equivalence ratio", 0.8, "", 0.5, 1.2, advanced=True),
                f("residence", "停留时间|Residence time", 2.0, "ms", 0.1, 50, advanced=True)]
        return group
    alpha = [f("start", "起始攻角|Start angle", -2.0, "°", -180, 180),
             f("end", "结束攻角|End angle", 8.0, "°", -180, 180),
             f("step", "攻角步长|Step", 2.0, "°", -180, 180)]
    aero = [f("naca", "翼型编号|Airfoil code", "2412" if module == "airfoil" else "0012", "NACA",
              allow_thin_plate=module=="wing"),
            f("mach", "马赫数|Mach", 0.1, "", 0, 0.9999)]
    target = f("cl", "目标升力系数|Target lift", 0.5, "CL", -5, 5)
    if module == "airfoil":
        return aero + [f("re", "雷诺数|Reynolds number", 1000000., "", 1, 1e10),
            option("study", "求解方式|Study", "alpha", {
                "alpha": "攻角扫描|Angle sweep", "cl": "指定升力|Target CL",
                "re": "雷诺数扫描|Re sweep", "mach": "马赫数扫描|Mach sweep"}),
            *alpha, target,
            f("re_end", "终止雷诺数|Final Reynolds", 2000000., "", 1, 1e10),
            f("mach_end", "终止马赫数|Final Mach", 0.3, "", 0, 0.9999),
            f("count", "采样点数|Samples", 5, "", 2, 200),
            f("panels", "面板数|Panels", 240, "", 40, 500, advanced=True),
            option("panel_check", "面板敏感性检查|Panel sensitivity", False, ON_OFF, advanced=True),
            f("ncrit", "转捩阈值|Transition Ncrit", 9., "", 0.01, 20, advanced=True),
            f("xtr_top", "上表面强制转捩|Upper trip", 1., "x/c", 0, 1, advanced=True),
            f("xtr_bottom", "下表面强制转捩|Lower trip", 1., "x/c", 0, 1, advanced=True),
            f("iterations", "迭代上限|Iterations", 200, "", 1, 10000, advanced=True)]
    if module == "wing":
        return aero + [
            f("span", "翼展|Span", 8., "m", 0.01, 500),
            f("root", "根弦长|Root chord", 1., "m", 0.001, 100),
            f("tip", "梢弦长|Tip chord", 1., "m", 0.001, 100),
            f("sweep", "前缘后掠角|LE sweep", 0., "°", -80, 80),
            f("dihedral", "上反角|Dihedral", 0., "°", -80, 80),
            f("twist", "翼尖扭转|Tip twist", -1., "°", -45, 45),
            option("study", "求解方式|Study", "alpha", {"alpha": "攻角扫描|Angle sweep", "cl": "指定升力|Target CL"}),
            *alpha, target, f("beta", "侧滑角|Sideslip", 0., "°", -90, 90, advanced=True),
            option("viscous", "型阻模型|Profile drag model", False, {
                False: "指定系数|Prescribed CD", True: "XFOIL 逐条带|XFOIL strips"}),
            f("re_ref", "参考弦长雷诺数|Reference chord Re", 1.e6, "", 1000, 1e10),
            f("profile_drag", "型阻系数|Profile drag", 0.008, "CD", 0, 1, advanced=True),
            f("nx", "弦向面板|Chordwise panels", 12, "", 2, 60, advanced=True),
            f("ny", "展向面板|Spanwise panels", 24, "", 2, 100, advanced=True)]
    if module == "flow":
        return [f("temp", "静温|Static temperature", 288.15, "K", 1, 5000),
                f("pressure", "静压|Static pressure", 101325., "Pa", 1, 1e9),
                f("mach", "马赫数|Mach", 0.8, "", 0, 10),
                f("gamma", "比热比|Heat capacity ratio", 1.4, "", 1.01, 2, advanced=True)]
    if module == "nozzle":
        return [f("temp", "总温|Total temperature", 900., "K", 1, 5000),
                f("pressure", "总压|Total pressure", 240000., "Pa", 1, 1e9),
                f("ambient", "背压|Back pressure", 101325., "Pa", 1, 1e9),
                f("mass", "质量流量|Mass flow", 20., "kg/s", 1e-5, 1e5),
                option("mode", "喷管形式|Nozzle model", "convergent", NOZZLES)]
    if module == "verify":
        return []
    raise ValueError("Unknown model")


def visible(module, key, params):
    if module == "wing" and key in ("viscous", "re_ref"):
        return key == "viscous" or params["viscous"]
    if key == "profile_drag" and params.get("viscous"):
        return False
    if module == "wing" and "wing_data" in params:
        return False
    if module == "airfoil" and "coordinates" in params and key == "naca":
        return False
    study = params.get("study")
    if key in ("end", "step", "start", "cl", "re_end", "mach_end", "count"):
        return {"start": study != "cl", "end": study == "alpha", "step": study == "alpha",
                "cl": study == "cl", "re_end": study == "re", "mach_end": study == "mach",
                "count": study in ("re", "mach")}[key]
    if key.startswith("manual_"):
        return params["ambient_mode"] == "manual"
    if key == "altitude_m":
        return params["ambient_mode"] == "isa"
    if key in ("grid", "workers"):
        return params.get("map") or study in ("bpr_fpr", "opr_tit", "altitude_mach")
    if key in ("phi", "residence"):
        return study == "finite"
    if key == "bpr_max":
        return params["sweep"]
    return True


def defaults(module):
    return {f.key: f.default for f in schema(module)}


def validate(module, raw):
    if not isinstance(raw, dict):
        raise ValueError("Invalid parameters")
    out = {f.key: f.validate(raw.get(f.key, f.default)) for f in schema(module)}
    extra = {"airfoil": {"coordinates", "filename"}, "wing": {"wing_data", "filename"}}.get(module, set())
    if set(raw) - out.keys() - extra:
        raise ValueError("Unsupported parameters")
    for k in extra.intersection(raw):
        out[k] = raw[k]
    if "filename" in out and not isinstance(out["filename"], str):
        raise ValueError("Invalid filename")
    if "coordinates" in out:
        coords = out["coordinates"]
        if (not isinstance(coords, list) or not 5 <= len(coords) <= 2000
            or not all(len(xy) == 2 and all(type(v) in (float, int) and isfinite(v) for v in xy) for xy in coords)):
            raise ValueError("Invalid coordinates")
    if "wing_data" in out:
        from .aero import validate_wing
        validate_wing(out["wing_data"])
    if module == "wing" and out["viscous"]:
        sections = (s for wing in out.get("wing_data", {}).get("surfaces", [])
                    for s in wing["sections"]) if "wing_data" in out else [{"naca":out["naca"]}]
        if any("naca" in s and parse_naca(str(s["naca"]), thin=True).thickness==0 for s in sections):
            raise ValueError("XFOIL 型阻估算需要非零厚度。|XFOIL strip drag requires finite thickness.")
    return out
