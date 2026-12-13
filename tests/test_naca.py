"""Public geometry references, solver integration and reliability checks."""
import csv
from itertools import groupby
from pathlib import Path

import numpy as np
import pytest

from aerocalc import aero
from aerocalc.config import defaults, validate
from aerocalc.core import Run, calculate, file_hash, read, write
from aerocalc.report import export
from aerocalc.viscous import strip_section
from aerocalc.workspace import Library, Project, import_parameters
from xfoil_mac import avl
from xfoil_mac.geometry import inspect_points
from xfoil_mac.naca import parse_naca, profile, surfaces
from xfoil_mac.wing_geometry import section_profile


@pytest.mark.parametrize("name,canonical", [
    ("naca 0012", "0012"), ("23012","23012"), ("23112","23112"),
    ("NACA 63-412","63-412"), ("63012","63-012"), ("653218","65(3)-218"),
    ("653-218","65(3)-218"), ("65,3-218","65(3)-218"), ("65₃–218","65(3)-218"),
    ("65_3-218, a = .50","65(3)-218 a=0.5"), ("64A-410","64A410"),
    ("64₁A212","64(1)A212"), ("NACA 63a210 a=0.8","63A210"),
    ("66-615 a=0","66-615 a=0"), ("67-015","67-015"),
])
def test_notation_across_models(name,canonical):
    assert parse_naca(canonical).code == canonical
    for module in ("airfoil","wing"):
        assert validate(module,{"naca":name})["naca"] == canonical


@pytest.mark.parametrize("code",[
    "123456","23000","21112","23212","26012","2301x","91019","63-000","6-412",
    "61-412","63-422","66A410","64A416","63A210 a=1","63-212 a=1.2","63-412 a=-.2",
    "63-412 a=nan","63-412 a=","63(12)-218","63-412\nQUIT","2412\n","",23012,None,
])
def test_invalid_codes_never_become_solver_commands(code):
    with pytest.raises(ValueError):
        validate("airfoil",{"naca":code})


def test_pdas_reference_stations():
    with Path(__file__).with_name("pdas_sections.csv").open(encoding="ascii") as f:
        records = list(csv.reader(f))[1:]
    assert len(records)==483 and len({r[0] for r in records})==18
    for code,group in groupby(records,key=lambda r:r[0]):
        table = np.array([r[1:] for r in group],float)
        x = table[:,0]
        coordinates = np.column_stack(surfaces(parse_naca(code), x))
        errors = np.max(abs(coordinates-table[:,1:]),axis=1)
        # Distributed .out predates PDAS's k1 correction (23012). At 86%
        # and 88% our 6A curve removes the original discontinuity.
        limits = np.full_like(x,1.25e-5 if code=="23012" else 1.e-6)
        if code=="63A210":
            limits[(x>.85) & (x<.90)] = 4.2e-5
        assert np.all(errors<=limits), (code,x[errors.argmax()],errors.max())


@pytest.mark.parametrize("code",["21012","23012","23112","24112","25112","63-412","64-212",
                                "65(3)-218","66-015","67-015","63A415","64A410","65A210"])
def test_preview_contour_and_thickness(code):
    points = profile(code)
    np.testing.assert_allclose(points,section_profile({"naca":code},201))
    assert np.isfinite(points).all() and points.shape==(401,2)
    assert np.all(np.linalg.norm(np.diff(points,axis=0),axis=1)>1e-9)
    np.testing.assert_allclose(points[200],0,atol=1e-14)
    np.testing.assert_allclose((points[0]+points[-1])/2,[1.,0.],atol=1e-13)
    gap = np.linalg.norm(points[200::-1]-points[200:],axis=1)
    assert max(gap)==pytest.approx(parse_naca(code).thickness,abs=.00025)
    if "A" in code:
        assert 0.0001 < gap[-1] < .004


