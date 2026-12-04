"""Finite-horizon demand-driven battery planning on a bounded SoC grid.

Only the supplied forecast enters this module. Future trace rows and the actual
world transition function are unavailable here. The planner imports physical
constants and the declared tariff, but implements its own transition and cost
calculation instead of calling the simulator.
"""

from __future__ import annotations

import math

from .energy_world import EnergyConfig, tariff


TOLERANCE = 1e-9


def _number(value: object, name: str, minimum: float = 0,
            maximum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{name} must be finite") from exc
    if not math.isfinite(result) or result < minimum:
        raise ValueError(f"{name} must be finite and at least {minimum}")
    if maximum is not None and result > maximum:
        raise ValueError(f"{name} must be at most {maximum}")
    return result


def _states(config: EnergyConfig) -> list[float]:
    result = [round(i * config.state_step_kwh, 12)
              for i in range(int(math.floor(config.capacity_kwh / config.state_step_kwh)) + 1)]
    if not math.isclose(result[-1], config.capacity_kwh, abs_tol=1e-10, rel_tol=0):
        result.append(config.capacity_kwh)
    else:
        result[-1] = config.capacity_kwh
    return result


def _transition_cost(before: float, after: float, load: float, hour: int,
                     config: EnergyConfig) -> float | None:
    delta = after - before
    if delta >= 0:
        charge = delta / config.charge_efficiency
        discharge = 0.0
        if charge > config.power_kw + TOLERANCE:
            return None
    else:
        charge = 0.0
        discharge = -delta * config.discharge_efficiency
        if discharge > config.power_kw + TOLERANCE or discharge > load + TOLERANCE:
            return None
    imported = max(0.0, load + charge - discharge)
    return (tariff(hour) * imported
            + config.exceedance_price * max(0.0, imported - config.grid_soft_limit_kw)
            + config.throughput_price * (charge + discharge))


def plan_day(forecast: list[float], start_soc: float,
             config: EnergyConfig | None = None, terminal_soc: float | None = None,
             start_hour: int = 0) -> dict:
    """Return a minimum-cost grid-feasible plan for 1–24 forecast hours.

    This is exact on the stated SoC grid, not a continuous-control optimum.
    The first transition begins at the exact actual SoC even if it is off-grid.
    Every subsequent state lies on the grid, and the terminal target is a lower
    bound. A physically unreachable grid target raises ValueError.
    """
    config = EnergyConfig() if config is None else config
    if not isinstance(config, EnergyConfig):
        raise ValueError("config must be an EnergyConfig")
    if not isinstance(forecast, (list, tuple)) or not 1 <= len(forecast) <= 24:
        raise ValueError("forecast must contain from 1 through 24 hourly loads")
    loads = [_number(value, "forecast load") for value in forecast]
    initial = _number(start_soc, "start_soc", maximum=config.capacity_kwh)
    target = _number(config.terminal_soc_kwh if terminal_soc is None else terminal_soc,
                     "terminal_soc", maximum=config.capacity_kwh)
    tariff(start_hour)
    grid = _states(config)
    horizon = len(loads)
    count = len(grid)
    future = [0.0 if state + TOLERANCE >= target else math.inf for state in grid]
    policy: dict[int, list[int | None]] = {}

    # The first hour is treated separately, because initial SoC need not be on
    # the grid after a previous forecast-mismatched execution.
    for time in range(horizon - 1, 0, -1):
        hour = (start_hour + time) % 24
        current = [math.inf] * count
        choices: list[int | None] = [None] * count
        for i, before in enumerate(grid):
            for j, after in enumerate(grid):
                if not math.isfinite(future[j]):
                    continue
                immediate = _transition_cost(before, after, loads[time], hour, config)
                if immediate is None:
                    continue
                cost = immediate + future[j]
                if cost < current[i] - 1e-12:
                    current[i], choices[i] = cost, j
        future = current
        policy[time] = choices

    best = math.inf
    next_index = None
    for j, after in enumerate(grid):
        if not math.isfinite(future[j]):
            continue
        immediate = _transition_cost(initial, after, loads[0], start_hour, config)
        if immediate is None:
            continue
        candidate = immediate + future[j]
        if candidate < best - 1e-12:
            best, next_index = candidate, j
    if next_index is None:
        raise ValueError("terminal target is unreachable on the selected SoC grid")

    actions = [grid[next_index] - initial]
    states = [initial, grid[next_index]]
    for time in range(1, horizon):
        chosen = policy[time][next_index]
        if chosen is None:
            raise RuntimeError("dynamic-programming policy has an unreachable continuation")
        actions.append(grid[chosen] - grid[next_index])
        states.append(grid[chosen])
        next_index = chosen

    return {
        "actions_delta_kwh": actions,
        "predicted_cost": best,
        "predicted_end_soc_kwh": states[-1],
        "forecast": loads,
        "predicted_soc_kwh": states,
        "start_soc_kwh": initial,
        "terminal_target_kwh": target,
        "state_step_kwh": config.state_step_kwh,
        "optimality_scope": "minimum cost on the declared state-of-charge grid",
    }
