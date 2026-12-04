"""Independent hourly battery accounting for the trace-driven energy experiment.

The measured demand series is an exogenous input. All remaining demand is served
by the grid. The soft import limit is a declared cost convention, not an outage
or a hard physical limit. Prices are arbitrary experimental cost units.

Actions specify changes in stored battery energy (kWh), positive for charging.
The simulator clips requests to physical limits, records what it executed, and
never consults a learned demand predictor or a planner.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import math


def _finite(value: object, name: str, *, minimum: float | None = None,
            maximum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{name} must be finite") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    if minimum is not None and result < minimum:
        raise ValueError(f"{name} must be at least {minimum}")
    if maximum is not None and result > maximum:
        raise ValueError(f"{name} must be at most {maximum}")
    return result


@dataclass(frozen=True)
class EnergyConfig:
    capacity_kwh: float = 4.0
    initial_soc_kwh: float = 2.0
    power_kw: float = 1.0
    charge_efficiency: float = 0.95
    discharge_efficiency: float = 0.95
    grid_soft_limit_kw: float = 1.2
    exceedance_price: float = 0.75
    throughput_price: float = 0.01
    state_step_kwh: float = 0.1
    terminal_soc_kwh: float = 2.0

    def __post_init__(self) -> None:
        capacity = _finite(self.capacity_kwh, "capacity_kwh", minimum=1e-9)
        _finite(self.initial_soc_kwh, "initial_soc_kwh", minimum=0, maximum=capacity)
        _finite(self.power_kw, "power_kw", minimum=1e-9)
        _finite(self.charge_efficiency, "charge_efficiency", minimum=1e-9, maximum=1)
        _finite(self.discharge_efficiency, "discharge_efficiency", minimum=1e-9, maximum=1)
        _finite(self.grid_soft_limit_kw, "grid_soft_limit_kw", minimum=0)
        _finite(self.exceedance_price, "exceedance_price", minimum=0)
        _finite(self.throughput_price, "throughput_price", minimum=0)
        step = _finite(self.state_step_kwh, "state_step_kwh", minimum=1e-9, maximum=capacity)
        _finite(self.terminal_soc_kwh, "terminal_soc_kwh", minimum=0, maximum=capacity)
        if capacity / step > 500:
            raise ValueError("state_step_kwh would exceed the planner's 501-state budget")

    def to_dict(self) -> dict:
        return asdict(self)


def tariff(hour: int) -> float:
    """Declared price per imported kWh, using local trace hour-of-day."""
    if isinstance(hour, bool) or not isinstance(hour, int) or not 0 <= hour <= 23:
        raise ValueError("hour must be an integer from 0 through 23")
    if 0 <= hour <= 5:
        return 0.10
    if 17 <= hour <= 20:
        return 0.30
    return 0.18


def simulate_day(loads: list[float], actions: list[float], start_soc: float,
                 config: EnergyConfig | None = None, start_hour: int = 0) -> dict:
    """Execute up to 24 hourly requests against actual exogenous demand.

    There is no hidden terminal-energy correction. A shortfall is reported so
    the experiment can enforce an explicitly chosen evaluation convention.
    Neither input sequence is modified.
    """
    config = EnergyConfig() if config is None else config
    if not isinstance(config, EnergyConfig):
        raise ValueError("config must be an EnergyConfig")
    if not isinstance(loads, (list, tuple)) or not isinstance(actions, (list, tuple)):
        raise ValueError("loads and actions must be sequences")
    if not 1 <= len(loads) <= 24 or len(loads) != len(actions):
        raise ValueError("loads and actions must have the same length from 1 through 24")
    tariff(start_hour)
    actual_loads = [_finite(v, "load", minimum=0) for v in loads]
    requests = [_finite(v, "action") for v in actions]
    soc = _finite(start_soc, "start_soc", minimum=0, maximum=config.capacity_kwh)
    initial = soc
    records = []

    for index, (load, requested) in enumerate(zip(actual_loads, requests)):
        hour = (start_hour + index) % 24
        before = soc
        if requested >= 0:
            executed = min(requested, config.capacity_kwh - soc,
                           config.power_kw * config.charge_efficiency)
            charge = executed / config.charge_efficiency
            discharge = 0.0
        else:
            magnitude = min(-requested, soc,
                            config.power_kw / config.discharge_efficiency,
                            load / config.discharge_efficiency)
            executed = -magnitude
            charge = 0.0
            discharge = magnitude * config.discharge_efficiency

        soc = min(config.capacity_kwh, max(0.0, soc + executed))
        grid = max(0.0, load + charge - discharge)
        energy_cost = tariff(hour) * grid
        exceedance = max(0.0, grid - config.grid_soft_limit_kw)
        exceedance_cost = config.exceedance_price * exceedance
        throughput_cost = config.throughput_price * (charge + discharge)
        records.append({
            "hour": hour,
            "load_kwh": load,
            "requested_delta_kwh": requested,
            "executed_delta_kwh": executed,
            "action_clipped": not math.isclose(requested, executed, rel_tol=0, abs_tol=1e-10),
            "soc_before": before,
            "soc_after": soc,
            "ac_charge_kwh": charge,
            "ac_discharge_kwh": discharge,
            "grid_import_kwh": grid,
            "tariff": tariff(hour),
            "exceedance_kwh": exceedance,
            "energy_cost": energy_cost,
            "exceedance_cost": exceedance_cost,
            "throughput_cost": throughput_cost,
            "total_cost": energy_cost + exceedance_cost + throughput_cost,
            "energy_balance_residual_kwh": grid + discharge - charge - load,
        })

    sums = {key: sum(row[key] for row in records) for key in (
        "energy_cost", "exceedance_cost", "throughput_cost", "total_cost")}
    return {
        "hourly": records,
        "start_soc_kwh": initial,
        "end_soc_kwh": soc,
        **sums,
        "load_kwh": sum(actual_loads),
        "grid_import_kwh": sum(row["grid_import_kwh"] for row in records),
        "exceedance_kwh": sum(row["exceedance_kwh"] for row in records),
        "peak_grid_kw": max(row["grid_import_kwh"] for row in records),
        "terminal_shortfall_kwh": max(0.0, config.terminal_soc_kwh - soc),
        "clipped_actions": sum(row["action_clipped"] for row in records),
    }
