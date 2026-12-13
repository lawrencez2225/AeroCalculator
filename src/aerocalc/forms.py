"""Localized parameter editor. A valid edit updates only the changed input."""
from __future__ import annotations

from PySide6.QtCore import Qt, QEvent, QSize, Signal
from PySide6.QtWidgets import QWidget, QVBoxLayout, QSizePolicy, QMenu

from xfoil_mac.naca import parse_naca

from .widgets import box, button, entry, label, scroll, Choice, divider, FIELD_WIDTH, FIELD_HEIGHT
from .config import HINTS, schema, visible
from .core import tr
from .report import fmt

EXPLAIN = {
    "airfoil": "翼型绕流按二维黏性模型计算。先从小攻角开始，查看 CL 和 CD，再结合 Cp 与壁面摩擦判断可信范围。|"
               "Use small angles first. Read lift and drag alongside pressure and wall friction in this 2D viscous model.",
    "wing": "AVL 计算薄升力面上的三维载荷。选择逐条带型阻时，还会用 XFOIL 解各截面。|"
            "AVL predicts the loads on thin lifting surfaces. Strip drag also solves each section with XFOIL.",
    "cycle": "压比决定压气机的温升。对比理想和实际循环，观察压缩功怎样影响净功与热效率。|"
             "Pressure ratio sets the compressor temperature rise. Compare compression work, net output and efficiency.",
    "flow": "把流动等熵减速至静止，可得到总温和总压。静止来流的两组参数应当相等。|"
            "Decelerating a gas isentropically to rest gives its total state. At Mach zero the two states coincide.",
    "nozzle": "给定总态与背压，计算满足流量的出口面积。收敛喷管堵塞后，继续降低背压不会提高出口马赫数。|"
              "The exit area is sized for the mass flow. Once a converging nozzle chokes, reducing back pressure cannot raise exit Mach.",
    "jet": "涡轮向压气机供功。推力由出口动量与压力项相加，再减去来流冲压阻力。|"
           "A turbine drives the compressor. Net thrust equals exhaust momentum plus pressure thrust less inlet ram drag.",
    "fan": "两股气流分别由核心与外涵喷管排出。改变涵道比时，请同时关注净推力与单位推力耗油率。|"
           "The core and bypass exhaust separately. Compare net thrust and fuel consumed per unit of thrust as bypass ratio changes.",
    "engine": "高压轴驱动核心压气机，低压轴驱动风扇。请检查两根轴的功率残差、燃烧组分和喷管压比。|"
              "The high spool drives the core compressor and the low spool powers the fan. Check shaft residuals, species and nozzle pressure ratios.",
    "verify": "三个内置算例逐项比较数值结果和定比热解析解。图中误差与容差的比值应不大于 1。|"
              "Three built-in cases compare numerical and constant-property analytical results. An error-to-tolerance ratio above one fails.",
}
MEANING = {
    "naca":"输入 2412、23012、23112、63-412、653218 或 64A410。点 NACA 选择示例。|"
           "Type 2412, 23012, 23112, 63-412, 653218 or 64A410. Click NACA for examples.",
    "panel_check":"每个收敛点用另一组面板数再算一次。在数据表中查看差值。|"
                  "Repeat each converged point with another panel count. See the differences in Data.",
    "mach":"来流速度与当地声速之比。|Ratio of flow velocity to the local speed of sound.",
    "flight_mach":"飞行速度与环境声速之比。|Flight speed divided by ambient sound speed.",
    "re_ref":"按参考弦长定义，截面 Re 按当地弦长成比例换算。|Based on reference chord. Each strip scales with its chord.",
    "start":"来流与弦线的夹角，也是 Re 和 Mach 扫描的固定攻角。|Angle of attack, held fixed in Re and Mach sweeps.",
    "step":"相邻工况之间的攻角间隔，不能为零。|Nonzero angle increment between consecutive runs.",
    "cl":"调整攻角使升力系数达到指定值。|Solve for the incidence that gives the requested lift coefficient.",
    "span":"包括两侧机翼的总展长。|Full span including both halves.",
    "root":"机翼对称面处的弦长。|Chord at the plane of symmetry.",
    "tip":"翼尖截面的弦长。|Chord at the tip section.",
    "sweep":"正角使前缘向下游后掠。|Positive values move the tip leading edge downstream.",
    "twist":"相对根部安装角，负值为几何洗出。|Incidence relative to root. Negative values give washout.",
    "panels":"离散翼型轮廓的面板数量。|Number of panels along the airfoil contour.",
    "nx":"沿弦长的面板数。检查网格时也要加密展向，比较攻角、力矩与诱导阻力。|Panels along the chord. Refine the span as well and compare incidence, moment and induced drag.",
    "ny":"每侧半翼的条带数。镜像矩形翼的涡元总数为弦向面板数 × 展向面板数 × 2，最多 6000。|Strips per half-wing. A mirrored wing uses twice the chordwise count times the spanwise count, up to 6,000 vortices.",
    "iterations":"单个工况的黏性求解迭代次数上限。|Viscous iteration limit for a single point.",
    "gamma":"气体定压比热与定容比热之比。|Ratio of constant-pressure to constant-volume specific heat.",
    "ambient":"喷管外部环境静压，须低于进口总压。|Ambient pressure must be less than inlet stagnation pressure.",
    "overall_pressure_ratio":"核心压气系统的总压比。|Pressure ratio across the full core compression system.",
    "fan_pressure_ratio":"风扇出口总压与进口总压之比。|Total pressure rise ratio across the fan.",
    "phi":"一次区的实际油气比与化学计量油气比之比。|Primary-zone fuel to air ratio relative to stoichiometry.",
    "residence":"理想均相反应器中混合物的平均停留时间。|Mean time spent in the homogeneous reactor.",
    "grid":"横纵两轴的计算点数，网格越密计算量越大。|Samples along each axis. Denser maps take longer.",
    "workers":"并行计算扫描点的进程数，改变它不会修改物理模型。|Parallel scan processes. The physical model remains unchanged.",
    "xtr_top":"上表面的最迟转捩位置，用弦长归一化。|Latest allowed upper-surface transition in chord fractions.",
    "xtr_bottom":"下表面的最迟转捩位置，用弦长归一化。|Latest allowed lower-surface transition in chord fractions.",
}


