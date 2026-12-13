"""File operations, queued jobs and history commands for the Qt shell."""
from __future__ import annotations
import copy
from pathlib import Path

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QFileDialog,QApplication,QMessageBox,QInputDialog,QMenu

from . import __version__
from .config import MODULES,defaults,validate,visible
from .core import home,write,read,now
from .dialogs import Guide,History,Resources,STATES
from .report import export,table_names
from .results import CompareView,advice
from .workspace import Project,TaskQueue,import_parameters

FILE_OPTIONS=QFileDialog.Option.DontUseNativeDialog


class Commands:
    def attempt(self,func):
        try:
            return func()
        except Exception as exc:
            self.show_error(exc)
            return None

    def show_error(self,exc):
        message=self.t(str(exc)) or type(exc).__name__
        self.notify(message,True)
        if not self.testing:
            box=QMessageBox(self)
            box.setWindowTitle("AeroCalculator")
            box.setIcon(QMessageBox.Icon.Warning)
            box.setTextFormat(Qt.TextFormat.PlainText)
            box.setText(message[:1500])
            box.exec()

    def notify(self,text,warning=False):
        self.last_message=text
        if warning:
            self.errors.append(text)
        if hasattr(self,"notice"):
            self.notice.setStyleSheet("color:"+(self.theme.warning if warning else self.theme.muted))
            self.notice.setText(text.replace("\n"," "))
            self.notice.setToolTip(text)

    def pick_save(self,stem,suffix):
        path,_=QFileDialog.getSaveFileName(self,self.t("选择保存位置|Choose destination"),
                  str(self.project.path.parent/(stem+"."+suffix)),f"{suffix.upper()} (*.{suffix})",
                  options=FILE_OPTIONS)
        if not path:
            return
        out=Path(path)
        if out.suffix.lower()!="."+suffix:
            out=Path(path+"."+suffix)
            if out.exists():
                raise FileExistsError(out)
        return out

    def idle(self):
        if self.queue.busy:
            self.notify(self.t("请先完成或停止排队任务。|Finish or stop queued tasks first."),True)
            return False
        return True

    def invalid_inputs(self,key):
        return [name for name in self.drafts[key] if visible(key,name,self.project.values[key])]

    def check_inputs(self,key=None):
        invalid=[k for k in self.drafts if (key is None or key==k) and self.invalid_inputs(k)]
        if invalid:
            raise ValueError(self.t("请检查标红的输入。|Review invalid inputs.")+" "+
                ", ".join(self.t(MODULES[k][0])+" / "+", ".join(self.invalid_inputs(k)) for k in invalid))

    def save_current(self):
        self.check_inputs()
        self.project.save()
        self.notify(self.t("已保存|Saved")+" · "+str(self.project.path))

    def do_save_as(self):
        if not self.idle():
            return
        self.check_inputs()
        path=self.pick_save(self.project.title+"-copy","aero")
        if path:
            self.attach(self.project.save_as(path),self.view)

    def do_new(self):
        if not self.idle():
            return
        self.save_current()
        name,ok=QInputDialog.getText(self,self.t("新建工程|New project"),self.t("工程名称|Project name"),
                      text=self.t("未命名工程|Untitled project"))
        if ok and name.strip():
            self.attach(Project.new(self.lib,name.strip()[:100]),None)

    def do_open(self,path=None):
        if not self.idle():
            return
        self.save_current()
        if not path:
            path,_=QFileDialog.getOpenFileName(self,self.t("打开工程|Open project"),str(self.lib.root/"Projects"),
                                               "AeroCalculator (*.aero)",options=FILE_OPTIONS)
        if path:
            p=Project.load(self.lib,Path(path))
            self.attach(p,p.selected)

    def attach(self,project,view):
        if self.queue.busy:
            raise RuntimeError("Busy")
        self.autosave.stop()
        self.project=project
        self.queue=TaskQueue(project)
        self.reset_session()
        self.view=view
        self.last_message=str(project.path)
        self.rebuild(False)

    def import_case(self):
        path,_=QFileDialog.getOpenFileName(self,self.t("导入算例|Import case"),str(self.project.path.parent),
                     "DAT / JSON (*.dat *.DAT *.json *.JSON)",options=FILE_OPTIONS)
        if path:
            self.attempt(lambda:self.apply_import(Path(path)))

    def import_uiuc(self):
        from .resources import directory
        root=directory("uiuc")
        if not root.is_dir():
            self.resources()
        if root.is_dir():
            path,_=QFileDialog.getOpenFileName(self,"UIUC",str(root),"Coordinates (*.dat)",options=FILE_OPTIONS)
            if path:
                self.attempt(lambda:self.apply_import(Path(path)))

    def apply_import(self,path):
        key,partial=import_parameters(path)
        # DAT imports retain the current operating conditions, not a new study.
        base=self.project.values[key] if path.suffix.lower()==".dat" else defaults(key)
        p=validate(key,base | partial)
        self.project.values[key]=p
        self.drafts[key].clear()
        self.steps[key]=0
        self.navigate(key)
        self.notify(self.t("已导入|Imported")+" · "+path.name)

    def reset_example(self):
        if not self.view:
            return
        k=self.view
        self.project.values[k]=defaults(k)
        self.drafts[k].clear()
        self.steps[k]=0
        self.plot_state.pop(k,None)
        self.changed()
        self.rebuild(False)
        self.notify(self.t("已载入示例参数|Example inputs loaded"))

    def export_menu(self,parent):
        menu=QMenu(parent)
        formats=[("csv","当前数据表|Active table"),("json","全部结果|Full result"),
                 ("png","当前图表|Active chart"),("svg","矢量图|Vector chart"),
                 ("pdf","图表文档|Chart document"),("html","离线交互报告|Offline report")]
        if self.view=="airfoil":
            formats.insert(1,("dat","翼型坐标|Airfoil coordinates"))
        for ext,desc in formats:
            menu.addAction(ext.upper()+"    "+self.t(desc),lambda checked=False,x=ext:self.attempt(lambda:self.do_export(x)))
        return menu

    def do_export(self,ext):
        if not self.view:
            return
        self.check_inputs(self.view)
        task=self.project.active_result(self.view)
        if not task:
            raise ValueError(self.t("请先计算当前参数。|Run the active inputs first."))
        panel=self.page.result_view
        result=self.project.result(task)
        chart=None
        table=table_names(result)[0]
        if panel and panel.task["id"]==task["id"]:
            chart=panel.charts.chart
            table=panel.tables.table
        path=self.pick_save(f"{self.view}-{table if ext=='csv' else task['id'][:6]}",ext)
        if path:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                export(path,result,self.lang,chart=chart,table=table)
            finally:
                QApplication.restoreOverrideCursor()
            self.notify(self.t("导出完成|Exported")+" · "+str(path))

    def history(self):
        dialog=History(self)
        dialog.exec()
        dialog.timer.stop()
        dialog.deleteLater()

    def resources(self):
        if not self.idle():
            return
        dialog=Resources(self)
        dialog.exec()
        dialog.deleteLater()

    def compare_recent(self):
        tasks=[task for task in self.project.runs if task["module"]==self.view and task["state"]=="complete"]
        if len(tasks)>=2:
            self.compare(tasks[-2:])
        else:
            self.notify(self.t("再运行同一模块一次即可对比。|Complete another run of this model to compare."))
            self.history()

    def compare(self,tasks):
        def show():
            d=CompareView(self,tasks)
            d.exec()
            d.deleteLater()
        self.attempt(show)

    def restore(self,task):
        key=task["module"]
        self.tutorial_step=None
        self.project.values[key]=copy.deepcopy(task["inputs"])
        self.drafts[key].clear()
        self.steps[key]=2 if task["state"]=="complete" else 0
        self.project.selected=key
        if task["state"]=="complete":
            self.project.selected_runs[key]=task["id"]
        self.view=key
        self.changed()
        self.rebuild(False)
        self.notify(self.t("已恢复算例|Case restored")+" · "+task["id"][:7])

    def run_task(self):
        if not self.view:
            self.navigate(self.project.selected)
        def launch():
            self.check_inputs(self.view)
            self.autosave.stop()
            task=self.queue.add(self.view)
            self.notify(self.t("任务已排队|Queued")+" · "+task["id"][:7])
            self.task_controls()
        self.attempt(launch)

    def tick(self):
        if not self.queue.busy:
            return
        try:
            completed=self.queue.poll()
        except Exception as exc:
            self.notify(str(exc),True)
            self.task_controls()
            return
        self.task_controls()
        if not completed:
            return
        k=completed["module"]
        msg=self.t(MODULES[k][0])+" · "+self.t(STATES[completed["state"]])+" · "+completed["id"][:7]
        if completed["state"]=="complete":
            if self.project.values[k]==completed["inputs"] and not self.invalid_inputs(k):
                self.steps[k]=2
                if self.view==k:
                    if self.tutorial_step in (0,1):
                        self.tutorial_step=2
                    self.rebuild()
            else:
                msg+=" · "+self.t("输入已改变，请在历史中查看。|Inputs changed. Open history to inspect.")
            self.notify(msg)
        elif completed["state"]=="failed":
            err=completed["error"]
            self.notify(msg+" · "+(advice(err,self.lang) or self.t(err)),True)
        else:
            self.notify(msg+" · "+self.t("可从历史中续算。|Resume from History."))
        if self.closing and not self.queue.busy:
            QTimer.singleShot(0,self.close)

    def help_guide(self):
        guide=Guide(self)
        guide.exec()
        guide.deleteLater()

    def about(self):
        m=QMessageBox(self)
        m.setWindowTitle(self.t("关于|About")+" AeroCalculator")
        m.setText("AeroCalculator   "+__version__)
        m.setInformativeText(self.t(
            "离线航空工程计算 · GPL-3.0-only\n\nXFOIL 6.996  ·  AVL 3.40b\nCantera  ·  CoolProp  ·  Qt for Python\n\n"
            "用于教学和初步分析。单位、模型假设和诊断信息见算例结果。\n完整许可声明见程序包的 licenses 目录。|"
            "Offline aeronautical calculations · GPL-3.0-only\n\nXFOIL 6.996  ·  AVL 3.40b\nCantera  ·  CoolProp  ·  Qt for Python\n\n"
            "For learning and preliminary analysis. Check the units, assumptions and diagnostics in each case. See licenses in the application package."))
        m.exec()
