"""NACA 4/5-digit and 6/6A-series sections, in chord units.

For the 5 and 6 families this is a NumPy implementation of the public-domain
PDAS NACA456 construction. See docs/NUMERICS.md for the tail convention,
input notation and references. The 4-digit path mirrors bundled XFOIL.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import re

import numpy as np

from .geometry import valid_naca4

_NORMAL = {1: (.058,361.4), 2: (.126,51.64), 3: (.2025,15.957), 4: (.29,6.643), 5: (.391,3.23)}
_REFLEX = {2: (.13,51.99), 3: (.217,15.793), 4: (.318,6.52), 5: (.441,3.191)}

# ScaleFactor, PDAS nacax.f90. Coefficients of t, t², t³ and t⁴.
_SCALE = {
    "63":  (8.1827699, 1.3776209, -.092851684, 7.5942563),
    "64":  (4.6535511, 1.038063, -1.5041794, 4.7882784),
    "65":  (6.5718716, .49376292, .7319794, 1.9491474),
    "66":  (6.7581414, .19253769, .81282621, .85202897),
    "67":  (6.627289, .098965859, .96759774, .90537584),
    "63A": (8.1845925, 1.0492569, 1.31150930, 4.4515579),
    "64A": (8.2125018, .76855961, 1.4922345, 3.6130133),
    "65A": (8.2514822, .46569361, 1.50113018, 2.0908904),
}

_SIX = re.compile(
    r"(6[3-7])(?:\(([0-9])\)|[,_]?([0-9]))?(A)?-?([0-9])([0-9]{2})"
    r"(?:\s*,?\s*A\s*=\s*(0?\.[0-9]{1,6}|0|1(?:\.0{1,6})?))?"
)
_TRANSLATE = str.maketrans("₀₁₂₃₄₅₆₇₈₉−–‑", "0123456789---")


@dataclass(frozen=True)
class Section:
    code: str
    family: str
    thickness: float
    design_cl: float = 0.
    loading: float = 1.
    bucket: str = ""

    @property
    def singular_tail(self):
        return self.family.startswith("6") and self.loading == 1. and self.design_cl > 0.


def parse_naca(value: str, *, thin: bool = False) -> Section:
    """Parse and canonicalize once for previews, project data and both solvers."""
    if not isinstance(value, str) or len(value) > 64 or not value.isprintable():
        raise ValueError("Invalid NACA code")
    code = value.strip().upper().removeprefix("NACA").strip().translate(_TRANSLATE)
    if valid_naca4(code, thin=thin):
        return Section(code, "4", int(code[-2:])/100)
    # Compact 63xxx through 67xxx designate the six series, e.g. 63012.
    match = _SIX.fullmatch(code)
    if match:
        prefix, parenthetic, digit, modified, lift, thickness = match.groups()[:6]
        family = prefix + (modified or "")
        if family not in _SCALE:
            raise ValueError("6A 系列支持 63A、64A、65A。|Use 63A, 64A or 65A.")
        limit = 15 if modified else 21
        if not 2 <= int(thickness) <= limit:
            raise ValueError(f"{family} 系列厚度范围为 02–{limit}%。|Use 02–{limit}% thickness for {family}.")
        default = .8 if modified else 1.
        a = float(match[7]) if match[7] is not None else default
        if modified and a != .8:
            raise ValueError("6A 采用修正的 a=0.8 中弧线。|6A uses the modified a=0.8 mean line.")
        bucket = parenthetic or digit or ""
        mark = f"({bucket})" if bucket else ""
        base = prefix + mark + ("A" if modified else "-")
        suffix = "" if a == default else " a=" + f"{a:.6f}".rstrip("0").rstrip(".")
        return Section(base+lift+thickness+suffix, family, int(thickness)/100, int(lift)/10, a, bucket)
    if re.fullmatch(r"[1-9][1-5][01][0-9]{2}", code) and code[-2:] != "00":
        if code[1:3] == "11":
            raise ValueError("反弯五位数的第二位应为 2–5。|Reflex position digit must be 2–5.")
        section = Section(code, "5", int(code[-2:])/100, int(code[0])*.15)
        if not _simple_nose(section):
            raise ValueError("弯度与厚度组合使轮廓折返，请减小厚度或设计升力。|"
                             "Contour folds back. Reduce thickness or design lift.")
        return section
    raise ValueError("请检查 NACA 编号，可用 2412、23012、23112、63-412、653218、64A410。|"
                     "Check NACA code. Try 2412, 23012, 23112, 63-412, 653218 or 64A410.")


def _five_mean_line(section, x):
    pos = int(section.code[1])
    reflex = section.code[2] == "1"
    r, k1 = (_REFLEX if reflex else _NORMAL)[pos]
    k21 = (3*(r-pos*.05)**2 - r**3)/(1-r)**3 if reflex else 0.
    coeff = np.where(x < r, 1., k21)
    linear = -k21*(1-r)**3 - r**3
    scale = k1*section.design_cl/1.8
    return (scale*(coeff*(x-r)**3 + linear*x + r**3),
            scale*(3*coeff*(x-r)**2 + linear))


def _basic_six_line(a, cl, stations):
    y = np.zeros_like(stations)
    slope = np.zeros_like(stations)
    if not cl:
        return y, slope
    # Endpoints have zero displacement. At x=a the limit of q log |q| is zero.
    interior = (stations > 0.) & (stations < 1.)
    x = stations[interior]
    b = 1-x
    if a == 1:
        scale = cl/(4*np.pi)
        y[interior] = -scale*(b*np.log(b)+x*np.log(x))
        slope[interior] = scale*(np.log(b)-np.log(x))
    else:
        c = 1-a
        g = -(a*a*(.5*np.log(a)-.25)+.25)/c if a else -.25
        h = g+c*(.5*np.log(c)-.25)
        q = a-x
        qlog = q*np.log(np.where(q == 0., 1., np.abs(q)))
        scale = cl/(2*np.pi*(a+1))
        diff = (q*qlog-b*b*np.log(b) + .5*(b*b-q*q))/(2*c)
        y[interior] = scale*(diff-x*np.log(x)+g-h*x)
        slope[interior] = scale*((b*np.log(b)-qlog)/c-1-np.log(x)-h)
    return y, slope


def _six_mean_line(section, stations):
    y, slope = _basic_six_line(section.loading, section.design_cl, stations)
    if not section.family.endswith("A") or not section.design_cl:
        return y, slope
    y *= .97948
    slope *= .97948
    # NACA 903, fig. 3 gives ordinates AND slopes at 85% and 90%.
    # A hard switch at 86% produces a jump. Hermite interpolation honors
    # both published stations and keeps position and tangent continuous.
    left, right = .85, .90
    width = right-left
    m1 = -.24521*section.design_cl
    tail = stations >= right
    slope[tail] = m1
    y[tail] = (stations[tail]-1)*m1
    join = (stations>left) & (stations<right)
    if np.any(join):
        yl, ml = _basic_six_line(.8, section.design_cl, np.array([left]))
        y0, m0 = yl[0]*.97948, ml[0]*.97948
        secant = ((right-1)*m1-y0)/width
        c2 = 3*secant-2*m0-m1
        c3 = m0+m1-2*secant
        u = (stations[join]-left)/width
        y[join] = y0+width*u*(m0+u*(c2+u*c3))
        slope[join] = m0+u*(2*c2+3*u*c3)
    return y, slope


@lru_cache(maxsize=64)
def _mapped_spline(family, t):
    """Map the PDAS 201-point circle. Use angular stations at both round ends."""
    from ._six_series_data import EPS, PSI
    c1,c2,c3,c4 = _SCALE[family]
    scale = t*(c1+t*(c2+t*(c3+t*c4)))
    phi = np.linspace(0., np.pi, 201)
    z = np.exp(scale*np.asarray(PSI[family]) + 1j*(phi-scale*np.asarray(EPS[family])))
    w = z + 1/z
    mapped = (w[0]-w)/abs(w[-1]-w[0])
    x, y = mapped.real.copy(), -mapped.imag
    x[0], x[-1], y[0], y[-1] = 0., 1., 0., 0.
    if np.any(np.diff(x) <= 0) or np.any(y < 0):
        raise ValueError("Invalid NACA mapping")
    angle = np.arccos(1-2*x)
    # C² natural cubic in angle; solve the tridiagonal system in O(n).
    h = np.diff(angle)
    diag = 2*(h[:-1]+h[1:])
    rhs = 6*np.diff(np.diff(y)/h)
    for i in range(1,len(diag)):
        factor = h[i]/diag[i-1]
        diag[i] -= factor*h[i]
        rhs[i] -= factor*rhs[i-1]
    y2 = np.zeros_like(y)
    for i in range(len(diag),0,-1):
        y2[i] = (rhs[i-1]-h[i]*y2[i+1])/diag[i-1]
    return angle, y, y2


def _six_thickness(section, x):
    angle, y, y2 = _mapped_spline(section.family, section.thickness)
    modified = section.family.endswith("A")
    # NASA TM-4741, "Derived airfoils": the rounded 6A mapping past 95%
    # chord is unsuitable. Continue the tangent to obtain a finite edge.
    u = np.arccos(1-2*(np.minimum(x,.95) if modified else x))
    i = np.clip(np.searchsorted(angle,u),1,len(angle)-1)
    h = angle[i]-angle[i-1]
    a = (angle[i]-u)/h
    b = 1-a
    half = a*y[i-1]+b*y[i]+h*h/6*((a**3-a)*y2[i-1]+(b**3-b)*y2[i])
    if modified:
        slope = (y[i]-y[i-1])/h+h/6*((1-3*a*a)*y2[i-1]+(3*b*b-1)*y2[i])
        half += np.maximum(x-.95,0.)*slope/np.sqrt(.95*.05)
    return half


def surfaces(section: Section, x):
    """Return upper/lower (x,y) arrays at the given mean-line stations."""
    x = np.asarray(x, dtype=float)
    if x.ndim!=1 or not np.all((x>=0) & (x<=1)):
        raise ValueError("Expected chord stations from 0 to 1")
    if section.family in ("4", "5"):
        half = 5*section.thickness*(.2969*np.sqrt(x)-.126*x-.3516*x**2+.2843*x**3-.1015*x**4)
        if section.family == "4":
            # Preserve the existing XFOIL NACA4 vertical thickness convention.
            m, p = int(section.code[0])/100, int(section.code[1])/10
            yc = m/(1-p)**2*((1-2*p)+2*p*x-x*x)
            if p:
                yc = np.where(x<p, m/p**2*(2*p*x-x*x), yc)
            return np.column_stack((x,yc+half)), np.column_stack((x,yc-half))
        yc,slope = _five_mean_line(section,x)
    else:
        half = _six_thickness(section,x)
        yc,slope = _six_mean_line(section,x)
    # Apply the thickness normal to the mean line, retaining both x offsets.
    dy = half/np.hypot(1.,slope)
    dx = slope*dy
    return np.column_stack((x-dx,yc+dy)), np.column_stack((x+dx,yc-dy))


def stations(samples, singular_tail=False):
    """Choose buffer coordinates, separate from the solver's actual panel grid."""
    if samples < 3:
        raise ValueError("Need at least three stations per side")
    if singular_tail:
        # For a=1 the analytical slope tends to -infinity as x approaches 1.
        # Do not send that singular tangent to XFOIL's sharp-edge wake model.
        # Retain exact surface points through x/c=.98 and the exact TE. PANE
        # redistributes its own computational nodes over the entire contour.
        angles = np.linspace(0.,np.arccos(1-2*.98),samples-1)
        return np.r_[.5*(1-np.cos(angles)),1.]
    return .5*(1-np.cos(np.linspace(0.,np.pi,samples)))


