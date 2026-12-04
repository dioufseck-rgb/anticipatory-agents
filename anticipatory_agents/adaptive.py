"""Receipt-bound cost learning and planning under an identical WORK constraint.

The world supplies only public observations and action receipts. Every decision
uses the accepted cost estimate that existed before its action; a pending cost
candidate does not enter the planner. The reserve constrains every simulated
WORK state, rather than overriding the first action of an unconstrained plan.
"""

from dataclasses import dataclass, field, replace
from functools import lru_cache

from .cost_model import PublicReceipt, WorkCostEstimator
from .policies import Decision, PlannedStep
from .world import Action, ModelSpec, Observation, transition


def _integer(value: object, *, minimum: int = 0) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= minimum


@dataclass(frozen=True)
class AdaptiveDecision(Decision):
    """A prospective decision together with its then-current model state.

    ``work_actions_pruned`` counts excluded WORK alternatives across distinct
    nonterminal states evaluated by the memoized search, not executed actions.
    Forced interventions have no search and therefore report zero pruned actions.
    """

    model_snapshot: dict = field(default_factory=dict)
    reserve_energy: int = 0
    work_actions_pruned: int = 0
    work_enabled: bool = True


class AdaptivePolicy:
    """An episode-local planner with a supplied or learned WORK-cost estimate.

    ``reserve_upper`` sets the common action constraint independently of the
    estimator's supplied support of 1 through 7. ``None`` removes that reserve
    for the diagnostic ablation; it does not change the learning rule or support.
    Invalid measured outputs permanently disable planned WORK. A forced action
    is explicitly exempt from this constraint and is logged as an intervention.

    Every selected or forced action must receive exactly one matching receipt
    before another action is selected. A new instance starts at time zero and
    must be created for every episode.
    """

    def __init__(
        self,
        model: ModelSpec,
        name: str,
        learn: bool = True,
        confirmations: int = 2,
        reserve_upper: int | None = 7,
    ) -> None:
        if not isinstance(model, ModelSpec):
            raise ValueError("model must be a ModelSpec")
        if not isinstance(name, str) or not name:
            raise ValueError("name must be a nonempty string")
        if not isinstance(learn, bool):
            raise ValueError("learn must be a boolean")
        if reserve_upper is not None and not _integer(reserve_upper):
            raise ValueError("reserve_upper must be a nonnegative integer or None")

        self.name = name
        self.model = model
        self.learning_enabled = learn
        self.reserve_energy = 0 if reserve_upper is None else model.base_cost + reserve_upper
        self.estimator = WorkCostEstimator(
            initial_cost=model.work_cost,
            base_cost=model.base_cost,
            confirmations=confirmations,
        )
        self._next_t = 0
        self._horizon: int | None = None
        self._pending_action: tuple[int, Action, int] | None = None
        self._terminal = False

    def snapshot(self) -> dict:
        """Return a detached, JSON-compatible record of the current model."""

        return {
            **self.estimator.snapshot(),
            "learning_enabled": self.learning_enabled,
            "reserve_energy": self.reserve_energy,
        }

    def _validate_observation(self, observation: Observation) -> None:
        if self._pending_action is not None:
            raise ValueError("The previous action must receive a receipt before deciding again")
        if self._terminal:
            raise ValueError("The episode is terminal; create a fresh policy")
        if not isinstance(observation, Observation):
            raise ValueError("observation must be an Observation")
        if not (
            _integer(observation.t)
            and _integer(observation.horizon, minimum=1)
            and _integer(observation.energy)
            and observation.energy <= self.model.capacity
            and _integer(observation.current_supply)
            and observation.current_supply in (0, 1)
        ):
            raise ValueError("Observation time, horizon, energy, and supply must be valid integers")
        if observation.t != self._next_t:
            raise ValueError("Observations must begin at time zero and advance one step per receipt")
        if self._horizon is not None and observation.horizon != self._horizon:
            raise ValueError("The episode horizon must remain unchanged")
        remaining = observation.horizon - observation.t
        forecast = observation.forecast_supply
        if (
            remaining <= 0
            or not isinstance(forecast, (tuple, list))
            or len(forecast) != remaining
            or any(not _integer(value) or value not in (0, 1) for value in forecast)
            or forecast[0] != observation.current_supply
        ):
            raise ValueError("The public forecast must describe the remaining horizon and current supply")

    def _bind(self, observation: Observation, action: Action) -> None:
        self._horizon = observation.horizon
        self._pending_action = (observation.t, action, observation.energy)

    def decide(self, observation: Observation) -> AdaptiveDecision:
        """Optimize the original lexicographic objective with constrained WORK."""

        self._validate_observation(observation)
        model = replace(self.model, work_cost=self.estimator.estimate)
        model_snapshot = self.snapshot()
        work_enabled = self.estimator.supported
        remaining = observation.horizon - observation.t
        supply = tuple(observation.forecast_supply)
        actions = (Action.WORK, Action.CHARGE, Action.IDLE)
        pruned = 0

        @lru_cache(maxsize=None)
        def solve(offset: int, energy: int):
            nonlocal pruned
            if offset == remaining:
                return (1, 0, 0, energy), ()
            best_score = None
            best_plan = ()
            for action in actions:
                if action is Action.WORK and (
                    not work_enabled or energy < self.reserve_energy
                ):
                    pruned += 1
                    continue
                outcome = transition(energy, action, supply[offset], model.work_cost, model)
                step = PlannedStep(
                    observation.t + offset,
                    action.value,
                    outcome.energy,
                    outcome.tasks,
                    outcome.brownout,
                )
                if outcome.brownout:
                    score, plan = (0, 0, 0, 0), (step,)
                else:
                    tail, tail_plan = solve(offset + 1, outcome.energy)
                    score = (tail[0], 1 + tail[1], outcome.tasks + tail[2], tail[3])
                    plan = (step,) + tail_plan
                # Strict improvement preserves the original WORK, CHARGE, IDLE tie order.
                if best_score is None or score > best_score:
                    best_score, best_plan = score, plan
            return best_score, best_plan

        score, plan = solve(0, observation.energy)
        first = plan[0]
        action = Action(first.action)
        constraint = (
            "WORK disabled because measurements left the model's supported assumptions"
            if not work_enabled
            else f"WORK requires energy >= {self.reserve_energy} at every simulated state"
        )
        decision = AdaptiveDecision(
            action=action,
            rationale=(
                f"Forward model over {remaining} steps; public supply forecast; "
                f"accepted extra WORK cost {model.work_cost}; {constraint}."
            ),
            predicted_energy_after=first.energy_after,
            predicted_brownout=first.brownout,
            score=score,
            plan=plan,
            model_states=solve.cache_info().currsize,
            model_snapshot=model_snapshot,
            reserve_energy=self.reserve_energy,
            work_actions_pruned=pruned,
            work_enabled=work_enabled,
        )
        self._bind(observation, action)
        return decision

    def record_action(self, observation: Observation, action: Action) -> AdaptiveDecision:
        """Bind an explicitly forced action and record its pre-outcome prediction.

        This method is for controlled observation/intervention fixtures. It does
        not optimize or apply the WORK gate, and its empty plan and rationale
        keep forced exposure separate from a policy-selected action.
        """

        self._validate_observation(observation)
        try:
            action = Action(action)
        except (TypeError, ValueError) as error:
            raise ValueError("action must be work, charge, or idle") from error
        model = replace(self.model, work_cost=self.estimator.estimate)
        outcome = transition(
            observation.energy, action, observation.current_supply, model.work_cost, model
        )
        decision = AdaptiveDecision(
            action=action,
            rationale=(
                "Forced action intervention; no optimization or WORK gate applied; "
                f"prediction uses accepted extra WORK cost {model.work_cost}."
            ),
            predicted_energy_after=outcome.energy,
            predicted_brownout=outcome.brownout,
            model_snapshot=self.snapshot(),
            reserve_energy=self.reserve_energy,
            work_enabled=self.estimator.supported,
        )
        self._bind(observation, action)
        return decision

    def _observe_frozen(self, receipt: PublicReceipt) -> dict:
        """Validate/extract a receipt while leaving valid frozen-model state alone."""

        if not self.estimator.supported:
            return self.estimator.observe(receipt)

        # Validation uses the same estimator implementation but cannot revise the
        # policy's own accepted model. Invalid outputs still latch unsupported in
        # the actual estimator, so the planner's failure response stays common.
        state = self.estimator.snapshot()
        validator = WorkCostEstimator(
            initial_cost=state["estimate"],
            base_cost=state["base_cost"],
            lower=state["lower"],
            upper=state["upper"],
            confirmations=state["confirmations"],
        )
        event = validator.observe(receipt)
        if event["status"] == "unsupported":
            return self.estimator.observe(receipt)
        if event["observed_cost"] is not None:
            event["status"] = "frozen"
        event.update(
            previous_estimate=state["estimate"],
            estimate=state["estimate"],
            pending_value=state["pending_value"],
            pending_count=state["pending_count"],
            count=state["pending_count"],
            revision=state["updates"],
        )
        return event

    def observe(self, receipt: PublicReceipt) -> dict:
        """Consume one matching receipt, then make the next timestep available.

        A provenance/type mismatch in the bound time, action, or starting energy
        raises without consuming the action or altering its model. Malformed
        measured outputs for the matching action are consumed by the estimator
        and mark it unsupported instead of silently skipping the measurement.
        """

        if self._pending_action is None:
            raise ValueError("No action is awaiting a receipt")
        if not isinstance(receipt, PublicReceipt):
            raise ValueError("A matching PublicReceipt is required")
        t, action, energy_before = self._pending_action
        if not (
            _integer(receipt.t)
            and isinstance(receipt.action, Action)
            and _integer(receipt.energy_before)
            and receipt.t == t
            and receipt.action is action
            and receipt.energy_before == energy_before
        ):
            raise ValueError("Receipt time, action, and initial energy must match the pending action")

        event = (
            self.estimator.observe(receipt)
            if self.learning_enabled
            else self._observe_frozen(receipt)
        )
        self._pending_action = None
        self._next_t = t + 1
        self._terminal = receipt.brownout is True or self._next_t == self._horizon
        return event
