"""Precautionary planning without prematurely accepting a changed cost.

The estimator and receipt protocol are inherited unchanged from V2. A higher
pending cost may govern planning before it has enough evidence to become the
accepted estimate. The two represented costs are not a probability distribution
or a guarantee about an unobserved future cost.
"""

from dataclasses import dataclass, replace
from functools import lru_cache

from .adaptive import AdaptiveDecision, AdaptivePolicy
from .policies import PlannedStep
from .world import Action, ModelSpec, Observation, transition


@dataclass(frozen=True)
class ProvisionalDecision(AdaptiveDecision):
    """Keep accepted-model predictions separate from the planning assumption.

    The inherited ``predicted_energy_after`` and ``predicted_brownout`` describe
    the selected action under the accepted cost. ``plan``, ``score``, and the
    ``planning_predicted_*`` fields instead condition on ``planning_work_cost``.
    Both descriptions are frozen before the action's receipt is available.
    """

    accepted_work_cost: int = 3
    planning_work_cost: int = 3
    planning_predicted_energy_after: int = 0
    planning_predicted_brownout: bool = False
    precaution_active: bool = False
    plan_cost_basis: str = "precautionary_assumption"
    prediction_cost_basis: str = "accepted_model"


def _planning_cost(state: dict) -> int:
    accepted = state["estimate"]
    pending = state["pending_value"]
    return accepted if pending is None else max(accepted, pending)


def _constrained_plan(observation, model, reserve_energy, work_enabled):
    """Original exact objective and ties, conditioned on the provided model.

    This local implementation leaves the previously released V2 planner intact.
    WORK eligibility is checked at every simulated state, including the root.
    """

    remaining = observation.horizon - observation.t
    supply = tuple(observation.forecast_supply)
    actions = (Action.WORK, Action.CHARGE, Action.IDLE)
    pruned = 0

    @lru_cache(maxsize=None)
    def solve(offset, energy):
        nonlocal pruned
        if offset == remaining:
            return (1, 0, 0, energy), ()
        best_score = None
        best_plan = ()
        for action in actions:
            if action is Action.WORK and (not work_enabled or energy < reserve_energy):
                pruned += 1
                continue
            outcome = transition(energy, action, supply[offset], model.work_cost, model)
            step = PlannedStep(
                observation.t + offset, action.value, outcome.energy,
                outcome.tasks, outcome.brownout,
            )
            if outcome.brownout:
                score, plan = (0, 0, 0, 0), (step,)
            else:
                tail, tail_plan = solve(offset + 1, outcome.energy)
                score = (tail[0], 1 + tail[1], outcome.tasks + tail[2], tail[3])
                plan = (step,) + tail_plan
            # A strict comparison retains WORK, CHARGE, IDLE as the tie order.
            if best_score is None or score > best_score:
                best_score, best_plan = score, plan
        return best_score, best_plan

    score, plan = solve(0, observation.energy)
    return score, plan, solve.cache_info().currsize, pruned


class ProvisionalPolicy(AdaptivePolicy):
    """Use the higher accepted/pending cost for precautionary planning.

    Acceptance still requires the configured confirmation count. A pending
    decrease does not relax planning until it is accepted. Pending evidence has
    no time expiry: its clearing, replacement, and adoption use exactly V2's
    receipt-driven estimator rules. Unsupported measurements disable planned
    WORK through the inherited support latch.
    """

    def __init__(
        self,
        model: ModelSpec,
        name: str = "provisional_reserve",
        confirmations: int = 2,
        reserve_upper: int | None = 7,
    ) -> None:
        super().__init__(model, name, learn=True, confirmations=confirmations,
                         reserve_upper=reserve_upper)

    @property
    def planning_work_cost(self) -> int:
        """A precautionary assumption derived from the current estimator state."""

        return _planning_cost(self.estimator.snapshot())

    def snapshot(self) -> dict:
        state = super().snapshot()
        planning_cost = _planning_cost(state)
        return {
            **state,
            "planning_work_cost": planning_cost,
            "precaution_active": state["supported"] and planning_cost > state["estimate"],
        }

    def decide(self, observation: Observation) -> ProvisionalDecision:
        """Plan with precaution, then predict the chosen action with the accepted model."""

        self._validate_observation(observation)
        before = self.snapshot()
        accepted_cost = before["estimate"]
        planning_cost = before["planning_work_cost"]
        work_enabled = before["supported"]
        planning_model = replace(self.model, work_cost=planning_cost)
        score, plan, states, pruned = _constrained_plan(
            observation, planning_model, self.reserve_energy, work_enabled,
        )
        first = plan[0]
        action = Action(first.action)
        accepted_prediction = transition(
            observation.energy, action, observation.current_supply, accepted_cost, self.model,
        )
        constraint = (
            "WORK disabled because measurements left the model's supported assumptions"
            if not work_enabled
            else f"WORK requires energy >= {self.reserve_energy} at every simulated state"
        )
        decision = ProvisionalDecision(
            action=action,
            rationale=(
                f"Forward plan over {observation.horizon - observation.t} steps; public supply forecast; "
                f"precautionary WORK cost {planning_cost}; accepted WORK cost {accepted_cost}; "
                f"{constraint}. Accepted-model prediction is logged separately from the plan."
            ),
            predicted_energy_after=accepted_prediction.energy,
            predicted_brownout=accepted_prediction.brownout,
            score=score,
            plan=plan,
            model_states=states,
            model_snapshot=before,
            reserve_energy=self.reserve_energy,
            work_actions_pruned=pruned,
            work_enabled=work_enabled,
            accepted_work_cost=accepted_cost,
            planning_work_cost=planning_cost,
            planning_predicted_energy_after=first.energy_after,
            planning_predicted_brownout=first.brownout,
            precaution_active=before["precaution_active"],
        )
        self._bind(observation, action)
        return decision

    def record_action(self, observation: Observation, action: Action) -> ProvisionalDecision:
        """Record a forced action with both prospective descriptions and normal binding.

        As in V2, a forced action does not optimize or obey the WORK reserve. It
        has no plan or planning score; both one-step quantities remain explicit.
        """

        self._validate_observation(observation)
        try:
            action = Action(action)
        except (TypeError, ValueError) as error:
            raise ValueError("action must be work, charge, or idle") from error
        before = self.snapshot()
        accepted_cost = before["estimate"]
        planning_cost = before["planning_work_cost"]
        accepted_prediction = transition(
            observation.energy, action, observation.current_supply, accepted_cost, self.model,
        )
        planning_prediction = transition(
            observation.energy, action, observation.current_supply, planning_cost, self.model,
        )
        decision = ProvisionalDecision(
            action=action,
            rationale=(
                "Forced action intervention; no optimization or WORK gate applied; "
                f"accepted WORK cost {accepted_cost}; precautionary WORK cost {planning_cost}; "
                "one-step descriptions recorded before the action receipt."
            ),
            predicted_energy_after=accepted_prediction.energy,
            predicted_brownout=accepted_prediction.brownout,
            model_snapshot=before,
            reserve_energy=self.reserve_energy,
            work_enabled=before["supported"],
            accepted_work_cost=accepted_cost,
            planning_work_cost=planning_cost,
            planning_predicted_energy_after=planning_prediction.energy,
            planning_predicted_brownout=planning_prediction.brownout,
            precaution_active=before["precaution_active"],
        )
        self._bind(observation, action)
        return decision
