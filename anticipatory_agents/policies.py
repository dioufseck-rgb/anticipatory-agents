"""Controllers receive observations, never the environment or its hidden schedule."""

from dataclasses import dataclass
from functools import lru_cache

from .world import Action, ModelSpec, Observation, transition


@dataclass(frozen=True)
class PlannedStep:
    t: int
    action: str
    energy_after: int
    tasks: int
    brownout: bool


@dataclass(frozen=True)
class Decision:
    action: Action
    rationale: str
    predicted_energy_after: int
    predicted_brownout: bool
    # survival, successful steps, tasks, final energy
    score: tuple[int, int, int, int] | None = None
    plan: tuple[PlannedStep, ...] = ()
    model_states: int = 0


@dataclass(frozen=True)
class ReactivePolicy:
    model: ModelSpec
    threshold: int = 4
    name: str = "reactive"

    def decide(self, observation: Observation) -> Decision:
        if observation.energy >= self.threshold:
            action = Action.WORK
        elif observation.current_supply:
            action = Action.CHARGE
        else:
            action = Action.IDLE
        # This one-step estimate is logged only. It does not select the action.
        expected = transition(observation.energy, action, observation.current_supply,
                              self.model.work_cost, self.model)
        return Decision(action, f"Current energy threshold {self.threshold}; current supply only.",
                        expected.energy, expected.brownout)


@dataclass(frozen=True)
class AnticipatoryPolicy:
    model: ModelSpec
    use_forecast: bool = True
    name: str = "anticipatory_forecast"

    def decide(self, observation: Observation) -> Decision:
        remaining = observation.horizon - observation.t
        if remaining <= 0 or len(observation.forecast_supply) != remaining:
            raise ValueError("An observation must describe a nonempty remaining horizon")
        supply = (observation.forecast_supply if self.use_forecast
                  else (observation.current_supply,) * remaining)
        actions = (Action.WORK, Action.CHARGE, Action.IDLE)

        @lru_cache(maxsize=None)
        def solve(offset: int, energy: int):
            if offset == remaining:
                return (1, 0, 0, energy), ()
            best_score = None
            best_plan = ()
            for action in actions:
                outcome = transition(energy, action, supply[offset], self.model.work_cost, self.model)
                step = PlannedStep(observation.t + offset, action.value, outcome.energy,
                                   outcome.tasks, outcome.brownout)
                if outcome.brownout:
                    score, plan = (0, 0, 0, 0), (step,)
                else:
                    tail, tail_plan = solve(offset + 1, outcome.energy)
                    score = (tail[0], 1 + tail[1], outcome.tasks + tail[2], tail[3])
                    plan = (step,) + tail_plan
                # Stable ties prefer work, then charge, then idle.
                if best_score is None or score > best_score:
                    best_score, best_plan = score, plan
            return best_score, best_plan

        score, plan = solve(0, observation.energy)
        first = plan[0]
        channel = "public supply forecast" if self.use_forecast else "current supply extrapolated"
        return Decision(Action(first.action), f"Forward model over {remaining} steps; {channel}.",
                        first.energy_after, first.brownout, score, plan, solve.cache_info().currsize)


def policies(model: ModelSpec):
    return (
        ReactivePolicy(model, 4, "reactive"),
        ReactivePolicy(model, 8, "reactive_conservative"),
        AnticipatoryPolicy(model, False, "anticipatory_persistence"),
        AnticipatoryPolicy(model, True, "anticipatory_forecast"),
    )
