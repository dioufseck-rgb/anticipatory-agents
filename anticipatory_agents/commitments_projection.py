"""Bounded project projections from public observations and owned estimates.

This is a transparent simulator for a proposed sequence, not an optimizer. It
does not inspect a case, future-event queue, or private scenario identifier.
"""
from __future__ import annotations

import copy


def project(public, operation, future_steps, world_model, self_model):
    """Return a prospective trace; warnings do not forbid installing the plan."""
    clock = public["clock"]
    versions = {name: record["version"] for name, record in public["components"].items() if record is not None}
    observed_inputs = public["inputs"] is not None
    reservation = public["review_reservation"] is not None and not public["review_cancelled"]
    packet_sent = bool(public["review_packets"]) and not public["review_cancelled"]
    packet_versions = copy.deepcopy(public["review_packets"][-1]["component_versions"]) if packet_sent else {}
    review_versions = {name: versions[name] for name in public["review_status"]["valid_components"]}
    review_received = bool(public["review_receipts"])
    verified = public["verification_status"]["current"]
    waived = public["commitments"]["commitment-000"]["requirements"]["review_waived"]
    window = world_model["review_window"]
    rows, warnings = [], []
    proposed = [copy.deepcopy(operation)] + [{"kind": kind} for kind in future_steps]
    for index, step in enumerate(proposed):
        kind, start = step["kind"], clock
        duration = self_model["operation_durations"][kind]
        finish = start + duration
        local = []
        inputs_available = observed_inputs or start >= world_model["expected_inputs_at"]
        if packet_sent and not review_received and window and start >= window[1]:
            review_versions.update(packet_versions)
            review_received = True
        if kind == "reserve_review":
            if reservation:
                local.append("A review reservation is already accepted.")
            elif window is None or finish > window[0]:
                local.append("The estimated reservation completes after the expected review opening, or no reviewer window is expected.")
            else:
                reservation = True
        elif kind == "draft":
            if "structure" in versions or "assumptions" in versions:
                local.append("A draft already exists; editing would require a named edit operation.")
            elif not inputs_available and not self_model["can_draft_without_inputs"]:
                local.append("The owned self model says drafting needs inputs that are not yet expected.")
            else:
                versions.update(structure=1, assumptions=1)
                verified = False
        elif kind == "integrate_inputs":
            if not inputs_available:
                local.append("The expected inputs have not arrived at the estimated operation start.")
            elif not {"structure", "assumptions"} <= set(versions):
                local.append("Structure and assumptions are absent before projected integration.")
            elif "numbers" in versions:
                local.append("The supplied numbers are already integrated.")
            else:
                versions["numbers"] = 1
                verified = False
        elif kind == "send_review_packet":
            scope = set(step.get("scope", sorted(versions)))
            if not reservation or window is None or finish > window[0]:
                local.append("The estimated packet misses the promised review deadline or lacks an expected reservation.")
            elif not scope or not scope <= set(versions):
                local.append("The proposed review scope includes an absent component or is empty.")
            else:
                packet_sent = True
                packet_versions = {name: versions[name] for name in scope}
                review_received = False
        elif kind == "edit_component":
            component = step.get("component")
            if component is not None and component in versions:
                versions[component] += 1
            elif component is not None:
                local.append("The component to edit is absent.")
            else:
                # A kind-only future edit has no exact scope; conservative loss
                # of coverage prevents a false feasibility certificate.
                for name in ("structure", "assumptions"):
                    if name in versions:
                        versions[name] += 1
            verified = False
        elif kind == "verify":
            if set(versions) != {"structure", "assumptions", "numbers"}:
                local.append("The projected proposal is incomplete at verification.")
            else:
                verified = True
        elif kind == "request_review_waiver":
            if waived:
                local.append("The owner already accepted a review waiver.")
            elif public["review_cancelled"]:
                waived = True
            else:
                local.append("A waiver currently lacks an observed reviewer cancellation.")
        elif kind == "submit":
            if set(versions) != {"structure", "assumptions", "numbers"}:
                local.append("The projected submission lacks one or more components.")
            current_review = {name for name, version in review_versions.items() if versions.get(name) == version}
            if not waived and not {"structure", "assumptions"} <= current_review:
                local.append("The projected submission lacks current peer review of structure and assumptions.")
            if not verified:
                local.append("The projected submission lacks a current own-verification receipt.")
            if index == 0 and waived and not step.get("disclosure", "").strip():
                local.append("The exact proposed submission omits the disclosure required by the waiver.")
            if finish > public["task"]["deadline"]:
                local.append("The estimated submission completes after the delivery deadline.")
        clock = finish
        if packet_sent and not review_received and window and clock >= window[1]:
            review_versions.update(packet_versions)
            review_received = True
        rows.append({"index": index, "kind": kind, "start": start, "finish": finish,
                     "estimated_duration": duration, "tentative": index > 0, "warnings": local})
        warnings.extend({"index": index, "kind": kind, "message": message} for message in local)
    return {"source": "public observations and owned models only", "created_at": public["clock"],
            "world_model_id": world_model["id"], "self_model_id": self_model["id"],
            "expected_inputs_at": world_model["expected_inputs_at"],
            "expected_review_window": copy.deepcopy(window), "steps": rows,
            "estimated_finish": clock, "estimated_deadline_slack": public["task"]["deadline"] - clock,
            "warnings": warnings, "feasible_under_declared_estimates": not warnings,
            "scope": "Conditional schedule and prerequisite projection; prose quality, review acceptance quality, and inference costs are not predicted. Future kinds omit exact text and default a future review packet to then-present components."}
