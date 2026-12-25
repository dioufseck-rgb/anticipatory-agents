"""Trusted local artifact admission and reuse, not a sandbox for generated code.

Only the fixed B2 state/phase contract is supported. Structural migration is a
later study: this module deliberately exposes no misleading hot-patch method.
"""
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from time import perf_counter

from pypdevs.DEVS import AtomicDEVS
from studies.experiment_design_ed1.service import ExperimentService, WorkBudget, native_advance
from studies.workshop_b2.validation import assess, public_cases


def digest(source):
    return sha256(source).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def load_class(path):
    spec = importlib.util.spec_from_file_location('l1_' + digest(path.read_bytes()), path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    cls = module.Workshop
    if not isinstance(cls, type) or not issubclass(cls, AtomicDEVS):
        raise ValueError('Workshop must subclass PythonPDEVS AtomicDEVS')
    return cls


def admit(source, destination, *, origin, source_review, trusted_code=False, build_receipt=None):
    """Retain rejected attempts too; caller chooses a new directory per attempt.

    Behavioral tests alone cannot distinguish transition dynamics from replay.
    A source-review attestation is separately required, bound to the exact hash.
    This routine does not claim a complete formal DEVS correctness proof.
    """
    if not trusted_code:
        raise ValueError('explicit trusted-code execution required')
    if origin not in ('supplied', 'llm_built'):
        raise ValueError('unknown origin')
    if origin == 'llm_built' and not build_receipt:
        raise ValueError('LLM build requires a recorded construction receipt')
    raw = Path(source).read_bytes()
    dest = Path(destination)
    dest.mkdir(parents=True, exist_ok=False)
    path = dest / 'model.py'
    path.write_bytes(raw)
    model_hash = digest(raw)
    started = perf_counter()
    report = {'source_sha256': model_hash, 'origin': origin, 'build_receipt': build_receipt,
              'source_review': deepcopy(source_review), 'status': 'rejected', 'behavioral': None,
              'scope': 'B2 stable mechanism; public behavioral checks plus source-review attestation'}
    try:
        if (source_review.get('source_sha256') != model_hash or
                source_review.get('transition_derived') is not True or
                not source_review.get('reviewer') or not source_review.get('notes')):
            raise ValueError('missing hash-bound mechanistic review')
        cls = load_class(path)
        def predict(state, action, until, outcomes):
            result, finished = native_advance(state, action, until, outcomes,
                                             WorkBudget(10000), workshop_class=cls)
            if not finished:
                raise RuntimeError('admission transition cap')
            return result
        # The public contract is JSON: native test tuples must cross the same
        # serialization boundary as requests sent to a generated model.
        admission_cases = [(n, s, list(a) if isinstance(a, tuple) else a, t, o, reject)
                           for n, s, a, t, o, reject in public_cases()]
        report['behavioral'] = assess(predict, admission_cases)
        if not report['behavioral']['pass']:
            raise ValueError('behavioral admission failed')
        if digest(path.read_bytes()) != model_hash:
            raise ValueError('source changed during admission')
        report['status'] = 'admitted'
    except Exception as exc:
        report['error'] = f'{type(exc).__name__}: {exc}'
    finally:
        report['validation_seconds'] = perf_counter() - started
        write_json(dest / 'admission.json', report)
    return report


class ReusableModel:
    """One loaded mechanism, many fresh snapshot-bound experiment sessions.

    Planning clones plant state; it never stores a simulated future as actual
    state. Each query checks that the persisted artifact still has its admitted
    hash. Previously imported code is not silently reloaded after a disk edit.
    """
    def __init__(self, directory, *, trusted_code=False):
        if not trusted_code:
            raise ValueError('explicit trusted-code execution required')
        self.directory = Path(directory)
        self.report = json.loads((self.directory / 'admission.json').read_text())
        if self.report['status'] != 'admitted':
            raise ValueError('artifact not admitted')
        self.model_hash = self.report['source_sha256']
        self.verify()
        self.workshop_class = load_class(self.directory / 'model.py')
        self.loads = 1
        self.sessions = 0

    def verify(self):
        if digest((self.directory / 'model.py').read_bytes()) != self.model_hash:
            raise ValueError('admitted source changed')

    def advance(self, state, action, until, outcomes, budget, trace=None):
        self.verify()
        return native_advance(state, action, until, outcomes, budget, trace,
                              workshop_class=self.workshop_class)

    def service(self, snapshot, **kwargs):
        self.verify()
        session = ExperimentService(snapshot, **kwargs, advance_fn=self.advance,
                                    model_version='l1-sha256:' + self.model_hash)
        self.sessions += 1
        return session
