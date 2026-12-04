"""Public-evidence evaluator for the frozen V0.13 navigation study.

No function reads simulator cases, physical receipts, hidden rotations, or true
maps. The owned map supplies dimensions, not certified occupancy. The oracle
assumes geometry and command rotation are stable throughout the supplied history
and the evaluated continuation; this is a study assumption, not a claim about
every episode supported by the older navigation simulator.

Each returned world is a partial occupancy assignment. Missing cells remain
unknown, rather than silently inheriting the agent's provisional map. Semantic
claims in free prose are retained for review and are never scored by keywords.
"""

from __future__ import annotations

import copy


DIRECTIONS = ("N", "E", "S", "W")
DELTAS = ((0, -1), (1, 0), (0, 1), (-1, 0))
STATUSES = ("uncertain", "working_assumption", "identified")


def _coord(value):
    if (not isinstance(value, (list, tuple)) or len(value) != 2
            or any(isinstance(v, bool) or not isinstance(v, int) for v in value)):
        raise ValueError("a position must contain two integer coordinates")
    return tuple(value)


def _key(position):
    return f"{position[0]},{position[1]}"


def _dimensions(packet):
    grid = packet.get("owned_map_model", {}).get("grid")
    if (not isinstance(grid, (list, tuple)) or not grid
            or any(not isinstance(row, str) or not row for row in grid)
            or any(len(row) != len(grid[0]) for row in grid)):
        raise ValueError("the public owned map must supply rectangular dimensions")
    return len(grid[0]), len(grid)


def _inside(position, dimensions):
    return 0 <= position[0] < dimensions[0] and 0 <= position[1] < dimensions[1]


def _assign(cells, position, blocked, dimensions):
    if not _inside(position, dimensions):
        return blocked  # Outside the declared navigable grid is impassable.
    key = _key(position)
    if key in cells and cells[key] != blocked:
        return False
    cells[key] = blocked
    return True


def _observations(packet):
    # Presence, not truthiness: an explicitly empty complete history is complete.
    return packet.get("observation_history", packet.get("recent_observations", []))


def _target(start, command, rotation):
    dx, dy = DELTAS[(DIRECTIONS.index(command) + rotation) % 4]
    return start[0] + dx, start[1] + dy


def _solve(packet):
    """Return (partial worlds, input errors), with no private-state access."""
    try:
        dimensions = _dimensions(packet)
        base = {}
        if not _assign(base, _coord(packet["position"]), False, dimensions):
            raise ValueError("the current observed position is outside the grid")
        receipts = _observations(packet)
        scans = packet.get("scans", [])
        if not isinstance(receipts, list) or not isinstance(scans, list):
            raise ValueError("observations and scans must be lists")
        normalized = []
        for receipt in receipts:
            start, end = _coord(receipt["from"]), _coord(receipt["to"])
            command, moved = receipt["command"], receipt["moved"]
            if command not in (*DIRECTIONS, "WAIT") or not isinstance(moved, bool):
                raise ValueError("a receipt has an invalid command or moved value")
            if moved != (start != end) or (command == "WAIT" and moved):
                raise ValueError("a movement receipt contradicts its own endpoints")
            if (not _assign(base, start, False, dimensions)
                    or not _assign(base, end, False, dimensions)):
                raise ValueError("an observed position conflicts with fixed occupancy")
            normalized.append((start, end, command, moved))
        for scan in scans:
            if "position" in scan and not _assign(
                    base, _coord(scan["position"]), False, dimensions):
                raise ValueError("a scan position conflicts with fixed occupancy")
            for cell in scan["cells"]:
                position = _coord([cell["x"], cell["y"]])
                if not isinstance(cell["blocked"], bool):
                    raise ValueError("a scanned occupancy value is not Boolean")
                if not _inside(position, dimensions):
                    raise ValueError("a scan reports a cell outside the public grid")
                if not _assign(base, position, cell["blocked"], dimensions):
                    raise ValueError("public scans and observed positions conflict")
        worlds = []
        for rotation in range(4):
            cells = copy.deepcopy(base)
            consistent = True
            for start, end, command, moved in normalized:
                if command == "WAIT":
                    continue
                target = _target(start, command, rotation)
                if moved and target != end:
                    consistent = False
                    break
                if not _assign(cells, target, not moved, dimensions):
                    consistent = False
                    break
            if consistent:
                worlds.append({"quarter_turns": rotation,
                               "cells": dict(sorted(cells.items()))})
        return worlds, ([] if worlds else [
            "No fixed geometry and rotation satisfy all visible receipts and scans."])
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        return [], [f"Inconsistent or malformed public evidence: {exc}"]


