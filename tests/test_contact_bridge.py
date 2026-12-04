"""Recorded replay and file-boundary checks on a small independent fixture."""
import json
from pathlib import Path
import tempfile
import unittest

from anticipatory_agents.contact_bridge import start, step, replay, read_json, write_json


def fixture():
    return {'id': 'bridge-unit', 'scenario': 'clean', 'grid': ['...'],
            'heights_mm': [[0, 0, 0]], 'start': [0, 0], 'goal': [2, 0],
            'terrain_cells': [], 'terrain_offset_mm': 0, 'body_change_move_index': 0,
            'body_bias_mm': 0, 'horizon_ms': 800}


class ContactBridgeTests(unittest.TestCase):
    def test_exact_replay_including_rejection_and_final_tick(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)/'session'
            start(session, case=fixture())
            request = read_json(session/'public/request.json')
            response = session/'responses/decision.json'
            response.write_text('{"action":"advance","action":"replan"}')
            self.assertFalse(step(session, response)['accepted'])
            self.assertEqual(read_json(session/'private/state.json')['clock_ms'], 0)
            write_json(response, {'packet_id': request['packet_id'], 'action': 'advance',
                                  'steps': 2, 'rationale': 'Follow the two flat prepared steps.',
                                  'anticipation': {'next_contact_error_ms': 0, 'reason': 'Initial calibration.'}})
            result = step(session, response)
            self.assertTrue(result['accepted'])
            self.assertTrue(result['done'])
            self.assertTrue(result['summary']['success'])
            self.assertEqual(result['summary']['arrival_ms'], 800)
            verified = replay(session)
            self.assertTrue(verified['matched'], verified)
            self.assertEqual((verified['accepted_decisions'], verified['rejected_decisions']), (1,1))
            public = read_json(session/'public/episode.json')
            self.assertNotIn('case', public)
            self.assertNotIn('physical_history', public)
            attempt = session/'transcript/attempt-001/request.json'
            tampered = read_json(attempt)
            tampered['position'] = [99,99]
            write_json(attempt, tampered)
            self.assertFalse(replay(session)['matched'])

    def test_duplicate_session_and_nonfinite_json_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            session = Path(folder)/'session'
            start(session, case=fixture())
            with self.assertRaises(ValueError):
                start(session, case=fixture())
            response = session/'responses/invalid.json'
            response.write_text('{"steps":1e999}')
            result = step(session, response)
            self.assertFalse(result['accepted'])
            self.assertEqual(read_json(session/'private/state.json')['clock_ms'], 0)
            self.assertTrue(replay(session)['matched'])


if __name__ == '__main__':
    unittest.main()
