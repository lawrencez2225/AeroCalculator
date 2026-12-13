"""Reproductions from real design points and numerical limits."""
import math
import pytest

from gas_turbine_cycle import combustion
from gas_turbine_cycle.aet import PerfectAir, solve_nozzle
from gas_turbine_cycle.turbofan import solve_turbofan
from gas_turbine_cycle.turbofan_models import TurbofanInputs
from gas_turbine_cycle.turbomachinery import CoolPropAirFlowProperties


def burn(target):
    backend = combustion.create_default_combustion_backend("ndodecane-reitz")
    inlet = CoolPropAirFlowProperties().state_tp(
        "3", temperature_k=300, pressure_pa=2e6, kind="total")
    return backend.solve_equilibrium(
        inlet, outlet_pressure_pa=1.94e6, target_temperature_k=target,
        fuel_temperature_k=300, combustion_efficiency=.99, fuel_lhv_j_per_kg=43100000)


@pytest.mark.parametrize("target", [1800., 2100.])
def test_lean_solution_when_rich_and_air_endpoints_are_both_cold(target):
    result = burn(target)
    assert result.valid
    assert 0 < result.equivalence_ratio < 1
    assert abs(result.outlet.temperature_k - target) <= .05
    assert result.normalized_energy_residual < 1e-7
    assert result.normalized_element_residual < 1e-8


def test_no_publication_of_an_unconverged_combustor_state(monkeypatch):
    monkeypatch.setattr(combustion, "FAR_MAX_ITERATIONS", 1)
    assert burn(1700).issues == ("COMBUSTION_EQUILIBRIUM_FAILED",)


@pytest.mark.parametrize("bpr, fpr", [(15, 2.1405000000000003), (17, 1.9620000000000002),
                                     (17, 2.0810000000000004), (18, 1.9025000000000003),
                                     (19, 1.8430000000000002), (20, 1.7835)])
def test_unattainable_pressure_ratio_is_not_a_malformed_input(bpr, fpr):
    result = solve_turbofan(
        TurbofanInputs(fan_pressure_ratio=fpr, bypass_ratio=bpr),
        combustion=combustion.create_default_combustion_backend("ndodecane-reitz"))
    assert not result.valid
    assert result.issues == ("NO_AVAILABLE_NOZZLE_PRESSURE_RATIO",)


def test_negligible_positive_nozzle_pressure_head():
    ambient = 101325.
    total = math.nextafter(ambient, math.inf)
    state = solve_nozzle(500., total, ambient, 20.)
    rho = ambient / (PerfectAir().gas_constant * 500.)
    assert state.velocity_m_s == pytest.approx(math.sqrt(2 * (total-ambient) / rho))
    assert 0 < state.mach < 1e-6
    with pytest.raises(ValueError):
        solve_nozzle(500., ambient, ambient, 20.)