NACA_EXAMPLES = (
    ("0012", "四位对称|Four-digit symmetric"),
    ("2412", "四位有弯度|Four-digit cambered"),
    ("23012", "五位普通|Five-digit normal"),
    ("23112", "五位反弯|Five-digit reflex"),
    ("63-412", "6 系列|6-series"),
    ("65(3)-218", "6 系列，等同 653218|6-series, also 653218"),
    ("65(3)-218 a=0.5", "6 系列，指定载荷|6-series, specified loading"),
    ("64A410", "6A 系列|6A-series"),
)


def naca_help(value, lang, thin):
    try:
        section=parse_naca(value,thin=thin)
    except ValueError as exc:
        return tr(str(exc),lang)
    if section.family=="4":
        kind=tr("四位数|Four-digit",lang)
    elif section.family=="5":
        kind=tr("五位反弯|Five-digit reflex" if section.code[2]=="1" else "五位普通|Five-digit normal",lang)
    else:
        kind=tr("6A 系列|6A-series" if section.family.endswith("A") else "6 系列|6-series",lang)
    parts=[kind, "NACA "+section.code, f"t/c = {section.thickness:.0%}"]
    if section.family!="4":
        parts.append(tr("设计 CL|Design CL",lang)+f" = {section.design_cl:g}")
    if section.family.startswith("6") and " a=" not in section.code:
        parts.append(f"a = {section.loading:g}")
    return "  ·  ".join(parts)


