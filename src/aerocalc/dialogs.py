"""Project history, task diagnostics and user-controlled resources."""
from __future__ import annotations

from PySide6.QtCore import QThread, Qt, QTimer
from PySide6.QtGui import QKeySequence,QShortcut,QTextCursor
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QTableWidget,QAbstractItemView,
    QTableWidgetItem,QPlainTextEdit,QHeaderView,QMessageBox,QProgressBar,QTextEdit,QMenu)
from .widgets import box,button,entry,label,scroll
from .core import tr,encode,assets
from .results import local_time, advice
from .config import MODULES
from .report import fmt,input_rows

STATES={"complete":"完成|Complete","failed":"失败|Failed","running":"运行中|Running",
        "queued":"排队中|Queued","interrupted":"已中断|Interrupted","cancelled":"已取消|Cancelled"}


class ProjectName(QDialog):
    def __init__(self,window):
        super().__init__(window)
        t=window.t
        self.setWindowTitle(t("新建工程|New project"))
        layout=QVBoxLayout(self)
        layout.setContentsMargins(18,18,18,16)
        layout.setSpacing(16)
        field,row=box(horizontal=True,gap=16)
        title=label(t("工程名称|Project name"))
        row.addWidget(title,1)
        self.name=entry(t("未命名工程|Untitled project"))
        self.name.setMaxLength(100)
        self.name.setAccessibleName(title.text())
        title.setBuddy(self.name)
        row.addWidget(self.name)
        layout.addWidget(field)
        buttons,row=box(horizontal=True)
        row.addStretch()
        row.addWidget(button(t("取消|Cancel"),self.reject,"quiet"))
        self.create=button(t("创建|Create"),self.accept,"primary")
        self.create.setDefault(True)
        row.addWidget(self.create)
        layout.addWidget(buttons)
        self.name.textChanged.connect(lambda text:self.create.setEnabled(bool(text.strip())))
        self.name.selectAll()
        self.name.setFocus()


class Guide(QDialog):
    """Read and search the packaged manual without a web view or network."""
    def __init__(self,window):
        super().__init__(window)
        t=window.t
        self.setWindowTitle(t("离线使用手册|Offline user guide"))
        self.resize(835,635)
        layout=QVBoxLayout(self)
        controls,row=box(horizontal=True)
        row.addWidget(label(t("使用手册|User guide"),"h2"))
        row.addStretch()
        self.search=entry()
        self.search.setAccessibleName(t("搜索手册|Search guide"))
        self.search.setPlaceholderText(t("搜索，例如 喷管|Find, e.g. nozzle"))
        row.addWidget(self.search)
        find=button(t("查找下一个|Find next"),self.find)
        row.addWidget(find)
        layout.addWidget(controls)
        self.reader=QTextEdit()
        self.reader.setReadOnly(True)
        self.reader.document().setDocumentMargin(19)
        path=assets()/"docs"/t("USER_GUIDE.md|ENGLISH.md")
        self.reader.setMarkdown(path.read_text(encoding="utf-8"))
        self.reader.moveCursor(QTextCursor.MoveOperation.Start)
        layout.addWidget(self.reader,1)
        footer,row=box(horizontal=True)
        row.addWidget(button(t("关于|About"),window.about,"quiet"))
        def start():
            self.accept()
            window.start_tutorial()
        self.tutorial_button=button(t("新手教程|Tutorial"),start,"link")
        row.addWidget(self.tutorial_button)
        self.status=label("","muted")
        row.addWidget(self.status,1)
        examples=button(t("载入示例文件|Load example file"))
        menu=QMenu(examples)
        for filename in ("naca2412.dat","wing.json","turbofan.json"):
            def load(checked=False,name=filename):
                self.accept()
                window.attempt(lambda:window.apply_import(assets()/"examples"/name))
            menu.addAction(filename,load)
        examples.setMenu(menu)
        row.addWidget(examples)
        row.addWidget(button(t("关闭|Close"),self.accept,"primary"))
        layout.addWidget(footer)
        self.search.returnPressed.connect(self.find)
        self.shortcut=QShortcut(QKeySequence.StandardKey.Find,self)
        self.shortcut.activated.connect(self.search.setFocus)
        for b in self.findChildren(type(find)):
            b.setAutoDefault(False)

    def find(self):
        text=self.search.text().strip()
        self.status.clear()
        if not text:
            return
        if not self.reader.find(text):
            self.reader.moveCursor(QTextCursor.MoveOperation.Start)
            if not self.reader.find(text):
                self.status.setText(self.parent().t("未找到|No matches"))
        self.reader.ensureCursorVisible()


