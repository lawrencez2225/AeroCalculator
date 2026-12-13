import time
from pathlib import Path
import pytest
from aerocalc.workspace import Library, Project, TaskQueue, import_parameters
from aerocalc.config import defaults, validate
from aerocalc.core import read, write
from gas_turbine_cycle.cases import case_bytes, ResearchCase, TurbofanInputs


@pytest.fixture
def project(tmp_path, monkeypatch):
    home = tmp_path/"用户 1"
    monkeypatch.setenv("AEROCALCULATOR_HOME", str(home))
    return Project.new(Library(home), "新工程")


def drain(queue):
    end = time.monotonic()+120
    while queue.busy:
        queue.poll()
        assert time.monotonic() < end
        time.sleep(.02)


def test_snapshot_queue_and_portable_copy(project, tmp_path):
    q = TaskQueue(project)
    a = q.add("flow")
    project.values["flow"]["mach"] = .2
    b = q.add("flow")
    drain(q)
    assert a["state"] == b["state"] == "complete"
    assert project.latest("flow") == b
    assert a["summary"][0] != b["summary"][0]
    assert project.result(a)["inputs"]["mach"] == .8
    cloned = project.save_as(tmp_path/"研究工程 1.aero")
    p = Project.load(project.lib, cloned.path)
    assert p.runs == project.runs and p.data != project.data
    assert p.result(p.latest("flow")) == project.result(b)
    assert len(project.lib.recent()) == 2
    write(p.folder(b)/"result.json", {"dummy": True})
    with pytest.raises(ValueError, match="checksum"):
        p.result(b)
    assert project.result(b)["inputs"]["mach"] == .2


def test_interrupted_running_cancelled_and_failed(project):
    a = project.enqueue("airfoil")
    b = project.enqueue("flow")
    a["state"] = "running"
    project.save()
    restored = Project.load(project.lib, project.path)
    assert [r["state"] for r in restored.runs] == ["interrupted"]*2
    q = TaskQueue(restored)
    for task in restored.runs:
        q.resume(task)
    q.poll()
    q.cancel(True)
    drain(q)
    assert [r["state"] for r in restored.runs] == ["cancelled"]*2
    restored.values["nozzle"]["ambient"] = 310000.
    failed = q.add("nozzle")
    q.resume(restored.runs[1])
    drain(q)
    assert failed["state"] == "failed" and failed["error"]
    assert (restored.folder(failed)/"failure.log").stat().st_size > 0
    assert restored.runs[1]["state"] == "complete"


def test_same_inputs_select_exact_historical_run(project):
    queue = TaskQueue(project)
    a, b = queue.add("flow"), queue.add("flow")
    drain(queue)
    assert project.active_result("flow") == b
    project.selected_runs["flow"] = a["id"]
    project.save()
    loaded = Project.load(project.lib,project.path)
    assert loaded.active_result("flow") == a
    loaded.values["flow"]["mach"] = .25
    assert loaded.active_result("flow") is None


def test_guard_manually_modified_parameters_and_paths(project):
    doc = read(project.path)
    write(project.path, doc | {"data":"../abc"})
    with pytest.raises(ValueError):
        Project.load(project.lib, project.path)
    with pytest.raises(RuntimeError):
        project.save()
    doc["parameters"]["engine"]["fan_efficiency"] = 1.3
    write(project.path, doc)
    with pytest.raises(ValueError):
        Project.load(project.lib, project.path)


@pytest.mark.parametrize("field,value", [
    ("summary", [["net thrust",42]]),
    ("created","invalid date"),
    ("state","complete"),
])
def test_invalid_index_metadata_is_detected_before_display(project,field,value):
    project.enqueue("flow")
    doc = read(project.path)
    doc["runs"][0][field]=value
    write(project.path,doc)
    with pytest.raises(ValueError):
        Project.load(project.lib,project.path)


def test_native_and_legacy_import(tmp_path):
    key, p = import_parameters(Path("examples/wing.json"))
    assert key == "wing" and p["wing_data"]["cases"]
    case = ResearchCase("中 en", TurbofanInputs(), "ndodecane-reitz")
    old = tmp_path/"case.json"
    old.write_bytes(case_bytes(case))
    original = old.read_bytes()
    key, p = import_parameters(old)
    assert key == "engine" and validate(key, p)["study"] == "bpr_fpr"
    assert old.read_bytes() == original
    write(tmp_path/"result.json", {"module":"cycle", "inputs":defaults("cycle")})
    assert import_parameters(tmp_path/"result.json") == ("cycle", defaults("cycle"))


def test_embedded_sections_are_portable_across_processes(project, tmp_path):
    from aerocalc.aero import section_profile, section_text
    model = read(Path("examples/wing.json"))
    model["cases"] = [{"alpha": 0}]
    dat = tmp_path/"翼段 2412.dat"
    dat.write_text(section_text(section_profile({"naca":"2412"})),encoding="ascii")
    for section in model["surfaces"][0]["sections"]:
        del section["naca"]
        section["twist"] = 0
        section["airfoil"] = dat.name
    path = tmp_path/"外部翼段.json"
    write(path, model)
    key, inputs = import_parameters(path)
    values = defaults(key) | inputs
    project.values[key] = values
    assert str(tmp_path) not in str(values)
    dat.unlink()
    q = TaskQueue(project)
    task = q.add(key)
    drain(q)
    assert task["state"] == "complete", task["error"]
    result = project.result(task)
    assert result["tables"]["wing"][0]["CLtot"] > .12  # camber from file
    reopened = Project.load(project.lib, project.path)
    assert reopened.values[key] == values and reopened.result(reopened.latest(key)) == result
    with pytest.raises(ValueError):
        validate("wing", {"wing_data":model})  # no external paths in projects
