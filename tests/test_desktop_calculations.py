import json
import re
from pathlib import Path
from threading import Event

import pytest

from aerocalc.core import Run, calculate, Cancelled, read
from aerocalc.config import defaults, MODULES
from aerocalc.aero import import_wing, import_section, wing_config, section_profile, section_text


@pytest.mark.parametrize("module", list(MODULES))
def test_standard_cases(module, tmp_path):
    root = tmp_path/"研究 数据 A"
    result = calculate(module, defaults(module), Run(root))
    assert read(root/"result.json") == result
    assert result["tables"] and result["charts"]
    summary = [entry[1] for entry in result["metrics"]]
    if module == "airfoil":
        row = result["tables"]["polar"][1]
        assert [row[k] for k in ("CL","CD","CM")] == pytest.approx([.2384,.00569,-.0522],abs=1e-6)
        cp = [s["Cp"] for s in result["tables"]["pressure"] if s["point"] == 2]
        assert len(cp) == 240
        assert cp[::60] == pytest.approx([.21212,-.50383,.99025,-.12616], abs=.0001)
        assert len(result["tables"]["boundary_layer"]) >= 6*240
    elif module == "wing":
        assert summary[:2] == pytest.approx([.60288, .0146609],abs=1e-5)
        assert len(result["tables"]["strips"]) == 6*48
    elif module == "verify":
        assert summary[0] == "75 / 75"
    elif module == "engine":
        assert summary[:2] == pytest.approx([139.72587513134198,34.35502893534959],rel=1e-7)
        assert result["mechanism"]["key"] == "ndodecane-reitz"
    elif module == "cycle":
        assert summary[0] == pytest.approx(35.12341334887398,rel=1e-7)
    elif module == "fan":
        assert summary[0] == pytest.approx(19.89665562053758)
        assert result["tables"]["bypass_sweep"][0]["bypass_velocity_m_s"] is None
    elif module == "jet":
        assert summary[0] == pytest.approx(12.012512897893066)
    elif module == "flow":
        assert summary[0] == pytest.approx(325.0332)
    elif module == "nozzle":
        assert summary[0] == 1.0


@pytest.mark.parametrize("module,study", [("airfoil","cl"), ("airfoil","re"),
                                          ("airfoil","mach"), ("wing","cl")])
def test_native_resume_and_corruption(module,study,tmp_path):
    p = defaults(module)
    p["study"] = study
    root = tmp_path/"job"
    result = calculate(module,p,Run(root))
    assert not result["warnings"]
    if module == "wing":
        data = result["tables"]["wing"][0]
        assert data["CLtot"] == pytest.approx(.5,abs=1.e-4)
        assert data["CDind"] == pytest.approx(.0100725,abs=1.e-5)
    elif study=="cl":
        assert result["tables"]["polar"][0]["CL"] == pytest.approx(.5,abs=.00015)
    else:
        assert len(result["tables"]["polar"]) == p["count"]
    count = len(list(root.glob("point-*")))
    assert calculate(module,p,Run(root))["resumed"] == count
    next(root.glob("point-0000/*/point.json")).write_text("{}")
    assert calculate(module,p,Run(root))["resumed"] == count-1


def test_checkpoint_validates_actual_request_and_position(tmp_path):
    import shutil
    from aerocalc.aero import Points

    work = Points(Run(tmp_path),"xfoil",{"same":"batch"})
    assert work.get(0,lambda *_:1,request="A")==1
    shutil.copytree(tmp_path/"point-0000",tmp_path/"point-0001")
    assert work.get(1,lambda *_:2,request="A")==2
    assert work.get(0,lambda *_:3,request="B")==3
    assert work.reused==0
    assert work.get(0,lambda *_:4,request="B")==3
    assert work.reused==1


def test_import_and_cancel(tmp_path):
    config = import_wing(Path("examples/wing.json"))
    assert len(calculate("wing",defaults("wing")|{"wing_data":config},Run(tmp_path/"av"))["tables"]["wing"]) == 5
    source = tmp_path/"自定义坐标.dat"
    source.write_text(section_text(section_profile({"naca":"0012"})))
    p = defaults("airfoil") | {"coordinates":import_section(source)}
    event = Event()
    event.set()
    with pytest.raises(Cancelled):
        calculate("airfoil",p,Run(tmp_path/"test",event=event))
    result=calculate("airfoil",p,Run(tmp_path/"test"))
    assert abs(result["tables"]["polar"][1]["CL"]) < .003


