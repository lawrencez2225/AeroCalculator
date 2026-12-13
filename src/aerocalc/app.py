"""AeroCalculator Qt Widgets application. All numerical work runs out of process."""
from __future__ import annotations

import os
from pathlib import Path
import sys

from PySide6.QtCore import QTimer,Qt,QSettings
from PySide6.QtGui import QShortcut,QKeySequence,QIcon,QFontDatabase
from PySide6.QtWidgets import (QApplication,QMainWindow,QMenu,QMessageBox,QProgressBar,
    QSizePolicy,QLineEdit,QFileDialog)

from . import __version__
from .art import logo
from .config import GROUPS,MODULES
from .core import home,write,read,tr
from .widgets import app_style,DAY,NIGHT,box,label,button,scroll,divider
from .workspace import Project,Library,TaskQueue
from .workbench import Workbench,home_page
from .operations import Commands
from .report import fmt
from .results import local_time


def application():
    config=str(home()/"config")
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat,QSettings.Scope.UserScope,config)
    app=QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("AeroCalculator")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("AeroCalculator")
    app.setStyle("Fusion")
    if app.platformName()=="offscreen" and sys.platform=="win32":
        for name in ("msyh.ttc","msyhbd.ttc","segoeui.ttf","seguisb.ttf"):
            font=Path(os.environ["SystemRoot"])/"Fonts"/name
            if font.exists():
                QFontDatabase.addApplicationFont(str(font))
    app.setWindowIcon(QIcon(logo(256)))
    return app


