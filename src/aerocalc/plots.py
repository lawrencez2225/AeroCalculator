"""QtAgg analysis surface with selectable profiles and a virtualized data table."""
from __future__ import annotations
from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QTableView, QAbstractItemView, QHeaderView, QSizePolicy,
)

from .widgets import label, button, box, Choice
from .report import draw, columns, fmt, table_names, TABLES, selected_chart
from .core import tr
from .columns import heading,display_value


class Rows(QAbstractTableModel):
    def __init__(self, rows, lang, parent, order=None):
        super().__init__(parent)
        self.rows, self.lang = rows, lang
        self.keys = order or columns(rows)

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self,parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.keys)

    def data(self,index,role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        key=self.keys[index.column()]
        v=self.rows[index.row()].get(key)
        if role==Qt.ItemDataRole.DisplayRole:
            return fmt(display_value(key,v,self.lang),self.lang,10)
        if role==Qt.ItemDataRole.ToolTipRole:
            return key+"  ·  "+fmt(v,self.lang,16)
        if role==Qt.ItemDataRole.TextAlignmentRole and type(v) in (int,float):
            return int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight)
        return None

    def headerData(self,section,orientation,role):
        if role==Qt.ItemDataRole.DisplayRole:
            return heading(self.keys[section],self.lang) if orientation==Qt.Orientation.Horizontal else str(section+1)
        if role==Qt.ItemDataRole.ToolTipRole and orientation==Qt.Orientation.Horizontal:
            return self.keys[section]


class Grid(QTableView):
    def __init__(self,lang):
        super().__init__()
        self.lang=lang
        self.setAlternatingRowColors(True)
        self.setShowGrid(False)
        self.horizontalHeader().setResizeContentsPrecision(80)
        self.horizontalHeader().setMinimumSectionSize(78)
        self.verticalHeader().setDefaultSectionSize(30)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ContiguousSelection)
        self.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)

    def set_rows(self,rows,order=None):
        old=self.model()
        self.setModel(Rows(rows,self.lang,self,order))
        if old:
            old.deleteLater()
        self.resizeColumnsToContents()
        for i in range(self.model().columnCount()):
            self.setColumnWidth(i,min(440,self.columnWidth(i)+12))

    def keyPressEvent(self,event):
        if event.matches(QKeySequence.StandardKey.Copy):
            selection=self.selectionModel().selection()
            if not selection:
                return
            area=selection[0]
            model=self.model()
            s=["\t".join(str(model.index(r,c).data()) for c in range(area.left(),area.right()+1))
                for r in range(area.top(),area.bottom()+1)]
            QApplication.clipboard().setText("\n".join(s))
            return
        super().keyPressEvent(event)


class Tables(QWidget):
    def __init__(self,result,lang):
        super().__init__()
        self.result=result
        self.names=table_names(result)
        self.choice=Choice()
        self.data=Grid(lang)
        self.count=label("","caption")
        self.lang=lang
        for k in self.names:
            self.choice.addItem(tr(TABLES.get(k,k),lang))
        self.choice.currentIndexChanged.connect(self.refresh)
        bar,row=box(horizontal=True)
        row.addWidget(self.choice)
        row.addStretch()
        row.addWidget(self.count)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(0,9,0,0)
        layout.addWidget(bar)
        layout.addWidget(self.data,1)
        self.refresh()

    @property
    def table(self):
        return self.names[self.choice.currentIndex()]

    def refresh(self):
        rows=self.result["tables"][self.table]
        self.data.set_rows(rows,self.result.get("columns",{}).get(self.table))
        self.count.setText(f"{len(rows):,} "+tr("行|rows",self.lang))


