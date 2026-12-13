"""Short lessons for a live workspace. Reading a lesson never changes inputs."""

TITLES = (
    "准备算例|Set up the case",
    "核对并计算|Check and run",
    "读懂结果|Read the result",
    "再试一次|Explore",
    "保存与导出|Save and export",
)

# Each model supplies a starting point, something observable and an experiment.
LESSONS = {
    "airfoil": (
        "在 NACA 栏输入 2412。保留 Re = 100 万、Mach = 0.1，攻角从 −2° 到 8°，步长 2°。轮廓会随编号变化。|"
        "Enter 2412 in the NACA field. Use Re = 1e6, Mach 0.1 and −2° to 8° in 2° steps. Watch the profile change.",
        "计算后打开“计算结果 → 图表 → 压力分布”，选择一个工况读升力系数 CL 和阻力系数 CD。到“诊断”查看分离警告。|"
        "After running, open Results → Plots → Pressure distribution. Choose a point to read lift CL and drag CD. Check Diagnostics for separation warnings.",
        "点“参数设置”里的 NACA 菜单，试试 23012、23112 或 63-412。高级参数可打开面板敏感性检查，在“数据”中比较两次计算。|"
        "In Inputs choose 23012, 23112 or 63-412 from the NACA menu. Enable Panel sensitivity in advanced inputs and compare both grids in Data.",
    ),
    "wing": (
        "从翼展 8 m、根弦与梢弦均为 1 m 的矩形翼开始。选“指定升力”，目标 CL 取 0.5。拖动旋转，滚轮缩放，双击复位。|"
        "Start with an 8 m span and 1 m root and tip chords. Choose Target CL and set 0.5. Drag to rotate, scroll to zoom and double-click to reset.",
        "在展向载荷图上看升力如何从翼根分布到翼尖。诱导阻力和给定的型阻是两项，AVL 无法预测失速。|"
        "Inspect the load from root to tip. Distinguish induced drag from the specified profile drag. AVL does not predict stall.",
        "只把梢弦改为 0.6 m，再次计算，点“对比”。比较相同 CL 下的诱导阻力，留意参考面积也变了。|"
        "Set the tip chord to 0.6 m, run and compare induced drag at the same CL. Note the change in reference area.",
    ),
    "cycle": (
        "从压比 10、涡轮入口温度 1400 K 开始。先保留压气机与涡轮的实际效率，关闭热图。|"
        "Start at pressure ratio 10 and turbine inlet temperature 1400 K. Keep the default efficiencies and leave the map off.",
        "在示例中找实际热效率，约 35.12%。对照理想循环，看看压气机耗功和涡轮输出各怎样变化。|"
        "Find the example's actual efficiency, about 35.12%. Compare compressor work and turbine output with the ideal cycle.",
        "把压比调到 15，再运行并点“对比”。开启热图可同时观察压比和温度的影响，空白点没有有效解。|"
        "Try a pressure ratio of 15 and compare. Enable the map to explore pressure and temperature together. Blank cells have no valid solution.",
    ),
    "flow": (
        "用海平面示例，静温 288.15 K、静压 101325 Pa、马赫数 0.8。注意温度用开尔文。|"
        "Try static temperature 288.15 K, static pressure 101325 Pa and Mach 0.8. Enter temperatures in kelvin.",
        "比较总温与静温、总压与静压。示例气流等熵减速到静止后，温度和压力都升高。|"
        "Compare total and static values. Bringing this flow to rest isentropically raises both temperature and pressure.",
        "把马赫数改为 0，再计算。检查速度是否为零、总温总压是否分别等于静温静压。|"
        "Set Mach to zero and run again. Check for zero speed and equal total and static temperatures and pressures.",
    ),
    "nozzle": (
        "选收敛喷管，进口总温 900 K、总压 240000 Pa，环境静压 101325 Pa。|"
        "Choose Convergent with inlet total temperature 900 K, total pressure 240000 Pa and ambient pressure 101325 Pa.",
        "示例的收敛喷管出口达到声速。查看出口压力和环境压力的差值，它决定压力推力。|"
        "The example convergent nozzle reaches Mach 1 at the exit. Inspect the exit-to-ambient pressure difference that produces pressure thrust.",
        "把环境压力提高到 180000 Pa，重新计算。对比堵塞状态、出口马赫数和出口速度。|"
        "Raise ambient pressure to 180000 Pa and rerun. Compare choking, exit Mach and velocity.",
    ),
    "jet": (
        "从飞行马赫数 0.8、空气流量 20 kg/s、压气机压比 12 的示例开始。|"
        "Start with the sample at Mach 0.8, air flow 20 kg/s and compressor pressure ratio 12.",
        "在推力分解里区分动量项和压力项。看各站总温，找到燃烧加热和涡轮提取功的区段。|"
        "Separate momentum and pressure thrust. Find where combustion adds heat and the turbine extracts work in the station temperatures.",
        "只改飞行马赫数到 0.6，保持空气流量不变。对比净推力和单位推力耗油率 TSFC。|"
        "Try Mach 0.6 with the same air flow. Compare net thrust and thrust-specific fuel consumption (TSFC).",
    ),
    "fan": (
        "示例的核心流量为 20 kg/s，涵道比为 6。先算一算，外涵空气流量应为 120 kg/s。|"
        "Start with core flow 20 kg/s and bypass ratio 6. Predict the bypass air flow before running. It should be 120 kg/s.",
        "分别看内涵和外涵的推力贡献。TSFC 表示单位净推力的燃油消耗，比较时先核对单位。|"
        "Inspect core and bypass thrust separately. TSFC measures fuel consumption per unit net thrust. Check the units before comparing.",
        "把涵道比改成 4，保持核心流量不变。点“对比”，看看推力和 TSFC 的变化。此时总流量也改变了。|"
        "Try bypass ratio 4 at constant core flow. Compare thrust and TSFC. Remember total flow changes too.",
    ),
    "engine": (
        "先算海平面静止设计点，保留内置燃烧机理，关闭扫描。第一次计算可能稍久。|"
        "Start at sea level and zero speed with the bundled combustion mechanism and scans off. Allow time for the first run.",
        "先在“数据”查看高、低压轴功率残差，再读净推力和 TSFC。“诊断”中注意热力学外推。|"
        "Check both shaft power residuals in Data before reading thrust and TSFC. Look for property extrapolation in Diagnostics.",
        "保持标准大气，改高度为 1000 m。重新计算，比较两次进口条件和净推力。|"
        "Keep the standard atmosphere and try 1000 m altitude. Compare inlet conditions and net thrust.",
    ),
    "verify": (
        "本模块无需填写参数。三个标准算例将数值结果与独立解析解逐项比较。|"
        "No inputs needed. Three reference cases compare the numerical results with independent analytic solutions.",
        "查看通过项数，预期为 75 / 75。在“数据”找到误差与容差之比，数值不超过 1 才通过。|"
        "Expect 75 / 75 checks. Open Data and look for the ratio of error to tolerance. A value at or below 1 passes.",
        "找到最接近容差上限的一项，核对单位和参考值。通过这些校核只说明所测条件符合预期。|"
        "Find the value closest to the tolerance limit. Check its units and reference value. Passing covers only the tested conditions.",
    ),
}


