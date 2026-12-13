import csv
from pathlib import Path

import pytest

from aerocalc.config import defaults
from aerocalc.core import Run, calculate, read, write
from aerocalc.report import compare, export, to_csv, interactive_spec
from aerocalc import resources


@pytest.mark.parametrize("lang", ["zh","en"])
def test_publication_formats_and_local_plotly(lang,tmp_path):
    result = calculate("cycle", defaults("cycle") | {"map":True}, Run(tmp_path))
    for ext, signature in (("png",b"\x89PNG"),("svg",b"<?xml"),("pdf",b"%PDF"),("csv",b"\xef\xbb\xbf")):
        dst = tmp_path / f"工程 数据.{ext}"
        export(dst, result, lang, chart=result["charts"][-1])
        assert dst.read_bytes().startswith(signature)
    export(tmp_path/"f.json", result, lang)
    assert read(tmp_path/"f.json") == result
    result["notices"].append("<script>UNTRUSTED</script>")
    result["charts"][0]["series"][0][0]="</script><script>UNTRUSTED</script>"
    export(tmp_path/"report.html",result,lang)
    html = (tmp_path/"report.html").read_text(encoding="utf-8")
    assert "Plotly.newPlot(" in html and "connect-src 'none'" in html
    assert "<script>UNTRUSTED" not in html and "<script src=" not in html
    data, _ = interactive_spec(result["charts"][-1],lang)
    assert data[0]["type"] == "heatmap"


def test_compare_and_machine_csv(tmp_path):
    a = calculate("flow", defaults("flow"), Run(tmp_path/"a"))
    b = calculate("flow", defaults("flow") | {"mach":.3}, Run(tmp_path/"b"))
    rows, charts = compare([a,b], ["A","B"],"en")
    assert rows[0]["Δ B−A"] < 0 and rows[-1]["quantity"] == "Mach"
    assert len(charts[0]["series"]) == 2
    to_csv(tmp_path/"x.csv", [{"a":"=1+2","b":-10},{"c":"abcd"}])
    with (tmp_path/"x.csv").open(encoding="utf-8-sig") as f:
        rows=list(csv.DictReader(f))
        assert rows == [{"a":"'=1+2","b":"-10","c":""},{"a":"","b":"","c":"abcd"}]


def test_surface_breaks_in_combined_charts_reports_and_comparisons():
    from aerocalc.report import plotted_series,selected_chart
    chart = dict(profiles=True,name="Shear",x="x/c",y="Cf",splits=[2],
                 series=[["A",[1.,.02,.03,1.],[.02,.5,.2,.01]]])
    traces,_ = interactive_spec(chart,"en")
    assert traces[0]["y"] == [.02,.5,None,.2,.01]
    separate = plotted_series(selected_chart(chart,0))
    assert len(separate) == 2 and separate[1][2] == [.2,.01]
    result = dict(module="airfoil",inputs=defaults("airfoil"),metrics=[],charts=[chart])
    _,charts = compare([result,result],["a","b"],"zh")
    assert len(charts[0]["series"]) == 2
    assert all(y[2] is None for _,x,y in charts[0]["series"])
    assert chart["series"][0][2] == [.02,.5,.2,.01]


def test_embedded_inputs_distinguish_same_filename_and_hide_unused_defaults():
    from aerocalc.aero import import_wing
    from aerocalc.report import input_rows
    from copy import deepcopy
    data = import_wing(Path("examples/wing.json"))
    a = dict(module="wing",metrics=[],charts=[],inputs=defaults("wing") | {
        "filename":"wing.json","wing_data":data})
    b = deepcopy(a)
    b["inputs"]["naca"] = "2412"  # unused in embedded configuration
    b["inputs"]["wing_data"]["mach"] = .4
    assert ("Reference · area","8","m²") in list(input_rows(b,"en"))
    assert ("Mach","0.4","") in list(input_rows(b,"zh"))
    rows,_ = compare([a,b],["A","B"],"en")
    assert len(rows)==1 and rows[0]["quantity"]=="Wing model" and rows[0]["A"]!=rows[0]["B"]


def test_reopened_tables_keep_column_order_and_csv_keys(tmp_path):
    from aerocalc.columns import display_value,heading
    r = calculate("flow",defaults("flow"),Run(tmp_path))
    reopened = read(tmp_path/"result.json")
    for lang in ("zh","en"):
        path = tmp_path/f"{lang}.csv"
        export(path,reopened,lang,table="flow")
        with path.open(encoding="utf-8-sig") as f:
            assert next(csv.reader(f)) == list(r["tables"]["flow"][0])
    assert heading("pressure_kPa","zh")=="压力 / kPa"
    assert heading("pressure_pa","en")=="Pressure (Pa)"
    assert display_value("role","total","en")=="Total"
    assert display_value("kind","total","en")=="Stagnation (total)"


def test_optional_resource_ownership(tmp_path,monkeypatch):
    monkeypatch.setenv("AEROCALCULATOR_HOME", str(tmp_path))
    from xfoil_mac import airfoils
    def stage(parent):
        root = airfoils.database_dir(parent)
        root.mkdir()
        (root/"demo.dat").write_text("data")
    monkeypatch.setattr(airfoils,"install_database",stage)
    root=resources.install("uiuc")
    assert len(resources.verify("uiuc")) == 1
    with pytest.raises(FileExistsError):
        resources.install("uiuc")
    (root/"user.dat").write_text("keep")
    with pytest.raises(ValueError):
        resources.remove("uiuc")
    assert (root/"user.dat").exists()
    (root/"user.dat").unlink()
    resources.remove("uiuc")
    assert not root.exists()
