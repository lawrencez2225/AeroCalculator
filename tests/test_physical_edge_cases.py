"""Reproductions from real design points and numerical limits."""
import math
import pytest

from gas_turbine_cycle import combustion
from gas_turbine_cycle.aet import PerfectAir, solve_nozzle
from gas_turbine_cycle.turbofan import solve_turbofan
from gas_turbine_cycle.turbofan_models import TurbofanInputs
from gas_turbine_cycle.turbomachinery import CoolPropAirFlowProperties
from gas_turbine_cycle import propulsion


@pytest.mark.parametrize("reverse", [False, True])
def test_cambered_contour_orientation_is_independent_of_sampling(reverse):
    from xfoil_mac.geometry import inspect_points

    # An asymmetric mesh with many lower-surface samples near maximum camber.
    points = [(1., 0.), (.5, .08), (0., 0.)]
    points += [(i / 100, .045) for i in range(41, 60)] + [(1., 0.)]
    report, ordered = inspect_points(points[::-1] if reverse else points)
    assert report["valid"], report["issues"]
    assert report["reversed"] is reverse
    assert ordered == points
    assert report["thickness_ratio"] == pytest.approx(.035)
    assert report["max_camber"] == pytest.approx(.0625)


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


@pytest.mark.parametrize("model", ["coolprop","cantera"])
@pytest.mark.parametrize("temperature", [300.,1200.])
def test_frozen_nozzle_tiny_head_matches_isentropic_differential(model, temperature):
    backend = (CoolPropAirFlowProperties() if model=="coolprop" else
               combustion.create_default_combustion_backend("ndodecane-reitz"))
    inlet = backend.state_tp("07",temperature_k=temperature,pressure_pa=150000.,kind="total")
    for dp in [1e-3,1e-6,1e-8,math.ulp(inlet.pressure_pa)]:
        ambient = inlet.pressure_pa - dp
        result = propulsion.solve_converging_nozzle(
            inlet,ambient_pressure_pa=ambient,mass_flow_kg_s=1.,isentropic_efficiency=.98,
            properties=backend,nozzle_name="core",outlet_label="7")
        expected = math.sqrt(2*.98*(inlet.pressure_pa-ambient)/inlet.density_kg_per_m3)
        assert result.exit_velocity_m_s == pytest.approx(expected,rel=1e-8,abs=1e-15)
        assert not result.choked and result.pressure_thrust_n==0
        assert result.exit_velocity_m_s*result.exit.density_kg_per_m3*result.exit_area_m2==pytest.approx(1.)


def test_failed_sonic_search_is_not_returned_as_a_choked_solution(monkeypatch):
    backend = CoolPropAirFlowProperties()
    inlet = backend.state_tp("07",temperature_k=490.,pressure_pa=300000.,kind="total")
    monkeypatch.setattr(propulsion, "_ROOT_ITERATIONS", 1)
    with pytest.raises(propulsion.PropulsionError) as caught:
        propulsion.solve_converging_nozzle(
            inlet,ambient_pressure_pa=100000.,mass_flow_kg_s=20.,isentropic_efficiency=.98,
            properties=backend,nozzle_name="core",outlet_label="7")
    assert caught.value.code=="NOZZLE_CRITICAL_PRESSURE_NOT_CONVERGED"


def test_reference_mechanism_cannot_be_replaced_by_launch_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "nDodecane_Reitz.yaml").write_text("incorrect fuel")
    result=burn(1800.)
    assert result.valid
    assert result.fuel_air_ratio == pytest.approx(.04371, abs=1.e-5)


def test_cantera_self_contained_mechanism_in_unicode_path(tmp_path):
    from dataclasses import replace
    from pathlib import Path
    from gas_turbine_cycle.mechanisms import resolve_mechanism
    spec = resolve_mechanism("ndodecane-reitz")
    path = tmp_path/"中文 示例"/"正十二烷.yaml"
    path.parent.mkdir()
    path.write_bytes(Path(spec.input_file).read_bytes())
    local = replace(spec, input_file=str(path))
    gas = combustion._new_solution(local)
    assert (gas.name, gas.n_species, gas.n_reactions) == ("nDodecane_IG",100,553)
    assert (gas.n_species, gas.n_reactions) == (local.expected_species,local.expected_reactions)
    assert combustion.CanteraCombustionBackend(local).state_tp(
        "3",temperature_k=600.,pressure_pa=2e6).temperature_k == pytest.approx(600.)
    with pytest.raises(ValueError,match="Unexpected chemistry"):
        combustion.CanteraCombustionBackend(replace(local,expected_reactions=432))


def test_thermo_fit_check_uses_actual_species_and_preserves_state(tmp_path):
    from aerocalc.config import defaults
    from aerocalc.core import calculate, Run

    backend = combustion.create_default_combustion_backend("ndodecane-reitz")
    before = backend._gas.state.copy()
    assert backend.temperature_extrapolations(300.,"fuel")==[]
    assert backend.temperature_extrapolations(299.,"fuel")==[("c12h26",300.,5000.)]
    assert backend.temperature_extrapolations(1700.)==[]
    assert (backend._gas.state==before).all()
    data = calculate("engine",defaults("engine")|{"fuel_temperature_k":280.},Run(tmp_path))
    rows = data["tables"]["thermo_limits"]
    assert len(rows)==1 and rows[0]["species"]=="c12h26"
    assert rows[0]["fit_min_K"]==300. and rows[0]["temperature_K"]==280.
    assert any("extrapolated" in w for w in data["warnings"])


def test_invalid_design_point_does_not_erase_other_cycles(tmp_path):
    from aerocalc.config import defaults
    from aerocalc.core import calculate, Run, read, write
    p=defaults("cycle") | dict(map=True, inlet_temperature_k=330., pressure_ratio=60.,
                               turbine_inlet_temperature_k=1000.)
    a=calculate("cycle",p,Run(tmp_path))
    assert any("NO_HEAT_ADDITION" in w for w in a["warnings"])
    assert len(a["tables"]["cycle_map"])==441
    assert any(r["valid"] for r in a["tables"]["cycle_map"])
    path=next(tmp_path.glob("brayton-*/5.json"))
    corrupt=read(path)
    corrupt["points"][0]["efficiency_pct"]=230.
    write(path,corrupt)
    b=calculate("cycle",p,Run(tmp_path))
    assert b["resumed"]==420 and b["tables"]==a["tables"]
