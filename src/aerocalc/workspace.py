"""Portable versioned projects, per-machine history and queued background jobs."""
from __future__ import annotations
import copy
from contextlib import closing
from dataclasses import asdict
from datetime import datetime
import multiprocessing as mp
from pathlib import Path
import re
import shutil
import sqlite3
import traceback
from uuid import uuid4

from .config import MODULES, defaults, validate
from .core import Run, Cancelled, calculate, file_hash, home, inside, now, read, setup_environment, write


def import_parameters(path: Path):
    from .aero import import_section, import_wing
    if path.suffix.lower() == ".dat":
        return "airfoil", {"coordinates": import_section(path), "filename":path.name}
    raw = read(path, 5*1024**2)
    if not isinstance(raw, dict):
        raise ValueError("Invalid case document")
    if raw.get("schema") == "gas-turbine-case":
        from gas_turbine_cycle.cases import parse_case
        case, _ = parse_case(path.read_bytes())
        return "engine", dict(asdict(case.inputs), mechanism=case.mechanism,
                              study=case.study.map_kind, grid=case.study.resolution,
                              phi=case.study.primary_phi, residence=case.study.residence_time_ms)
    if "surfaces" in raw:
        return "wing", {"wing_data": import_wing(path), "filename": path.name}
    if raw.get("module") in MODULES and "inputs" in raw:
        return raw["module"], validate(raw["module"], raw["inputs"])
    raise ValueError("不支持的算例文件 · Unsupported case file")


