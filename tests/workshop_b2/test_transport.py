import json,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from studies.workshop_b2.transport import StreamingClient


class StreamTests(unittest.TestCase):
    def test_incomplete_terminal_preserved_with_budget_reason(self):
        self.check_terminal('incomplete',SimpleNamespace(reason='max_output_tokens'),None)

    def test_failed_terminal_preserved_with_error_code(self):
        self.check_terminal('failed',None,SimpleNamespace(code='server_error'))

    def check_terminal(self,status,incomplete,error):
        from studies.model_build.provider import Provider
        terminal=SimpleNamespace(status=status,incomplete_details=incomplete,error=error,usage=None,
                                 id='offline-fixture',output_text='')
        class Stream:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def __iter__(self):return iter([SimpleNamespace(type='response.'+status,response=terminal)])
            def get_final_response(self):raise AssertionError('must not require completed after a terminal event')
        client=SimpleNamespace(responses=SimpleNamespace(stream=lambda **kwargs:Stream()))
        config={'max_api_calls':1,'builder_output_tokens':8192,'builder_reasoning':'medium','model':'fixture'}
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder);adapter=StreamingClient(client,out)
            value,row=Provider(out,config,client=adapter).ask('fixture',[],'build')
            self.assertIsNone(value);self.assertEqual(row['event'],'provider_failure' if status=='failed' else 'returned');self.assertEqual(row['status'],status)
            self.assertIsNone(row['tokens'])
            meta=json.loads((out/'transport.jsonl').read_text())
            self.assertEqual(meta['terminal_status'],status)
            self.assertEqual(meta['incomplete_reason'],getattr(incomplete,'reason',None))
            self.assertEqual(meta['response_error_code'],getattr(error,'code',None))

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
            request=dict(model='fixture',input='public',max_output_tokens=32768,store=False,reasoning={'effort':'medium'})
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
