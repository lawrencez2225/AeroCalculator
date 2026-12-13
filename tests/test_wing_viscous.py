import math

import pytest
from aerocalc.config import defaults
from aerocalc.core import Run, calculate
from aerocalc import viscous


def test_real_section_drag_and_no_double_counting(tmp_path):
    p = defaults("wing") | {"study":"cl","viscous":True,"profile_drag":.04,"ny":8}
    result = calculate("wing", p, Run(tmp_path))
    case = result["tables"]["wing"][0]
    strips = result["tables"]["strips"]
    assert len(strips) == 16
    assert case["section_coverage"] == 1
    assert case["CD_profile"] == pytest.approx(sum(s["cd_section"]*s["Area"] for s in strips)/8)
    assert .006 < case["CD_profile"] < .010
    assert case["CD_total"] == pytest.approx(case["CDind"] + case["CD_profile"])
    assert case["CDvis"] == 0
    assert calculate("wing", p, Run(tmp_path))["resumed"] >= 9


def test_do_not_fill_unresolved_strip_with_zero(monkeypatch, tmp_path):
    def fake(*args):
        raise ValueError("NO_CONVERGED_POLAR")
    monkeypatch.setattr(viscous,"section_point",fake)
    p = defaults("wing") | {"study":"cl", "viscous":True, "ny":3}
    r = calculate("wing", p, Run(tmp_path))
    case = r["tables"]["wing"][0]
    assert case["CD_profile"] is case["CD_total"] is None and r["warnings"]
    assert math.isfinite(case["CDind"])


def test_vertical_tail_interpolation():
    surface = {"sections":[dict(y=0,z=0,naca="0012"),dict(y=0,z=2,naca="0010")]}
    r = viscous.strip_section(surface,False,dict(Yle=0,Zle=1))
    assert len(r["coordinates"]) == 161
    with pytest.raises(ValueError):
        viscous.strip_section(surface,False,dict(Yle=0,Zle=3))