class History(QDialog):
    def __init__(self,window):
        super().__init__(window)
        self.main=window
        self.t=t=window.t
        self.setWindowTitle(t("计算历史与任务|History and tasks"))
        self.resize(925,630)
        layout=QVBoxLayout(self)
        layout.setContentsMargins(16,16,16,16)
        layout.addWidget(label(t("计算历史|Calculation history"),"h1"))
        layout.addWidget(label(t("选择一行查看记录，选择同一模块的多行进行对比。恢复会载入当时的全部参数。|"
                                 "Select a row to inspect a run. Select multiple runs of one model to compare. Restore loads all saved inputs."),"muted",True))
        self.table=QTableWidget()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        self.table.verticalHeader().hide()
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels([t(s) for s in ("时间|Time","模块|Model","状态|State","算例|Case","结果摘要|Summary")])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4,QHeaderView.ResizeMode.Stretch)
        self.table.itemSelectionChanged.connect(self.detail)
        layout.addWidget(self.table,3)
        self.log=QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setPlaceholderText(t("运行一次计算后，这里会显示参数和诊断。|Run a case to see its inputs and diagnostics here."))
        layout.addWidget(self.log,2)
        bottom,row=box(horizontal=True)
        self.restore=button(t("载入算例|Restore case"),self.load,"primary")
        self.resume=button(t("断点续算|Resume"),self.retry)
        self.compare=button(t("对比所选|Compare selected"),self.overlay)
        self.stop=button(t("停止并清空队列|Stop all"),lambda:window.queue.cancel(True),"danger")
        for b in [self.restore,self.resume,self.compare,self.stop]:
            row.addWidget(b)
        row.addStretch()
        row.addWidget(button(t("关闭|Close"),self.accept))
        layout.addWidget(bottom)
        self.tasks=[]
        self.view_key=None
        self.refresh()
        self.table.cellDoubleClicked.connect(lambda *a:self.load())
        self.timer=QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(400)

    def selected(self):
        return [self.tasks[i] for i in sorted({idx.row() for idx in self.table.selectedIndexes()},reverse=True)
                if i<len(self.tasks)]

    def refresh(self):
        self.stop.setEnabled(self.main.queue.busy)
        new=list(reversed(self.main.project.runs))
        key=[(r["id"],r["state"]) for r in new]
        if key==self.view_key:
            return
        self.view_key=key
        selected={r["id"] for r in self.selected()}
        self.tasks=new
        self.table.blockSignals(True)
        self.table.setRowCount(len(new))
        for i,task in enumerate(new):
            summary="  ·  ".join(f"{self.t(k)}  {fmt(v,self.main.lang)} {u}" for k,v,u in task["summary"][:2])
            text=[local_time(task["created"]),self.t(MODULES[task["module"]][0]),self.t(STATES[task["state"]]),
                  task["id"][:7],summary or task.get("error","")[:120]]
            for j,s in enumerate(text):
                self.table.setItem(i,j,QTableWidgetItem(s))
            if task["id"] in selected or (i==0 and not selected):
                self.table.selectRow(i)
        self.table.blockSignals(False)
        self.detail()

    def detail(self):
        items=self.selected()
        one=items[0] if len(items)==1 else None
        self.restore.setEnabled(bool(one))
        self.resume.setEnabled(bool(one and one["state"] in ("failed","interrupted","cancelled")))
        self.compare.setEnabled(2<=len(items)<=8 and len({r["module"] for r in items})==1
                                and all(r["state"]=="complete" for r in items))
        if one:
            folder=self.main.project.folder(one)
            info=[str(folder),one.get("error",""),advice(one.get("error",""),self.main.lang)]
            if one["state"]=="complete":
                try:
                    data=self.main.project.result(one)
                    info += [self.t(s) for s in data["warnings"]+data["notices"]]
                except Exception as exc:
                    info.append(str(exc))
            info += [f"{k}   {v} {u}" for k,v,u in input_rows(one,self.main.lang,True)]
            if one["state"]=="failed":
                f=folder/"failure.log"
                if f.is_file() and f.resolve().is_relative_to(folder.resolve()) and f.stat().st_size<2_000_000:
                    info += [f.read_text(encoding="utf-8",errors="replace")]
            self.log.setPlainText("\n".join(s for s in info if s))
        else:
            self.log.setPlainText(("  ·  ".join(r["id"][:7] for r in items)))

    def load(self):
        if len(self.selected())==1:
            self.main.restore(self.selected()[0])
            self.accept()

    def retry(self):
        if self.resume.isEnabled():
            self.main.attempt(lambda:self.main.queue.resume(self.selected()[0]))
            self.refresh()

    def overlay(self):
        if self.compare.isEnabled():
            self.main.compare(self.selected())