class Charts(QWidget):
    def __init__(self,charts,lang,theme):
        super().__init__()
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
        from matplotlib.figure import Figure
        self.charts, self.lang, self.theme=charts,lang,theme
        self.choice=Choice()
        self.choice.setSizeAdjustPolicy(Choice.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.choice.setMinimumContentsLength(6)
        for chart in charts:
            self.choice.addItem(tr(chart["name"],lang))
        self.profile=Choice()
        self.profile.setSizeAdjustPolicy(Choice.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.profile.setMinimumContentsLength(6)
        self.fig=Figure(figsize=(6.,3.4),dpi=100,layout="constrained")
        self.canvas=FigureCanvasQTAgg(self.fig)
        self.canvas.setMinimumSize(150,100)
        self.canvas.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Ignored)
        self.toolbar=NavigationToolbar2QT(self.canvas,self,coordinates=False)
        self.toolbar.hide()
        lay=QVBoxLayout(self)
        lay.setContentsMargins(0,9,0,0)
        lay.setSpacing(5)
        head,row=box(horizontal=True,gap=3)
        row.addWidget(self.choice,3)
        row.addWidget(self.profile,3)
        row.addStretch(1)
        for key,tip,func in [("pan","平移|Pan",self.toolbar.pan),
                             ("zoom","框选放大|Zoom to selection",self.toolbar.zoom),
                             ("fit","复位|Reset",self.reset)]:
            row.addWidget(button("",func,"quiet",key,theme.muted,tr(tip,lang)))
        self.info=label(tr("滚轮缩放，双击复位|Scroll to zoom. Double-click to reset.",lang),"caption")
        lay.addWidget(head)
        lay.addWidget(self.canvas,1)
        lay.addWidget(self.info)
        self.choice.currentIndexChanged.connect(self.select)
        self.profile.currentIndexChanged.connect(self.refresh)
        self.canvas.mpl_connect("motion_notify_event",self.cursor_info)
        self.canvas.mpl_connect("scroll_event",self.wheel)
        self.canvas.mpl_connect("button_press_event",self.click)
        self.select()

    def click(self,event):
        if event.dblclick:
            self.reset()

    def wheel(self,event):
        if event.inaxes!=self.ax or event.xdata is None or event.ydata is None:
            return
        scale=.83 if event.button=="up" else 1/.83
        for v, get, set_ in ((event.xdata,self.ax.get_xlim,self.ax.set_xlim),
                             (event.ydata,self.ax.get_ylim,self.ax.set_ylim)):
            lo,hi=get()
            set_(v+(lo-v)*scale,v+(hi-v)*scale)
        self.canvas.draw_idle()

    def cursor_info(self,event):
        if event.inaxes!=self.ax or event.xdata is None or event.ydata is None:
            return
        c=self.chart
        self.info.setText(f"{tr(c['x'],self.lang)}   {event.xdata:.6g}     ·     {tr(c['y'],self.lang)}   {event.ydata:.6g}")
        if "z" in c:
            def nearest(vals, x):
                return min(range(len(vals)),key=lambda i:abs(vals[i]-x))
            i,j=nearest(c["xs"],event.xdata), nearest(c["ys"],event.ydata)
            v=fmt(c["z"][j][i],self.lang)
            self.info.setText(f"{c['xs'][i]:.5g}  ×  {c['ys'][j]:.5g}     ·     {v}  {c['unit']}")

    def reset(self):
        self.ax.set_xlim(self.original[0])
        self.ax.set_ylim(self.original[1])
        self.canvas.draw_idle()

    @property
    def chart(self):
        return selected_chart(self.charts[self.choice.currentIndex()],self.profile.currentIndex()-1)

    def select(self):
        chart=self.charts[self.choice.currentIndex()]
        previous=self.profile.currentData()
        self.profile.blockSignals(True)
        self.profile.clear()
        self.profile.setVisible(bool(chart.get("profiles")))
        if chart.get("profiles"):
            self.profile.addItem(tr("全部工况|All cases",self.lang))
            for index,(title,_,_) in enumerate(chart["series"]):
                point=chart["points"][index] if "points" in chart else None
                self.profile.addItem(tr(title,self.lang),point)
            if "points" in chart:
                self.profile.setCurrentIndex(max(1,self.profile.findData(previous or chart["preferred"])))
            else:
                self.profile.setCurrentIndex(0)
        self.profile.blockSignals(False)
        self.refresh()

    def refresh(self):
        if self.toolbar.mode:
            if self.toolbar.mode.name=="PAN":
                self.toolbar.pan()
            else:
                self.toolbar.zoom()
        self.toolbar.update()
        self.ax=draw(self.fig,self.chart,self.lang,self.theme.dark)
        self.original=(self.ax.get_xlim(),self.ax.get_ylim())
        self.canvas.draw_idle()
