"""Results, context and reproducible comparison views."""
from __future__ import annotations
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,QVBoxLayout,QWidget,QTabWidget,QFileDialog,QPlainTextEdit,QSizePolicy,
)
from pathlib import Path

from .core import tr, encode
from .plots import Charts, Tables, Grid
from .preview import preview
from .widgets import label,box,button,scroll,divider
from .report import compare, fmt, input_rows, to_csv, export


def local_time(stamp):
    return datetime.fromisoformat(stamp).astimezone().strftime("%m-%d  %H:%M:%S")


ADVICE={
    "NO_AVAILABLE_NOZZLE_PRESSURE_RATIO":
        "喷管可用压比不足。检查外界静压、涵道比、风扇负荷和总压损失。|"
        "The nozzle lacks pressure head. Check back pressure, bypass ratio, fan load and pressure losses.",
    "INSUFFICIENT_ENTHALPY":
        "涡轮可用焓降不足以承担轴功。降低负荷或检查涡轮进口温度。|"
        "The turbine cannot meet the shaft demand. Reduce loading or check turbine entry temperature.",
    "COMBUSTION_FAR_NOT_BRACKETED":
        "给定目标温度不在当前燃烧机理的求解区间内。检查燃烧室进口状态和目标温度。|"
        "No combustion temperature bracket. Review inlet conditions and temperature target.",
    "NO_CONVERGED_POLAR":
        "本点黏性迭代未收敛。检查翼型坐标和流动条件，缩小迎角范围或调整迭代上限。|"
        "Viscous iteration did not converge. Check coordinates and flow inputs. Try milder angles or more iterations.",
    "mechanism missing":
        "请从可选资源安装 HyChem，或明确选择内置正十二烷机理。|"
        "Install HyChem in Resources or select the built-in n-dodecane mechanism.",
    "INVALID_OPR_OR_FPR":
        "总压比必须大于风扇压比。|Overall pressure ratio must exceed fan pressure ratio.",
    "HEAT_ADDITION":
        "压气机出口温度过高。检查压比和燃烧室出口温度。|"
        "Excessive compressor discharge temperature. Check pressure ratio and combustor exit temperature.",
    "不能按本模型":
        "喷管进口总压须高于环境静压。|Nozzle inlet stagnation pressure must exceed ambient pressure.",
    "INVALID_INPUT":
        "检查参数范围和单位，并查看原始日志。|Check input ranges, units and the detailed log.",
    "Solver exit":
        "求解器异常退出。请查看计算目录中的原始日志。|Unexpected solver exit. Inspect the run log.",
}


def advice(text,lang):
    return "\n".join(tr(v,lang) for k,v in ADVICE.items() if k in str(text))


def geometry_widget(key,params,theme,lang):
    frame,col=box(margin=(0,7,0,0),gap=6)
    drawing=preview(key,params,theme,lang)
    col.addWidget(drawing,1)
    info={"wing":"拖动旋转 · 滚轮缩放 · 双击复位|Drag to rotate · Scroll to zoom · Double-click to reset",
          "airfoil":"弦长归一化坐标|Chord-normalized coordinates"}.get(key,"概念插图 · 非按比例绘制|Concept illustration · not to scale")
    col.addWidget(label(tr(info,lang),"caption",True))
    return frame, drawing


