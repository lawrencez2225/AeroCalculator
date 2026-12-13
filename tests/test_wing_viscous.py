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


def test_real_avl_wing_and_fin_use_distinct_span_axes(tmp_path):
    from aerocalc.aero import wing_config

    wing = wing_config(defaults("wing")|{"study":"cl","beta":3.,"ny":8,"nx":6})
    wing["surfaces"].append({
        "name":"Fin", "mirror":False, "span_panels":8, "chord_panels":6,
        "sections":[dict(x=3.25,y=0.,z=.1,chord=1.,twist=0.,naca="0012"),
                    dict(x=4.,y=0.,z=2.,chord=.4,twist=0.,naca="0010")]})
    result = calculate("wing",defaults("wing")|{"wing_data":wing,"filename":"Fin.json"},Run(tmp_path))
    horizontal,vertical = result["charts"][:2]
    assert horizontal["x"]=="y (m)" and len(horizontal["series"])==2
    assert vertical["x"]=="z (m)" and len(vertical["series"])==1
    fin = [row for row in result["tables"]["strips"] if "Fin" in row["surface"]]
    _,height,load = vertical["series"][0]
    assert len(set(height))==8 and height==[s["Zle"] for s in fin]
    assert load==[s["c_cl"] for s in fin]
    assert result["tables"]["wing"][0]["CLtot"]==pytest.approx(.5,abs=.0001)


def test_span_plot_keeps_folded_and_mirrored_strip_order():
    from aerocalc.aero import span_series

    stations=[dict(Yle=y,Zle=z,c_cl=v) for y,z,v in [(0,0,.4),(-1,0,.3),(-1,1,.2),(0,1,.1)]]
    assert span_series(stations[:2])==("y",[-1,0],[.3,.4])
    assert span_series(stations)==("path",[0.,1.,2.,3.],[.4,.3,.2,.1])


def test_strip_resume_after_an_earlier_avl_case_recovers(tmp_path,monkeypatch):
    from aerocalc import aero

    original = aero.wing_point

    def omit_first(exe,folder,config,case,run):
        if case["alpha"]==0:
            raise ValueError("First case temporarily unavailable")
        return original(exe,folder,config,case,run)

    def section(exe,folder,params,reynolds,mach,cl,run):
        return {"status":"ok","method":"direct","CD":.005+.01*cl**2}

    p = defaults("wing")|{"start":0.,"end":4.,"step":4.,"ny":4,"nx":6,"viscous":True}
    monkeypatch.setattr(viscous,"section_drag",section)
    monkeypatch.setattr(aero,"wing_point",omit_first)
    partial = calculate("wing",p,Run(tmp_path))
    assert [r["status"] for r in partial["tables"]["wing"]]==["invalid","ok"]
    monkeypatch.setattr(aero,"wing_point",original)
    restored = calculate("wing",p,Run(tmp_path))
    assert len(restored["tables"]["strips"])==16
    for strip in restored["tables"]["strips"]:
        assert strip["cd_section"]==pytest.approx(.005+.01*strip["cl"]**2)
    assert restored["resumed"]>=5
