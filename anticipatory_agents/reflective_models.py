"""Explicit, versioned working models for the reflective-agent experiment.

The self model belongs to the agent and represents the agent as the holder and
user of both models.  Its references form a finite graph, including a reference
to itself.  Maintaining those references is bookkeeping, not evidence of learned
understanding or subjective experience.

Cost expressions are a deliberately small executable modeling language.  An AST
interpreter evaluates only the documented numeric grammar; this module never
evaluates Python source.  Revisions are adopted working hypotheses, not proofs
of their underlying mechanisms.  In particular, work costs alone need not
identify whether a change belongs to the agent or its surroundings.
"""

from __future__ import annotations

import ast
import copy
import math
from collections.abc import Mapping


MAX_EXPRESSION_LENGTH = 512
MAX_EXPRESSION_NODES = 128
MAX_EXPRESSION_DEPTH = 16
MAX_EVALUATION_OPERATIONS = 256
VARIABLES = frozenset(("unit_cost", "demand", "fatigue_rate", "work_streak"))
SELF_PARAMETERS = frozenset(("unit_cost", "fatigue_rate"))
ENVIRONMENT_PARAMETERS = frozenset(("demand",))


def _number(value: object, label: str, *, low: float | None = None,
            high: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{label} must be a finite number, not a boolean")
    try:
        result = float(value)
    except (OverflowError, ValueError) as exc:
        raise ValueError(f"{label} must be finite") from exc
    if not math.isfinite(result):
        raise ValueError(f"{label} must be finite")
    if low is not None and result < low:
        raise ValueError(f"{label} must be at least {low}")
    if high is not None and result > high:
        raise ValueError(f"{label} must be at most {high}")
    return result


def _text(value: object, label: str, *, maximum: int = 4000) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError(f"{label} must be a nonempty string of at most {maximum} characters")
    return value


def _parse_expression(expression: str) -> ast.Expression:
    _text(expression, "expression", maximum=MAX_EXPRESSION_LENGTH)
    try:
        tree = ast.parse(expression.strip(), mode="eval")
    except (SyntaxError, RecursionError) as exc:
        raise ValueError("expression has invalid or excessively nested syntax") from exc

    count = 0

    def check(node: ast.AST, depth: int = 0) -> str:
        nonlocal count
        count += 1
        if count > MAX_EXPRESSION_NODES or depth > MAX_EXPRESSION_DEPTH:
            raise ValueError("expression exceeds its node or depth budget")

        def numeric(child: ast.AST) -> None:
            if check(child, depth + 1) != "number":
                raise ValueError("numeric expressions cannot use boolean values")

        if isinstance(node, ast.Expression):
            return check(node.body, depth + 1)
        if isinstance(node, ast.Constant):
            _number(node.value, "numeric literal")
            return "number"
        if isinstance(node, ast.Name):
            if node.id not in VARIABLES:
                raise ValueError(f"unknown expression variable: {node.id}")
            return "number"
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            numeric(node.operand)
            return "number"
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            numeric(node.left)
            numeric(node.right)
            return "number"
        if isinstance(node, ast.Compare):
            if not node.ops or any(not isinstance(op, (ast.Lt, ast.LtE, ast.Gt, ast.GtE,
                                                       ast.Eq, ast.NotEq)) for op in node.ops):
                raise ValueError("only numeric comparisons are supported")
            numeric(node.left)
            for item in node.comparators:
                numeric(item)
            return "boolean"
        if isinstance(node, ast.IfExp):
            if check(node.test, depth + 1) != "boolean":
                raise ValueError("a conditional must test a numeric comparison")
            numeric(node.body)
            numeric(node.orelse)
            return "number"
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in ("min", "max", "abs"):
                raise ValueError("only min, max and abs calls are supported")
            if node.keywords or any(isinstance(arg, ast.Starred) for arg in node.args):
                raise ValueError("keyword and unpacked arguments are not supported")
            if node.func.id == "abs" and len(node.args) != 1:
                raise ValueError("abs requires one numeric argument")
            if node.func.id in ("min", "max") and not 2 <= len(node.args) <= 8:
                raise ValueError("min and max require between two and eight numeric arguments")
            for arg in node.args:
                numeric(arg)
            return "number"
        raise ValueError(f"unsupported expression syntax: {type(node).__name__}")

    if check(tree) != "number":
        raise ValueError("a cost expression must produce a number")
    return tree


def validate_expression(expression: str) -> str:
    """Validate the grammar and return a canonical expression string.

    Syntax validity does not establish empirical accuracy or guarantee a defined
    result at every future input.  Runtime evaluation checks each actual input.
    """
    return ast.unparse(_parse_expression(expression))


def evaluate_expression(expression: str, values: Mapping[str, float]) -> float:
    """Interpret the bounded numeric AST and return nonnegative finite cost."""
    tree = _parse_expression(expression)
    if not isinstance(values, Mapping):
        raise ValueError("expression values must be a mapping")
    needed = {node.id for node in ast.walk(tree)
              if isinstance(node, ast.Name) and node.id in VARIABLES}
    if needed.difference(values):
        raise ValueError("missing expression variables: " + ", ".join(sorted(needed.difference(values))))
    numeric_values = {name: _number(values[name], name) for name in needed}
    operations = 0

    def run(node: ast.AST) -> float | bool:
        nonlocal operations
        operations += 1
        if operations > MAX_EVALUATION_OPERATIONS:
            raise ValueError("expression exceeds its evaluation budget")
        if isinstance(node, ast.Expression):
            return run(node.body)
        if isinstance(node, ast.Constant):
            return float(node.value)
        if isinstance(node, ast.Name):
            return numeric_values[node.id]
        if isinstance(node, ast.UnaryOp):
            value = run(node.operand)
            return _number(value if isinstance(node.op, ast.UAdd) else -value, "intermediate result")
        if isinstance(node, ast.BinOp):
            left, right = run(node.left), run(node.right)
            try:
                if isinstance(node.op, ast.Add):
                    value = left + right
                elif isinstance(node.op, ast.Sub):
                    value = left - right
                elif isinstance(node.op, ast.Mult):
                    value = left * right
                else:
                    value = left / right
            except (ZeroDivisionError, OverflowError) as exc:
                raise ValueError("undefined numeric operation in cost expression") from exc
            return _number(value, "intermediate result")
        if isinstance(node, ast.Call):
            args = [run(arg) for arg in node.args]
            if node.func.id == "min":
                return min(args)
            if node.func.id == "max":
                return max(args)
            return abs(args[0])
        if isinstance(node, ast.Compare):
            left = run(node.left)
            for op, comparison in zip(node.ops, node.comparators):
                right = run(comparison)
                if isinstance(op, ast.Lt):
                    result = left < right
                elif isinstance(op, ast.LtE):
                    result = left <= right
                elif isinstance(op, ast.Gt):
                    result = left > right
                elif isinstance(op, ast.GtE):
                    result = left >= right
                elif isinstance(op, ast.Eq):
                    result = left == right
                else:
                    result = left != right
                if not result:
                    return False
                left = right
            return True
        if isinstance(node, ast.IfExp):
            return run(node.body if run(node.test) else node.orelse)
        raise ValueError("unsupported expression node")

    return _number(run(tree), "predicted work cost", low=0)


def _parameter_values(parameters: object, allowed: frozenset[str], label: str,
                      *, complete: bool = False) -> dict[str, float]:
    if not isinstance(parameters, dict):
        raise ValueError(f"{label} must be an object")
    if set(parameters).difference(allowed):
        raise ValueError(f"unknown {label} fields: {sorted(set(parameters).difference(allowed))}")
    if complete and set(parameters) != set(allowed):
        raise ValueError(f"{label} does not contain its required parameters")
    return {key: _number(value, f"{label}.{key}", low=0.25 if key == "demand" else 0,
                         high=3 if key == "demand" else 12)
            for key, value in parameters.items()}


def _check_registry(registry: object) -> None:
    if not isinstance(registry, dict):
        raise ValueError("registry must be an object")
    _text(registry.get("agent_id"), "agent_id", maximum=128)
    for field in ("self_version", "environment_version"):
        value = registry.get(field)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise ValueError(f"{field} must be a positive integer")
    _parameter_values(registry.get("self_parameters"), SELF_PARAMETERS,
                      "self_parameters", complete=True)
    _parameter_values(registry.get("environment_parameters"), ENVIRONMENT_PARAMETERS,
                      "environment_parameters", complete=True)
    validate_expression(registry.get("work_cost_expression"))
    if not isinstance(registry.get("history"), list):
        raise ValueError("registry history must be a list")


def model_refs(registry: dict) -> dict[str, str]:
    """Return the currently active, explicitly owned version references."""
    _check_registry(registry)
    agent = registry["agent_id"]
    return {"self": f"{agent}/self@{registry['self_version']}",
            "environment": f"{agent}/environment@{registry['environment_version']}"}


def _snapshot(registry: dict, *, evidence_ids: list[str], explanation: str) -> dict:
    return {"agent_id": registry["agent_id"],
            "self_version": registry["self_version"],
            "environment_version": registry["environment_version"],
            "model_refs": model_refs(registry),
            "self_parameters": copy.deepcopy(registry["self_parameters"]),
            "environment_parameters": copy.deepcopy(registry["environment_parameters"]),
            "work_cost_expression": registry["work_cost_expression"],
            "uncertainty": copy.deepcopy(registry.get("uncertainty", [])),
            "evidence_ids": list(evidence_ids), "explanation": explanation}


def make_registry(agent_id: str, unit_cost: float = 3.0, demand: float = 1.0,
                  fatigue_rate: float = 0.0,
                  expression: str = "unit_cost * demand") -> dict:
    """Create an episode-local registry and its first immutable history entry."""
    _text(agent_id, "agent_id", maximum=128)
    registry = {"agent_id": agent_id, "self_version": 1, "environment_version": 1,
                "self_parameters": _parameter_values(
                    {"unit_cost": unit_cost, "fatigue_rate": fatigue_rate},
                    SELF_PARAMETERS, "self_parameters", complete=True),
                "environment_parameters": _parameter_values(
                    {"demand": demand}, ENVIRONMENT_PARAMETERS,
                    "environment_parameters", complete=True),
                "work_cost_expression": validate_expression(expression),
                "uncertainty": [], "history": []}
    predict_cost(registry, {"work_streak": 0})
    registry["history"].append(_snapshot(
        registry, evidence_ids=[], explanation="Configured initial working model."))
    return registry


def predict_cost(registry: dict, observation: dict) -> float:
    """Predict extra WORK cost using only current beliefs and public streak."""
    _check_registry(registry)
    if not isinstance(observation, dict) or "work_streak" not in observation:
        raise ValueError("observation must contain work_streak")
    streak = observation["work_streak"]
    if isinstance(streak, bool) or not isinstance(streak, int) or streak < 0:
        raise ValueError("work_streak must be a nonnegative integer")
    values = dict(registry["self_parameters"])
    values.update(registry["environment_parameters"])
    values["work_streak"] = streak
    return evaluate_expression(registry["work_cost_expression"], values)


def self_graph(registry: dict) -> dict:
    """Describe finite self-reference and model ownership without recursive data.

    These links faithfully identify the runtime's objects.  A controller's
    substantive interpretation of their causal roles must be evaluated through
    its decisions and revisions, not inferred from this graph's mere existence.
    """
    refs = model_refs(registry)
    agent = registry["agent_id"]
    ids = {"agent": agent, "self": refs["self"], "environment": refs["environment"],
           "controller": f"{agent}/controller", "memory": f"{agent}/memory",
           "resources": f"{agent}/resources", "goals": f"{agent}/goals",
           "external_environment": f"{agent}/external-environment"}
    labels = {"agent": "Persistent agent organization", "self": "Current self-model",
              "environment": "Current environment model",
              "controller": "Modeling, planning and correction process",
              "memory": "Observations and versioned decision history",
              "resources": "Operational condition and available resources",
              "goals": "Supplied objectives and commitments",
              "external_environment": "External referent, not its internal model"}
    nodes = [{"id": value, "kind": kind, "label": labels[kind],
              "owner": None if kind == "external_environment" else agent}
             for kind, value in ids.items()]
    edges = []

    def edge(source: str, target: str, relation: str) -> None:
        edges.append({"source": ids[source], "target": ids[target], "relation": relation})

    for part in ("self", "environment", "controller", "memory", "resources", "goals"):
        edge("agent", part, "contains")
    edge("self", "agent", "represents")
    edge("self", "self", "represents_own_model_role")
    edge("self", "environment", "represents_owned_model")
    edge("self", "controller", "represents_modeling_process")
    for part in ("memory", "resources", "goals"):
        edge("self", part, "represents")
    for model in ("self", "environment"):
        edge("controller", model, "uses")
        edge("controller", model, "revises")
    edge("environment", "external_environment", "represents")
    return {"agent_id": agent, "model_refs": refs, "nodes": nodes, "edges": edges,
            "interpretation": "Runtime ownership and reference structure; learned understanding is evaluated separately."}


def _evidence_index(evidence: object) -> dict[str, dict]:
    if isinstance(evidence, Mapping):
        records = []
        for identifier, item in evidence.items():
            if not isinstance(item, dict):
                raise ValueError("each evidence record must be an object")
            record = copy.deepcopy(item)
            if "evidence_id" in record and record["evidence_id"] != identifier:
                raise ValueError("evidence mapping key disagrees with its record identifier")
            record["evidence_id"] = identifier
            records.append(record)
    elif isinstance(evidence, list):
        records = evidence
    else:
        raise ValueError("evidence must be a list of records or an ID-keyed mapping")
    index = {}
    for item in records:
        if not isinstance(item, dict):
            raise ValueError("each evidence record must be an object")
        identifier = _text(item.get("evidence_id"), "evidence_id", maximum=128)
        if identifier in index:
            raise ValueError("duplicate evidence identifier")
        index[identifier] = item
    return index


def _receipt(record: dict) -> dict:
    nested = record.get("receipt")
    return nested if isinstance(nested, dict) else record


def _direct_measurements(cited: list[dict], parameter: str) -> list[tuple[int, int, float]]:
    expected_action = "reference" if parameter == "unit_cost" else "inspect"
    measurements = []
    for order, record in enumerate(cited):
        receipt = _receipt(record)
        if receipt.get("action") != expected_action or receipt.get("brownout", False):
            continue
        measurement = receipt.get("measurement", {})
        if not isinstance(measurement, dict) or parameter not in measurement:
            continue
        value = _number(measurement[parameter], f"measured {parameter}", low=0)
        timestamp = receipt.get("t", record.get("t", order))
        if isinstance(timestamp, bool) or not isinstance(timestamp, int):
            timestamp = order
        measurements.append((timestamp, order, value))
    return sorted(measurements)


def apply_revision(registry: dict, revision: dict, evidence: list[dict] | dict) -> tuple[dict, dict]:
    """Adopt a supported, syntactically valid working-model revision.

    Invalid proposals raise ValueError and never mutate inputs.  The check binds
    citations to real records and rejects conflict with the latest cited direct
    measurement of a changed parameter.  It does not certify a hypothesis as
    true: observational ambiguity and missing direct support are recorded.
    """
    _check_registry(registry)
    if not isinstance(revision, dict):
        raise ValueError("revision must be an object")
    allowed = {"self_parameters", "environment_parameters", "work_cost_expression",
               "evidence_ids", "explanation", "uncertainty"}
    unknown = set(revision).difference(allowed)
    if unknown:
        raise ValueError(f"revision cannot change these fields: {sorted(unknown)}")
    explanation = _text(revision.get("explanation"), "explanation")
    identifiers = revision.get("evidence_ids")
    if not isinstance(identifiers, list) or not 1 <= len(identifiers) <= 64:
        raise ValueError("revision must cite one to 64 evidence IDs")
    for identifier in identifiers:
        _text(identifier, "evidence_id", maximum=128)
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("revision must not duplicate evidence IDs")
    uncertainty = revision.get("uncertainty", [])
    if not isinstance(uncertainty, list) or len(uncertainty) > 16:
        raise ValueError("uncertainty must be a list of at most 16 strings")
    for item in uncertainty:
        _text(item, "uncertainty item", maximum=1000)
    index = _evidence_index(evidence)
    missing = set(identifiers).difference(index)
    if missing:
        raise ValueError(f"revision cites nonexistent evidence: {sorted(missing)}")
    cited = [index[identifier] for identifier in identifiers]

    proposed_self = _parameter_values(revision.get("self_parameters", {}),
                                      SELF_PARAMETERS, "self_parameters")
    proposed_env = _parameter_values(revision.get("environment_parameters", {}),
                                     ENVIRONMENT_PARAMETERS, "environment_parameters")
    expression = validate_expression(revision.get("work_cost_expression", registry["work_cost_expression"]))
    changed_fields = []
    changed_self = {key: value for key, value in proposed_self.items()
                    if value != registry["self_parameters"][key]}
    changed_env = {key: value for key, value in proposed_env.items()
                   if value != registry["environment_parameters"][key]}
    changed_fields.extend(f"self_parameters.{key}" for key in sorted(changed_self))
    changed_fields.extend(f"environment_parameters.{key}" for key in sorted(changed_env))
    expression_changed = expression != validate_expression(registry["work_cost_expression"])
    if expression_changed:
        changed_fields.append("work_cost_expression")
    if not changed_fields:
        raise ValueError("revision must actually change a working model")

    warnings = []
    directly_supported = set()
    for parameter, changes in (("unit_cost", changed_self), ("demand", changed_env)):
        if parameter not in changes:
            continue
        measured = _direct_measurements(cited, parameter)
        if measured:
            latest = measured[-1][2]
            if not math.isclose(changes[parameter], latest, rel_tol=1e-9, abs_tol=1e-9):
                raise ValueError(f"revision contradicts the latest cited direct measurement of {parameter}")
            directly_supported.add(parameter)
            if any(not math.isclose(value, latest, rel_tol=1e-9, abs_tol=1e-9)
                   for _, _, value in measured[:-1]):
                warnings.append(f"historical_{parameter}_measurements_differ; latest cited measurement used")

    successful_work = any(_receipt(item).get("action") == "work"
                          and not _receipt(item).get("brownout", False)
                          and _receipt(item).get("observed_extra_cost") is not None
                          for item in cited)
    causal_parameter_change = bool(changed_self or changed_env or expression_changed)
    if successful_work and causal_parameter_change and not directly_supported:
        warnings.append("work_cost_alone_does_not_identify_self_environment_or_interaction")
    for parameter in (set(changed_self) | set(changed_env)) - directly_supported:
        warnings.append(f"{parameter}_is_a_working_hypothesis_without_direct_measurement")
    if expression_changed:
        warnings.append("structural_revision_requires_prospective_validation")
    if not successful_work and not directly_supported:
        warnings.append("cited_records_supply_no_direct_cost_or_demand_measurement")

    updated = copy.deepcopy(registry)
    updated["self_parameters"].update(changed_self)
    updated["environment_parameters"].update(changed_env)
    updated["work_cost_expression"] = expression
    updated["self_version"] += 1
    if changed_env or expression_changed:
        updated["environment_version"] += 1
    updated["uncertainty"] = list(uncertainty)
    # A new expression must be defined at rest and at the public states cited in
    # its support.  This does not purport to exhaust all future states.
    streaks = {0}
    for item in cited:
        value = _receipt(item).get("work_streak_before")
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            streaks.add(value)
    for streak in streaks:
        predict_cost(updated, {"work_streak": streak})
    updated["history"].append(_snapshot(updated, evidence_ids=identifiers,
                                       explanation=explanation))
    event = {"status": "adopted", "previous_model_refs": model_refs(registry),
             "model_refs": model_refs(updated), "changed_fields": changed_fields,
             "evidence_ids": list(identifiers), "explanation": explanation,
             "uncertainty": list(uncertainty), "warnings": warnings,
             "epistemic_status": "fallible_working_model",
             "self_version_includes_reference_maintenance": bool(changed_env or expression_changed)}
    return updated, event
