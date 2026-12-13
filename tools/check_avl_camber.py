"""Isolate mean-line interpolation from finite-wing and viscous effects.

Run with Python and NumPy. No solver or external coordinates are required.
For actual 3D solver checks see tests/test_naca.py.
"""
import numpy as np


def akima(x, y, query):
    """Value and first derivative using the local slopes of AVL sgutil.f."""
    secant = np.diff(y) / np.diff(x)
    left = 2 * secant[0] - secant[1]
    right = 2 * secant[-1] - secant[-2]
    d = np.r_[2 * left - secant[0], left, secant, right, 2 * right - secant[-1]]
    a = np.abs(d[3:] - d[2:-1])
    b = np.abs(d[1:-2] - d[:-3])
    equal = (a + b) == 0
    a[equal] = b[equal] = 1
    slopes = (a * d[1:-2] + b * d[2:-1]) / (a + b)
    i = np.clip(np.searchsorted(x, query, side="right") - 1, 0, len(x) - 2)
    dx = x[i + 1] - x[i]
    t = (query - x[i]) / dx
    p = slopes[i]
    q = 3 * secant[i] - 2 * p - slopes[i + 1]
    r = p + slopes[i + 1] - 2 * secant[i]
    return y[i] + dx * t * (p + t * (q + t * r)), p + t * (2 * q + 3 * t * r)


def check():
    # NACA a=1 with design Cl=0.4 at zero incidence. Midpoints avoid
    # evaluating the two logarithmic singularities in the analytic slope.
    n = 16_000
    theta = (np.arange(n) + 0.5) * np.pi / n
    x = (1 - np.cos(theta)) / 2
    scale = 0.4 / (4 * np.pi)
    analytic = scale * (np.log1p(-x) - np.log(x))
    cases = {"analytic": analytic}
    for count, uniform in ((50, True), (50, False), (150, False)):
        station = (1 - np.cos(np.linspace(0, np.pi, count))) / 2
        y = np.zeros_like(station)
        u = station[1:-1]
        y[1:-1] = -scale * (u * np.log(u) + (1 - u) * np.log1p(-u))
        grid = np.linspace(0, 1, count) if uniform else station
        _, slope = akima(station, y, grid)
        name = f"{count} " + ("uniform" if uniform else "cosine")
        cases[name], _ = akima(grid, slope, x)
    print("Slope grid       Cl(0)      Cm(c/4)")
    for name, slope in cases.items():
        cl = 2 * np.pi * np.mean(slope * (np.cos(theta) - 1))
        cm = -np.pi / 2 * np.mean(slope * (np.cos(theta) - np.cos(2 * theta)))
        print(f"{name:<12}  {cl: .6f}  {cm: .6f}")


if __name__ == "__main__":
    check()
