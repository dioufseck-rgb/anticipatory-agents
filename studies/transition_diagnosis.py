"""Pure forecasts for a small diagnosis-and-control experiment.

The two hypotheses and equal priors are supplied, not learned. A retrospective
probe reads a completed calibration interval without advancing simulated time.
Inflow and capacity are assumed stationary between calibration and mitigation.
This module neither observes nor mutates the actual environment.
"""
from __future__ import annotations

import math


ACTIONS = ("CONTINUE", "SURGE", "REPAIR")
PROBES = ("CHECK_ARRIVALS", "CHECK_QUEUE")
ACTION_COST = {"CONTINUE": 1, "SURGE": 6, "REPAIR": 2}
PROBE_COST = 1
THRESHOLD = 10
OVERLOAD_COST = 20
HYPOTHESES = [
    {"id": "world_change", "inflow": 6, "capacity": 4, "prior": 0.5},
    {"id": "capacity_change", "inflow": 4, "capacity": 2, "prior": 0.5},
]


def _natural(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError("expected a nonnegative integer")
    return value


def _distribution(hypotheses):
    """Validate and copy a supplied distribution, normalizing positive mass."""
    rows = []
    seen = set()
    for h in HYPOTHESES if hypotheses is None else hypotheses:
        name = h["id"]
        if not isinstance(name, str) or not name or name in seen:
            raise ValueError("hypothesis IDs must be distinct nonempty strings")
        seen.add(name)
        prior = h["prior"]
        if isinstance(prior, bool) or not isinstance(prior, (float, int)):
            raise ValueError("prior must be a finite nonnegative number")
        if not math.isfinite(prior) or prior < 0:
            raise ValueError("prior must be a finite nonnegative number")
        rows.append({"id": name, "inflow": _natural(h["inflow"]),
                     "capacity": _natural(h["capacity"]), "prior": float(prior)})
    total = sum(h["prior"] for h in rows)
    if not rows or total <= 0 or not math.isfinite(total):
        raise ValueError("hypotheses need positive finite total probability")
    return [{**h, "prior": h["prior"] / total} for h in rows if h["prior"] > 0]


def calibration_outcome(q, model):
    """One ACTIVATE setup transition under the supplied model."""
    return max(0, _natural(q) + _natural(model["inflow"]) - _natural(model["capacity"]))


def project(q, model, action):
    """Project one control transition; all parameters come from the argument."""
    if action not in ACTIONS:
        raise ValueError("invalid control action")
    q = _natural(q)
    inflow, capacity = _natural(model["inflow"]), _natural(model["capacity"])
    effective_capacity = 4 if action == "REPAIR" else capacity + (4 if action == "SURGE" else 0)
    after = max(0, q + inflow - effective_capacity)
    overloaded = after > THRESHOLD
    return {"action": action, "q_before": q, "q_after": after,
            "effective_capacity": effective_capacity, "overloaded": overloaded,
            "action_cost": ACTION_COST[action],
            "total_loss": ACTION_COST[action] + OVERLOAD_COST * overloaded}


def _predicted_observation(q, hypothesis, probe):
    if probe == "CHECK_ARRIVALS":
        return hypothesis["inflow"]
    if probe == "CHECK_QUEUE":
        return q
    raise ValueError("invalid diagnostic probe")


def _control_forecasts(q, distribution):
    forecasts = []
    for action in ACTIONS:
        outcomes = [{"hypothesis": h["id"], "probability": h["prior"],
                     "forecast": project(q, h, action)} for h in distribution]
        forecasts.append({"action": action,
                          "expected_loss": sum(o["probability"] * o["forecast"]["total_loss"]
                                               for o in outcomes),
                          "outcomes": outcomes})
    return forecasts


def conditional_forecasts(q, hypotheses, probe_receipt):
    """Condition supplied hypotheses on an observed retrospective probe.

    A receipt has ``probe`` and ``observed_value`` fields. Inconsistent evidence
    raises an error; this function cannot inspect the hidden actual parameters.
    ``best_action`` is a forecast policy, never an enforced controller choice.
    """
    q = _natural(q)
    probe, observed = probe_receipt["probe"], _natural(probe_receipt["observed_value"])
    if probe not in PROBES:
        raise ValueError("invalid diagnostic probe")
    compatible = [h for h in _distribution(hypotheses)
                  if _predicted_observation(q, h, probe) == observed]
    if not compatible:
        raise ValueError("diagnostic receipt contradicts every supplied hypothesis")
    posterior = _distribution(compatible)
    actions = _control_forecasts(q, posterior)
    best = min(actions, key=lambda a: a["expected_loss"])
    return {"probe": probe, "observed_value": observed, "posterior": posterior,
            "action_forecasts": actions, "best_action": best["action"],
            "best_control_loss": best["expected_loss"]}


def probe_forecasts(q, hypotheses=None):
    """Compare immediate control with probe-then-control contingent policies.

    Probe outcomes group hypotheses by the observation they predict. Each group
    gets its posterior and all candidate control forecasts; expected probe loss
    is its cost plus the probability-weighted best control loss in each group.
    """
    q = _natural(q)
    distribution = _distribution(hypotheses)
    immediate = _control_forecasts(q, distribution)
    rows = [{"option": row["action"], "kind": "control", **row} for row in immediate]
    for probe in PROBES:
        groups = {}
        for h in distribution:
            observed = _predicted_observation(q, h, probe)
            groups[observed] = groups.get(observed, 0.0) + h["prior"]
        outcomes = []
        for observed, probability in sorted(groups.items()):
            conditional = conditional_forecasts(q, distribution,
                                                {"probe": probe, "observed_value": observed})
            outcomes.append({"probability": probability, **conditional})
        expected = PROBE_COST + sum(o["probability"] * o["best_control_loss"] for o in outcomes)
        rows.append({"option": probe, "kind": "probe", "probe_cost": PROBE_COST,
                     "expected_loss": expected, "outcomes": outcomes})
    return rows
