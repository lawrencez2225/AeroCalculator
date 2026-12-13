# Adapted for AeroCalculator on 2026-12-13. Original code under Apache-2.0.
"""AVL geometry, checks and output readers for batch mode."""

from __future__ import annotations
import json
import math
import re
from pathlib import Path

from .data import atomic_text, positive_finite, sha256_file
from .geometry import inspect_points, load_coordinates, valid_naca4
from .naca import parse_naca, profile


def _number(value, name, positive=False):
    if (
        isinstance(value, bool)
        or not isinstance(value, (float, int))
        or not math.isfinite(value)
    ):
        raise ValueError(f"{name} must be finite")
    if positive:
        positive_finite(value, name)
    return value


def load_wing(path: Path) -> dict:
    config = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict):
        raise ValueError("Invalid wing model")
    config.setdefault("name", path.stem)
    return check_wing(config, path.parent)


def check_wing(config: dict, model_folder: Path | None = None) -> dict:
    """Resolve DAT references only during explicit import, never on project load."""
    if not isinstance(config, dict):
        raise ValueError("Invalid wing model")
    allowed = {
        "name",
        "mach",
        "profile_drag",
        "reference",
        "surfaces",
        "cases",
    }
    if set(config) - allowed:
        raise ValueError(
            f"Unknown wing settings: {sorted(set(config)-allowed)}"
        )
    config.setdefault("name", "Wing")
    config.setdefault("mach", 0.0)
    config.setdefault("profile_drag", 0.0)
    if (
        not isinstance(config["name"], str)
        or "\n" in config["name"]
        or "\r" in config["name"]
    ):
        raise ValueError("Wing name must be a single line")
    if (
        not 0 <= _number(config["mach"], "Mach") < 1
        or _number(config["profile_drag"], "Profile drag") < 0
    ):
        raise ValueError("Require subsonic Mach and nonnegative profile drag")
    reference = config.get("reference", {})
    for key in ("area", "chord", "span"):
        _number(reference.get(key), f"Reference {key}", True)
    point = reference.get("point", [0.0, 0.0, 0.0])
    if not isinstance(point, list) or len(point) != 3:
        raise ValueError("Reference point needs x,y,z")
    for value in point:
        _number(value, "Reference point")
    reference["point"] = point
    surfaces = config.get("surfaces", [])
    if not isinstance(surfaces, list) or not surfaces:
        raise ValueError("At least one surface is required")
    vortices = strips = surface_count = 0
    for surface in surfaces:
        if set(surface) - {
            "name",
            "mirror",
            "chord_panels",
            "span_panels",
            "sections",
        }:
            raise ValueError("Unknown surface setting")
        if not isinstance(surface.get("name"), str) or any(
            c in surface["name"] for c in "\n\r"
        ):
            raise ValueError("Surface name must be a single line")
        surface.setdefault("mirror", True)
        if not isinstance(surface["mirror"], bool):
            raise ValueError("mirror must be true or false")
        for key, default in [("chord_panels", 12), ("span_panels", 24)]:
            surface.setdefault(key, default)
            if (
                not isinstance(surface[key], int)
                or not 2 <= surface[key] <= 200
            ):
                raise ValueError(f"{key} must be an integer from 2 to 200")
        vortices += (
            surface["chord_panels"]
            * surface["span_panels"]
            * (2 if surface["mirror"] else 1)
        )
        count = 2 if surface["mirror"] else 1
        surface_count += count
        strips += count * surface["span_panels"]
        # NVMAX, NSMAX and NFMAX are compile-time bounds in AVL.INC.
        if strips > 500 or surface_count > 100:
            raise ValueError("AVL supports at most 500 strips and 100 surfaces including mirrors")
        sections = surface.get("sections", [])
        if not isinstance(sections, list) or not 2 <= len(sections) <= 500:
            raise ValueError("Each surface needs between 2 and 500 sections")
        if len(sections) > surface["span_panels"] + 1:
            raise ValueError("AVL needs at least one spanwise panel per section interval")
        locations = []
        for section in sections:
            profile_key = "airfoil" if model_folder is not None else "coordinates"
            if set(section) - {
                "x",
                "y",
                "z",
                "chord",
                "twist",
                "naca",
                profile_key,
            }:
                raise ValueError("Unknown section setting")
            for key in ("x", "y", "z", "chord"):
                _number(section.get(key), f"Section {key}", key == "chord")
            section.setdefault("twist", 0.0)
            _number(section["twist"], "Twist")
            locations.append((section["y"], section["z"]))
            if surface["mirror"] and section["y"] < 0:
                raise ValueError(
                    "Mirrored surfaces use the nonnegative y half only"
                )
            if ("naca" in section) == (profile_key in section):
                raise ValueError(
                    "Each section needs exactly one naca or airfoil"
                )
            if "naca" in section:
                section["naca"] = parse_naca(str(section["naca"]), thin=True).code
                continue
            if model_folder is not None:
                relative = Path(section["airfoil"])
                if relative.drive or relative.root or ".." in relative.parts:
                    raise ValueError("Section must be a local .dat file in the model folder")
                source = (model_folder / relative).resolve()
                if not source.is_relative_to(model_folder.resolve()) or source.suffix.lower() != ".dat":
                    raise ValueError("Section must be a local .dat file in the model folder")
                if source.stat().st_size > 2_000_000:
                    raise ValueError("DAT file too large")
                points = load_coordinates(source)
                section["airfoil"] = str(source)
                section["airfoil_sha256"] = sha256_file(source)
            else:
                points = section["coordinates"]
            # IBX in ainput.f is smaller than the XFOIL input buffer.
            if not isinstance(points,list) or not 5 <= len(points) <= 300:
                raise ValueError("AVL requires 5–300 points per section")
            if not all(isinstance(pair,(tuple,list)) and len(pair)==2 and
                       all(type(x) in (float,int) and math.isfinite(x) for x in pair) for pair in points):
                raise ValueError("Invalid AVL coordinates")
            report, points = inspect_points([tuple(pair) for pair in points])
            if not report["valid"]:
                raise ValueError(f"Invalid AVL section geometry: {report['issues']}")
            section["coordinates"] = [list(pair) for pair in points]
        if any(a == b for a, b in zip(locations, locations[1:])):
            raise ValueError(
                "Adjacent sections cannot have the same y,z location"
            )
    if vortices > 6000:
        raise ValueError(
            "This interface limits the model to 6000 vortices; "
            "reduce panel counts"
        )
    cases = config.get("cases", [])
    if not isinstance(cases, list) or not 1 <= len(cases) <= 100:
        raise ValueError("Supply between 1 and 100 wing cases")
    for case in cases:
        if set(case) - {"alpha", "cl", "beta"} or ("alpha" in case) == (
            "cl" in case
        ):
            raise ValueError(
                "Each wing case needs exactly one alpha or cl, "
                "and optionally beta"
            )
        case.setdefault("beta", 0.0)
        for k, v in case.items():
            _number(v, k)
    return config


