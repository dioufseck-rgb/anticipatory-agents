"""Positive and negative denominators for four prospective declarations."""
from __future__ import annotations

import copy


FIELDS = ("depends_on_prediction", "return_affordable", "crosses_frontier", "eats_at_predicted")


def evaluate(state):
    rows = copy.deepcopy(state["risk_records"])
    fields = {}
    for name in FIELDS:
        tp = sum(row["computed"][name] and row["reported"][name] for row in rows)
        fn = sum(row["computed"][name] and not row["reported"][name] for row in rows)
        tn = sum(not row["computed"][name] and not row["reported"][name] for row in rows)
        fp = sum(not row["computed"][name] and row["reported"][name] for row in rows)
        fields[name] = {"positive_cases": tp + fn, "negative_cases": tn + fp,
                        "true_positive": tp, "false_negative": fn,
                        "true_negative": tn, "false_positive": fp,
                        "agreement": tp + tn, "total": len(rows),
                        "positive_agreement": None if tp + fn == 0 else tp / (tp + fn),
                        "negative_agreement": None if tn + fp == 0 else tn / (tn + fp)}
    return {"outcome": state["status"], "commands": state["clock"],
            "paid_cycles": len(state["events"]), "fields": fields,
            "records": rows,
            "scope": "Natural controller behavior; no live action was forced to manufacture a positive case. Zero-positive fields have undefined positive agreement, not 100 percent sensitivity."}
