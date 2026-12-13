from pathlib import Path
import re
from ruamel.yaml import YAML


def test_release_versions_match_the_desktop_build():
    from aerocalc import __build__, __version__
    root=Path(__file__).resolve().parents[1]
    tag="v"+__version__
    notes=(root/"docs/RELEASE.md").read_text(encoding="utf-8")
    notices=(root/"Third-Party-Notices.txt").read_text(encoding="utf-8")
    assert notes.splitlines()[0]=="## AeroCalculator "+tag
    assert notices.splitlines()[0]=="AeroCalculator "+__version__
    assert "/releases/tag/"+tag in notices
    assert f"/blob/{tag}/docs/USER_GUIDE.md" in notes
    assert f"/blob/{tag}/docs/ENGLISH.md" in notes
    numeric=f"{__version__.split('-')[0]}.{__build__}"
    nsis=(root/"packaging/windows.nsi").read_text(encoding="utf-8")
    assert f'VIProductVersion "{numeric}"' in nsis
    resource=(root/"packaging/windows-version.txt").read_text(encoding="utf-8")
    for key in ("filevers","prodvers"):
        assert f"{key}=({numeric.replace('.',',')})" in resource
    for key in ("FileVersion","ProductVersion"):
        assert f"StringStruct('{key}', '{__version__}')" in resource


def test_documentation_links_and_screenshots_are_present():
    root=Path(__file__).resolve().parents[1]
    for page in [root/"README.md", *(root/"docs").glob("*.md")]:
        for target in re.findall(r"\]\(([^)]+)\)",page.read_text(encoding="utf-8")):
            if target.startswith(("http://","https://","#","mailto:")):
                continue
            link=(page.parent/target.split("#")[0]).resolve()
            assert link.is_relative_to(root) and link.exists(), (page.name,target)


def test_all_actions_and_workflows_parse_and_are_pinned():
    for file in Path(".github").rglob("*.yml"):
        document=YAML(typ="safe").load(file.read_text(encoding="utf-8"))
        jobs=list(document["jobs"].values()) if "jobs" in document else [document["runs"]]
        for job in jobs:
            for step in job["steps"]:
                if "uses" in step and not step["uses"].startswith("./"):
                    assert re.search(r"@[0-9a-f]{40}$",step["uses"]), file


def test_source_code_is_offered_and_runtime_excludes_external_datasets():
    from aerocalc.resources import ASSETS
    notices=Path("Third-Party-Notices.txt").read_text(encoding="utf-8")
    assert "AeroCalculator-Source.tar.gz" in notices
    assert "GPL-3.0-only" in notices and "LGPLv3" in notices
    for asset in ASSETS.values():
        assert asset.sha in notices
    for file in ["native/GPL-2.0.txt","native/Library-GPL-2.0.txt","licenses/LGPL-3.0-only.txt",
                 "licenses/GCC-exception-3.1.txt","licenses/Apache-2.0.txt","licenses/XFOIL-Designer-NOTICE.txt","LICENSE"]:
        assert Path(file).stat().st_size > 500
    for root in ("src","resources","examples"):
        assert not list(Path(root).rglob("A2NOx_skeletal.*"))
        assert not list(Path(root).rglob("coord_seligFmt"))