def _read_polar(result):
    """Use a visible case number, including gaps where a solve failed."""
    tables = result.get("tables", {})
    points = [p for p in tables.get("polar", []) if p.get("CL") is not None]
    if not points:
        return LESSONS["airfoil"][1]
    point = min(points, key=lambda p: (p["status"] != "ok", abs(p["alpha"])))
    case = point["point"]
    inputs = result["inputs"]
    code = "" if "coordinates" in inputs else "NACA " + inputs["naca"] + "  "
    sweep = {"re":f"Re {point['Re']:.5g}", "mach":f"M {point['Mach']:.5g}"}.get(
        inputs["study"], f"α {point['alpha']:g}°")
    values = (f"{code}#{case}   {sweep}   "
              f"CL {point['CL']:.4f}   CD {point['CD']:.5f}")
    if point["status"] != "ok":
        return (f"{values}。此点有警告，先到“诊断”核对原因。|"
                f"{values}. This point is flagged. Check Diagnostics before using it.")
    if "sensitivity" in tables:
        return (f"{values}。到“数据 → 面板敏感性”核对两次诊断和 ΔCD。差值小也需要对照实验。|"
                f"{values}. Open Data → Panel sensitivity. Check both statuses and ΔCD. A small change still needs experimental validation.")
    return (f"{values}。选“图表 → 压力分布”的 #{case}，查看上下表面的压力差。|"
            f"{values}. Choose #{case} in Plots → Pressure distribution and compare upper and lower surfaces.")


def lesson(key, step, result=None):
    setup, reading, experiment = LESSONS[key]
    if key == "airfoil" and step == 2 and result:
        return _read_polar(result)
    return (
        setup,
        "点击“计算”，等待底部进度结束。若失败，打开“计算历史”查看日志。|"
        "Click Run and watch the progress at the bottom. If the task fails, inspect its log in History."
        if key == "verify" else
        "核对单位和高级参数。入门模式可点“核对参数”，然后点“计算”。失败时到“计算历史”查看日志。|"
        "Check units and advanced inputs. In Guided mode use Review, then Run. If the task fails, open its log in History.",
        reading,
        experiment,
        "点顶部保存图标。移动时带上 .aero 和配套的 runs- 目录。点“导出”保存当前表格 CSV 或离线 HTML 报告。|"
        "Use the save icon. Move the .aero file with its runs- folder. Export the active table as CSV or the offline report as HTML.",
    )[step]
