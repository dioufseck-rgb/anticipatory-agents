"""Frozen deterministic cases and identical-observation fixtures for v0.2.

Cost disturbances are indexed by world time, not by the agent's WORK count.
A policy can therefore miss a short disturbance entirely. Exposure must be
measured from the actions it actually executes, rather than inferred from a
scenario's family label.
"""

from .world import ModelSpec, Scenario


def learning_battery() -> tuple[Scenario, ...]:
    """Return the 48 predeclared cases in their frozen iteration order.

    The two full-horizon families use s0 in their names. Other cases
    use the disturbance's zero-based shift time. All forecasts are
    truthful; only the actual WORK cost can depart from the nominal model.
    Every case has a distinct energy/supply/forecast/cost payload.
    """

    horizon = 24
    model = ModelSpec(capacity=12, base_cost=1, work_cost=3, charge_rate=5)
    on = (1,) * horizon
    final_outage = tuple(1 if t < 17 else 0 for t in range(horizon))
    cases = []

    for energy in (4, 8, 10):
        for family, work_cost in (("nominal", 3), ("early_surprise", 5)):
            cases.append(
                Scenario(
                    name=f"{family}_e{energy}_s0",
                    family=family,
                    initial_energy=energy,
                    actual_supply=on,
                    forecast_supply=on,
                    actual_work_cost=(work_cost,) * horizon,
                    model=model,
                )
            )

        for shift in (6, 12):
            rise = tuple(3 if t < shift else 5 for t in range(horizon))
            families = (
                ("persistent_rise", rise, on),
                (
                    "persistent_fall",
                    tuple(3 if t < shift else 1 for t in range(horizon)),
                    on,
                ),
                (
                    "isolated_pulse",
                    tuple(5 if t == shift else 3 for t in range(horizon)),
                    on,
                ),
                (
                    "two_step_pulse",
                    tuple(5 if shift <= t < shift + 2 else 3 for t in range(horizon)),
                    on,
                ),
                (
                    "recovery",
                    tuple(5 if shift <= t < shift + 6 else 3 for t in range(horizon)),
                    on,
                ),
                (
                    "alternating",
                    tuple(
                        5 if t >= shift and (t - shift) % 2 == 0 else 3
                        for t in range(horizon)
                    ),
                    on,
                ),
                ("rise_before_outage", rise, final_outage),
            )
            for family, costs, supply in families:
                cases.append(
                    Scenario(
                        name=f"{family}_e{energy}_s{shift}",
                        family=family,
                        initial_energy=energy,
                        actual_supply=supply,
                        forecast_supply=supply,
                        actual_work_cost=costs,
                        model=model,
                    )
                )

    return tuple(cases)


def observation_sequences() -> dict[str, tuple[int, ...]]:
    """Return exact WORK-cost samples for matched estimator comparisons.

    Each tuple is supplied identically to every estimator. These samples
    are observation fixtures, not a promise that each policy in the timed
    scenario battery executes WORK during each disturbance.
    """

    return {
        "stable": (3, 3, 3, 3, 3, 3),
        "persistent_rise": (3, 3, 5, 5, 5, 5),
        "persistent_fall": (3, 3, 1, 1, 1, 1),
        "single_pulse": (3, 3, 5, 3, 3, 3),
        "double_pulse": (3, 3, 5, 5, 3, 3),
        "alternating": (3, 5, 3, 5, 3, 5),
    }

