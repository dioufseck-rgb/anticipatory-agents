"""A deterministic energy-constrained world with a narrow observation boundary.

The environment owns the actual future. Agents receive only :class:`Observation`
objects, which contain the current state and the supplied forecast. The pure
``transition`` function can also be used by an agent's internal model.
"""

from dataclasses import dataclass, field
from enum import Enum


def _require_integer(name: str, value: int, *, minimum: int = 0) -> None:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{name} must be an integer greater than or equal to {minimum}")


@dataclass(frozen=True)
class ModelSpec:
    """The energy dynamics assumed by an agent and shared with the world."""

    capacity: int = 12
    base_cost: int = 1
    work_cost: int = 3
    charge_rate: int = 5

    def __post_init__(self) -> None:
        _require_integer("capacity", self.capacity, minimum=1)
        _require_integer("base_cost", self.base_cost)
        _require_integer("work_cost", self.work_cost)
        _require_integer("charge_rate", self.charge_rate)


@dataclass(frozen=True)
class Scenario:
    """A finite world and a forecast that may disagree with that world.

    ``actual_work_cost`` may differ from ``model.work_cost``. It is used only by
    the environment, allowing experiments with an incorrect internal model.
    """

    name: str
    family: str
    initial_energy: int
    actual_supply: tuple[int, ...]
    forecast_supply: tuple[int, ...]
    actual_work_cost: tuple[int, ...]
    model: ModelSpec = field(default_factory=ModelSpec)

    def __post_init__(self) -> None:
        if not isinstance(self.model, ModelSpec):
            raise ValueError("model must be a ModelSpec")
        # Freeze sequence inputs as well as the dataclass's field bindings.
        for name in ("actual_supply", "forecast_supply", "actual_work_cost"):
            try:
                values = tuple(getattr(self, name))
            except TypeError as error:
                raise ValueError(f"{name} must be a sequence of integers") from error
            object.__setattr__(self, name, values)

        if not self.actual_supply:
            raise ValueError("scenario arrays must have a nonzero length")
        if not (
            len(self.actual_supply)
            == len(self.forecast_supply)
            == len(self.actual_work_cost)
        ):
            raise ValueError("scenario arrays must have the same length")

        _require_integer("initial_energy", self.initial_energy)
        if self.initial_energy > self.model.capacity:
            raise ValueError("initial_energy must not exceed capacity")

        for name in ("actual_supply", "forecast_supply"):
            for value in getattr(self, name):
                _require_integer(name, value)
                if value not in (0, 1):
                    raise ValueError(f"{name} values must be 0 or 1")
        for value in self.actual_work_cost:
            _require_integer("actual_work_cost", value)

    @property
    def horizon(self) -> int:
        return len(self.actual_supply)


class Action(str, Enum):
    WORK = "work"
    CHARGE = "charge"
    IDLE = "idle"


@dataclass(frozen=True)
class Observation:
    """Information available to an agent immediately before choosing an action.

    ``horizon`` is the total scenario length. ``forecast_supply`` starts at
    ``t`` and therefore has length ``horizon - t``; its first element is always
    the observed current supply. Actual future supply and actual work costs
    are deliberately absent.
    """

    t: int
    horizon: int
    energy: int
    current_supply: int
    forecast_supply: tuple[int, ...]


@dataclass(frozen=True)
class Outcome:
    energy: int
    tasks: int
    brownout: bool


def transition(
    energy: int,
    action: Action,
    supply: int,
    work_cost: int,
    model: ModelSpec,
) -> Outcome:
    """Apply one action without mutating any input.

    Charging is capped before the base energy cost is paid. A work action
    completes a task only if both its work cost and the base cost can be paid.
    Finishing at exactly zero energy is successful; going below zero causes a
    brownout and completes no task.
    """

    _require_integer("energy", energy)
    if energy > model.capacity:
        raise ValueError("energy must not exceed capacity")
    _require_integer("supply", supply)
    if supply not in (0, 1):
        raise ValueError("supply must be 0 or 1")
    _require_integer("work_cost", work_cost)
    try:
        action = Action(action)
    except (TypeError, ValueError) as error:
        raise ValueError("action must be work, charge, or idle") from error

    if action is Action.CHARGE:
        energy = min(model.capacity, energy + model.charge_rate * supply)
    energy -= model.base_cost
    if action is Action.WORK:
        energy -= work_cost

    if energy < 0:
        return Outcome(energy=0, tasks=0, brownout=True)
    return Outcome(energy=energy, tasks=int(action is Action.WORK), brownout=False)


@dataclass(frozen=True)
class StepResult:
    """Experiment trace for an action; this is not an agent observation.

    ``t`` is the zero-based index of the action just taken. ``done`` describes
    the state after the action.
    """

    t: int
    action: Action
    energy_before: int
    energy_after: int
    supply: int
    work_cost: int
    tasks: int
    brownout: bool
    done: bool


class Environment:
    """Execute a scenario one action at a time, stopping on horizon or failure."""

    def __init__(self, scenario: Scenario) -> None:
        self._scenario = scenario
        self._t = 0
        self._energy = scenario.initial_energy
        self._tasks = 0
        self._brownout = False

    @property
    def t(self) -> int:
        return self._t

    @property
    def energy(self) -> int:
        return self._energy

    @property
    def tasks(self) -> int:
        return self._tasks

    @property
    def brownout(self) -> bool:
        return self._brownout

    @property
    def done(self) -> bool:
        return self._brownout or self._t == self._scenario.horizon

    def _require_active(self) -> None:
        if self.done:
            raise ValueError("the environment is done")

    def observe(self) -> Observation:
        self._require_active()
        scenario = self._scenario
        current_supply = scenario.actual_supply[self._t]
        forecast = (current_supply,) + scenario.forecast_supply[self._t + 1 :]
        return Observation(
            t=self._t,
            horizon=scenario.horizon,
            energy=self._energy,
            current_supply=current_supply,
            forecast_supply=forecast,
        )

    def step(self, action: Action) -> StepResult:
        self._require_active()
        scenario = self._scenario
        t = self._t
        energy_before = self._energy
        supply = scenario.actual_supply[t]
        work_cost = scenario.actual_work_cost[t]
        outcome = transition(energy_before, action, supply, work_cost, scenario.model)

        self._t += 1
        self._energy = outcome.energy
        self._tasks += outcome.tasks
        self._brownout = outcome.brownout

        return StepResult(
            t=t,
            action=Action(action),
            energy_before=energy_before,
            energy_after=outcome.energy,
            supply=supply,
            work_cost=work_cost,
            tasks=outcome.tasks,
            brownout=outcome.brownout,
            done=self.done,
        )
