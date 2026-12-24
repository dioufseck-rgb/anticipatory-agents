from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json
import math
import tempfile
import unittest
import os
import shutil

from studies.model_build import admission, domain, experiment
from studies.model_build.__main__ import FixtureProvider
from studies.model_build.execution import Predictor
from studies.model_build.provider import CallLimit, Provider, ProviderInfrastructureStop
from studies.model_build.reference import Schedule, simulate

CONFIG = json.loads((experiment.HERE.parents[1] / "experiments/model_build_b1.json").read_text())


class Dynamics(unittest.TestCase):
    def test_public_native_traces(self):
        for check in admission.public_checks():
            self.assertTrue(admission.match(check["expected"], simulate(check["request"])))

    def test_384_generated_native_traces(self):
        checks = admission.hidden_checks(113800, cases=16)
        self.assertEqual(len(checks), 384)
        for check in checks:
            self.assertTrue(admission.match(check["expected"], simulate(check["request"])))

    def test_output_is_pure(self):
        model = Schedule(admission.public_checks()[0]["request"])
        model.state = model.intTransition()
        before = deepcopy(model.state)
        self.assertEqual(model.outputFnc(), model.outputFnc())
        self.assertEqual(model.state, before)

    def test_wait_then_urgent_job(self):
        state = domain.initial(admission.public_checks()[0]["request"]["jobs"])
        self.assertEqual(domain.exact_values(state), {"start:P": 40.0, "wait": 0.0})
        state = domain.step(state, "wait")
        self.assertEqual(state["now"], 1)
        state = domain.step(state, "start:Q")
        state = domain.step(state, "start:P")
        self.assertEqual(state["cost"], 0)
        self.assertEqual(state["now"], 8)

    def test_rule_is_not_oracle(self):
        state = domain.initial(admission.public_checks()[0]["request"]["jobs"])
        self.assertEqual(domain.rule(state), "start:P")
        self.assertGreater(domain.exact_values(state)[domain.rule(state)], 0)

    def test_illegal_unreleased_start(self):
        state = domain.initial(admission.public_checks()[0]["request"]["jobs"])
        with self.assertRaises(ValueError):
            domain.step(state, "start:Q")

    def test_wait_does_not_force_new_arrival(self):
        # At t=1 it is optimal to do A before the new arrival B.
        jobs = [{"id":"A", "release":0, "duration":1, "due":1, "weight":100},
                {"id":"B", "release":1, "duration":5, "due":100, "weight":1}]
        state = domain.initial(jobs)
        self.assertEqual(domain.exact_values(state)["wait"], 100)

    def test_native_values_match_oracle(self):
        for seed in range(15):
            state = domain.initial(domain.generated_case(seed))
            while domain.remaining(state):
                orders, requests, n = domain.query_requests(state)
                q = domain.interpret(state, orders, requests, [simulate(r) for r in requests], n)
                self.assertEqual(q, domain.exact_values(state))
                state = domain.step(state, min(q, key=q.get))

    def test_independent_bellman_values(self):
        def recurse(state):
            q = {}
            for action in domain.legal_actions(state):
                after = domain.step(state, action)
                q[action] = after["cost"] - state["cost"]
                if domain.remaining(after):
                    q[action] += min(recurse(after).values())
            return q
        for seed in range(12):
            state = domain.initial(domain.generated_case(seed))
            self.assertEqual(domain.exact_values(state), recurse(state))

    def test_bad_traces_rejected(self):
        req = admission.public_checks()[0]["request"]
        for trace in ([], [{"id":"P", "start":0, "finish":float("nan")},
                          {"id":"Q", "start":5, "finish":7}],
                      [{"id":"P", "start":0, "finish":5}, {"id":"Q", "start":4, "finish":7}]):
            with self.assertRaises(ValueError):
                domain.check_trace(req, trace)


