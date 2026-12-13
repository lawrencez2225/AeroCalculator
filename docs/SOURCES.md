# Source records

AeroCalculator is released under GPL-3.0-only. Copyright 2026 lawrencez2225.
The original repositories and their history remain separate.

| Imported component | Commit | Retained material |
| --- | --- | --- |
| [XFOIL Designer](https://github.com/lawrencez2225/XFOIL-Designer-Public) | b287acdbfc686e7665bd1ff92f4bb989942205a9 | Solver sources, geometry, sweep commands, validation, readers, boundary-layer evidence, wing example |
| Gas Turbine | a7993b6773e07dc947d3b23c216c34a7840d2fce | Author's computation modules, analysis helpers and numerical checks |

The 2026-12-13 desktop adaptation separates model code from the old dashboards,
uses explicit application data paths, and adds native batch processing. The
original XFOIL Designer Python files retain their Apache-2.0 notices in
`licenses`. See `native/README.md` for solver attributions and original archives.
The engine snapshot contains no course materials, saved studies, mechanisms,
private revision history or build environments. The AET comments reference
the equations' educational context.

For the reference gas-turbine snapshot with CoolProp 8.0 and Cantera 3.2,
the default cycle has efficiency 0.35123413348873983. The default extended
engine with n-dodecane gives 139725.87513134198 N and 34.35502893534959 kg/(kN h).
Cross-platform checks use these and an independent 75-value constant-property
test. Neither represents measured-engine validation.

For the native regression, use a clean Apple Silicon machine with a separate
Git LFS checkout of the named XFOIL commit. Build the solvers, set PYTHONPATH
to src and run `python tools/compare_solvers.py /path/to/XFOIL_6.996`.
The optional reference binary is downloaded directly from MIT and verified.
The comparison tests one NACA 2412 operating point and a target-lift wing.
It does not establish validity beyond those numerical checks.

## Extended NACA sections in v0.1.0-beta.2

The five-digit and 6/6A-series generator uses the public-domain
[PDAS NACA456](https://www.pdas.com/naca456pdas.html) construction by
Ralph L. Carmichael. The [extraction tool](../tools/extract_naca.py) verifies
the upstream archive before extracting the conformal mapping tables and
sample ordinates. See the [geometry checks and tunnel comparisons](NACA_VALIDATION.md)
for the archive digest, trailing-edge conventions, and numerical and experimental
results. The [module illustrations](../resources/illustrations/README.md) introduce
the models. They are independent of all geometries and solver inputs.
