import json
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