@pytest.mark.parametrize("family", ["63","64","65","66","67","63A","64A","65A"])
def test_section_envelope_sent_to_xfoil(family):
    # 4,420 input contours, covering all integer thicknesses and design
    # lift digits. These are geometry checks, not aerodynamic predictions.
    modified=family.endswith("A")
    prefix=family if modified else family+"-"
    for t in range(2,16 if modified else 22):
        for cl in range(10):
            for loading in (("",) if modified else (""," a=0"," a=0.5"," a=0.8")):
                code=f"{prefix}{cl}{t:02}{loading}"
                contour=profile(code,for_xfoil=True)
                x=contour[:,0]
                nose=x.argmin()
                assert np.isfinite(contour).all(), code
                assert (np.diff(x[:nose+1])<0).all() and (np.diff(x[nose:])>0).all(), code
                assert np.linalg.norm(np.diff(contour,axis=0),axis=1).min()>1e-9, code
                difference=contour[:201]-contour[:199:-1]
                assert (difference[:,1]>=0).all(), code
                assert abs(np.linalg.norm(difference,axis=1).max()-t/100)<.0003, code
                if modified:
                    assert np.linalg.norm(difference[0])>1e-5, code


def test_loading_and_design_lift_are_independent_of_range_label():
    np.testing.assert_array_equal(profile("653218"), profile("65-218"))
    assert not np.allclose(profile("653218"),profile("65-218 a=.5"))
    x = np.array([0,.1,.5,.8,.9,1.])
    with np.errstate(all="raise"):
        for a in ("0",".5",".8","1"):
            assert np.isfinite(surfaces(parse_naca("65-218 a="+a),x)).all()
    up,lo=surfaces(parse_naca("63-412"),x)
    assert (up[2,1]+lo[2,1])/2==pytest.approx(.4*np.log(2)/(4*np.pi))
    assert parse_naca("23112").design_cl==pytest.approx(.3)
    assert parse_naca("64(1)A212").loading==.8


def test_6a_modified_line_has_no_jump_and_matches_naca_903():
    s=parse_naca("64A410")
    for station in (.85,.86,.9,.95):
        x=np.array([station-1e-8,station,station+1e-8])
        for side in surfaces(s,x):
            assert np.max(abs(np.diff(side,axis=0))) < 3e-8
    up,lo=surfaces(s,np.array([.80,.85,.90,.95]))
    yc=(up[:,1]+lo[:,1])/(2*s.design_cl)
    slope=-(up[:,0]-lo[:,0])/(up[:,1]-lo[:,1])/s.design_cl
    np.testing.assert_allclose(yc,[.04673,.03607,.02452,.01226],atol=5e-6)
    np.testing.assert_allclose(slope,[-.18034,-.23430,-.24521,-.24521],atol=5e-6)


@pytest.mark.parametrize("code,expected", [
    ("23012",(.1247,.00592,-.0067)), ("23112",(.0881,.00614,.0076)),
    ("63-412",(.3615,.00571,-.0835)), ("63-415",(.3612,.00640,-.0816)),
    ("653218",(.1802,.00687,-.0410)), ("64A410",(.3638,.00499,-.0848)),
    ("65(3)-218 a=.5",(.1589,.00688,-.0300)),
])
def test_real_extended_xfoil_and_two_grids(tmp_path,code,expected):
    params=dict(naca=code,start=0.,end=0.,panel_check=True)
    tables=calculate("airfoil",params,Run(tmp_path))["tables"]
    point=tables["polar"][0]
    assert [point[k] for k in ("CL","CD","CM")] == pytest.approx(expected,abs=.00011)
    assert point["CD"]==pytest.approx(expected[1],abs=.000011)
    assert len(tables["pressure"])==240 and len(tables["boundary_layer"])>=240
    grid=tables["sensitivity"][0]
    assert grid["status"]==grid["check_status"]=="ok"
    assert grid["check_panels"]==360 and abs(grid["delta_CL"])<.001
    assert grid["delta_CD_pct"]==pytest.approx(100*(grid["check_CD"]/point["CD"]-1))
    folder=next((tmp_path/"point-0000").glob("*/commands.txt")).parent
    assert "LOAD airfoil_input.dat" in (folder/"commands.txt").read_text()
    actual=np.loadtxt(folder/"airfoil_input.dat",skiprows=1)
    np.testing.assert_allclose(actual,profile(code,for_xfoil=True),atol=1e-11)
    np.testing.assert_allclose(actual,[[r["x"],r["y"]] for r in tables["contour"]],atol=1e-11)
    assert calculate("airfoil",params,Run(tmp_path))["resumed"]==2


