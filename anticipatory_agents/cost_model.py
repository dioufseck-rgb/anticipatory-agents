"""Learn extra WORK cost from public, measured energy receipts.

The estimator never receives the environment's actual cost or supply. A
successful WORK receipt identifies its extra cost exactly as the measured
energy decrease minus the known base cost. Failed or incomplete work is
censored: clamping energy to zero destroys that identification.
"""

from dataclasses import dataclass

from .world import Action


@dataclass(frozen=True)
class PublicReceipt:
    """The public result of an executed action, without hidden world fields.

    Validation belongs to ``WorkCostEstimator.observe`` so a malformed
    measurement produces an auditable unsupported event instead of bypassing
    the estimator's permanent support latch.
    """

    t: int
    action: Action
    energy_before: int
    energy_after: int
    completed_work: bool
    brownout: bool


def _nonnegative_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


class WorkCostEstimator:
    """An episode-local, deterministic confirmation rule for extra WORK cost.

    ``confirmations`` counts consecutive valid WORK observations of the same
    candidate cost, including observations separated by other actions or
    censored work. An observation equal to the accepted estimate clears a
    candidate; a different candidate starts its own count at one. This is an
    evidence threshold, not a statistical confidence measure.

    Invalid measurements or costs outside ``[lower, upper]`` permanently mark
    the estimator unsupported. The accepted estimate is then frozen. A fresh
    instance is required for a new episode; no state is shared between agents.
    """

    def __init__(
        self,
        initial_cost: int = 3,
        base_cost: int = 1,
        lower: int = 1,
        upper: int = 7,
        confirmations: int = 2,
    ) -> None:
        for name, value in (
            ("initial_cost", initial_cost),
            ("base_cost", base_cost),
            ("lower", lower),
            ("upper", upper),
        ):
            if not _nonnegative_integer(value):
                raise ValueError(f"{name} must be a nonnegative integer")
        if not _nonnegative_integer(confirmations) or confirmations < 1:
            raise ValueError("confirmations must be a positive integer")
        if lower > upper:
            raise ValueError("lower must not exceed upper")
        if not lower <= initial_cost <= upper:
            raise ValueError("initial_cost must lie within [lower, upper]")

        self._initial_cost = initial_cost
        self._base_cost = base_cost
        self._lower = lower
        self._upper = upper
        self._confirmations = confirmations
        self._estimate = initial_cost
        self._supported = True
        self._pending_value: int | None = None
        self._pending_count = 0
        self._updates = 0
        self._observations = 0
        self._censored = 0
        self._violations = 0

    @property
    def estimate(self) -> int:
        """The accepted extra WORK cost, excluding the known base cost."""

        return self._estimate

    @property
    def supported(self) -> bool:
        """Whether all measurements have satisfied the model's assumptions."""

        return self._supported

    def snapshot(self) -> dict:
        """Return a detached snapshot of estimates, evidence, and counters.

        ``observations`` counts well-formed, exact WORK samples inside the
        supported cost bounds. Censored receipts and violations have their own
        counters and never count as confirmation evidence.
        """

        return {
            "estimate": self._estimate,
            "pending_value": self._pending_value,
            "pending_count": self._pending_count,
            "updates": self._updates,
            "observations": self._observations,
            "censored": self._censored,
            "violations": self._violations,
            "supported": self._supported,
            "confirmations": self._confirmations,
            "lower": self._lower,
            "upper": self._upper,
            "initial_cost": self._initial_cost,
            "base_cost": self._base_cost,
        }

    def _clear_pending(self) -> None:
        self._pending_value = None
        self._pending_count = 0

    def _reject(self) -> None:
        self._violations += 1
        self._supported = False
        self._clear_pending()

    def _event(
        self,
        t: int | None,
        status: str,
        previous_estimate: int,
        observed_cost: int | None = None,
    ) -> dict:
        return {
            "t": t,
            "status": status,
            "previous_estimate": previous_estimate,
            "estimate": self._estimate,
            "observed_cost": observed_cost,
            "pending_value": self._pending_value,
            "pending_count": self._pending_count,
            "count": self._pending_count,
            "revision": self._updates,
        }

    def observe(self, receipt: PublicReceipt) -> dict:
        """Consume one public receipt and return the resulting evidence event.

        Time/action provenance is the caller's responsibility. Receipt fields
        must have their declared types, times and energies must be nonnegative,
        and exact inferred costs must lie inside the configured bounds. A
        successful WORK action ending at zero remains an exact measurement.
        """

        previous = self._estimate
        if not isinstance(receipt, PublicReceipt):
            self._reject()
            return self._event(None, "unsupported", previous)

        if not (
            _nonnegative_integer(receipt.t)
            and isinstance(receipt.action, Action)
            and _nonnegative_integer(receipt.energy_before)
            and _nonnegative_integer(receipt.energy_after)
            and isinstance(receipt.completed_work, bool)
            and isinstance(receipt.brownout, bool)
        ):
            self._reject()
            return self._event(receipt.t, "unsupported", previous)

        if receipt.action is not Action.WORK:
            return self._event(receipt.t, "ignored", previous)

        if receipt.brownout or not receipt.completed_work:
            self._censored += 1
            return self._event(receipt.t, "censored", previous)

        observed_cost = receipt.energy_before - receipt.energy_after - self._base_cost
        if not self._lower <= observed_cost <= self._upper:
            self._reject()
            return self._event(receipt.t, "unsupported", previous, observed_cost)

        self._observations += 1
        if not self._supported:
            return self._event(receipt.t, "unsupported", previous, observed_cost)

        if observed_cost == self._estimate:
            self._clear_pending()
            return self._event(receipt.t, "stable", previous, observed_cost)

        if observed_cost == self._pending_value:
            self._pending_count += 1
        else:
            self._pending_value = observed_cost
            self._pending_count = 1

        if self._pending_count >= self._confirmations:
            self._estimate = observed_cost
            self._updates += 1
            self._clear_pending()
            return self._event(receipt.t, "updated", previous, observed_cost)
        return self._event(receipt.t, "pending", previous, observed_cost)
