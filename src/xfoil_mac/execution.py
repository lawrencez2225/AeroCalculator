# Adapted for AeroCalculator on 2026-12-13. Original code under Apache-2.0.
"""Bounded XFOIL runs with retained raw outputs and per-attempt checkpoints."""

from __future__ import annotations

import math
from .flow import solver_factors
from .solver_settings import SolverSettings


def path_to_angle(start: float, target: float, step: float) -> list[float]:
    count = math.ceil(abs(target - start) / step)
    if count > 40000:
        raise ValueError(
            "Retry continuation requires too many intermediate angles"
        )
    direction = 1 if target >= start else -1
    return [start + direction * step * i for i in range(count)] + [target]


def solver_commands(
    config: dict,
    alphas: list[float],
    seed: float | None = None,
    retry_round: int = 0,
    graphics: bool = False,
    reset_boundary_layer: bool = False,
) -> list[str]:
    commands = [] if graphics else ["PLOP", "G", ""]
    flow_type = config.get("flow_type", 1)
    re_factor, mach_factor = solver_factors(config)
    settings = SolverSettings.from_config(config)
    commands += [
        (
            "LOAD airfoil_input.dat"
            if config["input"]["kind"] == "file"
            else f"NACA {config['input']['naca']}"
        )
    ]
    commands += (
        settings.panel_commands() if "solver_settings" in config else ["PANE"]
    )
    commands += [
        "PSAV geometry.dat",
        "OPER",
        "VISC",
        f"{config['re']:.10g}",
        "MACH",
        f"{config['mach']:.10g}",
        "TYPE",
        "1",
        "ITER",
        str(min(10000, config["iterations"] * 2**retry_round)),
    ]
    if "solver_settings" in config:
        commands += settings.transition_commands()
    warm = []
    if retry_round:
        seed = seed if seed is not None else 0.0
        warm = path_to_angle(0, seed, 1.0)
        warm += path_to_angle(
            seed, alphas[0], config["retry_step"] / 2 ** (retry_round - 1)
        )[1:-1]
    elif len(alphas) == 1 and abs(alphas[0]) > 1:
        warm = path_to_angle(0, alphas[0], 1.0)[:-1]
    if reset_boundary_layer and not warm:
        warm = [0.0]
    commands += [f"ALFA {alpha:.10g}" for alpha in warm]
    if flow_type != 1:
        # Initialize at ordinary Re/M before switching to CL-dependent factors.
        commands += [
            f"ALFA {alphas[0]:.10g}",
            "TYPE",
            str(flow_type),
            "RE",
            f"{re_factor:.10g}",
            "MACH",
            f"{mach_factor:.10g}",
        ]
    if reset_boundary_layer:
        # INIT toggles a flag, so first establish a viscous state above. Keep
        # the TYPE 1 initialization for CL-dependent Re/Mach before resetting
        # only the boundary layer at the requested operating condition.
        commands += ["INIT"]
    step = alphas[1] - alphas[0] if len(alphas) > 1 else 1
    commands += ["PACC", "polar.txt", ""]
    if config.get("boundary_layer") or config.get("explicit_alphas"):
        for index, alpha in enumerate(alphas, 1):
            commands += [
                f"ASEQ {alpha:.10g} {alpha:.10g} 1",
                f"CPWR cp_sequence_{index:04d}.txt",
            ]
            if config.get("boundary_layer"):
                commands += [f"DUMP bl_sequence_{index:04d}.txt"]
    else:
        commands += [
            "CSAV cp_sequence_",
            f"ASEQ {alphas[0]:.10g} {alphas[-1]:.10g} {step:.10g}",
        ]
    commands += ["PACC", "", "QUIT"]
    return commands