class Boundaries(unittest.TestCase):
    def test_local_generated_code_is_disallowed(self):
        with self.assertRaises(ValueError):
            Predictor(__file__, trusted_fixture=True)
        with self.assertRaises(ValueError):
            Predictor(__file__)

    def test_trusted_reference_worker(self):
        predictor = Predictor(experiment.HERE / "reference.py", trusted_fixture=True)
        check = admission.assess(predictor, admission.public_checks())
        self.assertTrue(check["pass"])
        self.assertEqual(check["timing"]["simulation_calls"], 6)

    def test_builder_never_gets_hidden_case_or_reference(self):
        seen = []
        class Fake:
            def ask(self, tag, messages, phase):
                seen.append(deepcopy(messages))
                return {"source":"def simulate(request): return []"}, {"event":"returned"}
        with tempfile.TemporaryDirectory() as d:
            with patch.object(admission, "assess", return_value={"pass":True}):
                candidate, record = experiment.build(Fake(), Path(d)/"build", CONFIG, "test-image")
            self.assertTrue(record["accepted"])
            self.assertEqual(record["source_sha256"], experiment.sha(candidate))
        packet = json.loads(seen[0][-1]["content"])
        self.assertEqual(set(packet), {"task", "public_checks"})
        self.assertEqual(packet["public_checks"], admission.public_checks())
        self.assertNotIn("evaluation_seed", json.dumps(seen))
        self.assertNotIn("class Schedule", json.dumps(seen))

    def test_failed_build_stays_failed(self):
        class Bad:
            def ask(self, *args):
                return None, {"event":"returned"}
        with tempfile.TemporaryDirectory() as d:
            candidate, record = experiment.build(Bad(), Path(d)/"build", CONFIG, "test-image")
            self.assertIsNone(candidate)
            self.assertFalse(record["accepted"])
            self.assertEqual(record["attempts"], 3)

    def test_build_provider_failure_not_retried(self):
        class Bad:
            def ask(self, *args):
                return None, {"event":"provider_failure"}
        with tempfile.TemporaryDirectory() as d:
            candidate, record = experiment.build(Bad(), Path(d)/"build", CONFIG, "test-image")
            self.assertEqual(record["attempts"], 1)

    def test_actor_packet_no_oracle(self):
        seen = []
        class Capture(FixtureProvider):
            def ask(self, tag, messages, phase):
                seen.append(json.loads(messages[-1]["content"]))
                return super().ask(tag, messages, phase)
        experiment.episode(Capture(), domain.generated_case(900), "worksheet", None, "test", CONFIG)
        self.assertTrue(all(set(p) == {"state", "legal_actions", "worksheet", "predicted_remaining_costs",
                                     "prediction_unavailable"} for p in seen))
        self.assertTrue(all(p["predicted_remaining_costs"] is None for p in seen))
        self.assertNotIn("reference_values", json.dumps(seen))

    def test_invalid_commit_keeps_failure_and_fallback(self):
        class Bad:
            def ask(self, *args):
                return {"action":"start:NONEXISTENT", "worksheet":""}, {"event":"returned"}
        result = experiment.episode(Bad(), domain.generated_case(8), "worksheet", None, "test", CONFIG)
        self.assertEqual(result["invalid_decisions"], len(result["decisions"]))
        self.assertTrue(all(not d["optimal"] and d["fallback"] for d in result["decisions"]))
        self.assertEqual(len(result["decisions"][-1]["after"]["completed"]), 4)

    def test_failed_query_does_not_stop_episode(self):
        class Bad:
            def batch(self, req):
                raise TimeoutError()
        result = experiment.episode(FixtureProvider(), domain.generated_case(8), "built", Bad(), "test", CONFIG)
        self.assertEqual(result["query_failures"], len(result["decisions"]))
        self.assertEqual(result["episode_regret"], 0)