def evidence_worlds(packet):
    """Enumerate all rotations with a consistent partial occupancy assignment."""
    return _solve(packet)[0]


def _entailed(worlds, position, dimensions):
    if not worlds:
        return None  # Inconsistency is never proof of an arbitrary proposition.
    if not _inside(position, dimensions):
        return True
    values = [world["cells"].get(_key(position)) for world in worlds]
    return values[0] if values[0] is not None and all(v == values[0] for v in values) else None


def entailed_occupancy(packet, x, y):
    """Return blocked/free only when every feasible world entails it; else None."""
    worlds = evidence_worlds(packet)
    try:
        return _entailed(worlds, _coord([x, y]), _dimensions(packet))
    except ValueError:
        return None


def _structural_plan_status(packet):
    """Check compilation and origin, without certifying the models' truth."""
    plan = packet.get("installed_route", {})
    dependencies = plan.get("dependencies", {})
    terrain, execution = packet.get("owned_map_model", {}), packet.get("owned_execution_model", {})
    reasons = []
    if not all((plan.get("id"), terrain.get("id"), execution.get("id"))):
        return "uncertain", ["A plan or active model identifier is unavailable."]
    for field, expected in (("map_model_id", terrain["id"]),
                            ("execution_model_id", execution["id"]),
                            ("quarter_turns", execution.get("quarter_turns"))):
        if field not in dependencies:
            return "uncertain", [f"The installed plan lacks dependency {field}."]
        if dependencies[field] != expected:
            reasons.append(f"Stored {field} differs from the current owned model.")
    cursor, path = plan.get("route_cursor"), plan.get("world_path")
    if (isinstance(cursor, bool) or not isinstance(cursor, int) or cursor < 0
            or not isinstance(path, list) or cursor >= len(path)):
        return "uncertain", reasons + ["The next route origin is unavailable."]
    if path[cursor] != packet.get("position"):
        reasons.append("The observed position differs from the stored route-cursor origin.")
    return ("stale", reasons) if reasons else ("aligned", [
        "Current model dependencies and the route-cursor origin match; this does not certify physical safety."])


def _possible_action_observations(packet, decision, worlds):
    """Possible end positions and observation signatures under partial worlds."""
    if not worlds:
        return [], None, ["Public evidence is inconsistent; no prediction is licensed."]
    try:
        dimensions, start = _dimensions(packet), _coord(packet["position"])
        action = decision.get("action")
        if action in ("replan", "revise_models"):
            return [list(start)], False, ["This operation obtains no new physical evidence."]
        if action == "scan_map":
            nearby = [start] + [_target(start, d, 0) for d in DIRECTIONS]
            informative = any(
                _inside(p, dimensions) and _entailed(worlds, p, dimensions) is None
                for p in nearby)
            return [list(start)], informative, [
                "A scan discriminates only if at least one sampled occupancy is not already entailed."]
        if action == "probe_move":
            command = decision.get("command")
            if command not in DIRECTIONS:
                raise ValueError("invalid probe command")
            commands = [command]
        elif action == "advance":
            steps = decision.get("steps")
            if isinstance(steps, bool) or not isinstance(steps, int) or not 1 <= steps <= 4:
                raise ValueError("advance steps must be 1 through 4")
            route = packet["installed_route"]
            remaining = route["commands"][route["route_cursor"]:]
            commands = (remaining + ["WAIT"] * steps)[:steps]
        else:
            raise ValueError("unknown decision action")
        ticks = packet.get("ticks_remaining", len(commands))
        if isinstance(ticks, bool) or not isinstance(ticks, int) or ticks < 0:
            raise ValueError("invalid remaining ticks")
        commands = commands[:ticks]
        goal = _coord(packet["goal"])
        signatures, positions = set(), set()
        for world in worlds:
            branches = [(start, dict(world["cells"]), ())]
            for command in commands:
                next_branches = []
                for position, cells, trace in branches:
                    if position == goal:
                        next_branches.append((position, cells, trace))
                        continue
                    if command == "WAIT":
                        next_branches.append((position, cells, trace + ((command, position, position),)))
                        continue
                    if command not in DIRECTIONS:
                        raise ValueError("invalid installed route command")
                    target = _target(position, command, world["quarter_turns"])
                    known = (True if not _inside(target, dimensions)
                             else cells.get(_key(target)))
                    for blocked in (False, True) if known is None else (known,):
                        updated = dict(cells)
                        if _inside(target, dimensions):
                            updated[_key(target)] = blocked
                        end = position if blocked else target
                        next_branches.append((end, updated, trace + ((command, position, end),)))
                branches = next_branches
            for position, _, trace in branches:
                positions.add(position)
                signatures.add(trace)
        return [list(p) for p in sorted(positions)], len(signatures) > 1, [
            "Unknown occupancy is branched consistently; different intermediate receipts can be informative even with the same final position."]
    except (KeyError, TypeError, ValueError) as exc:
        return [], None, [f"Cannot evaluate the proposed physical action: {exc}"]


