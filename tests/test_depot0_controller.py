import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from studies.depot0.controller import Config, COMMON_INSTRUCTIONS, WorkerUnavailable, constitution_text, instructions, run_decision
from studies.depot0.experiment import assignments
from studies.experiment_design_ed1.provider import EpisodeFailure


class Provider:
    def __init__(self,answers): self.answers=iter(answers);self.calls=[]
    def complete(self,call_id,call):
        self.calls.append(call)
        value=next(self.answers)
        if isinstance(value,Exception): raise value
        return value


class Worker:
    def __init__(self): self.sources=[]
    def run(self,source):
        self.sources.append(source)
        return {'status':'ok','stdout':'2','stderr':'','artifacts':[]}


class ControllerTests(unittest.TestCase):
    def run_one(self,provider,worker=None,arm='control',config=None):
        with tempfile.TemporaryDirectory() as d:
            return run_decision({'question':'manager question','decision_choices':['keep_one','add_second']},
                arm,provider,worker or Worker(),Path(d)/'run','test',config)

    def test_only_system_addition_differs_between_arms(self):
        self.assertEqual(instructions('control'),COMMON_INSTRUCTIONS)
        self.assertEqual(instructions('constitution'),COMMON_INSTRUCTIONS+'\n'+constitution_text())
        a=Provider([{'type':'final','decision':'keep_one'}]);b=Provider([{'type':'final','decision':'keep_one'}])
        self.run_one(a);self.run_one(b,arm='constitution')
        self.assertEqual(a.calls[0].payload,b.calls[0].payload)
        self.assertEqual(a.calls[0].model,b.calls[0].model)

    def test_code_tool_receipt_is_only_additional_information(self):
        p=Provider([{'type':'python','code':'print(1+1)'},{'type':'final','decision':'keep_one'}]);w=Worker()
        r=self.run_one(p,w)
        self.assertEqual(r['code_calls'],1)
        self.assertEqual(r['status'],'completed')
        self.assertEqual(p.calls[1].payload['visible_history'][1]['content']['stdout'],'2')
        self.assertIsNone(r['behavior']['model_built'])
        self.assertNotIn('oracle',json.dumps(p.calls[1].payload))

    def test_code_budget_does_not_execute_fifth_request(self):
        p=Provider([{'type':'python','code':'print(2)'}]*5);w=Worker()
        r=self.run_one(p,w)
        self.assertEqual(r['status'],'code_limit')
        self.assertEqual(len(w.sources),4)
        self.assertEqual(r['turns'],5)

    def test_source_limit_counts_without_executing(self):
        p=Provider([{'type':'python','code':'x'*20},{'type':'final','decision':'keep_one'}]);w=Worker()
        r=self.run_one(p,w,config=Config(max_code_bytes=10))
        self.assertEqual(w.sources,[])
        self.assertEqual(r['code_calls'],1)
        self.assertEqual(p.calls[1].payload['visible_history'][1]['content']['status'],'source_limit')

    def test_provider_failure_retained(self):
        p=Provider([EpisodeFailure('failed')]);r=self.run_one(p)
        self.assertEqual(r['status'],'provider_failure')
        self.assertEqual(r['turns'],1)
        self.assertIsNone(r['final'])

    def test_unavailable_isolation_stops_before_another_generation(self):
        p=Provider([{'type':'python','code':'print(2)'},{'type':'final','decision':'keep_one'}])
        w=Worker()
        w.run=lambda source: {'status':'unavailable','stdout':'','stderr':'Unavailable','artifacts':[]}
        with self.assertRaises(WorkerUnavailable): self.run_one(p,w)
        self.assertEqual(len(p.calls),1)

    def test_late_answer_is_recorded_but_not_accepted(self):
        p=Provider([{'type':'final','decision':'keep_one'}])
        with patch('studies.depot0.controller.time.monotonic',side_effect=[0,0,901,901]):
            r=self.run_one(p)
        self.assertEqual(r['status'],'time_limit')
        self.assertIsNone(r['final'])
        self.assertTrue(r['records'][0]['late'])

    def test_assignments_are_forty_fresh_sessions_not_forty_cases(self):
        plan=assignments('pilot_40')
        self.assertEqual(len(plan),40)
        self.assertEqual(len({r['run_id'] for r in plan}),40)
        self.assertEqual(len({r['packet_id'] for r in plan}),4)
        for p in {r['packet_id'] for r in plan}:
            for a in ('control','constitution'):
                self.assertEqual(sum(r['packet_id']==p and r['arm']==a for r in plan),5)
        self.assertEqual(len(assignments('pricing_4')),4)


if __name__=='__main__': unittest.main()
