import json
from pathlib import Path
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from scripts.run_l1_parallel import prepare,execute_arm
from studies.model_lifetime_l1.pilot import freeze,provider_for,build,review_and_admit,FixtureBackend
from studies.experiment_design_ed1.provider import atomic_json


class ParallelTests(unittest.TestCase):
    def test_separate_journals_same_world_no_duplicate_calls_on_resume(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);m=freeze(out,live=False,operations=1);p=provider_for(out,m)
            b=build(out,p,m)
            review_and_admit(out,0,{'source_sha256':b['source_sha256'],'safe_to_execute':True,
                'transition_derived':True,'reviewer':'fixture','notes':'supplied reference'},live=False)
            # Supply deterministic usage metadata for the scheduling-only fixture.
            for path in (out/'provider').glob('call-*.json'):
                r=json.loads(path.read_text());r['estimated_usd']=0;atomic_json(path,r)
            m['max_usd']=10;atomic_json(out/'manifest.json',m)
            atomic_json(out/'price_quote.json',{'per_million':{'input':2.5,'cached_input':.25,'output':15}})
            m,plan=prepare(out)
            with patch('scripts.run_l1_parallel.OpenAIBackend',lambda **kw:FixtureBackend()):
                with ThreadPoolExecutor(max_workers=3) as pool:
                    results=list(pool.map(lambda a:execute_arm(out,m,plan,a),['D','S','B']))
                self.assertEqual(len({r['episodes'][0]['task_cost'] for r in results}),1)
                before={r['arm']:r['provider']['generation_submissions'] for r in results}
                for arm in ['D','S','B']:
                    again=execute_arm(out,m,plan,arm)
                    self.assertEqual(again['provider']['generation_submissions'],before[arm])
            self.assertEqual(prepare(out)[1],plan)
            self.assertEqual(plan['aggregate_maximum_usd'],9)