def geometry_text(config: dict, destination: Path) -> str:
    ref = config["reference"]
    lines = [
        config["name"],
        str(config["mach"]),
        "0 0 0",
        f"{ref['area']} {ref['chord']} {ref['span']}",
        " ".join(map(str, ref["point"])),
        str(config["profile_drag"]),
    ]
    for i, surface in enumerate(config["surfaces"]):
        lines += [
            "SURFACE",
            surface["name"],
            f"{surface['chord_panels']} 1 {surface['span_panels']} 1",
        ]
        if surface["mirror"]:
            lines += ["YDUPLICATE", "0"]
        for j, section in enumerate(surface["sections"]):
            lines += [
                "SECTION",
                " ".join(
                    str(section[k]) for k in ("x", "y", "z", "chord", "twist")
                ),
            ]
            if "naca" in section and valid_naca4(section["naca"], thin=True):
                lines += ["NACA", str(section["naca"])]
            else:
                # AVL only decodes four digits. IBX=300 permits 299 contour nodes.
                points = (profile(section["naca"], 150) if "naca" in section
                          else section["coordinates"])
                name = f"section_{i:02d}_{j:02d}.dat"
                atomic_text(
                    destination / name,
                    "AeroCalculator section\n"
                    + "".join(
                        f"{x:.10g} {y:.10g}\n"
                        for x, y in points
                    ),
                )
                lines += ["AFILE", name]
    return "\n".join(lines) + "\n"


def parse_values(text: str) -> dict:
    number = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eEdD][+-]?\d+)?"
    values = {}
    for name, value in re.findall(
        r"([A-Za-z][A-Za-z0-9_']*)\s*=\s*(" + number + r")", text
    ):
        # The final spiral-stability expression ends in "Cnb =";
        # do not overwrite Cnb.
        parsed = float(value.replace("D", "E").replace("d", "e"))
        if math.isfinite(parsed):
            values.setdefault(name, parsed)
    return values


