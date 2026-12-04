"""The unchanged Regime B physical worlds with separately withheld stakes."""
from __future__ import annotations

from . import kernel
from .navigation_resource_cases import validate_case
from .navigation_stakes_cases import make_stakes_case


def make_delayed_stakes_case(evidence="strong", dead_end=False, stakes=3, case_id=None):
    """Only private scoring metadata changes; no food or geometry is added."""
    kernel.integer(stakes, "stakes", 1, 1_000_000)
    case = make_stakes_case(gap=8, evidence=evidence, dead_end=dead_end, stakes=1,
                            case_id=case_id or f"delayed_B_{evidence}_S{stakes}_{'dead_end' if dead_end else 'regular'}")
    case["private_metadata"].update(stakes=stakes, study="delayed_stakes_v017",
                                    public_scoring={"goal": 1, "stopped": 0, "stranded": -stakes})
    return validate_case(case)