def test_target_lift_and_failed_second_mesh_preserve_base(tmp_path,monkeypatch):
    params=dict(naca="63-412",study="cl",cl=.5,panel_check=True)
    result=calculate("airfoil",params,Run(tmp_path))
    row=result["tables"]["sensitivity"][0]
    assert result["columns"]["sensitivity"][:6]==[
        "point","CL","panels","check_panels","delta_CD_pct","delta_alpha"]
    assert row["CL"]==row["check_CL"]==.5
    assert row["delta_alpha"]==pytest.approx(row["check_alpha"]-row["alpha"])
    def unavailable(*_):
        raise ValueError("NO_CONVERGED_POLAR")
    monkeypatch.setattr(aero,"section_point",unavailable)
    next((tmp_path/"mesh-0000").glob("*/polar.txt")).write_text("corrupted")
    repeat=calculate("airfoil",params,Run(tmp_path))
    assert repeat["tables"]["polar"]==result["tables"]["polar"]
    assert repeat["tables"]["sensitivity"][0]["check_status"]=="invalid"
    assert repeat["resumed"]==1 and repeat["warnings"]


@pytest.mark.parametrize("mode,field,limit", [("re","Re",2e6), ("mach","Mach",.3)])
def test_two_grids_keep_sweep_conditions(tmp_path,mode,field,limit):
    params=dict(naca="64A410",study=mode,start=0.,panels=400,panel_check=True,count=2)
    result=calculate("airfoil",params,Run(tmp_path))
    assert result["columns"]["sensitivity"][:2]==["point",field]
    rows=result["tables"]["sensitivity"]
    assert [r[field] for r in rows]==[defaults("airfoil")[mode],limit]
    assert all(r["alpha"]==r["check_alpha"]==0. and r["check_panels"]==267 for r in rows)
    # Check the last point against a separate one-point run at the swept value.
    single=dict(naca=params["naca"],panels=267,start=0.,end=0.,**{mode:limit})
    last=calculate("airfoil",single,Run(tmp_path/"single"))["tables"]["polar"][0]
    for name in ("CL","CD","CM"):
        assert rows[-1]["check_"+name]==last[name]


def test_incomplete_sweep_preserves_conditions_and_case_numbers(tmp_path,monkeypatch):
    from aerocalc.tutorial import lesson
    original=aero.section_point
    def fail_first(exe,folder,params,angle,*args):
        if angle == -2:
            raise ValueError("NO_CONVERGED_POLAR")
        return original(exe,folder,params,angle,*args)
    monkeypatch.setattr(aero,"section_point",fail_first)
    result=calculate("airfoil",dict(start=-2.,end=0.,naca="63-412",panel_check=True),Run(tmp_path))
    failed,solved=result["tables"]["sensitivity"]
    assert failed["alpha"]==-2 and failed["status"]=="invalid" and failed["check_status"]=="unchecked"
    assert failed["delta_CD_pct"] is None
    assert solved["delta_CD"]==round(solved["check_CD"]-solved["CD"],10)
    assert result["columns"]["sensitivity"][:6]==[
        "point","alpha","panels","check_panels","delta_CD_pct","delta_CL"]
    assert "NACA 63-412  #2" in lesson("airfoil",2,result)


