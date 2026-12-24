import io,json,os,tempfile,unittest,urllib.error
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from studies.workshop_b2_use import b2_use as b


class OpenAIUseTests(unittest.TestCase):
    def args(self):
        return SimpleNamespace(model=b.DEFAULT_MODEL,cap_low=16000,cap_high=64000)

    def test_default_model_and_budget_estimate(self):
        self.assertEqual(b.DEFAULT_MODEL,'gpt-5.4-2026-03-05')
        with tempfile.TemporaryDirectory() as d:
            store=b.Store(Path(d),2,1,b.PRICES[b.DEFAULT_MODEL])
            row=dict(arm='direct_low',case=0,step=0,tokens=dict(input=100000,output=50000))
            store.reserve();store.put(row)
            self.assertEqual(store.usd,1.)
            with self.assertRaises(b.Stop):store.reserve()

    def test_openai_request_preserves_effort_caps_and_uses_standard_pricing(self):
        with patch.dict(os.environ,{'OPENAI_API_KEY':'offline-canary'}):client=b.OpenAIClient(self.args())
        for effort,cap in [('low',16000),('high',64000)]:
            response=dict(status='completed',output=[dict(type='message',content=[dict(type='output_text',text='{"action":"wait","worksheet":""}')])],usage=dict(input_tokens=20,output_tokens=10))
            with patch.object(client,'http',return_value=response) as http:
                text,status,tokens=client.ask('rules','state',effort,{})
            method,url,body=http.call_args.args
            self.assertEqual(method,'POST');self.assertEqual(url,'https://api.openai.com/v1/responses')
            self.assertEqual(body['model'],b.DEFAULT_MODEL)
            self.assertEqual(body['reasoning'],{'effort':effort})
            self.assertEqual(body['max_output_tokens'],cap)
            self.assertEqual(body['service_tier'],'default')
            self.assertEqual(status,'completed');self.assertEqual(tokens,dict(input=20,output=10))
            self.assertNotIn('offline-canary',json.dumps(body))

    def test_missing_key_prompts_without_changing_parent_environment(self):
        with patch.dict(os.environ,{},clear=True),patch.object(b.getpass,'getpass',return_value='fixture') as prompt:
            client=b.OpenAIClient(self.args())
            self.assertEqual(client.key,'fixture');self.assertNotIn('OPENAI_API_KEY',os.environ)
            prompt.assert_called_once()

    def test_generation_post_is_not_retried_after_503(self):
        with patch.dict(os.environ,{'OPENAI_API_KEY':'offline-canary'}):client=b.OpenAIClient(self.args())
        error=urllib.error.HTTPError(client.base,503,'unavailable',{},io.BytesIO(b'{}'))
        with patch.object(b.urllib.request,'urlopen',side_effect=error) as call,patch.object(b.time,'sleep') as sleep:
            with self.assertRaisesRegex(b.Stop,'1 attempt'):client.http('POST',client.base,{})
            self.assertEqual(call.call_count,1);sleep.assert_not_called()

    def test_unknown_price_stops_before_network_or_output_creation(self):
        with tempfile.TemporaryDirectory() as d:
            args=SimpleNamespace(mock=False,model='unsupported',out=str(Path(d)/'run'))
            with patch.object(b,'OpenAIClient') as client:
                with self.assertRaisesRegex(SystemExit,'No verified OpenAI price'):b.run(args)
                client.assert_not_called()
            self.assertFalse(Path(args.out).exists())


if __name__=='__main__':unittest.main()
