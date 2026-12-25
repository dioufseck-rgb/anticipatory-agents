"""Thin supplied adapters: native B2 execution, unchanged ED1 queries, L1 admission.

Schemas are declared/versioned metadata. B2 still rejects new fields/phases;
this module does not implement structural extension, migration, or rollback.
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from studies.experiment_design_ed1 import policy, service
from studies.model_lifetime_l1 import lifecycle
from studies.workshop_b2 import reference
from .contracts import ExperimentRequest, ModelEvent, TraceRow


def source_hashes():
    modules = (reference, policy, service, lifecycle)
    root = Path(__file__).resolve().parents[2]
    paths = [Path(m.__file__).resolve() for m in modules]
    paths += [Path(__file__).with_name(n) for n in ("contracts.py", "adapters.py", "decision.py")]
    return tuple((p.relative_to(root).as_posix(), sha256(p.read_bytes()).hexdigest()) for p in paths)


B2_SCHEMA = {"schema_version": "b2-public-state-v1", "extensible_contract": True,
             "implemented_extensions": False,
             "fields": {"now": "number", "jobs": "job-parameter mapping",
                        "done": "completion-time mapping", "machines": "two machine states"},
             "phases": ["idle", "setup", "process", "await_inspection", "inspect", "rework"]}


class B2ModelAdapter:
    """A planning-state clone. Outcomes are explicit scenario inputs, never fetched from a world."""
    def __init__(self, snapshot, *, outcomes=None, model_store=None):
        self._store = model_store
        self._outcomes = deepcopy(outcomes or {})
        self._version = model_store.version if model_store else service.MODEL_VERSION
        self.source_hashes = model_store.source_hashes if model_store else source_hashes()
        self.restore(snapshot)

    @property
    def version(self): return self._version

    @property
    def schema(self): return deepcopy(B2_SCHEMA)

    @property
    def assumptions(self):
        return ({"id": "b2-fixed-mechanism", "source": "public B2 contract",
                 "scope": "stable mechanism; first inspection scenario passed explicitly"},)

    def restore(self, snapshot):
        service.validate_snapshot(snapshot)
        self._state = deepcopy(snapshot)

    def _advance(self, action, until):
        budget = service.WorkBudget(100000)
        advance = self._store.model.advance if self._store else service.native_advance
        result, finished = advance(self._state, action, until, self._outcomes, budget)
        if not finished:
            raise RuntimeError("native adapter transition safety cap reached")
        service.validate_snapshot(result)
        self._state = deepcopy(result)
        return self.observe()

    def inject(self, event):
        if not isinstance(event, ModelEvent) or event.kind != "action" or set(event.payload) != {"action"}:
            raise ValueError("B2 adapter accepts only an explicit action event")
        action_id = event.payload["action"]
        actions = policy.legal_actions(self._state)
        if action_id not in actions:
            raise ValueError("illegal action")
        # Commits through native transitions at the current instant. This never
        # treats a report as physical truth or performs a schema migration.
        self._advance(actions[action_id], self._state["now"])

    def advance(self, until): return self._advance(None, until)
    def next_event_time(self): return policy.next_event(self._state)
    def legal_actions(self): return tuple(policy.legal_actions(self._state))
    def observe(self): return deepcopy(self._state)


class ED1KernelAdapter:
    def __init__(self, snapshot, *, planning_seed, failure_probability=.3,
                 work_limit=100000, max_rounds=3, model_store=None):
        # A generous safety cap permits the declared complete scenario bundle.
        # If exhausted, the selector rejects partial evidence explicitly.
        kwargs = dict(planning_seed=planning_seed, failure_probability=failure_probability,
                      work_limit=work_limit, max_rounds=max_rounds)
        self._model_store = model_store
        self.session = (model_store.model.service(snapshot, **kwargs) if model_store else
                        service.ExperimentService(snapshot, **kwargs))
        self.source_hashes = model_store.source_hashes if model_store else source_hashes()
        self.trace = []

    @property
    def snapshot(self): return self.session.snapshot
    @property
    def snapshot_id(self): return self.session.snapshot_id
    @property
    def model_version(self): return self.session.model_version
    @property
    def failure_probability(self): return self.session.failure_probability
    @property
    def budget(self): return self.session.budget
    @property
    def ledger(self): return self.session.ledger
    @property
    def rounds(self): return self.session.rounds
    @property
    def max_rounds(self): return self.session.max_rounds

    def submit(self, request):
        value = request.to_ed1() if isinstance(request, ExperimentRequest) else deepcopy(request)
        response = self.session.submit(value)
        self.trace.append(TraceRow(time=self.snapshot["now"], kind="model_query", source="ED1KernelAdapter",
                                   model_version=self.model_version, snapshot_id=self.snapshot_id,
                                   payload={"request": deepcopy(value), "response": deepcopy(response)},
                                   source_hashes=self.source_hashes))
        return response

    def project_action(self, action_id):
        model = B2ModelAdapter(self.snapshot, model_store=self._model_store)
        model.inject(ModelEvent("action", {"action": action_id}))
        return model.observe()

    def invalidate(self): self.session.invalidate()


class L1ModelStoreAdapter:
    """One admitted artifact. No API that falsely implies hot-state migration."""
    def __init__(self, directory, *, trusted_code=False):
        self.model = lifecycle.ReusableModel(directory, trusted_code=trusted_code)
        self.version = "l1-sha256:" + self.model.model_hash
        self.source_hashes = source_hashes() + (("admitted_model.py", self.model.model_hash),)

    @staticmethod
    def admit(source, destination, **kwargs):
        return lifecycle.admit(source, destination, **kwargs)

    def service(self, snapshot, **kwargs):
        return ED1KernelAdapter(snapshot, model_store=self, **kwargs)

    def new_model(self, snapshot, *, outcomes=None):
        return B2ModelAdapter(snapshot, outcomes=outcomes, model_store=self)
