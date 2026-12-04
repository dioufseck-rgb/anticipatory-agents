"""One ordinary controller for all registered V0.9 profiles.

It alternates short execution batches with explicit replanning. It neither
diagnoses disturbances nor revises models, and is not an LLM or a learned policy.
Only a public packet and public organization descriptor enter choose_decision.
"""


def choose_decision(packet, organization):
    if packet["done"]:
        raise ValueError("episode has ended")
    if (organization["decision_index"] % 2
            and packet.get("plan_installations_remaining", 0) > 0):
        return {"packet_id": packet["packet_id"], "action": "replan",
                "rationale": "Periodically replace the plan using current owned models and public task state."}
    operation = next(op for op in organization["operations"] if op["name"] == "advance")
    arguments = set(operation["input_fields"]) - {"anticipation"}
    if len(arguments) != 1:
        raise ValueError("This demonstration requires one bounded batch-size argument")
    argument = arguments.pop()
    count = min(4, packet.get(argument + "_remaining", 4))
    return {"packet_id": packet["packet_id"], "action": "advance", argument: count,
            "rationale": "Execute up to four prepared actions, then reconsider the plan at the next boundary."}