class Accounting(unittest.TestCase):
    def test_auth_failure_stops_after_recording(self):
        class Rejected(Exception):
            status_code = 401
        class Client:
            def __init__(self): self.responses = self
            def create(self, **kw): raise Rejected()
        with tempfile.TemporaryDirectory() as d:
            p = Provider(d, CONFIG, client=Client())
            with self.assertRaises(ProviderInfrastructureStop):
                p.ask("auth", [], "build")
            rows = [json.loads(x) for x in (Path(d)/"api.jsonl").read_text().splitlines()]
            self.assertEqual(rows[-1]["status_code"], 401)
            self.assertEqual(p.count, 1)
    def test_real_sdk_request_offline(self):
        try:
            import httpx2
            from openai import OpenAI
        except ImportError:
            self.skipTest("optional OpenAI SDK not installed")
        requests = []
        def respond(request):
            requests.append(json.loads(request.content))
            return httpx2.Response(200, json={"id":"fixture-response", "object":"response", "created_at":0,
                "model":CONFIG["model"], "status":"completed", "output":[{"type":"message", "id":"m1",
                  "status":"completed", "role":"assistant", "content":[{"type":"output_text",
                    "text":'{"action":"wait","worksheet":""}', "annotations":[]}]}],
                "usage":{"input_tokens":10,"output_tokens":5,"total_tokens":15,
                         "input_tokens_details":{"cached_tokens":0},"output_tokens_details":{"reasoning_tokens":0}}})
        with tempfile.TemporaryDirectory() as d:
            with httpx2.Client(transport=httpx2.MockTransport(respond)) as transport:
                client = OpenAI(api_key="offline-fixture", http_client=transport, max_retries=0)
                value, row = Provider(d, CONFIG, client=client).ask("offline", [{"role":"user","content":"JSON"}], "decision")
        self.assertEqual(value["action"], "wait")
        self.assertEqual(row["tokens"]["input"], 10)
        self.assertEqual(len(requests), 1)
        self.assertFalse(requests[0]["store"])
        self.assertEqual(requests[0]["text"]["format"]["type"], "json_object")

    def test_provider_usage_and_no_retry(self):
        response = SimpleNamespace(status="completed", id="fixture-response", output_text='{"action":"wait","worksheet":""}',
            usage=SimpleNamespace(input_tokens=100, output_tokens=20,
                                  input_tokens_details=SimpleNamespace(cached_tokens=10)))
        class Client:
            def __init__(self):
                self.responses = self
                self.calls = 0
            def create(self, **kw):
                self.calls += 1
                if self.calls == 1:
                    return response
                raise TimeoutError()
        cfg = {**CONFIG, "max_api_calls":2}
        with tempfile.TemporaryDirectory() as d:
            client = Client()
            provider = Provider(d, cfg, client=client)
            value, row = provider.ask("ok", [], "decision")
            self.assertEqual(row["tokens"]["cached_input"], 10)
            self.assertIsNone(row["estimated_usd"])
            value, row = provider.ask("failed", [], "decision")
            self.assertIsNone(value)
            self.assertEqual(row["event"], "provider_failure")
            self.assertEqual(client.calls, 2)
            with self.assertRaises(CallLimit):
                provider.ask("over", [], "decision")

    def test_break_even_includes_build_cost_and_reversals(self):
        rows = []
        for i in range(3):
            for arm in experiment.ARMS:
                rows.append({"replicate":0, "case":i, "arm":arm, "realized_cost":1,
                             "episode_regret":0, "invalid_decisions":0, "query_failures":0,
                             "decisions": [],
                             "decision_seconds": [1,20,1][i] if arm == "built" else 10})
        result = experiment.summarize(rows, [{"accepted":True, "construction_seconds":5}])
        curve = result["break_even"][0]
        self.assertEqual(curve["first_crossing"], 1)
        self.assertEqual(curve["sustained_crossing"], 3)
        result = experiment.summarize(rows, [{"accepted":False, "construction_seconds":5}])
        self.assertIsNone(result["break_even"][0]["first_crossing"])

    def test_frozen_mutation_stops_instead_of_falling_back(self):
        class Fake:
            source = experiment.HERE / "reference.py"
        with self.assertRaises(experiment.FrozenArtifactChanged):
            experiment.episode(FixtureProvider(), domain.generated_case(2), "built", Fake(), "test", CONFIG,
                               frozen_sha="wrong-frozen-hash")


class LocalIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("bwrap"):
            raise unittest.SkipTest("bubblewrap unavailable; Docker has a separate CI check")
        from studies.model_build.isolation import identity
        cls.runtime = identity()
        if not admission.assess(Predictor(experiment.HERE/'reference.py', image=cls.runtime), admission.public_checks())["pass"]:
            raise unittest.SkipTest("bubblewrap namespaces unavailable in this host")

    def test_native_predictions_isolated(self):
        result = admission.assess(Predictor(experiment.HERE/'reference.py', image=self.runtime), admission.hidden_checks(939500))
        self.assertTrue(result["pass"])
        self.assertEqual(len(result["checks"]), 96)

    def test_no_host_files_credentials_network_or_writes(self):
        with tempfile.TemporaryDirectory() as d:
            sentinel = Path(d)/"host-only.txt"
            sentinel.write_text("host-only-canary")
            source = Path(d)/"model.py"
            assertions = '''
import os, socket
assert 'OPENAI_API_KEY' not in os.environ
assert 'B1_HOST_SECRET' not in os.environ
assert not os.path.exists(HOST_SENTINEL)
try:
    socket.socket()
except PermissionError:
    pass
else:
    raise AssertionError('network permitted')
try:
    open('/candidate/model.py', 'w')
except OSError:
    pass
else:
    raise AssertionError('source writable')
'''.replace('HOST_SENTINEL', repr(str(sentinel)))
            source.write_text(assertions + (experiment.HERE/'reference.py').read_text())
            with patch.dict(os.environ, {"B1_HOST_SECRET":"canary", "OPENAI_API_KEY":"offline-canary"}):
                result = admission.assess(Predictor(source, image=self.runtime), admission.public_checks())
            self.assertTrue(result["pass"], result)

    def test_infinite_candidate_times_out(self):
        with tempfile.TemporaryDirectory() as d:
            source=Path(d)/"model.py"; source.write_text("while True: pass\n")
            import subprocess
            with self.assertRaises(subprocess.TimeoutExpired):
                Predictor(source, image=self.runtime, timeout=0.25).batch([admission.public_checks()[0]["request"]])


if __name__ == "__main__":
    unittest.main()