def field_help(f, lang):
    tip=MEANING.get(f.key, HINTS.get(f.key,""))
    if f.key.endswith("pressure_recovery"):
        tip="下游总压与上游总压之比。|Downstream total pressure divided by upstream total pressure."
    elif "mechanical_efficiency" in f.key:
        tip="传递至负载的轴功与涡轮输出功之比。|Shaft work delivered to the load divided by turbine work."
    elif f.key.endswith("flow_kg_s"):
        tip="每秒通过该截面的空气质量。|Air mass passing this section per second."
    elif f.key.endswith("efficiency") and "combustion" not in f.key:
        tip="描述实际过程相对于等熵过程的性能。|Performance relative to the isentropic process."
    parts=[tr(f.label,lang)]
    if not f.options and not isinstance(f.default,str):
        parts.append(f"{f.low:g} – {f.high:g} {f.unit}".strip())
    if tip:
        parts.append(tr(tip,lang))
    return "  ·  ".join(parts)


def advanced_changes(key, params):
    return [f for f in schema(key) if f.advanced and params[f.key]!=f.default and visible(key,f.key,params)]


def advanced_text(key, params, lang):
    changed=advanced_changes(key,params)
    if not changed:
        return ""
    return tr("高级参数已生效|Active advanced settings",lang)+"  ·  "+", ".join(
        tr(f.label,lang)+" "+fmt(f.options[params[f.key]] if f.options else params[f.key],lang)
        +(" "+f.unit if f.unit else "") for f in changed)


