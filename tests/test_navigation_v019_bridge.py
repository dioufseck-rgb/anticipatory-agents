"""Native saved-state bridge checks for the fork adapter, before live use."""
import json
from pathlib import Path
import tempfile
import unittest

from anticipatory_agents import navigation_v018_bridge as bridge
from anticipatory_agents.navigation_fork_registration import register
from studies.navigation_v019_baselines import PublicPolicy


class ForkBridgeTests(unittest.TestCase):
    def test_all_four_saved_sessions_replay_after_public_baseline(self):
        register()
        for evidence in ('A','B'):
            for upper in ('A','B'):
                with self.subTest(evidence=evidence,upper=upper),tempfile.TemporaryDirectory() as directory:
                    session=Path(directory)/'opaque-session'
                    config={'schema_version':1,'domain':'navigation-fork','scenario':{'name':'fork'},
                            'agent':{'id':'navigator','budgets':{'diagnostics':0,'model_revisions':100,'plan_installations':100}},
                            'initialization':{'recipe':{'evidence':evidence,'upper_marker':upper},
                                              'run_prefix':True,'risk_required':False}}
                    bridge.start(session,config=config,provider='deterministic_preflight')
                    request=json.loads((session/'public/request.json').read_text())
                    self.assertEqual((request['tick'],request['position'],request['energy']),(46,[34,6],1000))
                    policy=PublicPolicy('cue_count_projector')
                    for number in range(4):
                        decision=policy.decide(request)
                        path=session/'responses'/f'{number}.json'
                        path.write_text(json.dumps(decision))
                        result=bridge.step(session,path,provider='deterministic_preflight')
                        self.assertTrue(result['accepted'],result)
                        request=json.loads((session/'public/request.json').read_text())
                    self.assertTrue(request['done'])
                    self.assertEqual(request['energy'],280)
                    result=bridge.replay(session)
                    self.assertTrue(result['matched'],result)
                    self.assertEqual(result['accepted_decisions'],4)
                    self.assertFalse(result['fresh_llm_inference'])


if __name__=='__main__':unittest.main()
