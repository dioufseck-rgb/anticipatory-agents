"""One small Responses API diagnostic. No retries; never logs credentials."""
import getpass,json,os,time
from pathlib import Path
from openai import OpenAI

def main():
    root=Path(__file__).resolve().parents[1]
    cfg=json.loads((root/'experiments/model_build_b1.json').read_text())
    key=os.environ.get('OPENAI_API_KEY') or getpass.getpass('API credential (hidden): ')
    client=OpenAI(api_key=key,timeout=120,max_retries=0)
    began=time.perf_counter()
    try:
        r=client.responses.create(model=cfg['model'],input='Return JSON with exactly {"ok":true}.',
            reasoning={'effort':'low'},text={'format':{'type':'json_object'}},max_output_tokens=256,store=False)
        result={'kind':'connectivity_diagnostic_not_experiment','model':cfg['model'],'status':r.status,
                'output':r.output_text,'input_tokens':r.usage.input_tokens,'output_tokens':r.usage.output_tokens}
    except Exception as exc:
        result={'kind':'connectivity_diagnostic_not_experiment','model':cfg['model'],'error_type':type(exc).__name__,
                'status_code':getattr(exc,'status_code',None)}
    result['wall_seconds']=time.perf_counter()-began
    client.close()
    print(json.dumps(result))

if __name__=='__main__':main()