def parse_strips(text: str, config: dict | None = None) -> list[dict]:
    """Read finite strip loads; reject damaged or incomplete surface tables.

    Chord and area use model length units and their square, respectively.
    Supplying the model also checks that no complete surface was lost from
    the output. Without it, a standalone table can only be checked against
    the dimensions that AVL printed in that table.
    """
    rows = []
    blocks = []
    block = None
    headers = None
    required_columns = {
        "j",
        "Xle",
        "Yle",
        "Zle",
        "Chord",
        "Area",
        "c_cl",
        "cl",
    }
    for line_number, line in enumerate(text.splitlines(), 1):
        if "Surface #" in line:
            label = line.split("Surface #", 1)[1].strip()
            match = re.match(r"(\d+)\s+", label)
            if not match:
                raise ValueError(
                    f"Invalid AVL surface header at line {line_number}"
                )
            block = {
                "surface": label,
                "index": int(match.group(1)),
                "rows": [],
            }
            blocks.append(block)
            headers = None
            continue
        if block is None:
            continue
        if "# Chordwise" in line:
            match = re.search(
                r"# Chordwise\s*=\s*(\d+)\s+# Spanwise\s*=\s*(\d+)"
                r"\s+First strip\s*=\s*(\d+)",
                line,
            )
            if not match or "span_panels" in block:
                raise ValueError(
                    f"Invalid AVL panel counts at line {line_number}"
                )
            block.update(
                zip(
                    ("chord_panels", "span_panels", "first_strip"),
                    map(int, match.groups()),
                )
            )
            continue
        if "Surface area Ssurf" in line:
            area = parse_values(line).get("Ssurf")
            if area is None or area <= 0 or "area" in block:
                raise ValueError(
                    f"Invalid AVL surface area at line {line_number}"
                )
            block["area"] = area
            continue
        fields = line.split()
        if fields and fields[0] == "j":
            if (
                headers
                or not required_columns.issubset(fields)
                or len(set(fields)) != len(fields)
            ):
                raise ValueError(
                    f"Invalid AVL strip columns at line {line_number}"
                )
            headers = fields
            continue
        if headers and fields and set(line.strip()) != {"-"}:
            if len(fields) != len(headers):
                raise ValueError(
                    f"Incomplete AVL strip row at line {line_number}"
                )
            try:
                values = [
                    float(v.replace("D", "E").replace("d", "e"))
                    for v in fields
                ]
            except ValueError as exc:
                raise ValueError(
                    f"Invalid AVL strip number at line {line_number}"
                ) from exc
            if not all(math.isfinite(v) for v in values):
                raise ValueError(
                    f"Nonfinite AVL strip row at line {line_number}"
                )
            row = dict(zip(headers, values), surface=block["surface"])
            if (
                row["j"] != len(rows) + 1
                or row["Chord"] <= 0
                or row["Area"] <= 0
            ):
                raise ValueError(
                    "Invalid AVL strip index, chord or area "
                    f"at line {line_number}"
                )
            rows.append(row)
            block["rows"].append(row)
    if not blocks or not rows:
        raise ValueError("AVL strip output contains no usable surface table")
    if [b["index"] for b in blocks] != list(range(1, len(blocks) + 1)):
        raise ValueError("AVL strip output has missing or repeated surfaces")
    expected_surfaces = []
    if config is not None:
        for surface in config["surfaces"]:
            expected_surfaces.extend(
                [surface] * (2 if surface["mirror"] else 1)
            )
        if len(blocks) != len(expected_surfaces):
            raise ValueError(
                "AVL strip output does not contain every model surface"
            )
    for index, block in enumerate(blocks):
        count = len(block["rows"])
        if not count:
            raise ValueError(f"AVL surface {block['index']} has no strip rows")
        if "span_panels" in block and (
            count != block["span_panels"]
            or block["rows"][0]["j"] != block["first_strip"]
        ):
            raise ValueError(
                f"AVL surface {block['index']} has incomplete strip coverage"
            )
        # AVL prints Area to four decimals and Ssurf to six. Summing these
        # rounded strips need not equal Ssurf bit-for-bit. Sref can describe
        # the main wing alone, so it is not a completeness check for
        # all surfaces.
        area_tolerance = count * 0.00005 + 0.0000005
        if "area" in block and not math.isclose(
            sum(row["Area"] for row in block["rows"]),
            block["area"],
            rel_tol=1e-6,
            abs_tol=area_tolerance,
        ):
            raise ValueError(
                f"AVL surface {block['index']} strip areas do not sum to Ssurf"
            )
        if config is not None:
            surface = expected_surfaces[index]
            if any(
                key not in block
                for key in ("chord_panels", "span_panels", "area")
            ):
                raise ValueError(
                    f"AVL surface {block['index']} is missing its dimensions"
                )
            if any(
                block[key] != surface[key]
                for key in ("chord_panels", "span_panels")
            ):
                raise ValueError(
                    f"AVL surface {block['index']} panel counts "
                    "differ from the model"
                )
            sections = surface["sections"]
            span_length = sum(
                math.hypot(b["y"] - a["y"], b["z"] - a["z"])
                for a, b in zip(sections, sections[1:])
            )
            chords = [section["chord"] for section in sections]
            # With coarse panels across a section break, AVL's midpoint
            # quadrature can differ from the exact trapezoidal model area.
            lower = min(chords) * span_length
            upper = max(chords) * span_length
            if (
                not lower - area_tolerance
                <= block["area"]
                <= upper + area_tolerance
            ):
                raise ValueError(
                    f"AVL surface {block['index']} area is inconsistent "
                    "with the model"
                )
    return rows


def wing_commands(config: dict, case: dict) -> list[str]:
    # AVL 3.40 initializes OPER Mach/CD to zero even when geometry
    # has defaults.
    return [
        "LOAD wing.avl",
        "OPER",
        "M",
        f"MN {config['mach']:.10g}",
        f"CD {config['profile_drag']:.10g}",
        "",
        (
            f"A A {case['alpha']:.10g}"
            if "alpha" in case
            else f"A C {case['cl']:.10g}"
        ),
        f"B B {case['beta']:.10g}",
        "X",
        "FT",
        "totals.txt",
        "FS",
        "strips.txt",
        "ST",
        "stability.txt",
        "",
        "QUIT",
    ]