class ParameterPane(QWidget):
    edited=Signal()
    # Logical pixels. Both layouts share these columns, including rows
    # with a menu, no units, a warning border or hidden advanced settings.
    UNIT_WIDTH=60
    GAP=5
    # Room for the wrapped label, the scrollbar and the outer card margins.
    CARD_WIDTH=FIELD_WIDTH+UNIT_WIDTH+2*GAP+100+46

    def __init__(self, key, params, lang, pro, theme, drafts, expanded=False):
        super().__init__()
        self.key, self.params, self.lang, self.pro, self.theme, self.drafts = key,params,lang,pro,theme,drafts
        self.t=lambda s:tr(s,lang)
        self.expanded=expanded or bool(drafts)
        self.controls={}
        self.rows={}
        self.hints={}
        self.fields=schema(key)
        lay=QVBoxLayout(self)
        lay.setContentsMargins(0,0,0,0)
        lay.setSpacing(7)
        self.body, col=box(gap=5,margin=(0,0,6,0))
        self.scroller=scroll(self.body)
        # Keep the right edge stationary when advanced or study-specific
        # rows turn scrolling on. An unused scrollbar draws no handle.
        self.scroller.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.scroller.verticalScrollBar().setStyleSheet(
            "QScrollBar::handle:disabled {background:transparent;}")
        if "filename" in params:
            col.addWidget(label(self.t("已内嵌|Embedded")+" · "+params["filename"],"accent",True))
        for advanced in (False,True):
            if advanced:
                self.fold = button("",self.toggle,"fold")
                col.addWidget(self.fold)
                self.changed_settings = label("","muted",True)
                col.addWidget(self.changed_settings)
            for f in self.fields:
                if f.advanced!=advanced:
                    continue
                row, layout=box(horizontal=True,gap=self.GAP)
                name=label(self.t(f.label),wrap=True)
                name.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)
                layout.addWidget(name,1)
                v=params[f.key]
                if f.options:
                    control=Choice()
                    control.setFixedSize(FIELD_WIDTH,FIELD_HEIGHT)
                    for val, description in f.options.items():
                        control.addItem(self.t(description),val)
                    control.setCurrentIndex(list(f.options).index(v))
                    control.currentIndexChanged.connect(lambda i,f=f:self.select(f,i))
                else:
                    raw=str(v) if not isinstance(v,float) or not v.is_integer() else str(int(v))
                    control=entry(drafts.get(f.key,raw))
                    control.setAlignment(Qt.AlignmentFlag.AlignRight)
                    control.setMaxLength(64 if f.key=="naca" else 32)
                    control.textChanged.connect(lambda text, f=f:self.edit(f,text))
                    control.setProperty("invalid",f.key in drafts)
                layout.addWidget(control)
                if f.key=="naca":
                    u=button("NACA",role="link",glyph="chevdown",color=theme.accent,
                             tip=self.t("选择翼型编号示例|Choose a NACA example"))
                    u.setStyleSheet("QPushButton#link {padding:0; font-size:12px;}")
                    u.setIconSize(QSize(14,14))
                    self.naca_menu=QMenu(u)
                    for code,kind in NACA_EXAMPLES:
                        self.naca_menu.addAction(code+"    "+self.t(kind),
                            lambda checked=False,c=code:self.controls["naca"].setText(c))
                    u.setMenu(self.naca_menu)
                else:
                    u=label(f.unit,"caption")
                u.setFixedSize(self.UNIT_WIDTH,FIELD_HEIGHT)
                layout.addWidget(u)
                control.setAccessibleName(name.text())
                control.setObjectName(f.key)
                tip=field_help(f,lang)
                name.setToolTip(tip)
                control.setToolTip(tip)
                control.installEventFilter(self)
                self.hints[control]=tip
                self.controls[f.key]=control
                self.rows[f.key]=row
                col.addWidget(row)
        if not self.fields:
            col.addWidget(label(self.t("内置校核算例没有可调参数。|Reference cases use fixed inputs."),"muted",True))
        col.addStretch(1)
        lay.addWidget(self.scroller,1)
        self.hint=label(self.t("选择参数可查看定义和单位。|Focus an input to see its meaning and units."),"muted",True)
        self.hint.setMinimumHeight(34)
        lay.addWidget(self.hint)
        self.sync()

    def eventFilter(self,obj,event):
        if event.type()==QEvent.Type.FocusIn and obj in self.hints and hasattr(self,"hint"):
            self.hint.setText(naca_help(obj.text(),self.lang,self.key=="wing")
                              if obj is self.controls.get("naca") else self.hints[obj])
        return super().eventFilter(obj,event)

    def toggle(self):
        self.expanded=not self.expanded
        self.sync()

    def sync(self):
        has_advanced=False
        if any(f.advanced and f.key in self.drafts and visible(self.key,f.key,self.params)
               for f in self.fields):
            self.expanded=True
        for f in self.fields:
            show=bool(visible(self.key,f.key,self.params))
            if f.advanced and show:
                has_advanced=True
            if f.key=="start" and self.params.get("study") in ("re","mach"):
                self.rows["start"].layout().itemAt(0).widget().setText(self.t("固定攻角|Fixed angle"))
            elif f.key=="start":
                self.rows["start"].layout().itemAt(0).widget().setText(self.t(f.label))
            self.rows[f.key].setVisible(show and (not f.advanced or self.expanded))
        self.fold.setVisible(has_advanced)
        self.fold.setText(("−   " if self.expanded else "+   ")+self.t("高级参数|Advanced settings"))
        self.show_changes()

    def show_changes(self):
        text=advanced_text(self.key,self.params,self.lang)
        self.changed_settings.setVisible(bool(text))
        self.changed_settings.setText(text)

    def select(self,f,i):
        self.params[f.key]=list(f.options)[i]
        self.sync()
        self.edited.emit()

    def edit(self,f,text):
        control=self.controls[f.key]
        if f.key=="naca":
            self.hint.setText(naca_help(text,self.lang,self.key=="wing"))
        try:
            value=text.strip() if isinstance(f.default,str) else float(text.strip())
            value=f.validate(value)
        except (ValueError,OverflowError):
            self.drafts[f.key]=text
            valid=False
        else:
            self.drafts.pop(f.key,None)
            self.params[f.key]=value
            valid=True
        if bool(control.property("invalid"))==valid:
            control.setProperty("invalid",not valid)
            control.style().unpolish(control)
            control.style().polish(control)
        self.show_changes()
        self.edited.emit()