class MainWindow(Commands,QMainWindow):
    def __init__(self,testing=False):
        super().__init__()
        self.testing=testing
        self.errors=[]
        self.last_message=""
        self.closing=False
        self.project=None
        self.lib=Library()
        self.settings=home()/"preferences.json"
        try:
            prefs=read(self.settings,64*1024)
            if not isinstance(prefs,dict):
                prefs={}
        except (ValueError,OSError):
            prefs={}
        self.lang="en" if prefs.get("language")=="en" else "zh"
        self.theme=NIGHT if prefs.get("dark") else DAY
        self.pro=bool(prefs.get("professional"))
        app_style(self.theme,self.lang)
        for path,*_ in self.lib.recent():
            try:
                self.project=Project.load(self.lib,path)
                break
            except Exception as exc:
                self.errors.append(str(exc))
        if not self.project:
            self.project=Project.new(self.lib,self.t("我的工程|My project"))
        self.queue=TaskQueue(self.project)
        self.reset_session()
        self.view=None
        self.page=None
        self.autosave=QTimer(self)
        self.autosave.setSingleShot(True)
        self.autosave.timeout.connect(self.save_background)
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(90)
        self.setMinimumSize(970,605)
        screen=QApplication.primaryScreen().availableGeometry()
        self.resize(min(1360,max(970,screen.width()-72)),min(860,max(605,screen.height()-88)))
        self.shortcuts=[]
        for seq,fn in (("Ctrl+N",self.do_new),("Ctrl+O",self.do_open),("Ctrl+S",self.save_current),
                       ("Ctrl+Shift+S",self.do_save_as),("Ctrl+Return",self.run_task),
                       ("Ctrl+H",self.history),("Ctrl+I",self.import_case),
                       ("F6",lambda:self.set_mode(not self.pro)),("F1",self.help_guide)):
            shortcut=QShortcut(QKeySequence(seq),self)
            shortcut.activated.connect(lambda fn=fn:self.attempt(fn))
            self.shortcuts.append(shortcut)
        self.rebuild(False)
        if self.errors:
            self.notify(self.t("部分最近工程未能读取，原文件已保留。|Some recent projects could not be opened. Original files were kept."),True)

    def reset_session(self):
        self.tutorial_step=None
        self.steps={k:(2 if self.project.latest(k) else 0) for k in MODULES}
        self.drafts={k:{} for k in MODULES}
        self.expanded={}
        self.plot_state={}

    def t(self,s):
        return tr(s,self.lang)

    def changed(self):
        self.autosave.start(750)

    def save_background(self):
        try:
            self.project.save()
        except Exception as exc:
            self.notify(str(exc),True)

    def prefs(self):
        self.attempt(lambda:write(self.settings,dict(language=self.lang,professional=self.pro,dark=self.theme.dark)))

    def set_mode(self,pro):
        self.pro=pro
        if self.view and not pro and self.project.latest(self.view) and not self.invalid_inputs(self.view):
            self.steps[self.view]=2
        self.prefs()
        self.rebuild()

    def set_step(self,step):
        if not self.view:
            return
        if step!=0 and self.invalid_inputs(self.view):
            self.notify(self.t("请修正标红的参数。|Correct highlighted inputs."),True)
            return
        self.steps[self.view]=step
        self.rebuild()

    def switch_language(self):
        self.lang="en" if self.lang=="zh" else "zh"
        self.apply_preferences()

    def switch_theme(self):
        self.theme=DAY if self.theme.dark else NIGHT
        self.apply_preferences()

    def apply_preferences(self):
        self.prefs()
        app_style(self.theme,self.lang)
        self.last_message=""
        self.rebuild()

    def start_tutorial(self):
        key=self.view or "airfoil"
        self.tutorial_step=0
        self.steps[key]=0
        self.navigate(key)

    def navigate(self,key):
        if key is None:
            self.tutorial_step=None
        elif key!=self.view and self.tutorial_step is not None:
            self.tutorial_step=0
            self.steps[key]=0
        self.view=key
        if key:
            self.project.selected=key
            self.changed()
        self.rebuild()

    def rebuild(self,remember=True):
        old=self.centralWidget()
        if remember and isinstance(self.page,Workbench):
            self.page.remember()
        self.setWindowTitle(f"{self.project.title}   ·   AeroCalculator")
        root,row=box("base",horizontal=True,gap=0)
        row.addWidget(self.sidebar())
        center,col=box("base",gap=0)
        col.addWidget(self.top())
        self.page=Workbench(self,self.view) if self.view else home_page(self)
        col.addWidget(self.page,1)
        col.addWidget(self.bottom())
        row.addWidget(center,1)
        if old:
            self.takeCentralWidget()
            old.hide()
            old.deleteLater()
        self.setCentralWidget(root)
        self.task_controls()
        self.notify(self.last_message or self.t("准备就绪   ·   本地计算|Ready   ·   Local computation"))

    def sidebar(self):
        t=self.t
        rail,col=box("rail",margin=(12,14,12,10),gap=6)
        rail.setFixedWidth(214)
        brand,row=box(horizontal=True,gap=5,margin=(2,1,0,8))
        mark=label("")
        mark.setPixmap(logo(72,False).scaled(34,34,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
        row.addWidget(mark)
        row.addWidget(label("AeroCalculator","wordmark"),1)
        col.addWidget(brand)
        def nav(text,fn,symbol,active=False):
            b=button("  "+text,fn,"active" if active else "nav",symbol,"#7AE4D6" if active else "#91ADBF")
            b.setFixedHeight(35)
            return b
        col.addWidget(nav(t("工作台|Workspace"),lambda:self.navigate(None),"home",self.view is None))
        modules,items=box(gap=3)
        self.case_buttons={}
        focus=None
        for group,keys in GROUPS:
            items.addSpacing(7)
            section=label(t(group),"group")
            section.setContentsMargins(12,2,0,3)
            items.addWidget(section)
            for key in keys:
                module=nav(t(MODULES[key][0]),lambda k=key:self.navigate(k),key,key==self.view)
                items.addWidget(module)
                if key==self.view:
                    focus=module
                    if self.pro:
                        self.case_branches(key,items)
        items.addStretch()
        scroller=scroll(modules)
        col.addWidget(scroller,1)
        if focus:
            QTimer.singleShot(0,scroller,lambda:scroller.ensureWidgetVisible(focus,0,75))
        border=divider()
        border.setStyleSheet("background:#274358;")
        col.addWidget(border)
        col.addWidget(nav(t("计算历史|History"),self.history,"history"))
        col.addWidget(nav(t("可选资源|Resources"),self.resources,"resources"))
        badge=label("   v"+__version__,"group")
        col.addWidget(badge)
        return rail

    def case_branches(self,key,items):
        completed=[r for r in self.project.runs if r["module"]==key and r["state"]=="complete"]
        runs=list(enumerate(completed,1))
        recent=runs[-3:]
        active=self.project.active_result(key)
        if active and active not in completed[-3:]:
            recent[0]=next(item for item in runs if item[1] is active)
        for index,task in reversed(recent):
            metrics=task.get("summary",[])
            title="#"+str(index).zfill(2)
            tip=self.t("恢复算例|Restore case")+" · "+local_time(task["created"])
            if metrics:
                name,value,unit=metrics[0]
                v=fmt(value,self.lang)
                if key=="airfoil":
                    # A different angle can be active in the pressure panel.
                    title+=f"   {v} "+self.t("收敛|converged")
                else:
                    title+="   "+("CL "+v if unit=="CL" else f"{v} {unit}")
                tip+=f"\n{self.t(name)}   {v} {unit}"
            b=button(title,lambda r=task:self.attempt(lambda:self.restore(r)),"caseRun",tip=tip)
            b.setCheckable(True)
            b.setFixedHeight(26)
            self.case_buttons[task["id"]]=b
            items.addWidget(b)

    def top(self):
        t=self.t
        head,row=box("top",horizontal=True,margin=(15,9,12,9),gap=4)
        head.setFixedHeight(56)
        b=button(t("文件|File"),None,"quiet")
        menu=QMenu(b)
        def file_menu():
            menu.clear()
            for title,fn in (("新建工程|New project",self.do_new),("打开|Open",self.do_open),
                            ("保存|Save",self.save_current),("另存为|Save as",self.do_save_as),
                            ("导入算例|Import case",self.import_case)):
                menu.addAction(t(title),lambda checked=False,fn=fn:self.attempt(fn))
            recent=menu.addMenu(t("最近的工程|Recent projects"))
            for path,name,date,n in self.lib.recent():
                a=recent.addAction(f"{name}   ·   {date[:10]}",lambda checked=False,p=path:self.attempt(lambda:self.do_open(p)))
                a.setToolTip(str(path))
        menu.aboutToShow.connect(file_menu)
        b.setMenu(menu)
        row.addWidget(b)
        if self.pro:
            def menu_button(title,items):
                option=button(t(title),None,"quiet")
                group=QMenu(option)
                for name,fn in items:
                    group.addAction(t(name),lambda checked=False,f=fn:self.attempt(f))
                option.setMenu(group)
                row.addWidget(option)
            def undo(redo=False):
                edit=QApplication.focusWidget()
                if isinstance(edit,QLineEdit):
                    edit.redo() if redo else edit.undo()
            menu_button("编辑|Edit",[("撤销|Undo",undo),("重做|Redo",lambda:undo(True)),
                                    ("还原示例|Reset example",self.reset_example)])
            menu_button("分析|Analysis",[("计算|Run",self.run_task),("停止|Stop",self.queue.cancel),
                                       ("计算历史|History",self.history)])
            menu_button("工具|Tools",[("可选资源|Resources",self.resources),("导入算例|Import case",self.import_case),
                                     ("校核|Verify",lambda:self.navigate("verify"))])
        for symbol,tip,fn in (("plus","新建工程|New project",self.do_new),("open","打开工程|Open project",self.do_open),
                              ("save","保存工程|Save project",self.save_current)):
            row.addWidget(button("",lambda fn=fn:self.attempt(fn),"quiet",symbol,self.theme.muted,t(tip)))
        project=label("  "+self.project.title,"strong")
        project.setToolTip(str(self.project.path))
        project.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        row.addWidget(project,1)
        switch,options=box("inset",horizontal=True,margin=3,gap=0)
        for pro,text in ((False,"入门模式|Guided"),(True,"专业模式|Professional")):
            opt=button(t(text),lambda mode=pro:self.set_mode(mode),"chosen" if pro==self.pro else "tab")
            opt.setToolTip(t("切换模式|Switch mode")+"  ·  F6")
            options.addWidget(opt)
        row.addWidget(switch)
        row.addSpacing(4)
        row.addWidget(button(t("EN|中文"),self.switch_language,"quiet",tip=t("English|简体中文")))
        row.addWidget(button("",self.switch_theme,"quiet","sun" if self.theme.dark else "moon",self.theme.muted,t("切换主题|Toggle theme")))
        row.addWidget(button("",lambda:self.attempt(self.help_guide),"quiet","help",self.theme.muted,
                            t("离线使用手册|Offline user guide")+" · F1"))
        return head

    def bottom(self):
        footer,row=box("bottom",horizontal=True,margin=(15,5,12,5),gap=9)
        self.notice=label("","muted")
        self.notice.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Preferred)
        row.addWidget(self.notice,1)
        self.task_text=label("","muted")
        self.progress=QProgressBar()
        self.progress.setRange(0,100)
        self.progress.setTextVisible(False)
        self.progress.setFixedWidth(95)
        self.stop=button(self.t("停止|Stop"),lambda:self.attempt(self.queue.cancel),"danger","stop",self.theme.danger)
        self.hist=button(self.t("任务|Tasks"),self.history,"quiet","tasks",self.theme.muted)
        for w in (self.task_text,self.progress,self.stop,self.hist):
            row.addWidget(w)
        return footer

    def task_controls(self):
        q=self.queue
        for w in (self.task_text,self.progress,self.stop):
            w.setVisible(q.busy)
        if q.busy:
            self.progress.setValue(q.percent)
            name=self.t(MODULES[q.active["module"]][0]) if q.active else ""
            self.task_text.setText(f"{name}   {self.t(q.message)}   {q.percent}%")
        self.hist.setText(self.t("任务|Tasks")+f"  {len(q.pending)+int(bool(q.active))}")

    def closeEvent(self,event):
        if self.queue.busy:
            if not self.closing and not self.testing:
                response=QMessageBox.question(self,"AeroCalculator",
                    self.t("停止当前计算并关闭？可在计算历史中续算。|Stop and close? Resume later from History."))
                if response!=QMessageBox.StandardButton.Yes:
                    event.ignore()
                    return
            self.closing=True
            self.queue.cancel(True)
            event.ignore()
            if not self.queue.busy:
                QTimer.singleShot(0,self.close)
            return
        self.autosave.stop()
        self.prefs()
        if any(self.drafts.values()) and not self.testing:
            answer=QMessageBox.question(self,"AeroCalculator",self.t(
                "标红的输入无法保存。保留上一次有效数值并关闭？|"
                "Highlighted inputs cannot be saved. Keep the last valid values and close?"))
            if answer!=QMessageBox.StandardButton.Yes:
                self.closing=False
                event.ignore()
                return
        try:
            self.project.save()
        except Exception as exc:
            if not self.testing:
                answer=QMessageBox.question(self,"AeroCalculator",str(exc)+"\n"+
                              self.t("放弃未保存修改并关闭？|Close without saving changes?"))
                if answer!=QMessageBox.StandardButton.Yes:
                    event.ignore()
                    return
        self.timer.stop()
        event.accept()
