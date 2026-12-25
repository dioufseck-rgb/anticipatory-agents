"""Phase-A component records and interfaces; no structural migration implementation.

Frozen records prevent rebinding. Adapters copy mutable payloads at boundaries;
these contracts are serialization records, not a security/immutability sandbox.
"""
from dataclasses import dataclass, field
from typing import Any, Mapping, Protocol, runtime_checkable
from copy import deepcopy
from math import isfinite


@dataclass(frozen=True)
class Report:
    report_id: str
    observed_at: float
    received_at: float
    source: str
    kind: str
    payload: Mapping[str, Any] = field(default_factory=dict)
    retracts: tuple[str, ...] = ()


def report_to_scheduler(report: Report, *, sequence: int) -> dict:
    """Explicit bridge from typed observation times to the DEVS report port.

    This preserves provenance and retraction references; it does not reconcile
    conflicting evidence or promote report contents to verified physical state.
    """
    if not isinstance(report, Report) or type(sequence) is not int or sequence <= 0:
        raise ValueError('typed report and positive source sequence required')
    for value in (report.observed_at, report.received_at):
        if type(value) not in (int, float) or not isfinite(value) or value < 0:
            raise ValueError('report times must be finite and nonnegative')
    if report.observed_at > report.received_at:
        raise ValueError('observation cannot follow report receipt')
    return {'report_id': report.report_id, 'kind': report.kind, 'source': report.source,
            'event_time': report.observed_at, 'received_time': report.received_at,
            'sequence': sequence, 'values': deepcopy(dict(report.payload)),
            'retracts': list(report.retracts)}


@dataclass(frozen=True)
class StateUpdate:
    values: Mapping[str, Any]
    confidence: float
    source: str
    observed_at: float
    status: str = "observed"
    retracts: tuple[str, ...] = ()


@dataclass(frozen=True)
class ModelEvent:
    kind: str
    payload: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Prediction:
    prediction_id: str
    event: str
    at: float
    issued_at: float
    model_version: str
    expected: Mapping[str, Any] = field(default_factory=dict)
    assumption_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class Decision:
    action: str | None
    next_time: float | None
    model_version: str
    status: str
    predictions: tuple[Prediction, ...] = ()
    margin: float | None = None
    scenario_ids: tuple[str, ...] = ()
    values: tuple[tuple[str, float], ...] = ()
    reason: str | None = None
    source_hashes: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class ExperimentRequest:
    query_id: str
    snapshot_id: str
    model_version: str
    root_actions: tuple[str, ...]
    replications: int = 8
    continuation_policy: str = "fixed_rule_v1"
    conditions: tuple[tuple[str, str], ...] = ()
    outputs: tuple[str, ...] = ("cost", "remaining_commitments")
    horizon_kind: str = "completion"
    event_epochs: int | None = None

    def to_ed1(self) -> dict:
        horizon = {"kind": self.horizon_kind}
        if self.horizon_kind == "events":
            horizon["event_epochs"] = self.event_epochs
        return {"query_id": self.query_id, "snapshot_id": self.snapshot_id,
                "model_version": self.model_version,
                "query_type": "compare_actions" if len(self.root_actions) > 1 else "scenario_diagnostic",
                "root_actions": list(self.root_actions), "replications": self.replications,
                "continuation_policy": self.continuation_policy,
                "conditions": [{"job": j, "first_inspection": value} for j, value in self.conditions],
                "horizon": horizon, "outputs": list(self.outputs)}


@dataclass(frozen=True)
class TraceRow:
    time: float
    kind: str
    source: str
    model_version: str
    snapshot_id: str
    payload: Mapping[str, Any] = field(default_factory=dict)
    source_hashes: tuple[tuple[str, str], ...] = ()
    trace_version: str = "situated-agent-trace-v1"


@runtime_checkable
class SituatedModel(Protocol):
    @property
    def version(self) -> str: ...
    @property
    def schema(self) -> Mapping[str, Any]: ...
    @property
    def assumptions(self) -> tuple[Mapping[str, Any], ...]: ...
    def restore(self, snapshot: Mapping[str, Any]) -> None: ...
    def inject(self, event: ModelEvent) -> None: ...
    def advance(self, until: float) -> Mapping[str, Any]: ...
    def next_event_time(self) -> float | None: ...
    def legal_actions(self) -> tuple[str, ...]: ...
    def observe(self) -> Mapping[str, Any]: ...


class ExperimentDesigner(Protocol):
    def design(self, kernel: Any) -> ExperimentRequest: ...


class Mapper(Protocol):
    def map(self, report: Report, state: Mapping[str, Any], schema: Mapping[str, Any]) -> StateUpdate: ...


class Decider(Protocol):
    def decide(self, snapshot: Mapping[str, Any], kernel: Any, *, next_time: float | None = None) -> Decision: ...
