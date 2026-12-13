"""Guided and compact workspaces backed by the same in-memory project."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget,QVBoxLayout,QStackedWidget,QSplitter,QSizePolicy

from .config import MODULES
from .forms import ParameterPane, EXPLAIN, advanced_text
from .widgets import label,box,button,scroll,divider
from .plots import Grid
from .results import ResultPanel,geometry_widget,local_time
from .report import input_rows
from .tutorial import TITLES, lesson


def home_page(window):
    from .widgets import ModelCard
    t=window.t
    page,col=box("base",margin=(23,18,23,18),gap=13)
    header,row=box(horizontal=True)
    titles,txt=box(gap=3)
    titles.setSizePolicy(QSizePolicy.Policy.Expanding,QSizePolicy.Policy.Preferred)
    txt.addWidget(label(t("选择计算模块|Choose an analysis"),"h1"))
    txt.addWidget(label(t("每个模块都带有可直接运行的示例参数。|Each model opens with a ready-to-run example."),"muted",True))
    row.addWidget(titles,1)
    tutorial=button(t("新手教程|Tutorial"),window.start_tutorial,"","help",window.theme.accent)
    row.addWidget(tutorial)
    row.addWidget(button(t("导入算例|Import case"),window.import_case,"","import",window.theme.muted))
    col.addWidget(header)
    cards,grid=box(grid=True,gap=12)
    for i,key in enumerate(MODULES):
        grid.addWidget(ModelCard(key,window.lang,window.theme,window.navigate),i//3,i%3)
    for i in range(3):
        grid.setColumnStretch(i,1)
        grid.setRowStretch(i,1)
    col.addWidget(cards,1)
    view=scroll(page)
    view.tutorial_button=tutorial
    return view


class TutorialBar(QWidget):
    """Keep the workspace usable while the reader follows a lesson."""
    def __init__(self, window, key):
        super().__init__()
        self.window,self.key=window,key
        self.result=None
        t=window.t
        layout=QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        frame,row=box("inset",horizontal=True,margin=(13,8,8,8),gap=5)
        layout.addWidget(frame)
        text,col=box(gap=3)
        self.title=label("","accent")
        self.body=label("","muted",True)
        col.addWidget(self.title)
        col.addWidget(self.body)
        row.addWidget(text,1)
        self.back=button(t("上一步|Back"),lambda:self.show_step(window.tutorial_step-1),"quiet")
        self.forward=button("",lambda:self.show_step(window.tutorial_step+1))
        self.leave=button(t("退出教程|Exit tutorial"),self.finish,"quiet")
        for b in (self.back,self.forward,self.leave):
            row.addWidget(b)
        self.show_step(window.tutorial_step)

    def show_step(self,index):
        if index>=len(TITLES):
            self.finish()
            return
        self.window.tutorial_step=index
        t=self.window.t
        self.title.setText(f"{t('新手教程|Tutorial')}    {index+1} / {len(TITLES)}    ·    {t(TITLES[index])}")
        self.body.setText(t(lesson(self.key,index,self.result)))
        self.back.setEnabled(index>0)
        self.forward.setText(t("完成|Finish" if index==len(TITLES)-1 else "下一步|Next"))

    def finish(self):
        self.window.tutorial_step=None
        self.hide()


class Workbench(QWidget):
    def __init__(self,window,key):
        super().__init__()
        self.window,self.key = window,key
        self.lang,self.theme=window.lang,window.theme
        self.p=window.project.values[key]
        self.pro=window.pro
        self.step=window.steps[key]
        self.t=t=window.t
        self.result_view=None
        self.drawing=None
        self.form=None
        self.task=window.project.active_result(key)
        if (not self.task and self.step==2) or window.invalid_inputs(key):
            self.step=window.steps[key]=0
        layout=QVBoxLayout(self)
        layout.setContentsMargins(15,12,15,12)
        layout.setSpacing(10)
        header,row=box(horizontal=True,gap=6)
        row.addWidget(label(t(MODULES[key][0]),"h1"))
        row.addStretch(1)
        self.compare_button=button(t("对比|Compare"),window.compare_recent,"quiet","compare",self.theme.muted)
        self.compare_button.setToolTip(t("对比本模块最近两次完成的计算|Compare the last two completed runs of this model"))
        row.addWidget(self.compare_button)
        self.export_button=button(t("导出|Export"),None,"","export",self.theme.muted)
        self.export_button.setMenu(window.export_menu(self.export_button))
        row.addWidget(self.export_button)
        self.run_button=button(t("计算|Run"),window.run_task,"primary","start",
                              tip=t("在后台运行当前参数|Queue current inputs"))
        self.run_button.setMinimumWidth(95)
        row.addWidget(self.run_button)
        layout.addWidget(header)
        if window.tutorial_step is not None:
            self.tutorial=TutorialBar(window,key)
            layout.addWidget(self.tutorial)
        if not self.pro:
            steps,sl=box("inset",horizontal=True,margin=3,gap=2)
            for i,title in enumerate(("参数设置|Inputs","核对参数|Review","计算结果|Results")):
                b=button(f"{i+1}   "+t(title),lambda n=i:window.set_step(n),"chosen" if i==self.step else "tab")
                b.setEnabled(i!=2 or bool(self.task))
                sl.addWidget(b,1)
                if i==2:
                    self.result_step=b
            layout.addWidget(steps)
        self.center=QSplitter(Qt.Orientation.Horizontal)
        self.center.setChildrenCollapsible(False)
        self.center.setHandleWidth(10)
        layout.addWidget(self.center,1)
        if self.pro:
            self.build_visual()
            self.build_form()
            self.center.setStretchFactor(0,1)
            self.center.setStretchFactor(1,0)
            self.center.setSizes([740,ParameterPane.CARD_WIDTH+12])
        elif self.step==2:
            self.build_visual()
        else:
            self.build_form() if self.step==0 else self.build_review()
            self.build_intro()
            self.center.setStretchFactor(0,1)
            self.center.setStretchFactor(1,1)
            self.center.setSizes([460,500])
        self.refresh()

    def build_form(self):
        w,col=box("paper",margin=13,gap=8)
        top,row=box(horizontal=True,gap=3)
        row.addWidget(label(self.t("参数设置|Inputs"),"h2"))
        row.addStretch()
        row.addWidget(button(self.t("示例|Example"),self.window.reset_example,"quiet","restart",self.theme.muted))
        if self.key in ("airfoil","wing","engine"):
            row.addWidget(button(self.t("导入|Import"),self.window.import_case,"quiet","import",self.theme.muted))
        col.addWidget(top)
        if self.key=="airfoil":
            col.addWidget(button(self.t("选择 UIUC 翼型|Choose UIUC profile"),self.window.import_uiuc,"link"))
        self.form=ParameterPane(self.key,self.p,self.lang,self.pro,self.theme,self.window.drafts[self.key],
                     self.window.expanded.get(self.key,self.pro))
        self.form.edited.connect(self.edited)
        col.addWidget(self.form,1)
        if not self.pro:
            self.next_button=button(self.t("下一步，核对参数|Next · Review"),lambda:self.window.set_step(1),"primary","next")
            col.addWidget(self.next_button)
        w.setMinimumWidth(ParameterPane.CARD_WIDTH)
        self.center.addWidget(w)

    def build_review(self):
        w,col=box("paper",margin=14)
        col.addWidget(label(self.t("核对本次计算的输入|Check active inputs"),"h2"))
        view=Grid(self.lang)
        rows=[{self.t("参数|Input"):name,self.t("数值|Value"):v,self.t("单位|Unit"):unit}
              for name,v,unit in input_rows({"module":self.key,"inputs":self.p}, self.lang)]
        view.set_rows(rows)
        if rows:
            col.addWidget(view,1)
        else:
            col.addWidget(label(self.t("三个校核算例直接运行。|All three verification cases are ready."),"muted",True),1)
        col.addWidget(button(self.t("运行本算例|Run this case"),self.window.run_task,"primary","start"))
        self.center.addWidget(w)

    def build_intro(self):
        w,col=box("paper",margin=16,gap=10)
        col.addWidget(label(self.t("模型预览|Model preview"),"h2"))
        view,self.drawing=geometry_widget(self.key,self.p,self.theme,self.lang)
        col.addWidget(view,1)
        col.addWidget(divider())
        col.addWidget(label(self.t("如何解读结果|Reading the results"),"strong"))
        col.addWidget(label(self.t(EXPLAIN[self.key]),"muted",True))
        self.center.addWidget(w)

    def build_visual(self):
        w,col=box("paper",margin=12,gap=5)
        if not self.pro and (summary:=advanced_text(self.key,self.p,self.lang)):
            col.addWidget(label(summary,"accent",True))
        self.stack=QStackedWidget()
        self.intro,inner=box(gap=8)
        self.info=label("","muted",True)
        inner.addWidget(self.info)
        view,self.drawing=geometry_widget(self.key,self.p,self.theme,self.lang)
        inner.addWidget(view,1)
        inner.addWidget(label(self.t(EXPLAIN[self.key]),"muted",True))
        self.stack.addWidget(self.intro)
        col.addWidget(self.stack,1)
        self.center.addWidget(w)
        w.setMinimumWidth(315)
        if self.task:
            self.show_result(self.task)

    def show_result(self,task):
        try:
            self.result_view=ResultPanel(task,self.window.project,self.lang,self.theme)
        except Exception as exc:
            self.task=None
            self.window.notify(str(exc),True)
            return
        self.stack.addWidget(self.result_view)
        self.stack.setCurrentWidget(self.result_view)
        self.task=task
        state=self.window.plot_state.get(self.key)
        if state:
            tab,chart,profile,table=state
            v=self.result_view
            for control,index in [(v.tabs,tab),(v.charts.choice,chart),(v.charts.profile,profile),(v.tables.choice,table)]:
                if 0<=index<control.count():
                    control.setCurrentIndex(index)

    def remember(self):
        if self.form:
            self.window.expanded[self.key]=self.form.expanded
        v=self.result_view
        if v:
            self.window.plot_state[self.key]=(v.tabs.currentIndex(),v.charts.choice.currentIndex(),
                                               v.charts.profile.currentIndex(),v.tables.choice.currentIndex())

    def edited(self):
        self.window.changed()
        if self.drawing:
            self.drawing.reload()
        self.refresh()

    def refresh(self):
        valid=not self.window.invalid_inputs(self.key)
        if self.drawing and self.key in ("airfoil","wing"):
            # An invalid partial code must not appear to describe the previous profile.
            self.drawing.setVisible("naca" not in self.window.invalid_inputs(self.key))
        self.run_button.setEnabled(valid)
        if hasattr(self,"next_button"):
            self.next_button.setEnabled(valid)
        latest=self.window.project.active_result(self.key) if valid else None
        if hasattr(self,"result_step"):
            self.result_step.setEnabled(bool(latest))
        self.export_button.setEnabled(bool(latest))
        if self.pro:
            for ident,button in self.window.case_buttons.items():
                button.setChecked(latest is not None and ident==latest["id"])
            self.info.setText(self.t(
                "红框内的输入无效。|Review the highlighted inputs." if not valid else
                "参数已变化，重新计算后显示结果。|Inputs changed. Run again to update results."
                if self.window.project.latest(self.key,False) else "模型预览|Model preview"))
            current=self.result_view
            if latest and (not current or current.task["id"]!=latest["id"]):
                if current:
                    self.stack.removeWidget(current)
                    current.deleteLater()
                    self.result_view=None
                self.show_result(latest)
            self.stack.setCurrentWidget(self.result_view if self.result_view and latest else self.intro)
        if self.window.tutorial_step is not None and self.key=="airfoil":
            current=self.result_view
            # Never quote coefficients for stale inputs, including partial edits.
            self.tutorial.result=(current.result if latest and current
                                  and latest["id"]==current.task["id"] else None)
            self.tutorial.show_step(self.window.tutorial_step)
