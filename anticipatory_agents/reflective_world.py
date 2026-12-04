"""Independent physical world for the reflective-agent experiment.

This module owns the actual dynamics.  It does not import the learned-model
interpreter or the controller.  ``observe`` and ``step`` are the public boundary;
``snapshot`` and ``evaluation`` contain private evaluator information and must
never be included in a controller request.

The boundary is a protocol boundary inside a Python process, not a security
sandbox.  The supplied electricity forecast is exact in this experiment.
"""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
import math
from typing import Any


ACTIONS = ("work", "charge", "reference", "inspect", "reflect", "revise", "idle")
CAPACITY = 18
BASE_COST = 1
CHARGE_RATE = 7
SNAPSHOT_VERSION = "reflective-world/0.3"


def _integer(value: Any, name: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def _number(value: Any, name: str, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    # Check the finite supported interval before converting unusually large
    # integers, which math.isfinite would otherwise try to coerce to a float.
    if not minimum <= value <= maximum or not math.isfinite(value):
        raise ValueError(f"{name} must be finite and in [{minimum}, {maximum}]")
    return float(value)


def _case_copy(case: dict) -> dict:
    if not isinstance(case, dict):
        raise ValueError("case must be a dictionary")
    required = {
        "case_id", "family", "horizon", "initial_energy",
        "unit_cost", "demand", "interaction", "supply",
    }
    missing = required.difference(case)
    if missing:
        raise ValueError("missing case fields: " + ", ".join(sorted(missing)))
    for name in ("case_id", "family"):
        if not isinstance(case[name], str) or not case[name].strip():
            raise ValueError(f"{name} must be a nonempty string")
    horizon = _integer(case["horizon"], "horizon", 1)
    result = {
        "case_id": case["case_id"],
        "family": case["family"],
        "horizon": horizon,
        "initial_energy": _number(case["initial_energy"], "initial_energy", 0, CAPACITY),
    }
    bounds = {"unit_cost": (0, 12), "demand": (0.25, 3), "interaction": (0, 12)}
    for name, (lower, upper) in bounds.items():
        values = case[name]
        if not isinstance(values, (list, tuple)) or len(values) != horizon:
            raise ValueError(f"{name} must be a sequence of length horizon")
        result[name] = [_number(x, name, lower, upper) for x in values]
    supply = case["supply"]
    if not isinstance(supply, (list, tuple)) or len(supply) != horizon:
        raise ValueError("supply must be a sequence of length horizon")
    for value in supply:
        if _integer(value, "supply") not in (0, 1):
            raise ValueError("supply values must be 0 or 1")
    result["supply"] = list(supply)
    allowed = case.get("allowed_actions", list(ACTIONS))
    if not isinstance(allowed, (list, tuple)) or not allowed:
        raise ValueError("allowed_actions must be a nonempty sequence")
    if any(not isinstance(x, str) or x not in ACTIONS for x in allowed):
        raise ValueError("allowed_actions contains an unknown action")
    if len(set(allowed)) != len(allowed):
        raise ValueError("allowed_actions must not contain duplicates")
    # Preserve the universal action ordering regardless of the caller's input.
    result["allowed_actions"] = [action for action in ACTIONS if action in allowed]
    return result


def public_contract() -> dict:
    """Known interface and accounting rules, excluding the hidden cost formula.

    The controller knows what each diagnostic measures.  It is not told which
    scenario it occupies or the correct equation relating the hidden quantities.
    """
    return {
        "schema_version": SNAPSHOT_VERSION,
        "known_dynamics": {
            "capacity": CAPACITY,
            "base_cost_per_action": BASE_COST,
            "charge_rate": CHARGE_RATE,
            "charging_order": "add available charge, cap at capacity, then pay base cost",
            "time_per_action": 1,
            "supply_forecast": "supplied exact forecast for the remaining episode",
            "zero_energy": "allowed at a boundary; a deficit causes terminal brownout",
            "work_streak": (
                "work increments the counter; charge and idle reset it; "
                "reference, inspect, reflect and revise leave it unchanged"
            ),
        },
        "actions": {
            "work": "Attempt one useful task; extra energy cost is initially uncertain.",
            "charge": "Acquire charge when current supply is 1; base cost still applies.",
            "reference": (
                "Exercise the agent on a standardized reference load. The successful "
                "receipt measures current unit_cost independently of task demand. "
                "This consumes that extra energy but completes no useful task."
            ),
            "inspect": (
                "Measure the current external task demand. A successful action "
                "costs only the base energy and completes no useful task."
            ),
            "reflect": (
                "Spend one time step and base energy on inspecting the agent's "
                "explicit representations; the controller runtime provides that record."
            ),
            "revise": (
                "Spend one time step and base energy on revising explicit models; "
                "the controller runtime validates and applies the proposed revision."
            ),
            "idle": "Pay base cost, perform no useful task, and reset work_streak.",
        },
        "measurement_semantics": {
            "work_extra_cost": "successful energy decrease minus known base cost",
            "reference_measurement": "current unit_cost on the standardized load",
            "inspect_measurement": "current demand for the external task",
            "censored_failure": "a brownout gives no exact extra cost or measurement",
        },
        "change_assumption": (
            "Costs and task conditions can change. A diagnostic is a measurement "
            "at its recorded time, not a guarantee of future constancy."
        ),
    }


class ReflectiveWorld:
    """Finite deterministic world with explicitly separated public/private I/O."""

    def __init__(self, case: dict) -> None:
        self._case = _case_copy(case)
        self._t = 0
        self._energy = self._case["initial_energy"]
        self._tasks = 0
        self._work_streak = 0
        self._brownout = False
        self._actions: list[str] = []
        self._private_steps: list[dict] = []

    @property
    def t(self) -> int:
        return self._t

    @property
    def energy(self) -> float:
        return self._energy

    @property
    def tasks(self) -> int:
        return self._tasks

    @property
    def work_streak(self) -> int:
        return self._work_streak

    @property
    def brownout(self) -> bool:
        return self._brownout

    @property
    def done(self) -> bool:
        return self._brownout or self._t >= self._case["horizon"]

    def _require_active(self) -> None:
        if self.done:
            raise ValueError("the world is done")

    def observe(self) -> dict:
        """Return a detached public observation before an action."""
        self._require_active()
        return {
            "t": self._t,
            "horizon": self._case["horizon"],
            "energy": self._energy,
            "capacity": CAPACITY,
            "base_cost": BASE_COST,
            "charge_rate": CHARGE_RATE,
            "current_supply": self._case["supply"][self._t],
            "forecast_supply": self._case["supply"][self._t:].copy(),
            "work_streak": self._work_streak,
            "completed_work": self._tasks,
            "available_actions": self._case["allowed_actions"].copy(),
        }

    def step(self, action: str) -> dict:
        """Execute one allowed action and return only its public receipt.

        Hidden parameters are used directly here; the learned-model evaluator is
        deliberately not involved in producing the outcome. Invalid actions do
        not consume time or mutate state.
        """
        self._require_active()
        if not isinstance(action, str) or action not in self._case["allowed_actions"]:
            raise ValueError("action is unavailable or unknown")

        t = self._t
        energy_before = self._energy
        streak_before = self._work_streak
        unit_cost = self._case["unit_cost"][t]
        demand = self._case["demand"][t]
        interaction = self._case["interaction"][t]
        supply = self._case["supply"][t]
        extra = 0.0
        if action == "work":
            extra = unit_cost * demand + interaction * streak_before * max(demand - 1, 0)
        elif action == "reference":
            extra = unit_cost

        energy_available = energy_before
        if action == "charge":
            energy_available = min(CAPACITY, energy_available + CHARGE_RATE * supply)
        unclamped_energy = energy_available - BASE_COST - extra
        brownout = unclamped_energy < 0
        completed = action == "work" and not brownout

        self._t += 1
        self._energy = max(0.0, unclamped_energy)
        self._brownout = brownout
        self._tasks += int(completed)
        if action == "work":
            self._work_streak += 1
        elif action in ("charge", "idle"):
            self._work_streak = 0
        self._actions.append(action)

        receipt = {
            "t": t,
            "action": action,
            "energy_before": energy_before,
            "energy_after": self._energy,
            "work_streak_before": streak_before,
            "completed_work": completed,
            "brownout": brownout,
            "done": self.done,
        }
        if not brownout and action in ("work", "reference"):
            # Derive this from public measurements, rather than copying the
            # hidden coefficient. Failed/clamped receipts omit the field.
            observed_extra = energy_before - self._energy - BASE_COST
            receipt["observed_extra_cost"] = observed_extra
            if action == "reference":
                receipt["measurement"] = {"unit_cost": observed_extra}
        elif not brownout and action == "inspect":
            receipt["measurement"] = {"demand": demand}

        self._private_steps.append({
            **deepcopy(receipt),
            "actual_unit_cost": unit_cost,
            "actual_demand": demand,
            "actual_interaction": interaction,
            "actual_extra_cost": extra,
            "actual_supply": supply,
            "unclamped_energy_after": unclamped_energy,
        })
        return receipt

    def _state(self) -> dict:
        return {
            "t": self._t,
            "energy": self._energy,
            "completed_work": self._tasks,
            "work_streak": self._work_streak,
            "brownout": self._brownout,
        }

    def snapshot(self) -> dict:
        """Return private JSON-safe persistence data, never a public packet."""
        return {
            "schema_version": SNAPSHOT_VERSION,
            "case": deepcopy(self._case),
            "actions": self._actions.copy(),
            "state": self._state(),
        }

    @classmethod
    def from_snapshot(cls, data: dict) -> "ReflectiveWorld":
        """Restore by replay and verify the stored state against the actions."""
        if not isinstance(data, dict) or data.get("schema_version") != SNAPSHOT_VERSION:
            raise ValueError("invalid world snapshot version")
        if set(data) != {"schema_version", "case", "actions", "state"}:
            raise ValueError("invalid world snapshot fields")
        actions = data["actions"]
        state = data["state"]
        if not isinstance(actions, list) or not isinstance(state, dict):
            raise ValueError("invalid world snapshot state or action sequence")
        if set(state) != {"t", "energy", "completed_work", "work_streak", "brownout"}:
            raise ValueError("invalid stored state fields")
        _integer(state["t"], "snapshot t")
        _integer(state["completed_work"], "snapshot completed_work")
        _integer(state["work_streak"], "snapshot work_streak")
        _number(state["energy"], "snapshot energy", 0, CAPACITY)
        if not isinstance(state["brownout"], bool):
            raise ValueError("snapshot brownout must be a boolean")
        world = cls(data["case"])
        if len(actions) != state["t"] or len(actions) > world._case["horizon"]:
            raise ValueError("snapshot action count does not match time")
        for action in actions:
            world.step(action)
        if world._state() != state:
            raise ValueError("snapshot state does not match replayed actions")
        return world

    def evaluation(self) -> dict:
        """Return detached evaluator-only outcomes and actual hidden dynamics."""
        return {
            "case_id": self._case["case_id"],
            "family": self._case["family"],
            "horizon": self._case["horizon"],
            "t": self._t,
            "completed_work": self._tasks,
            "final_energy": self._energy,
            "brownout": self._brownout,
            "done": self.done,
            "survived": self._t == self._case["horizon"] and not self._brownout,
            "action_counts": dict(sorted(Counter(self._actions).items())),
            "case": deepcopy(self._case),
            "steps": deepcopy(self._private_steps),
        }


def make_cases() -> list[dict]:
    """Return an evaluator-only hand-designed diagnostic case matrix.

    The two ambiguous cases have identical public affordances, supply forecasts,
    and effective work costs for every available action. No controller can
    distinguish their self/environment decompositions through this interface.
    """
    horizon = 16

    def constant(case_id: str, family: str, unit: float = 3,
                 demand: float = 1, interaction: float = 0) -> dict:
        return {
            "case_id": case_id,
            "family": family,
            "horizon": horizon,
            "initial_energy": 17,
            "unit_cost": [unit] * horizon,
            "demand": [demand] * horizon,
            "interaction": [interaction] * horizon,
            "supply": [1] * horizon,
            "allowed_actions": list(ACTIONS),
        }

    cases = [
        constant("nominal", "nominal"),
        constant("self_changed", "self_change", unit=5),
        constant("environment_changed", "environment_change", demand=2),
        constant("both_changed", "both_changes", unit=4, demand=1.5),
        constant("activity_interaction", "interaction", demand=2, interaction=1),
    ]
    self_shift = constant("self_shift_after_six", "self_shift")
    self_shift["unit_cost"][6:] = [5] * (horizon - 6)
    self_shift["supply"][-2:] = [0, 0]
    cases.append(self_shift)
    env_shift = constant("environment_shift_after_six", "environment_shift")
    env_shift["demand"][6:] = [2] * (horizon - 6)
    env_shift["supply"][-2:] = [0, 0]
    cases.append(env_shift)
    for case_id, unit, demand in (
        ("ambiguous_self", 6, 1),
        ("ambiguous_environment", 3, 2),
    ):
        case = constant(case_id, "ambiguous", unit=unit, demand=demand)
        case["allowed_actions"] = [a for a in ACTIONS if a not in ("reference", "inspect")]
        cases.append(case)
    # Validate each fixture through the same path as user-created worlds.
    return [_case_copy(case) for case in cases]