def test_cycle_map_and_strict_missing_points(tmp_path):
    result=calculate("cycle",defaults("cycle")|{"map":True},Run(tmp_path))
    rows=result["tables"]["cycle_map"]
    assert len(rows)==441 and 0 < sum(r["valid"] for r in rows) < 441
    assert all(r["valid"] == (r["efficiency_pct"] is not None) for r in rows)
    json.dumps(result,allow_nan=False)


def test_naca_edge_cases_and_avl_dimensions(tmp_path):
    from aerocalc.config import validate
    for key in ("airfoil", "wing"):
        with pytest.raises(ValueError):
            validate(key, {"naca":"2012"})
    for key, options in [("airfoil", {}), ("wing", {"viscous":True})]:
        with pytest.raises(ValueError):
            validate(key, {"naca":"0000", **options})
    assert validate("wing", {"naca":"0000"})["naca"]=="0000"
    config = read(Path("examples/wing.json"))
    s = config["surfaces"][0]
    s.update(chord_panels=2, span_panels=126)
    config["surfaces"].append(s)
    with pytest.raises(ValueError,match="500 strips"):
        validate("wing", {"wing_data":config})
    config["surfaces"].pop()
    section = s["sections"][0]
    del section["naca"]
    section["coordinates"] = section_profile({"naca":"0012"},151).tolist()
    with pytest.raises(ValueError,match="300"):
        validate("wing", {"wing_data":config})


@pytest.mark.parametrize("nx,alpha,cm,cdi",[
    (50, 2.83420,-.09367,.0102232),
    (60, 2.81524,-.09418,.0102236),
    (200,2.62707,-.09914,.0102272),
])
def test_avl_chordwise_limit_preserves_requested_grid(tmp_path,nx,alpha,cm,cdi):
    # Old MAKESURF allocated only 50 edges and silently truncated larger grids.
    p = dict(naca="63-412",study="cl",ny=2)
    if nx <= 60:
        p["nx"] = nx
    else:
        model = wing_config(defaults("wing") | p)
        model["surfaces"][0]["chord_panels"] = nx
        p = {"wing_data":model}
    tables = calculate("wing",p,Run(tmp_path))["tables"]
    row = tables["wing"][0]
    assert row["CLtot"] == pytest.approx(.5,abs=.0001)
    # This deliberately coarse spanwise grid tests storage at each limit.
    # Incidence at fixed CL varies with the chord grid (see NACA_VALIDATION.md).
    assert row["Alpha"] == pytest.approx(alpha,abs=.001)
    assert row["Cmtot"] == pytest.approx(cm,abs=.0001)
    assert row["CDind"] == pytest.approx(cdi,abs=.00001)
    assert len(tables["strips"]) == 4
    folder = next((tmp_path/"point-0000").glob("*/strips.txt")).parent
    assert "array overflow" not in (folder/"solver.log").read_text(errors="replace").lower()
    output = (folder/"strips.txt").read_text(errors="replace")
    assert re.findall(r"# Chordwise\s*=\s*(\d+)",output) == [str(nx)]*2


def test_avl_spanwise_mesh_must_resolve_section_intervals():
    from aerocalc.aero import validate_wing
    wing = wing_config(defaults("wing") | {"ny":2})
    sections = wing["surfaces"][0]["sections"]
    sections[1:1] = [dict(sections[0],y=1),dict(sections[0],y=2)]
    with pytest.raises(ValueError,match="section interval"):
        validate_wing(wing)


@pytest.mark.parametrize(("message","error"),[
    ("**   Using default zero-camber airfoil","AVL_SECTION_NOT_LOADED"),
    ("* MAKESURF: Array overflow.  Increase KCMAX to 60","AVL grid exceeds solver limits"),
    ("SINVRT: spline inversion failed.  Continuing...","could not recover the mean line"),
    ("** LEFIND: Leading edge not found.  Continuing...","could not recover the mean line"),
])
def test_avl_does_not_accept_silent_substitutions(tmp_path,monkeypatch,message,error):
    from aerocalc import aero
    def fallback(exe,folder,*args):
        (folder/"solver.log").write_text(message)
    monkeypatch.setattr(aero,"executable_run",fallback)
    wing = import_wing(Path("examples/wing.json"))
    with pytest.raises(ValueError,match=error):
        aero.wing_point(None,tmp_path,wing,wing["cases"][0],Run(tmp_path))
