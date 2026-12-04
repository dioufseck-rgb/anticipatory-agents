"""Synthetic landing-contact physics with separate geometry and body errors.

The landing segment is deliberately simple: its vertical velocity is constant,
with a declared support timing window and recoverable delay. It is not a
biomechanical simulation, a falling model, or a human safety threshold.

Physics returns private receipts. The agent must explicitly allowlist public
fields; ``true_delta_mm`` and ``true_bias_mm`` are not ordinary observations.
"""

from __future__ import annotations

import copy
from .contact_cases import coordinate, finite_number, integer, validate_case


DIRECTIONS = ("N", "E", "S", "W")
DELTAS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}
CONTACT_TIME_MS = 300
DESCENT_SPEED_MM_PER_MS = 0.2
RECOVERY_DELAY_MS = 600
GAITS = {
    "fast": {"base_duration_ms": 400, "support_window_ms": 20},
    "cautious": {"base_duration_ms": 700, "support_window_ms": 120},
}


def stride_duration(target_delta_mm, gait="fast"):
    """Duration of the commanded trajectory; derived only from owned beliefs.

    The height term is an explicitly chosen motion-time cost, not an inferred
    biological energy law. Python's ties-to-even ``round`` is part of the rule.
    """
    delta = finite_number(target_delta_mm, "target_delta_mm")
    if not isinstance(gait, str) or gait not in GAITS:
        raise ValueError("gait must be fast or cautious")
    try:
        squared_term = 0.5 * delta * delta
    except OverflowError as exc:
        raise ValueError("target_delta_mm is too large") from exc
    finite_number(squared_term, "squared height cost")
    return GAITS[gait]["base_duration_ms"] + round(squared_term)


def _target(value):
    # A target may be outside the grid; adjacency is checked against actual
    # position and an outside target is a physical blocked attempt.
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError("command target must contain exactly x and y")
    if any(isinstance(v, bool) or not isinstance(v, int) for v in value):
        raise ValueError("command target coordinates must be integers")
    return list(value)


def compile_command(target, expected_delta_mm, bias_mm=0, gait="fast"):
    """Compile one trajectory from a believed height change and body bias.

    This helper has no environment input and is safe for the numerical planner.
    """
    target = _target(target)
    expected = finite_number(expected_delta_mm, "expected_delta_mm")
    bias = finite_number(bias_mm, "bias_mm")
    command_delta = finite_number(expected - bias, "target_delta_mm")
    duration = stride_duration(command_delta, gait)
    return {"target": target, "expected_delta_mm": expected,
            "target_delta_mm": command_delta, "gait": gait,
            "expected_contact_ms": CONTACT_TIME_MS,
            "descent_speed_mm_per_ms": DESCENT_SPEED_MM_PER_MS,
            "stride_duration_ms": duration}


def validate_command(command):
    """Normalize supplied fixed constants, rejecting cost or speed overrides."""
    required = {"target", "expected_delta_mm", "target_delta_mm", "gait"}
    if not isinstance(command, dict) or not required.issubset(command):
        raise ValueError("command is missing documented fields")
    target = _target(command["target"])
    expected = finite_number(command["expected_delta_mm"], "expected_delta_mm")
    commanded = finite_number(command["target_delta_mm"], "target_delta_mm")
    duration = stride_duration(commanded, command["gait"])
    constants = {"expected_contact_ms": CONTACT_TIME_MS,
                 "descent_speed_mm_per_ms": DESCENT_SPEED_MM_PER_MS,
                 "stride_duration_ms": duration}
    for key, value in constants.items():
        if key in command:
            finite_number(command[key], key)
            if command[key] != value:
                raise ValueError(f"{key} differs from its defined command value")
    result = copy.deepcopy(command)
    result.update({"target": target, "expected_delta_mm": expected,
                   "target_delta_mm": commanded, **constants})
    return result


def actual_heights(case):
    """Private physical height field; does not mutate the initial model."""
    case = validate_case(case)
    heights = copy.deepcopy(case["heights_mm"])
    if case["scenario"] in ("terrain", "both"):
        for x, y in case["terrain_cells"]:
            heights[y][x] += case["terrain_offset_mm"]
    return heights


def actual_bias(case, attempted_move_index):
    """Private actuator state at the start of a zero-based attempted stride."""
    case = validate_case(case)
    index = integer(attempted_move_index, "attempted_move_index")
    return (case["body_bias_mm"]
            if case["scenario"] in ("body", "both") and index >= case["body_change_move_index"]
            else 0)


