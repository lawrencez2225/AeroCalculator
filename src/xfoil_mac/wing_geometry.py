"""Section lofts for appearance previews, independent of AVL's thin-surface
model.
"""

import math
import numpy as np
from .naca import parse_naca, stations, surfaces


def section_profile(section: dict, samples: int = 81, *, singular_tail=False) -> np.ndarray:
    """Common upper-TE / LE / lower-TE grid, retaining finite TE thickness.

    Analytic sections share mean-line stations, including normal offsets for
    five-digit and 6/6A-series sections.
    File sections use their validated, normalized coordinates, not a NACA
    proxy.
    """
    x = stations(samples, singular_tail)
    if "naca" in section:
        upper,lower = surfaces(parse_naca(str(section["naca"]), thin=True),x)
        return np.vstack((upper[::-1],lower[1:]))
    points = np.asarray(section["coordinates"], dtype=float)
    leading = int(np.argmin(points[:, 0]))
    upper_points, lower_points = points[:leading+1][::-1], points[leading:]
    # A unit-chord DAT can extend upstream of x=0 and have a slanted
    # trailing edge. Retain the nose and both actual endpoints.
    def sample(side):
        xs = side[0,0] + x*(side[-1,0]-side[0,0])
        out = np.column_stack((xs,np.interp(xs,side[:,0],side[:,1])))
        out[0],out[-1] = side[0],side[-1]
        return out

    return np.vstack((sample(upper_points)[::-1],sample(lower_points)[1:]))


def section_ring(section: dict, span_axis, samples: int = 81) -> np.ndarray:
    """Illustrate incidence by rotating the physical contour about its LE.

    This display rotation is not written back to AVL geometry. Thickness
    follows
    the local normal, so vertical and dihedral surfaces do not collapse to
    lines.
    """
    axis = np.array(span_axis, dtype=float, copy=True)
    axis[0] = 0
    axis = axis / np.linalg.norm(axis)
    normal = np.cross([1.0, 0.0, 0.0], axis)
    angle = math.radians(section["twist"])
    chord_direction = (
        np.array([math.cos(angle), 0, 0]) - math.sin(angle) * normal
    )
    thickness_direction = (
        np.array([math.sin(angle), 0, 0]) + math.cos(angle) * normal
    )
    profile = section_profile(section, samples)
    origin = np.array([section[k] for k in ("x", "y", "z")])
    return origin + section["chord"] * (
        profile[:, :1] * chord_direction + profile[:, 1:] * thickness_direction
    )


def surface_lofts(
    surface: dict, samples: int = 81, span_steps: int = 17
) -> list[np.ndarray]:
    """Linearly join corresponding points on each section, then reflect if
    requested.
    """
    sections = surface["sections"]
    rings = []
    for i, section in enumerate(sections):
        left, right = (
            sections[max(0, i - 1)],
            sections[min(i + 1, len(sections) - 1)],
        )
        axis = np.array([0.0, right["y"] - left["y"], right["z"] - left["z"]])
        if np.linalg.norm(axis) == 0:
            neighbor = (
                sections[i + 1] if i + 1 < len(sections) else sections[i - 1]
            )
            axis = np.array(
                [
                    0.0,
                    neighbor["y"] - section["y"],
                    neighbor["z"] - section["z"],
                ]
            )
        rings.append(section_ring(section, axis, samples))
    stations = []
    for left, right in zip(rings, rings[1:]):
        for fraction in np.linspace(0, 1, span_steps, endpoint=False):
            stations.append((1 - fraction) * left + fraction * right)
    loft = np.array([*stations, rings[-1]])
    return [loft, loft * np.array([1, -1, 1])] if surface["mirror"] else [loft]


def loft_triangles(loft: np.ndarray, reflected: bool = False) -> np.ndarray:
    """Triangulate the skin, including the finite trailing-edge closure."""
    a = loft[:-1].reshape(-1, 3)
    b = loft[1:].reshape(-1, 3)
    c = np.roll(loft[1:], -1, axis=1).reshape(-1, 3)
    d = np.roll(loft[:-1], -1, axis=1).reshape(-1, 3)
    faces = np.concatenate(
        (np.stack((a, b, c), axis=1), np.stack((a, c, d), axis=1))
    )
    return faces[:, ::-1] if reflected else faces
