# Numerical backends

This tree contains the actual Fortran and include files used by the build.
No X server, original GUI or prebuilt binaries are needed. Run
`python tools/build_native.py` with GNU Fortran and GCC. The command runs
a viscous polar with sequential pressure output and a target-lift wing solve.

* XFOIL 6.996 by Mark Drela. Source snapshot from
  [XFOIL Designer](https://github.com/lawrencez2225/XFOIL-Designer-Public/tree/b287acdbfc686e7665bd1ff92f4bb989942205a9/XFOIL_6.996/source),
  including the July 2026 CSAV and foreground-color edits in xoper.f.
  Original [MIT archive](https://web.mit.edu/drela/Public/web/xfoil/xfoil6.996.tgz)
  SHA-256 0feb71b58070d8514d830fcb0b609a10a11399d362493d7b9bbfb7343dff3f23.
* AVL 3.40b by Mark Drela and Harold Youngren. [MIT source](https://web.mit.edu/drela/Public/web/avl/avl3.40b.tgz)
  SHA-256 6d62e563578b79795a84958cfe4e221a4c9847fbeb4a821d45bc049934fc6a90.
  Uses its self-contained matrix solver and bundled EISPACK. The NACA4
  outer-mold-line ordinates in `ainput.f` use the forward mean-line parabola
  and its continuous value at maximum camber. The slope used in the
  vortex-lattice equations for four-digit codes is unchanged. For
  `AFILE` and `AIRFOIL`, `ainput.f` retains 150 cosine-spaced camber
  stations instead of interpolating 50 slopes at equal chord increments.
  See the [mesh and loading checks](../docs/NACA_VALIDATION.md#机翼的网格与坐标).
  On 2026-12-13 AeroCalculator
  adjusted `amake.f` and `AVL.INC` for up to 200 chordwise panels,
  including the last edge of each grid and one more section than strips
  per surface. Oversized grids stop instead of silently changing size.
* Xplot11 by Harold Youngren and Mark Drela. The separate batch driver
  headless.c replaces the window-system adapter on both platforms. The
  scientific code does not use its display metrics for the requested outputs.

Source headers apply, including GPL-2.0-or-later and GNU Library GPL-2.0-or-later.
We distribute the complete combined executables under the GPLv3 option.
See the texts here and the top-level LICENSE. Build files and the new
driver are dated 2026-12-13.
