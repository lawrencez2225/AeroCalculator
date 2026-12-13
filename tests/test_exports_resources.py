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