class ResultPanel(QWidget):
    def __init__(self,task,project,lang,theme,result=None):
        super().__init__()
        self.task=task
        self.result=result or project.result(task)
        self.lang=lang
        t=lambda s:tr(s,lang)
        data=self.result
        col=QVBoxLayout(self)
        col.setContentsMargins(0,0,0,0)
        col.setSpacing(8)
        metrics, row=box(horizontal=True,gap=5)
        self.measurements=[]
        self.labels=[]
        for k,v,unit in data["metrics"]:
            w,l=box("inset",margin=(8,8,8,8),gap=3)
            text=label(t(k),"caption",True)
            self.labels.append(text)
            value=label(fmt(v,lang,6),"metric")
            value.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            value.setToolTip(fmt(v,lang,15)+" "+unit)
            self.measurements.append(value)
            l.addWidget(text)
            l.addWidget(value)
            l.addWidget(label(unit or " ","caption"))
            row.addWidget(w,1)
        col.addWidget(metrics)
        self.tabs=QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.setUsesScrollButtons(True)
        self.charts=Charts(data["charts"],lang,theme)
        self.tables=Tables(data,lang)
        self.tabs.addTab(self.charts,t("图表|Plots"))
        self.tabs.addTab(self.tables,t("数据|Data"))
        self.preview, self.drawing = geometry_widget(task["module"],task["inputs"],theme,lang)
        self.tabs.addTab(self.preview,t("几何|Geometry" if task["module"] in ("airfoil","wing") else "示意图|Diagram"))
        notes,inner=box(margin=(3,14,12,4),gap=10)
        warnings=data["warnings"]
        if warnings:
            inner.addWidget(label(t("求解警告|Solver warnings"),"warning"))
            messages=[t(m) for m in warnings]
            warn=QPlainTextEdit()
            warn.setReadOnly(True)
            warn.setPlainText("\n".join(messages))
            warn.setMinimumHeight(100)
            inner.addWidget(warn)
            explanation=advice(messages,lang)
            if explanation:
                inner.addWidget(label(explanation,"warning",True))
        inner.addWidget(label(t("解读与适用范围|Interpretation and scope"),"strong"))
        for message in data["notices"]:
            inner.addWidget(label(t(message),"muted",True))
        inner.addWidget(divider())
        inner.addWidget(label(t("计算记录|Run record"),"strong"))
        for text in (f"AeroCalculator {data['version']}  ·  "+local_time(task["created"]),
                     t("复用工况|Reused points")+"   "+str(data.get("resumed",0)),
                     str(project.folder(task)), encode(data.get("solvers",data.get("mechanism",{})))):
            if text=="{}":
                continue
            item=label(text,"caption",True)
            item.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            item.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
            inner.addWidget(item)
        inner.addStretch()
        self.tabs.addTab(scroll(notes), t("诊断|Diagnostics")+(" · "+str(len(warnings)) if warnings else ""))
        inputs=Grid(lang)
        inputs.set_rows([{t("参数|Input"):k, t("数值|Value"):v, t("单位|Unit"):u} for k,v,u in input_rows(data,lang)])
        self.tabs.addTab(inputs,t("参数|Inputs"))
        col.addWidget(self.tabs,1)
        if data["module"]=="airfoil":
            self.charts.profile.currentIndexChanged.connect(self.match_profile)
            self.charts.choice.currentIndexChanged.connect(self.match_profile)
            self.tabs.currentChanged.connect(self.match_profile)
            self.match_profile()
        if warnings:
            msg="条求解警告，查看诊断|solver warning · See diagnostics" if len(warnings)==1 else (
                "条求解警告，查看诊断|solver warnings · See diagnostics")
            foot=button(f"{len(warnings)} "+t(msg),
                        lambda:self.tabs.setCurrentIndex(3),"link")
            foot.setStyleSheet("color:"+theme.warning)
            col.addWidget(foot)
        elif data["notices"]:
            col.addWidget(label(t(data["notices"][0]),"caption",True))

    def match_profile(self):
        point=self.charts.profile.currentData() if self.tabs.currentIndex()==0 else None
        row_number=point or self.result.get("summary_point",1)
        row=self.result["tables"]["polar"][row_number-1]
        self.labels[0].setText(tr("诊断|Diagnostic" if point else "收敛点|Converged",self.lang))
        status={"ok":"通过|OK","unchecked":"未检查|Unchecked","suspect":"存疑|Suspect",
                "invalid":"无效|Invalid"}.get(row["status"],row["status"])
        values=(status if point else self.result["metrics"][0][1],row["CL"],row["CD"],row["L/D"])
        self.labels[1].setText(f"#{row_number}   α {row['alpha']:.4g}°")
        for item,value in zip(self.measurements,values):
            item.setText(fmt(value,self.lang,6))
            item.setToolTip(fmt(value,self.lang,15))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        scale=16 if self.width()<630 else 20
        for v in self.measurements:
            v.setStyleSheet(f"font-size:{scale}px;font-weight:650;")


class CompareView(QDialog):
    def __init__(self,window,tasks):
        super().__init__(window)
        self.window=window
        self.t=window.t
        self.setWindowTitle(self.t("算例对比|Compare cases"))
        self.resize(950,650)
        self.results=[window.project.result(task) for task in tasks]
        self.names=[chr(65+i) for i in range(len(tasks))]
        self.rows, charts=compare(self.results,self.names,window.lang)
        col=QVBoxLayout(self)
        col.addWidget(label(self.t("算例对比|Compare cases"),"h1"))
        col.addWidget(label("    ·    ".join(f"{n}   {local_time(task['created'])}   {task['id'][:6]}"
                     for n,task in zip(self.names,tasks)),"muted",True))
        tabs=QTabWidget()
        area=Grid(window.lang)
        area.set_rows(self.rows)
        tabs.addTab(area,self.t("性能与参数差异|Metrics and input changes"))
        if charts:
            self.plots=Charts(charts,window.lang,window.theme)
            tabs.addTab(self.plots,self.t("曲线叠加|Overlays"))
        col.addWidget(tabs,1)
        bottom,row=box(horizontal=True)
        row.addWidget(label(self.t("仅叠加坐标轴相同的曲线。|Only matching axes can be overlaid."),"muted"))
        row.addStretch()
        row.addWidget(button(self.t("导出对比表|Export CSV"),lambda:self.save(False)))
        if charts:
            row.addWidget(button(self.t("导出叠加图|Export overlay"),lambda:self.save(True),"primary"))
        col.addWidget(bottom)

    def save(self,graphic):
        suffix="png" if graphic else "csv"
        path=self.window.pick_save("comparison",suffix)
        if path:
            if graphic:
                self.window.attempt(lambda:export(path,self.results[0],self.window.lang,chart=self.plots.chart))
            else:
                self.window.attempt(lambda:to_csv(path,self.rows))