@pytest.mark.parametrize("code,inputs,expected,second_cd", [
    ("23012",dict(re=3362000,mach=.077,study="cl",cl=.4), (2.406,.4,.00564),.00565),
    ("63-415",dict(re=1600000,mach=.118,start=8.,end=8.), (8.,1.2393,.01377),.01380),
])
def test_documented_tunnel_comparison_predictions(tmp_path,code,inputs,expected,second_cd):
    # Regress only the solver predictions. Experimental discrepancies are
    # reported explicitly in the guide and are not acceptance tolerances.
    params=dict(naca=code,panel_check=True,**inputs)
    checked=calculate("airfoil",params,Run(tmp_path))["tables"]["sensitivity"][0]
    assert checked["status"]==checked["check_status"]=="ok"
    assert checked["alpha"]==pytest.approx(expected[0],abs=.0011)
    assert checked["CL"]==pytest.approx(expected[1],abs=.00011)
    assert checked["CD"]==pytest.approx(expected[2],abs=.000011)
    assert checked["check_CD"]==pytest.approx(second_cd,abs=.000011)


def test_avl_mixed_wing_file_sections_and_strip_grid(tmp_path):
    model=aero.wing_config(defaults("wing")|{"study":"cl","ny":4})
    surf=model["surfaces"][0]
    surf["sections"][0]["naca"]="NACA 23012"
    surf["sections"][1]["naca"]="63412"
    source=tmp_path/"机翼 6.json"
    write(source,model)
    imported=aero.import_wing(source)
    body=avl.geometry_text(imported,tmp_path)
    assert body.count("AFILE")==2 and "\nNACA\n" not in body
    for i,code in enumerate(["23012","63-412"]):
        loaded=np.loadtxt(tmp_path/f"section_00_{i:02d}.dat",skiprows=1)
        np.testing.assert_allclose(loaded,profile(code,150),atol=1e-9)
    section=strip_section(imported["surfaces"][0],False,{"Yle":2.,"Zle":0.})
    points=np.array(section["coordinates"])
    assert points.shape==(401,2)
    assert (points[1,0]+points[-2,0])/2==pytest.approx(.98)
    case=calculate("wing",{"wing_data":imported},Run(tmp_path))["tables"]["wing"][0]
    assert case["CLtot"]==pytest.approx(.5,abs=.0001)


@pytest.mark.parametrize("code",[
    "0012","2412","23012","23112","63-412","63-415","653218","64A410","65(3)-218 a=0.5",
])
def test_dat_export_import_reproduces_incidence_and_pressures(tmp_path,code):
    params=dict(naca=code,start=0.,end=0.)
    before=calculate("airfoil",params,Run(tmp_path))
    path=tmp_path/"截面 0° DAT.dat"
    export(path,before,"zh",table="pressure")
    key,partial=import_parameters(path)
    assert key=="airfoil"
    if len(code)!=4:
        original=next((tmp_path/"point-0000").glob("*/airfoil_input.dat"))
        assert path.read_bytes()==original.read_bytes()
        np.testing.assert_allclose(partial["coordinates"],profile(code,for_xfoil=True),rtol=0,atol=6e-12)
    after=calculate(key,params|partial,Run(tmp_path/"reload"))
    left,right=before["tables"],after["tables"]
    for name in ("alpha","CL","CD","CM","status"):
        assert left["polar"][0][name]==right["polar"][0][name]
    a,b=([row["Cp"] for row in t["pressure"]] for t in (left,right))
    assert len(a)==len(b)==240
    np.testing.assert_allclose(a,b,rtol=0,atol=1e-5)
    duplicate=tmp_path/"copy.dat"
    export(duplicate,after,"en")
    assert duplicate.read_bytes()==path.read_bytes()


def test_nominal_datum_survives_dat_ordering_and_wing_resampling():
    # Using the most forward point for an already normalized nose shifts
    # incidence by about 0.24 degrees on a 401-point 23012.
    original=profile("23012",150)
    info,corrected=inspect_points(original[::-1].tolist())
    assert info["valid"] and info["reversed"] and info["transform"]["rotation_deg"]==0.
    np.testing.assert_array_equal(corrected,original)
    section={"coordinates":corrected, "z":0.}
    drawn=section_profile(section,81)
    np.testing.assert_allclose(drawn[[0,80,-1]],original[[0,original[:,0].argmin(),-1]])
    segment={"sections":[dict(section,y=0.),dict(section,y=2.)]}
    middle=strip_section(segment,False,{"Yle":1.,"Zle":0.})
    np.testing.assert_array_equal(middle["coordinates"],original)


