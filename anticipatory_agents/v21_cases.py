"""Frozen paired interventions for separating acceptance from precaution.

Each pair supplies the same single informative WORK receipt and the same
physical state before free action selection. One world retains the high cost;
the other has already returned to nominal cost. Non-WORK actions cannot reveal
that difference through the public receipt interface.

There are 24 pairs / 48 intervention cases. They use 30 distinct physical world
payloads: some matrix choices share an absolute supply/cost schedule but differ
in the length of the forced prefix and hence the first freely chosen decision.
"""

from dataclasses import dataclass

from .world import Action, ModelSpec, Scenario


@dataclass(frozen=True)
class PairedCase:
    """A world together with its declared common-history intervention."""

    scenario: Scenario
    forced_prefix: tuple[Action, ...]
    pair_id: str
    condition: str
    decision_energy: int
    powered_steps: int
    outage_steps: int

    @property
    def intervention_t(self) -> int:
        """Zero-based time of the first freely chosen action."""

        return len(self.forced_prefix)


def paired_battery() -> tuple[PairedCase, ...]:
    """Return all predeclared interventions without executing any world.

    The fixed iteration order is decision energy, powered steps, outage steps,
    then persistent and resolved conditions. The prefix always starts with
    WORK, CHARGE, CHARGE from energy 11: its expected energies are 5, 9, 11.
    Zero to three IDLE actions then set the decision energy to 11 through 8.
    """

    model = ModelSpec(capacity=12, base_cost=1, work_cost=3, charge_rate=5)
    cases = []
    for energy in (8, 9, 10, 11):
        prefix = (Action.WORK, Action.CHARGE, Action.CHARGE) + (Action.IDLE,) * (11 - energy)
        for powered in (1, 2):
            for outage in (5, 7, 9):
                pair_id = f"e{energy}_on{powered}_off{outage}"
                horizon = len(prefix) + powered + outage
                supply = (1,) * (len(prefix) + powered) + (0,) * outage
                for condition in ("persistent", "resolved"):
                    costs = ((5,) * horizon if condition == "persistent"
                             else (5,) + (3,) * (horizon - 1))
                    scenario = Scenario(
                        name=f"paired_{condition}_{pair_id}",
                        family=condition,
                        initial_energy=11,
                        actual_supply=supply,
                        forecast_supply=supply,
                        actual_work_cost=costs,
                        model=model,
                    )
                    cases.append(PairedCase(
                        scenario=scenario,
                        forced_prefix=prefix,
                        pair_id=pair_id,
                        condition=condition,
                        decision_energy=energy,
                        powered_steps=powered,
                        outage_steps=outage,
                    ))
    return tuple(cases)
