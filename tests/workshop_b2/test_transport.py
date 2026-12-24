import json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from studies.workshop_b2.transport import StreamingClient


class StreamTests(unittest.TestCase):
    def test_stream_preserves_request_and_final_result_without_event_content(self):
        final=SimpleNamespace(status='completed',output_text='{"source":"fixture"}')
        received={}
        class Stream:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def __iter__(self):return iter([{'unlogged':'private-event-canary'},{}])
            def get_final_response(self):return final
        def stream(**kwargs):received.update(kwargs);return Stream()
        client=SimpleNamespace(responses=SimpleNamespace(stream=stream))
        with tempfile.TemporaryDirectory() as d:
            out=Path(d);adapter=StreamingClient(client,out)
            request=dict(model='fixture',input='public',max_output_tokens=8192,store=False,reasoning={'effort':'medium'})
            self.assertIs(adapter.responses.create(**request),final)
            self.assertEqual(received,request)
            text=(out/'transport.jsonl').read_text();self.assertNotIn('private-event-canary',text)
            self.assertEqual(json.loads(text)['events'],2)

    def test_stream_failure_is_logged_and_not_retried(self):
        count=[]
        def stream(**kwargs):count.append(1);raise RuntimeError('fixture')
        with tempfile.TemporaryDirectory() as d:
            adapter=StreamingClient(SimpleNamespace(responses=SimpleNamespace(stream=stream)),Path(d))
            with self.assertRaises(RuntimeError):adapter.responses.create(model='fixture')
            self.assertEqual(len(count),1)
            row=json.loads((Path(d)/'transport.jsonl').read_text())
            self.assertEqual(row['terminal_status'],'interrupted');self.assertEqual(row['events'],0)
