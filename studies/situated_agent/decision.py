"""Computed selection on a complete paired scenario bundle; no oracle imports.

The experiment policy and weighted-tardiness norm are supplied. A safety-cap
failure is an explicit fallback, never a ranking of censored subset means.
"""
from math import isfinite
from statistics import mean

from studies.experiment_design_ed1 import policy, service
from .contracts import Decision, ExperimentRequest


class IncompleteEvidence(ValueError):
    pass


class FixedExperimentDesigner:
    def __init__(self, replications=8):
        if replications not in (1, 2, 4, 8):
            raise ValueError("ED1 supports 1, 2, 4, or 8 replications")
        self.replications = replications

    def design(self, kernel):
        return ExperimentRequest(query_id=f"phase-a-{kernel.session.rounds + 1}",
                                 snapshot_id=kernel.snapshot_id, model_version=kernel.model_version,
                                 root_actions=tuple(sorted(policy.legal_actions(kernel.snapshot))),
                                 replications=self.replications)


class ComputedDecider:
    def __init__(self, designer=None, *, strict=False):
        self.designer = designer or FixedExperimentDesigner()
        self.strict = strict

    @staticmethod
    def _complete_values(snapshot, kernel, request, response):
        roots = request.root_actions
        if response.get("status") != "ok":
            raise IncompleteEvidence("query_not_accepted")
        if (response.get("snapshot_id") != service.snapshot_id(snapshot) or
                response.get("model_version") != kernel.model_version or
                response.get("query_id") != request.query_id):
            raise IncompleteEvidence("evidence_identity_mismatch")
        if request.conditions or response.get("conditions"):
            raise IncompleteEvidence("conditional_ranking_not_implemented")
        if request.continuation_policy != "fixed_rule_v1" or response.get("continuation_policy") != "fixed_rule_v1":
            raise IncompleteEvidence("unsupported_continuation")
        if set(roots) != set(policy.legal_actions(snapshot)) or len(roots) != len(set(roots)):
            raise IncompleteEvidence("root_set_mismatch")
        grouped = {root: {} for root in roots}
        for path in response.get("paths", []):
            root = path.get("root_action")
            scenario = path.get("planning_replication_id")
            if root not in grouped or not isinstance(scenario, str) or scenario in grouped[root]:
                raise IncompleteEvidence("invalid_or_duplicate_path")
            value = path.get("terminal_cost")
            if (path.get("status") != "completed" or type(value) not in (int, float) or
                    not isfinite(value) or value < 0):
                raise IncompleteEvidence("incomplete_scenario_bundle")
            grouped[root][scenario] = float(value)
        ids = set(grouped[roots[0]])
        if len(ids) != request.replications or any(set(values) != ids for values in grouped.values()):
            raise IncompleteEvidence("unpaired_or_missing_scenarios")
        if set(response.get("paired_complete_replications", [])) != ids:
            raise IncompleteEvidence("paired_manifest_mismatch")
        values = tuple(sorted((root, mean(grouped[root][i] for i in sorted(ids))) for root in roots))
        return values, tuple(sorted(ids))

    def select(self, snapshot, kernel, request, response, *, next_time=None):
        if service.snapshot_id(snapshot) != kernel.snapshot_id:
            raise ValueError("snapshot differs from the query service")
        try:
            values, scenarios = self._complete_values(snapshot, kernel, request, response)
        except IncompleteEvidence as exc:
            if self.strict:
                raise
            action = policy.fixed_rule(snapshot, kernel.failure_probability)
            return Decision(action, self._next(kernel, action, next_time), kernel.model_version,
                            "fallback_incomplete_evidence", reason=str(exc), source_hashes=kernel.source_hashes)
        ranked = sorted(values, key=lambda item: (item[1], item[0]))
        action = ranked[0][0]
        margin = ranked[1][1] - ranked[0][1] if len(ranked) > 1 else None
        return Decision(action, self._next(kernel, action, next_time), kernel.model_version,
                        "computed_complete_pairs", margin=margin, scenario_ids=scenarios,
                        values=values, source_hashes=kernel.source_hashes)

    @staticmethod
    def _next(kernel, action, supplied):
        if supplied is not None:
            if not isfinite(supplied) or supplied <= kernel.snapshot["now"]:
                raise ValueError("next decision time must be in the future")
            return supplied
        # Phase A supplies an event-clock default. This is not the future C2
        # optimal wake-time policy; scheduler experiments may override it.
        return policy.next_event(kernel.project_action(action))

    def decide(self, snapshot, kernel, *, next_time=None):
        if service.snapshot_id(snapshot) != kernel.snapshot_id:
            raise ValueError("snapshot differs from the query service")
        actions = tuple(policy.legal_actions(snapshot))
        if not actions:
            return Decision(None, None, kernel.model_version, "terminal", source_hashes=kernel.source_hashes)
        if len(actions) == 1:
            return Decision(actions[0], self._next(kernel, actions[0], next_time), kernel.model_version,
                            "forced", source_hashes=kernel.source_hashes)
        request = self.designer.design(kernel)
        return self.select(snapshot, kernel, request, kernel.submit(request), next_time=next_time)
