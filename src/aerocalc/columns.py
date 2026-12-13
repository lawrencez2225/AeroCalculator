"""Localized table headings and units. Exported machine keys never change."""

from gas_turbine_cycle.table_labels import _DISPLAY_LABELS, _DISPLAY_VALUES
from .config import LABELS
from .core import tr


HEADERS = {k: "|".join(v) for k, v in _DISPLAY_LABELS.items()}
HEADERS.update({
    "chemistry_stage":"燃烧阶段|Combustion stage",
    "burner_inlet_K":"燃烧室进口温度 / K|Burner inlet / K",
    "air_extrapolation":"空气组分外推及拟合范围|Extrapolated air species and fit limits",
    "fit_min_K":"拟合温度下限 / K|Lower limit / K", "fit_max_K":"拟合温度上限 / K|Upper limit / K",
    "quantity": "物理量|Quantity",
    "point": "工况|Case", "point_index":"序号|Point", "status": "诊断|Status",
    "reason": "原因|Reason", "issue":"原因|Reason", "valid":"有效|Valid",
    "alpha":"攻角 α (°)|Angle α (°)", "Alpha":"攻角 α (°)|Angle α (°)",
    "Beta":"侧滑角 β (°)|Sideslip β (°)", "surface":"表面|Surface",
    "Top_Xtr":"上表面转捩 x/c|Upper transition x/c",
    "Bot_Xtr":"下表面转捩 x/c|Lower transition x/c",
    "panels":"原面板数|Base panels", "check_panels":"复算面板数|Check panels",
    "check_CL":"复算 CL|Check CL", "check_CD":"复算 CD|Check CD", "check_CM":"复算 CM|Check CM",
    "check_alpha":"复算 α (°)|Check α (°)", "delta_alpha":"Δα (°)",
    "delta_CL":"ΔCL", "delta_CD":"ΔCD", "delta_CM":"ΔCM",
    "delta_CD_pct":"ΔCD (%)", "check_status":"复算诊断|Check status",
    "upper_separated":"上表面分离占比|Upper separated fraction",
    "lower_separated":"下表面分离占比|Lower separated fraction",
    "Dstar":"位移厚度 δ*/c|Displacement δ*/c", "Theta":"动量厚度 θ/c|Momentum θ/c",
    "CLtot":"总升力系数 CL|Total CL", "CDind":"诱导阻力 CDi|Induced CD",
    "CDvis":"给定型阻 CDv|Prescribed CD", "CDtot":"AVL 总阻力|AVL total CD",
    "Cmtot":"俯仰力矩 Cm|Pitching Cm", "CD_profile":"估算型阻|Estimated profile CD",
    "CD_total":"含估算型阻的 CD|CD with profile estimate",
    "section_coverage":"有效面积比例|Area coverage", "Chord":"弦长 (m)|Chord (m)",
    "Area":"面积 (m²)|Area (m²)", "c_cl":"c · Cl (m)", "cd_section":"截面 Cd|Section Cd",
    "section_status":"截面诊断|Section status", "section_method":"求解方法|Method",
    "mode":"模式|Mode", "label":"站位|Station", "cycle":"循环|Cycle",
    "state_label":"状态|State", "process":"过程|Process", "stream":"流路|Stream",
    "temperature_k":"温度 (K)|Temperature (K)", "pressure_pa":"压力 (Pa)|Pressure (Pa)",
    "pressure_kpa":"压力 (kPa)|Pressure (kPa)", "enthalpy_j_per_kg":"比焓 (J/kg)|Enthalpy (J/kg)",
    "entropy_j_per_kg_k":"比熵 (J/(kg·K))|Entropy (J/(kg·K))",
    "entropy_kj_per_kg_k":"比熵 (kJ/(kg·K))|Entropy (kJ/(kg·K))",
    "cp_j_per_kg_k":"cp (J/(kg·K))", "cv_j_per_kg_k":"cv (J/(kg·K))",
    "compressor_work_j_per_kg":"压缩比功 (J/kg)|Compressor work (J/kg)",
    "turbine_work_j_per_kg":"涡轮比功 (J/kg)|Turbine work (J/kg)",
    "net_work_j_per_kg":"净比功 (J/kg)|Net work (J/kg)",
    "heat_input_j_per_kg":"加热量 (J/kg)|Heat input (J/kg)",
    "heat_rejected_j_per_kg":"放热量 (J/kg)|Heat rejected (J/kg)",
    "back_work_ratio":"背功比|Back work ratio", "efficiency_pct":"热效率 (%)|Efficiency (%)",
    "thermal_efficiency":"热效率|Thermal efficiency", "overall_efficiency":"总效率|Overall efficiency",
    "propulsive_efficiency":"推进效率|Propulsive efficiency", "pressure_ratio":"压比|Pressure ratio",
    "T0_K":"总温 (K)|Total temperature (K)", "p0_Pa":"总压 (Pa)|Total pressure (Pa)",
    "flow_parameter":"无量纲流量|Flow parameter", "speed_m_s":"速度 (m/s)|Speed (m/s)",
    "back_Pa":"背压 (Pa)|Back pressure (Pa)", "area_m2":"面积 (m²)|Area (m²)",
    "mach":"Mach", "velocity_m_s":"流速 (m/s)|Velocity (m/s)",
    "mass_flux_kg_s_m2":"质量通量 (kg/(s·m²))|Mass flux (kg/(s·m²))",
    "critical_pressure_pa":"临界压力 (Pa)|Critical pressure (Pa)",
    "pressure_thrust_n":"压力推力 (N)|Pressure thrust (N)",
    "net_thrust_n":"净推力 (N)|Net thrust (N)", "gross_thrust_n":"总推力 (N)|Gross thrust (N)",
    "momentum_thrust_n":"动量推力 (N)|Momentum thrust (N)", "ram_drag_n":"冲压阻力 (N)|Ram drag (N)",
    "tsfc_kg_n_s":"TSFC (kg/(N·s))", "TSFC":"TSFC (kg/(kN·h))",
    "net_kN":"净推力 (kN)|Net thrust (kN)", "core_kN":"核心推力 (kN)|Core thrust (kN)",
    "bypass_kN":"外涵推力 (kN)|Bypass thrust (kN)", "bypass_ratio":"涵道比|Bypass ratio",
    "fuel_air_ratio":"油气比|Fuel/air ratio", "fuel_mass_flow_kg_s":"燃油流量 (kg/s)|Fuel rate (kg/s)",
    "equivalence_ratio":"当量比|Equivalence ratio", "mechanism_key":"机理|Mechanism",
    "supports_nox":"含 NOx|Includes NOx", "normalized_element_residual":"元素相对残差|Element residual",
    "normalized_energy_residual":"能量相对残差|Energy residual",
    "normalized_mass_residual":"质量相对残差|Mass residual",
    "case":"算例|Case", "passed":"通过|Passed", "reference":"解析值|Reference",
    "computed":"计算值|Computed", "absolute_error":"绝对误差|Absolute error",
    "relative_error":"相对误差|Relative error", "absolute_tolerance":"绝对容差|Absolute tolerance",
})
VALUES = {k: "|".join(v) for k, v in _DISPLAY_VALUES.items()}
VALUES.update({
    "fuel":"燃料|Fuel", "inlet":"燃烧室进口|Burner inlet", "equilibrium":"燃烧室出口|Burner outlet",
    "primary":"主燃区|Primary zone", "diluted":"掺混后|After dilution",
    "upper": "上表面|Upper", "lower": "下表面|Lower", "wake":"尾迹|Wake",
    "ok":"通过|OK", "invalid":"无效|Invalid", "suspect":"存疑|Suspect",
    "unchecked":"未检查|Unchecked", "direct":"直接求解|Direct",
    "interpolated":"插值|Interpolated", "ideal":"理想|Ideal", "actual":"实际|Actual",
    "real":"实际|Actual", "contribution":"贡献项|Contribution",
    "convergent":"收敛喷管|Convergent", "fully_expanded":"完全膨胀|Fully expanded",
    "core_nozzle":"核心喷管|Core nozzle", "bypass_nozzle":"外涵喷管|Bypass nozzle",
    "nozzle":"喷管|Nozzle", "bpr_fpr":"BPR × FPR", "opr_tit":"OPR × TIT",
    "altitude_mach":"高度 × Mach|Altitude × Mach",
})


def heading(key, lang):
    return tr(HEADERS.get(key,key),lang)


def display_value(key, value, lang):
    if not isinstance(value,str):
        return value
    if key=="role" and value=="total":
        return tr("合计|Total",lang)
    if key in ("x_name","y_name"):
        return tr(LABELS.get(value,value),lang)
    if key in ("surface","status","check_status","section_method","section_status","kind","mode","stream","chemistry_stage",
               "cycle","role","component","spool","nozzle","metric","map_kind"):
        return tr(VALUES.get(value,value),lang)
    return value
