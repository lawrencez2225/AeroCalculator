# Adapted for AeroCalculator on 2026-12-13. Original code under Apache-2.0.
"""Read XFOIL DUMP surface/wake fields and retain their distinct identities."""

import math
from pathlib import Path



def read_boundary_layer(path: Path, geometry):
    """Read a complete DUMP in PSAV panel order or raise a descriptive error.

    ``s``, ``x``, ``y``, ``Dstar`` and ``Theta`` use the input coordinate
    length units (normally chord-normalized). ``Ue_Vinf``, ``Cf`` and ``H``
    are dimensionless. XFOIL's DUMP column H is the kinematic shape factor
    HK; at nonzero Mach it need not equal Dstar / Theta.
    """
    if len(geometry) < 3 or not all(
        math.isfinite(value) for point in geometry for value in point
    ):
        raise ValueError(
            "Cannot validate boundary layer without finite panel geometry: "
            f"{path}"
        )
    leading = min(range(len(geometry)), key=lambda i: geometry[i][0])
    if leading in (0, len(geometry) - 1):
        raise ValueError(
            "Panel geometry must run from upper TE through LE to lower TE: "
            f"{path}"
        )
    records = []
    for line_number, line in enumerate(path.read_text().splitlines(), 1):
        fields = line.replace(",", " ").split()
        if not fields or fields[0].startswith("#"):
            continue
        if not records and [field.lower() for field in fields[:3]] == [
            "s",
            "x",
            "y",
        ]:
            continue
        try:
            values = [
                float(v.replace("D", "E").replace("d", "e")) for v in fields
            ]
        except ValueError as error:
            raise ValueError(
                f"Invalid boundary-layer data at {path}:{line_number}"
            ) from error
        if len(values) < 8 or not all(math.isfinite(v) for v in values):
            raise ValueError(
                "Expected eight finite boundary-layer fields at "
                f"{path}:{line_number}"
            )
        i = len(records)
        if records and values[0] < records[-1]["s"]:
            raise ValueError(
                "Boundary-layer arc length is out of order at "
                f"{path}:{line_number}"
            )
        if i < len(geometry):
            # DUMP prints x/y to five decimals; PSAV keeps seven significant
            # digits. Check both coordinates before assigning surface identity.
            if not all(
                math.isclose(value, expected, abs_tol=5.1e-6, rel_tol=5.1e-7)
                for value, expected in zip(values[1:3], geometry[i])
            ):
                raise ValueError(
                    f"Boundary-layer panel {i + 1} does not match geometry at "
                    f"{path}:{line_number}"
                )
        side = (
            "wake"
            if i >= len(geometry)
            else "upper" if i <= leading else "lower"
        )
        records.append(
            dict(
                zip(
                    ("s", "x", "y", "Ue_Vinf", "Dstar", "Theta", "Cf", "H"),
                    values,
                ),
                surface=side,
            )
        )
    if len(records) < len(geometry):
        raise ValueError(
            f"Incomplete boundary-layer surface in {path}: "
            f"{len(records)} rows for {len(geometry)} panels"
        )
    return records


def boundary_layer_error(path: Path, geometry) -> str | None:
    """Return the precise output error for checkpoint and retry accounting."""
    try:
        read_boundary_layer(path, geometry)
    except (OSError, ValueError) as error:
        return str(error)
    return None
