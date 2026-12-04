"""Predetermined diagnostic cases; no sampled training set or fitted parameters."""

from .world import ModelSpec, Scenario


def battery() -> tuple[Scenario, ...]:
    model = ModelSpec()
    horizon = 24
    on = (1,) * horizon
    costs = (model.work_cost,) * horizon
    cases = []
    for energy in (6, 8, 10):
        cases.append(Scenario(f"steady_e{energy}", "steady", energy, on, on, costs, model))
        for start, duration in ((6, 6), (10, 8)):
            outage = tuple(0 if start <= t < start + duration else 1 for t in range(horizon))
            suffix = f"e{energy}_s{start}_d{duration}"
            cases.append(Scenario(f"announced_{suffix}", "announced_outage", energy,
                                  outage, outage, costs, model))
            cases.append(Scenario(f"false_alarm_{suffix}", "false_alarm", energy,
                                  on, outage, costs, model))
            cases.append(Scenario(f"unannounced_{suffix}", "unannounced_outage", energy,
                                  outage, on, costs, model))
            shifted = tuple(model.work_cost if t < start else 5 for t in range(horizon))
            cases.append(Scenario(f"cost_shift_e{energy}_s{start}", "work_cost_shift", energy,
                                  on, on, shifted, model))
    return tuple(cases)