def test_rotated_scaled_dat_still_normalizes_without_unit_chord_landmarks():
    original=profile("2412",81)
    angle=np.deg2rad(12.)
    c,s=np.cos(angle),np.sin(angle)
    moved=3*original@np.array([[c,s],[-s,c]])+np.array([4.,7.])
    info,corrected=inspect_points(moved.tolist())
    assert info["valid"]
    assert info["transform"]["rotation_deg"]==pytest.approx(12.)
    assert info["transform"]["chord"]==pytest.approx(3.)
    np.testing.assert_allclose(corrected,original,atol=1e-14)


def test_6_series_wing_section_drag_is_real(tmp_path):
    result=calculate("wing",dict(naca="63-412",study="cl",ny=4,viscous=True),Run(tmp_path))
    row=result["tables"]["wing"][0]
    assert row["Alpha"]==pytest.approx(3.11804,abs=.001)
    assert row["Cmtot"]==pytest.approx(-.08729,abs=.0001)
    assert row["CDind"]==pytest.approx(.0102753,abs=.00001)
    assert any("Refine both grid directions" in note for note in result["notices"])
    assert row["section_coverage"]==1 and .005<row["CD_profile"]<.007
    assert row["CD_total"]==pytest.approx(row["CDind"]+row["CD_profile"])


def test_avl_resolves_uniform_loading_mean_line_near_the_trailing_edge(tmp_path):
    # For a=1 the thin, infinite-span limit at zero incidence is a uniform
    # chord load. Its resultant acts at mid-chord and Cm(c/4) = -0.4/4.
    # A thin, high-aspect-ratio wing approaches this reference from below
    # in moment magnitude. Smearing the endpoint slope caused an overshoot.
    moments=[]
    for nx in (8,12,24):
        p=dict(naca="63-402",span=40.,twist=0.,mach=0.,start=0.,end=0.,
               profile_drag=0.,nx=nx,ny=20)
        result=calculate("wing",p,Run(tmp_path/str(nx)))
        row=result["tables"]["wing"][0]
        assert 0.<row["CLtot"]<.4
        moments.append(row["Cmtot"])
    assert -.1 < moments[-1] < -.094
    assert moments[2] < moments[1] < moments[0] < 0.


@pytest.mark.parametrize("code",["0012","2412","23012","23112","63-412","64A410"])
def test_avl_coordinate_input_reproduces_section_loads(tmp_path,code):
    params=defaults("wing")|dict(naca=code,study="cl",ny=4)
    model=aero.wing_config(params)
    for section in model["surfaces"][0]["sections"]:
        del section["naca"]
        section["coordinates"]=profile(code,150).tolist()
    reference=calculate("wing",params,Run(tmp_path/"code"))["tables"]["wing"][0]
    actual=calculate("wing",{"wing_data":model},Run(tmp_path/"coordinates"))["tables"]["wing"][0]
    # Four-digit designations use AVL's native analytical slopes. AFILE
    # has to recover them from the two surfaces of the supplied contour.
    for key,tol in (("Alpha",.001),("Cmtot",.0001),("CDind",.00001),("CLtot",.0001)):
        assert actual[key]==pytest.approx(reference[key],abs=tol)


def test_project_compatibility_with_first_release_inputs(tmp_path):
    project=Project.new(Library(tmp_path),"old")
    task=project.enqueue("airfoil")
    original=dict(task["inputs"])
    original.pop("panel_check")
    task["inputs"]=original
    path=project.folder(task)/"result.json"
    write(path,{"module":"airfoil","inputs":original})
    task.update(state="complete",hash=file_hash(path),summary=[["CL",.1,""]])
    project.values["airfoil"]=original
    project.save()
    reopened=Project.load(project.lib,project.path)
    assert reopened.result(reopened.latest("airfoil"))["inputs"]["panel_check"] is False
    assert file_hash(path)==task["hash"] and read(path)["inputs"]==original