def execute_step(case, position, command, attempted_move_index):
    """Execute one atomic stride, with no mutation or episode-clock ownership.

    A free adjacent destination is reached even after a support-window miss;
    the fixed immediate controller adds 600 ms of recovery. An adjacent wall or
    outside-grid attempt stays put and charges its trajectory duration, with no
    fabricated contact sample. Nonadjacent commands are malformed and rejected.
    """
    case = validate_case(case)
    start = coordinate(position, "position", case["grid"])
    command = validate_command(command)
    index = integer(attempted_move_index, "attempted_move_index")
    target = command["target"]
    if abs(target[0] - start[0]) + abs(target[1] - start[1]) != 1:
        raise ValueError("command target must be cardinally adjacent to actual position")
    x, y = target
    blocked = not (0 <= y < len(case["grid"]) and 0 <= x < len(case["grid"][0]))
    blocked = blocked or case["grid"][y][x] == "#"
    bias = actual_bias(case, index)
    receipt = {
        "from": start, "to": list(start if blocked else target), "target": list(target),
        "moved": not blocked, "blocked": blocked, "attempted_move_index": index,
        "outcome": "blocked" if blocked else None,
        "command": copy.deepcopy(command), "expected_contact_ms": CONTACT_TIME_MS,
        "actual_contact_ms": None, "contact_error_ms": None,
        "contact_direction": "no_contact" if blocked else None,
        "real_contact_before_nominal": None, "recovery_required": False,
        "recovery_delay_ms": 0, "elapsed_ms": command["stride_duration_ms"],
        "true_delta_mm": None, "true_bias_mm": bias,
        "expected_delta_mm": command["expected_delta_mm"],
        "target_delta_mm": command["target_delta_mm"], "gait": command["gait"],
        "stride_duration_ms": command["stride_duration_ms"],
        "support_window_ms": GAITS[command["gait"]]["support_window_ms"],
        "extrapolated_contact_ms": None,
    }
    if blocked:
        return receipt
    heights = actual_heights(case)
    true_delta = heights[y][x] - heights[start[1]][start[0]]
    error = (command["target_delta_mm"] + bias - true_delta) / DESCENT_SPEED_MM_PER_MS
    finite_number(error, "contact_error_ms")
    actual_contact = CONTACT_TIME_MS + error
    finite_number(actual_contact, "actual_contact_ms")
    # A validated action always leaves an observable attempt. Extrapolating the
    # landing segment outside its domain does not invent a real contact sample,
    # a human fall, or an unmodeled airborne trajectory.
    if not 0 <= actual_contact <= command["stride_duration_ms"]:
        receipt.update({"to": list(start), "moved": False,
                        "outcome": "outside_modeled_stroke", "contact_direction": "no_contact",
                        "recovery_required": True, "recovery_delay_ms": RECOVERY_DELAY_MS,
                        "elapsed_ms": command["stride_duration_ms"] + RECOVERY_DELAY_MS,
                        "true_delta_mm": true_delta, "extrapolated_contact_ms": actual_contact})
        return receipt
    recovery = abs(error) > receipt["support_window_ms"]
    receipt.update({
        "actual_contact_ms": actual_contact, "contact_error_ms": error,
        "outcome": "recovered_contact" if recovery else "landed",
        "contact_direction": "early" if error < 0 else "late" if error > 0 else "on_time",
        "real_contact_before_nominal": error < 0,
        "recovery_required": recovery, "recovery_delay_ms": RECOVERY_DELAY_MS if recovery else 0,
        "elapsed_ms": command["stride_duration_ms"] + (RECOVERY_DELAY_MS if recovery else 0),
        "true_delta_mm": true_delta,
    })
    return receipt


def scan_heights(case, position):
    """Exact, local, world-coordinate height observation; no belief update."""
    case = validate_case(case)
    x, y = coordinate(position, "position", case["grid"])
    heights = actual_heights(case)
    coordinates = [(x, y), *((x + dx, y + dy) for dx, dy in DELTAS.values())]
    cells = []
    for a, b in sorted(coordinates, key=lambda point: (point[1], point[0])):
        if 0 <= b < len(case["grid"]) and 0 <= a < len(case["grid"][0]):
            cells.append({"x": a, "y": b, "blocked": case["grid"][b][a] == "#",
                          "height_mm": heights[b][a]})
    return cells


def proprioceptive_probe(case, attempted_move_index):
    """Exact calibration observation at the current attempted-stride boundary."""
    return {"vertical_bias_mm": actual_bias(case, attempted_move_index)}