@lru_cache(maxsize=128)
def _simple_nose(section):
    """Allow a leading edge ahead of x=0, but reject a folded contour."""
    upper,lower = surfaces(section,stations(401))
    contour = np.r_[upper[::-1,0],lower[1:,0]]
    nose = int(contour.argmin())
    return np.all(np.diff(contour[:nose+1]) < 0) and np.all(np.diff(contour[nose:]) > 0)


def profile(code, samples=201, *, thin=False, for_xfoil=False):
    """Selig order, upper TE to LE to lower TE, without a duplicate nose."""
    section = parse_naca(code, thin=thin)
    x = stations(samples, for_xfoil and section.singular_tail)
    upper,lower = surfaces(section,x)
    return np.vstack((upper[::-1],lower[1:]))


def xfoil_four_buffer(code):
    """Reproduce the NACA4 input buffer of the bundled XFOIL for DAT export."""
    section = parse_naca(code)
    if section.family != "4":
        raise ValueError("Expected a four-digit NACA section")
    # native/xfoil/xfoil.f chooses IQX/3 per side, with IQX=601.
    # native/xfoil/naca.f uses a 1.5 trailing-edge bunching exponent.
    f = np.linspace(0.,1.,601//3)
    x = 1-2.5*f*(1-f)**1.5-(1-f)**2.5
    upper,lower = surfaces(section,x)
    return np.vstack((upper[::-1],lower[1:]))