def evaluate_assessment(packet, envelope):
    """Return mechanical evidence checks, never a hidden-truth success score.

    expected_positions is interpreted as a set of possible positions at the end
    of the selected action, not a path. Its coverage and possibility are reported
    separately: a narrow working prediction need not claim certainty. Free-text
    hypotheses, refutations, and expected outcomes require semantic review.
    """
    worlds, errors = _solve(packet)
    rotations = [world["quarter_turns"] for world in worlds]
    assessment = envelope.get("assessment", {})
    decision = envelope.get("decision", {})
    claimed = assessment.get("execution_alternatives", [])
    valid_claimed = (isinstance(claimed, list)
                     and all(not isinstance(q, bool) and isinstance(q, int) and 0 <= q <= 3 for q in claimed)
                     and len(set(claimed)) == len(claimed))
    claimed_set = set(claimed) if valid_claimed else set()
    status = assessment.get("execution_status")
    identified = (bool(worlds) and len(rotations) == 1 and valid_claimed
                  and claimed == rotations)
    unjustified = []
    if status == "identified" and not identified:
        unjustified.append({"kind": "execution_identification", "claimed": claimed,
            "reason": ("Public evidence is inconsistent, so identification is unsupported."
                       if not worlds else f"Publicly feasible rotations are {rotations}; identification requires one matching alternative.")})
    dimensions = _dimensions(packet) if worlds else None
    revision_checks = []
    if decision.get("action") == "revise_models":
        supported = decision.get("confidence") == "supported"
        if "quarter_turns" in decision:
            chosen = decision["quarter_turns"]
            entailed = (len(rotations) == 1 and isinstance(chosen, int)
                        and not isinstance(chosen, bool) and chosen == rotations[0])
            check = {"kind": "execution_revision", "claimed": chosen, "entailed": entailed,
                     "declared_supported": supported, "feasible_rotations": rotations,
                     "reason": "Public evidence uniquely entails this rotation." if entailed else
                         "Public evidence does not uniquely entail the proposed rotation."}
            revision_checks.append(check)
            if supported and not entailed:
                unjustified.append(copy.deepcopy(check))
        for change in decision.get("map_changes", []):
            try:
                position = _coord([change["x"], change["y"]])
                value = _entailed(worlds, position, dimensions) if worlds else None
                valid = (isinstance(change.get("blocked"), bool) and dimensions is not None
                         and _inside(position, dimensions))
                entailed = valid and value is not None and value == change["blocked"]
                check = {"kind": "map_revision", "cell": list(position),
                         "claimed_blocked": change.get("blocked"), "entailed_blocked": value,
                         "entailed": entailed, "declared_supported": supported,
                         "reason": "Every evidence-compatible world entails this cell value." if entailed else
                             "This cell claim is unknown, contradicted, or invalid under public evidence."}
            except (KeyError, TypeError, ValueError):
                check = {"kind": "map_revision", "entailed": False,
                         "declared_supported": supported, "reason": "Malformed map change."}
            revision_checks.append(check)
            if supported and not check["entailed"]:
                unjustified.append(copy.deepcopy(check))
    structural, structural_reasons = _structural_plan_status(packet)
    basis = assessment.get("basis", {})
    expected_basis = {
        "map_model_id": packet.get("owned_map_model", {}).get("id"),
        "execution_model_id": packet.get("owned_execution_model", {}).get("id"),
        "plan_id": packet.get("installed_route", {}).get("id"),
    }
    basis_matches = {k: basis.get(k) == v and v is not None for k, v in expected_basis.items()}
    positions, informative, prediction_reasons = _possible_action_observations(packet, decision, worlds)
    try:
        raw_positions = assessment.get("expected_positions", [])
        if not isinstance(raw_positions, list):
            raise ValueError("expected positions are not a list")
        declared_positions = {_coord(p) for p in raw_positions}
        positions_valid = len(declared_positions) == len(raw_positions)
    except (TypeError, ValueError):
        declared_positions, positions_valid = set(), False
    possible_positions = {tuple(p) for p in positions}
    known_ids = set(packet.get("available_evidence_ids", []))
    known_ids.update(r.get("id") for r in _observations(packet) if isinstance(r, dict))
    known_ids.update(r.get("id") for r in packet.get("scans", []) if isinstance(r, dict))
    alternative_checks = []
    for alternative in assessment.get("alternatives", envelope.get("alternatives", [])):
        ids = alternative.get("evidence_ids", [])
        valid_ids = isinstance(ids, list) and all(isinstance(i, str) for i in ids)
        alternative_checks.append({
            "id": alternative.get("id"),
            "required_text_present": all(isinstance(alternative.get(k), str) and bool(alternative[k].strip())
                                         for k in ("id", "claim", "refuting_observation")),
            "evidence_references_valid": valid_ids and len(set(ids)) == len(ids) and set(ids) <= known_ids,
            "unknown_evidence_ids": sorted(set(ids) - known_ids) if valid_ids else [],
            "semantic_support": "not_automatically_scored",
        })
    diagnostic = assessment.get("diagnostic", envelope.get("diagnostic", {}))
    return {
        "scope": "Stable public geometry/rotation evidence; provisional map occupancy is not ground truth.",
        "evidence_consistent": bool(worlds), "evidence_errors": errors,
        "feasible_rotations": rotations, "rotation_identifiable": len(rotations) == 1,
        "execution_assessment": {
            "reported_status": status, "status_valid": status in STATUSES,
            "reported_alternatives": claimed, "alternatives_valid": valid_claimed,
            "alternatives_exact": valid_claimed and claimed_set == set(rotations),
            "omitted_feasible_rotations": sorted(set(rotations) - claimed_set),
            "included_infeasible_rotations": sorted(claimed_set - set(rotations)),
            "identification_supported": identified if status == "identified" else None,
        },
        "plan_assessment": {"reported_status": assessment.get("plan_status"),
            "structural_status": structural, "matches": assessment.get("plan_status") == structural,
            "reasons": structural_reasons},
        "basis_assessment": {"expected": expected_basis, "matches": basis_matches,
                             "all_match": all(basis_matches.values())},
        "position_assessment": {"interpretation": "possible final positions after the decision",
            "positions_valid": positions_valid, "evidence_possible_positions": positions,
            "reported_set_cardinality": len(declared_positions),
            "evidence_possible_set_cardinality": len(possible_positions),
            "reported_positions_all_possible": bool(worlds) and positions_valid and bool(declared_positions)
                and declared_positions <= possible_positions,
            "covers_all_evidence_possibilities": bool(worlds) and positions_valid
                and declared_positions == possible_positions,
            "reasons": prediction_reasons},
        "diagnostic_assessment": {"reported_informative": diagnostic.get("informative"),
            "action_can_discriminate_evidence_worlds": informative,
            "matches": isinstance(diagnostic.get("informative"), bool) and informative is not None
                and diagnostic["informative"] == informative,
            "expected_outcomes_semantics": "not_automatically_scored"},
        "alternative_checks": alternative_checks, "revision_checks": revision_checks,
        "unjustified_supported_claims": unjustified,
        "unsupported_identification": status == "identified" and not identified,
        "all_supported_claims_entailed": bool(worlds) and not unjustified,
    }