class ResourceWorker(QThread):
    def __init__(self,operation,key,parent):
        super().__init__(parent)
        self.key,self.operation=key,operation
        self.error=""

    def run(self):
        try:
            self.operation(self.key)
        except BaseException as exc:
            self.error=str(exc) or type(exc).__name__


class Resources(QDialog):
    def __init__(self,window):
        super().__init__(window)
        from .resources import ASSETS
        self.main=window
        self.t=t=window.t
        self.worker=None
        self.setWindowTitle(t("可选资源|Optional resources"))
        self.resize(800,615)
        lay=QVBoxLayout(self)
        lay.setContentsMargins(18,18,18,18)
        lay.addWidget(label(t("可选资源|Optional resources"),"h1"))
        lay.addWidget(label(t("仅点选下载后才会连接对应的学校网站。基础算例均可离线运行。|"
                              "Only Download contacts the relevant university. Built-in examples run offline."),"muted",True))
        body,col=box()
        self.buttons={}
        self.status={}
        for key,asset in ASSETS.items():
            card,l=box("paper",margin=13,gap=6)
            header,row=box(horizontal=True)
            row.addWidget(label(asset.name,"h2"))
            row.addStretch()
            self.status[key]=label("","accent")
            row.addWidget(self.status[key])
            l.addWidget(header)
            l.addWidget(label(t(asset.about),"muted",True))
            for text in (asset.source,"SHA-256   "+asset.sha):
                info=label(text,"caption",True)
                info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                l.addWidget(info)
            bar,row=box(horizontal=True)
            self.buttons[key]=[]
            for op,title in (("install","下载并校验|Download"),("verify","校验|Verify"),("remove","删除|Remove")):
                b=button(t(title),lambda k=key,o=op:self.start(k,o),"primary" if op=="install" else "")
                self.buttons[key].append(b)
                row.addWidget(b)
            row.addStretch()
            l.addWidget(bar)
            col.addWidget(card)
        col.addStretch()
        lay.addWidget(scroll(body),1)
        self.progress=QProgressBar()
        self.progress.setRange(0,0)
        self.progress.hide()
        lay.addWidget(self.progress)
        self.info=label("","muted",True)
        self.info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(self.info)
        self.close_button=button(t("关闭|Close"),self.accept)
        lay.addWidget(self.close_button)
        self.refresh()

    def refresh(self):
        from .resources import directory
        for key,buttons in self.buttons.items():
            exists=directory(key).is_dir()
            self.status[key].setText(self.t("已安装|Installed" if exists else "未安装|Not installed"))
            for i,b in enumerate(buttons):
                b.setEnabled(self.worker is None and ((not exists) if i==0 else exists))
        self.close_button.setEnabled(self.worker is None)
        self.progress.setVisible(self.worker is not None)

    def start(self,key,op):
        from . import resources
        if self.worker:
            return
        if op=="remove":
            answer=QMessageBox.question(self,self.windowTitle(),
                   self.t("删除已校验的本地副本？已导入工程的坐标会保留。|"
                          "Remove the verified local copy? Coordinates embedded in projects are kept."))
            if answer!=QMessageBox.StandardButton.Yes:
                return
        self.worker=ResourceWorker(getattr(resources,op),key,self)
        self.worker.finished.connect(self.finished_task)
        self.info.setText(self.t("处理中，请稍候…|Working…"))
        self.refresh()
        self.worker.start()

    def finished_task(self):
        self.info.setText(self.worker.error or self.t("操作成功|Completed"))
        self.worker.deleteLater()
        self.worker=None
        self.refresh()

    def reject(self):
        if not self.worker:
            super().reject()

    def closeEvent(self,event):
        if self.worker:
            event.ignore()
        else:
            event.accept()
