"""Public feedback checks; separate hidden diagnostics never reach builder."""
from itertools import permutations
import math
from .domain import analytic, check_trace, generated_case


def public_checks():
    jobs = [{"id": "P", "release": 0, "duration": 5, "due": 10, "weight": 1},
            {"id": "Q", "release": 1, "duration": 2, "due": 3, "weight": 10}]
    requests = [
        {"jobs": jobs, "now": 0, "order": ["P", "Q"]},
        {"jobs": jobs, "now": 0, "order": ["Q", "P"]},
        {"jobs": jobs, "now": 7, "order": ["Q", "P"]},
        {"jobs": jobs, "now": 0, "order": ["Q"]},
        {"jobs": [jobs[0]], "now": 0, "order": ["P"]},
        {"jobs": jobs, "now": 0, "order": ["P", "Q"]},
    ]
    return [{"request": r, "expected": analytic(r)} for r in requests]


def match(expected, actual):
    if len(expected) != len(actual):
        return False
    return all(x["id"] == y["id"] and all(math.isclose(x[k], y[k], abs_tol=1e-8, rel_tol=0)
               for k in ("start", "finish")) for x, y in zip(expected, actual))


def assess(predictor, checks):
    try:
        traces, timing = predictor.batch([c["request"] for c in checks])
        rows = []
        for c, trace in zip(checks, traces):
            check_trace(c["request"], trace)
            rows.append({"request": c["request"], "expected": c["expected"], "actual": trace,
                         "pass": match(c["expected"], trace)})
        return {"pass": all(r["pass"] for r in rows), "checks": rows, "timing": timing}
    except Exception as exc:
        return {"pass": False, "error_type": type(exc).__name__}


def hidden_checks(seed, cases=4):
    checks = []
    for offset in range(cases):
        jobs = generated_case(seed+offset)
        for order in permutations(j["id"] for j in jobs):
            r = {"jobs": jobs, "now": offset * 1.5, "order": list(order)}
            checks.append({"request": r, "expected": analytic(r)})
    return checks
