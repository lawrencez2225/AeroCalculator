# AeroCalculator user guide

AeroCalculator is an offline Qt desktop application for education and preliminary aerospace analysis. Validate important engineering decisions independently.

## Install and start

Use the [GitHub release page](https://github.com/lawrencez2225/AeroCalculator/releases). Compare the SHA-256 of your package with the entry in `SHA256SUMS.txt`. Windows packages are unsigned. The Apple Silicon app has an ad-hoc signature without Developer ID notarization. Follow your operating system's security prompts and your organization's device policy.

- **Windows x64 portable**. Extract the whole ZIP to a writable folder and run `AeroCalculator.exe`. Keep `portable.flag` and `_internal` with the executable. The application manages projects, settings and caches in the adjacent `AeroData` folder.
- **Windows x64 setup**. Choose an empty program directory for the current user. Application data lives in `%LOCALAPPDATA%\AeroCalculator`. The system's installed apps list provides the uninstaller.
- **Apple Silicon Mac**. Open the DMG, drag the app into Applications and start it there. Data lives in `~/Library/Application Support/AeroCalculator`.

The packages include Python, Qt, XFOIL, AVL and the basic fuel mechanism. You can run all nine examples offline without installing development tools, a browser service or XQuartz.

## Interactive tutorial

Choose **Tutorial** on the home screen for a five-step airfoil lesson. Select any other model in the sidebar for its lesson. In a module, use **F1 → Tutorial**. Follow the prompts while using the workspace. The lessons work offline and you can leave at any time.

Starting the tutorial keeps your inputs. **Example** replaces them, so save a copy first if needed. Use **Back** and **Next** to read without starting a calculation. Click **Run** to solve. When the current case succeeds, the first two steps advance to the result explanation. Example values apply only to the default inputs.

## First run

1. Select **EN** on the top bar. Choose **Airfoil analysis**. The **Example** button restores that model's default inputs. Click an input to see its meaning and unit.
2. Use **Next · Review** or click **Run** directly. The sample solves NACA 2412 at Re 1,000,000 and Mach 0.1 from −2° to 8° in 2° increments.
3. On **Plots**, switch to pressure distribution and select case 2 at 0°. Expect CL near 0.2384 and CD near 0.00569. Negative pressure coefficients appear higher on the chart. Select **Data** for tables or **Diagnostics** for solver evidence.
4. Press F6, change Reynolds number, run again and choose **Compare**. To compare other cases, select 2 to 8 completed runs of the same model in **History**.
5. **File → Save as** creates an independent project copy. The active project saves valid edits automatically. Switch modes or language freely. Modified, active advanced settings are listed even when collapsed.

In professional mode, the sidebar shows recent runs under the active model. Hover over a run for its timestamp and main result. Select it to restore that run's inputs and outputs. This replaces the current inputs, so run the new case or save a copy before restoring an earlier one.

## Choosing a NACA section

In Airfoil or Wing, type a designation or open the **NACA** menu beside the code. Focus the input to read the thickness and design parameters. Design CL sets the mean line. **Target CL** is a separate operating condition.

| Family | Examples | Interpretation |
| --- | --- | --- |
| Four digits | `0012`, `2412` | Standard symmetric or cambered section. The last two digits give thickness in percent. |
| Five digits | `23012`, `23112` | The third digit selects normal (0) or reflex (1). Both examples have design CL 0.3 and maximum camber at 15% chord. |
| 6-series | `63-412`, `65(3)-218` or `653218` | Families 63 through 67, thickness 02–21%. Parentheses denote the nominal low-drag range. |
| 6A-series | `64A410`, `64(1)A212` | Families 63A, 64A and 65A, thickness 02–15%. Modified a = 0.8 mean line. |

Compact five-digit strings beginning with 63 through 67 denote the 6-series. Type `63-012` for clarity when entering `63012`. Standard 6-series loading defaults to a = 1. Use `65(3)-218 a=0.5` to specify the chord fraction under uniform loading from 0 to 1. The range marker does not independently reshape the section. Import DAT coordinates for an exact historical variant, combined mean lines or a particular specimen.

**Try a second grid.** Choose `63-412`, set both angles to 0°, Re to 1e6, Mach to 0.1 and Ncrit to 9. Enable **Advanced settings → Panel sensitivity**. Run and open **Data → Panel sensitivity**. At 240 and 360 panels, expect CL near 0.3615 and 0.3616, CD near 0.00571 and 0.00572. Differences are check minus original. At fixed CL compare the angles and drag. Above 333 base panels, the comparison uses a coarser grid to stay within 500 panels.

Check **Diagnostics** for separation and missing points. Repeating with another mesh addresses only part of the numerical uncertainty. Low drag depends strongly on disturbances, roughness and transition. Consult experiments near stall or widespread separation. Select **Target CL** and set 0.5. Run `63-412` and `23012` with identical Reynolds number, Mach and transition conditions. Use **Compare** to examine drag at the same CL.

**Why check experiments?** For `63-415` at 8°, Re 1.6 million, Mach 0.118 and Ncrit 9, the lift-to-drag ratios at 240 and 360 panels are about 90.0 and 89.85. Risø-R-1193(EN) reports about 67 at 8° for the original smooth section in a tunnel with about 1% turbulence. Transition, specimen and tunnel conditions were not matched here. Two grids can agree closely and still differ substantially from measurements. Do not apply this difference as a general correction.

**Data → Input contour** shows the coordinates sent to XFOIL for five-digit and 6-series sections. XFOIL redistributes its panels over the full profile. Cambered 6-series sections with a = 1 have a singular trailing-edge slope. XFOIL splines from the 98% station to the exact edge. The 6A thickness follows the tangent beyond 95% chord.

Check geometry before comparing programs. For example, the native XFOIL command `NACA 23012` adds thickness vertically. AeroCalculator adds thickness normal to the five-digit mean line. This can affect lift, drag and moment. Load the same DAT in both programs for a direct comparison.

### Try a 6-series wing

1. In **Wing analysis** enter `63-412`. Select **Target CL** and enter 0.5. Keep the default rectangular wing and prescribed drag coefficient. Run and note incidence, pitching moment and induced drag.
2. In **Advanced settings** change 12 chordwise × 24 spanwise panels per side to 16 × 32. Run again and use **Compare** to check each of the three quantities. Refine both directions. The 6,000-vortex limit includes both sides of a mirrored wing.
3. Select **XFOIL strips** to estimate profile drag. Start with a few strips per side. If drag is blank, check coverage and diagnostics. Prefer the designation for standard sections. A dense cluster of coordinates near a sharp trailing edge can cause convergence failures. Preserve the original file and check the section separately, including transition settings. Wing DAT files allow up to 300 points per section. The 401-point airfoil export is for two-dimensional checks.

## Models and limits

- **Airfoil** uses the viscous two-dimensional XFOIL solver with a NACA code or a coordinate file. Choose angle, Reynolds, Mach or target lift. Re and Mach sweeps hold incidence fixed. The overview chooses the highest lift-to-drag ratio among unflagged points when available. Selecting a particular Cp or boundary-layer profile displays its coefficients. Take care near separation. A converged polar point alone cannot establish stall.
- **Wing** uses AVL for thin lifting surfaces. Drag to rotate the view, scroll to zoom and double-click to reset. Inspect strip loads, induced drag and stability derivatives. A prescribed profile coefficient or section-by-section XFOIL estimates can be used. An incomplete set of section estimates leaves integrated profile and total drag unavailable. The raw AVL `CDtot` and the estimate `CD_total` have distinct meanings.
- **Brayton cycle** compares actual and ideal air-standard cycles with variable properties. Temperature–entropy paths are illustrative. The optional map spans pressure ratios 2 to 60 and inlet temperatures 1000 to 1800 K.
- **Flow relations** converts static inputs to stagnation conditions. At Mach zero the two states coincide. For **Nozzle**, reduce the back pressure of a converging nozzle and observe choking at Mach one. Check the pressure thrust contribution.
- **Turbojet** and **Turbofan** are simplified models. Inspect station properties, momentum and pressure thrust. In the bypass sweep a zero bypass ratio leaves the bypass velocity undefined.
- **Extended engine** is a two-spool, separate-exhaust design point. Start with the default n-dodecane fuel and check shaft residuals. Explore finite-rate chemistry or select a BPR–FPR, OPR–TIT or altitude–Mach map. The altitude sweep uses the standard atmosphere. Start at 21 × 21 with one to four processes. Invalid points stay blank. A design-point sweep does not match a fixed engine at off-design conditions.
- **Verification** compares 75 metrics in three reference cases with independent analytical values at matched constant-property assumptions. The absolute error divided by its tolerance should be at most one. This check does not establish agreement with measured engines.

If diagnostics flag **Extrapolated properties**, inspect the temperature and species limits under **Data**. A converged solution can still depend on thermodynamic fits outside their intended range. The engine map table also lists inlet air extrapolation for each valid point.

## Import and export

Use **File → Import case**. The application reads the original without moving or modifying it. To preserve current inputs independently, save a copy beforehand.

- A single-contour Selig DAT file has optional header text and two whitespace-separated columns. Trace from the upper trailing edge to the leading edge and back along the lower surface, or in reverse. Transforms normalize the chord. The 2D solver accepts at most 2000 points. The current operating conditions are preserved.
- An XFOIL Designer wing JSON specifies references, surfaces, sections and cases. Provide one `naca` string such as `"23012"` or `"63-412"`, or one relative `airfoil` DAT path inside the model directory per section. AVL accepts 5 to 300 contour points. Mirrored surfaces use the nonnegative y half. Each case takes either `alpha` or `cl`, plus optional `beta`. The geometry and cases come from the imported model. Embedded coordinates travel with the project. Use **Example** to switch back to the parametric wing.
- A Gas Turbine `gas-turbine-case` v1 JSON restores the specified fuel and map parameters. Change the study to **Design point** if you need only one case.
- Importing AeroCalculator result JSON restores its inputs. Open the `.aero` file for the original history.

Example files are in `_internal\examples` on Windows or `Contents/Resources/examples` inside the Mac app. Each model also provides ready-to-run inputs in the application.

Choose **Export** for the active CSV table, the complete JSON result or the selected chart as PNG, SVG or PDF. The standalone HTML report embeds Plotly and works in a browser offline. Restoring a historical calculation also selects that run for export.

After an airfoil run, choose **Export → DAT Airfoil coordinates** for the profile before panel redistribution. Reimport it under the same operating conditions. For native sections the file contains 399 or 401 points, above the 300-point AVL limit. Use the NACA code directly in a wing.

An explicit nominal nose at (0, 0) and trailing-edge midpoint at (1, 0) preserve the reference chord even if some upper-surface points extend upstream of the origin. Saved coordinates remain unchanged. If an older import already rotated your contour, reload the original DAT.

## Projects, recovery and upgrades

Keep the `.aero` document and the matching `runs-…` directory together. A new project may have no run folder yet. Automatically created projects live in `Projects` under the application data directory. `library.sqlite3` is a recent-project and history index. `preferences.json` holds language, layout and theme. Back up both the project and its run folder before upgrading.

**Run** captures a snapshot of the current inputs. **Stop** requests cancellation of the active calculation. **History → Stop all** also clears pending tasks. For an interrupted, cancelled or failed task, choose **Resume** to retry the original inputs. Verified solver points and map checkpoints can be reused. A single design point restarts. To make changes, restore the case, edit and run again.

Close the app before upgrading. Extract a new portable version into a fresh folder, then copy `AeroData` across. Reopen the `.aero` file manually if a move invalidates a recent path. Uninstalling the Windows setup version or removing the Mac app leaves external project data intact.

## Optional data and diagnostics

**Resources** downloads UIUC coordinates and Stanford HyChem only when requested. Verify or remove each dataset independently. A changed upstream checksum stops installation. HyChem A2 includes NOx chemistry. The built-in n-dodecane mechanism does not. Missing optional fuel data requires an explicit choice of another mechanism or installation.

- `NO_CONVERGED_POLAR` means the requested point did not yield a converged polar record. Inspect coordinates, Reynolds number and incidence first. Try a different panel count or iteration limit.
- `AVL_SECTION_NOT_LOADED` means AVL could not use the requested section. Check the data location, write access and path length.
- `NO_AVAILABLE_NOZZLE_PRESSURE_RATIO` means total pressure is insufficient at the nozzle inlet. Check component losses, shaft demands and ambient pressure. Leave infeasible map points out of performance comparisons.
- The history window identifies each run folder. Raw solver files and failure logs aid troubleshooting. If an input turns red, check its range and use decimal points or scientific notation.

Use F1 for help, F6 for mode, Ctrl+Enter to run and Ctrl+N/O/S for new, open and save. Ctrl+Shift+S saves a copy, Ctrl+I imports a case and Ctrl+H shows history. On macOS use Command in place of Ctrl.