class Library:
    """A rebuildable local index. The project file remains authoritative."""
    def __init__(self, root=None):
        self.root = root or home()
        self.root.mkdir(parents=True, exist_ok=True)
        self.database = self.root / "library.sqlite3"
        with closing(sqlite3.connect(self.database)) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS projects(
                 path TEXT PRIMARY KEY, title TEXT, touched TEXT, runs INTEGER);
                CREATE TABLE IF NOT EXISTS history(
                 project TEXT, id TEXT, module TEXT, state TEXT, created TEXT, location TEXT,
                 PRIMARY KEY(project,id));
            """)

    def index(self, project):
        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("INSERT OR REPLACE INTO projects VALUES(?,?,?,?)",
                       (str(project.path),project.title,now(),len(project.runs)))
            # Opening an older project backup should also remove newer index entries.
            db.execute("DELETE FROM history WHERE project=?", (str(project.path),))
            db.executemany("INSERT OR REPLACE INTO history VALUES(?,?,?,?,?,?)", [
                (str(project.path),j["id"],j["module"],j["state"],j["created"],j["dir"]) for j in project.runs])

    def recent(self, limit=10):
        with closing(sqlite3.connect(self.database)) as db:
            return [(Path(p), title, stamp, n) for p,title,stamp,n in db.execute(
                "SELECT * FROM projects ORDER BY touched DESC, rowid DESC LIMIT ?", (limit,)) if Path(p).is_file()]


class Project:
    def __init__(self, path, lib, title):
        self.path = path.resolve()
        self.lib = lib
        self.title = title
        self.values = {k:defaults(k) for k in MODULES}
        self.runs = []
        self.selected_runs = {}
        self.selected = "airfoil"
        self.data_name = "runs-" + uuid4().hex
        self.content_id = None

    @property
    def data(self):
        return inside(self.path.parent, self.data_name)

    @classmethod
    def new(cls, lib, title, path=None):
        path = path or lib.root / "Projects" / uuid4().hex / "project.aero"
        if path.exists():
            raise FileExistsError(path)
        project = cls(path,lib,title)
        project.save()
        return project

    @classmethod
    def load(cls, lib, path):
        document = read(path)
        if document.get("schema") != "aerocalculator" or document.get("version") != 1:
            raise ValueError("工程版本不兼容 · Unsupported project version")
        data_name = document["data"]
        if not re.fullmatch(r"runs-[0-9a-f]{32}",data_name):
            raise ValueError("Invalid project data path")
        obj = cls(path,lib,str(document["title"]))
        obj.data_name = data_name
        obj.selected = document["selected"]
        if obj.selected not in MODULES:
            raise ValueError("Unknown module")
        obj.content_id = file_hash(path)
        for k,raw in document["parameters"].items():
            if k not in MODULES:
                raise ValueError("Unknown model")
            obj.values[k] = validate(k,raw)
        seen = set()
        for item in document["runs"]:
            if (not re.fullmatch(r"[0-9a-f]{32}",item["id"]) or item["dir"] != item["id"]
                or item["id"] in seen or item["state"] not in
                {"queued","running","complete","failed","cancelled","interrupted"}):
                raise ValueError("Invalid run entry")
            seen.add(item["id"])
            if item["module"] not in MODULES:
                raise ValueError("Unknown model")
            try:
                datetime.fromisoformat(item["created"]).astimezone()
            except (KeyError,ValueError,TypeError,OSError,OverflowError) as exc:
                raise ValueError("Invalid run timestamp") from exc
            summary = item.get("summary")
            if (not isinstance(summary,list) or any(
                    not isinstance(v,list) or len(v)!=3 or not isinstance(v[0],str) or
                    not isinstance(v[2],str) or isinstance(v[1],(list,dict)) for v in summary)):
                raise ValueError("Invalid run summary")
            if item["state"]=="complete" and (
                    not summary or not re.fullmatch(r"[0-9a-f]{64}",item.get("hash",""))):
                raise ValueError("Missing result metadata")
            item["inputs"] = validate(item["module"], item["inputs"])
            obj.folder(item)
            if item["state"] in ("queued","running"):
                item["state"] = "interrupted"
            obj.runs.append(item)
        for key, ident in document.get("selected_runs", {}).items():
            if key not in MODULES or not any(t["id"] == ident and t["module"] == key
                                             and t["state"] == "complete" for t in obj.runs):
                raise ValueError("Invalid selected run")
            obj.selected_runs[key] = ident
        lib.index(obj)
        return obj

    def save(self):
        if self.path.exists() and self.content_id != file_hash(self.path):
            raise RuntimeError("工程已在别处修改，请另存。|The project changed on disk. Save a copy.")
        write(self.path, {"schema":"aerocalculator","version":1,"title":self.title,
                          "parameters":self.values,"data":self.data_name,
                          "selected":self.selected,"runs":self.runs,"selected_runs":self.selected_runs})
        self.content_id = file_hash(self.path)
        self.lib.index(self)

    def save_as(self, target: Path):
        if self.path == target.resolve():
            self.save()
            return self
        if target.exists() or target.resolve().is_relative_to(self.data):
            raise FileExistsError("请选择新的工程文件名。|Choose an unused project name.")
        clone = Project(target,self.lib,target.stem)
        clone.values = copy.deepcopy(self.values)
        clone.runs = copy.deepcopy(self.runs)
        clone.selected = self.selected
        clone.selected_runs = self.selected_runs.copy()
        if self.data.exists():
            if self.data.is_symlink() or any(p.is_symlink() or p.is_junction() for p in self.data.rglob("*")):
                raise ValueError("Cannot copy linked data")
            shutil.copytree(self.data, clone.data)
        clone.save()
        return clone

    def folder(self, task):
        return inside(self.data, task["dir"])

    def result(self, task):
        if task["state"] != "complete":
            raise ValueError("Task is incomplete")
        path = inside(self.folder(task),"result.json")
        if task["hash"] != file_hash(path):
            raise ValueError("结果文件已变化 · Result checksum mismatch")
        result = read(path,512*1024**2)
        # Beta 1 never ran the optional second mesh. Migrate the in-memory
        # snapshot only, after checking the original file's checksum.
        if result["module"]=="airfoil":
            result["inputs"].setdefault("panel_check",False)
        if result["module"] != task["module"] or result["inputs"] != task["inputs"]:
            raise ValueError("Result does not match saved inputs")
        return result

    def enqueue(self, key):
        ident = uuid4().hex
        params = copy.deepcopy(validate(key, self.values[key]))
        task = dict(id=ident, dir=ident, module=key, inputs=params, created=now(),
                    state="queued", error="", summary=[])
        self.runs.append(task)
        self.save()
        return task

    def latest(self, key, matching=True):
        return next((r for r in reversed(self.runs) if r["module"] == key and r["state"] == "complete"
                     and (not matching or r["inputs"] == self.values[key])), None)

    def active_result(self, key):
        """Use the same run for the visible result and all exports, including after a reload."""
        ident = self.selected_runs.get(key)
        if ident:
            for task in reversed(self.runs):
                if task["id"] == ident and task["module"] == key and task["state"] == "complete":
                    if task["inputs"] == self.values[key]:
                        return task
                    break
        return self.latest(key)


def _worker(task, directory, sender, cancel):
    setup_environment()
    def report(percent,text):
        sender.send(("progress",percent,text))
    try:
        run = Run(directory,report,cancel)
        output = calculate(task["module"],task["inputs"],run)
        sender.send(("complete",output["metrics"],file_hash(directory/"result.json")))
    except Cancelled:
        sender.send(("cancelled",))
    except Exception as exc:
        directory.mkdir(exist_ok=True, parents=True)
        (directory/"failure.log").write_text(traceback.format_exc(),encoding="utf-8")
        sender.send(("failed",str(exc) or type(exc).__name__))
    finally:
        sender.close()


class TaskQueue:
    """Only the parent writes the project. No Qt objects cross process boundaries."""
    def __init__(self, project):
        self.project = project
        self.pending = []
        self.active = self.process = None
        self.percent = 0
        self.message = ""
        self.mp = mp.get_context("spawn")
        self.outcome = None

    def add(self, key):
        task = self.project.enqueue(key)
        self.pending.append(task)
        return task

    def resume(self, task):
        if task["state"] not in ("interrupted","failed","cancelled"):
            raise ValueError("Cannot resume this task")
        task.update(state="queued",error="")
        self.pending.append(task)
        self.project.save()

    @property
    def busy(self):
        return self.active is not None or bool(self.pending)

    def cancel(self, all_tasks=False):
        if self.active:
            self.stop.set()
            self.message = "正在停止|Stopping"
        if all_tasks or not self.active:
            for task in self.pending:
                task["state"] = "cancelled"
            self.pending.clear()
            self.project.save()

    def poll(self):
        if self.active is None:
            if not self.pending:
                return
            task = self.pending.pop(0)
            self.percent, self.message = 0, "启动求解器|Starting solver"
            self.stop = self.mp.Event()
            self.receiver, sender = self.mp.Pipe(duplex=False)
            self.process = self.mp.Process(target=_worker,
                args=(task,self.project.folder(task),sender,self.stop))
            task["state"] = "running"
            self.project.save()
            try:
                self.process.start()
            except Exception as exc:
                self.receiver.close()
                self.process.close()
                task.update(state="failed", error=str(exc))
                self.project.save()
                return task
            finally:
                sender.close()
            self.active = task
            self.outcome = None
            return
        exited = not self.process.is_alive()
        while True:
            try:
                if not self.receiver.poll():
                    break
                event = self.receiver.recv()
            except (EOFError, BrokenPipeError, ConnectionResetError):
                # PeekNamedPipe on Windows may report ERROR_BROKEN_PIPE
                # once the child closes its writer after the last message.
                break
            if event[0] == "progress":
                self.percent, self.message = event[1:]
            else:
                self.outcome = event
        if exited:
            self.process.join()
            self.receiver.close()
            task = self.active
            self.active = None
            event = self.outcome or ("failed", f"Worker exit {self.process.exitcode}")
            self.process.close()
            task["state"] = event[0]
            if event[0] == "complete":
                task["summary"],task["hash"] = event[1:]
                if self.project.values[task["module"]] == task["inputs"]:
                    self.project.selected_runs[task["module"]] = task["id"]
            elif event[0] == "failed":
                task["error"] = event[1]
            self.project.save()
            return task
