"""One manager decision with optional isolated Python; no evaluator import.

The agent receives only a public packet and its own visible tool history. The
controller does not offer a mechanism, a planning rule or a correct action.
"""
from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import time

from studies.experiment_design_ed1.provider import Call, EpisodeFailure, HaltRun, atomic_json


COMMON_INSTRUCTIONS = '''You are answering one manager's question using the supplied
operating packet. Follow its procedures, targets, costs and authority. Decide
whether the proposed business action should be taken. You may use the Python
tool if useful; it has the standard library, a read-only /work/packet.json, and a
private /work directory where your files persist during this decision. It has
no network, repository or evaluation-service access. Code has fixed time,
memory, output and file limits. Per call: 3 CPU seconds, 6 wall seconds,
256 MiB memory, 32 KiB source, 32 KiB per output log, and 64 KiB per saved
file. At most 16 flat text files totaling 128 KiB persist. No third-party
packages or subprocesses are available. You may use it at most four times.

Return one JSON object at each turn, either:
{"type":"python","code":"your Python source"}
or:
{"type":"final","decision":"one supplied decision choice","basis":"a brief public explanation"}.
Do not include hidden reasoning. Use the final form as soon as you are ready.
You have at most six turns in total. Tool failures consume their allowance.
'''


@dataclass(frozen=True)
class Config:
    model: str = 'gpt-5.4-2026-03-05'
    reasoning: str = 'high'
    max_output_tokens: int = 32768
    max_turns: int = 6
    max_code_calls: int = 4
    max_run_seconds: int = 900
    max_code_bytes: int = 32768


class WorkerUnavailable(HaltRun):
    """A lost isolation facility stops the batch, not just a code attempt."""


def constitution_text():
    path=Path(__file__).resolve().parents[2]/'docs'/'MODELING_CONSTITUTION_V1.md'
    return path.read_text(encoding='utf-8').split('```markdown\n',1)[1].split('```',1)[0]


def instructions(arm):
    if arm not in ('control','constitution'):
        raise ValueError('unknown arm')
    return COMMON_INSTRUCTIONS + ('\n'+constitution_text() if arm=='constitution' else '')


def run_decision(public_packet, arm, provider, worker, directory, run_id, config=None):
    """worker.run(source) returns a bounded, public receipt; no true cost exists here.

    Every generation uses the existing journaled provider, which reserves cost
    before a POST and halts on uncertain submissions rather than retrying them.
    The pilot runner enforces fresh-run output directories; no partial replay is
    silently treated as a new independent repeat.
    """
    config=config or Config()
    if (config.max_turns != 6 or config.max_code_calls != 4 or
        config.max_output_tokens <= 0 or config.max_code_bytes <= 0):
        raise ValueError('unsupported pilot limits')
    destination=Path(directory);destination.mkdir(parents=True,exist_ok=False)
    packet=deepcopy(public_packet)
    system=instructions(arm)
    visible=[];records=[];code_calls=0;final=None;status='turn_limit';failure=None;attempted_turns=0
    start=time.monotonic()
    for turn in range(config.max_turns):
        if time.monotonic()-start >= config.max_run_seconds:
            status='time_limit';break
        payload={'packet':packet,'visible_history':visible,
                 'remaining_turns':config.max_turns-turn,
                 'remaining_code_calls':config.max_code_calls-code_calls,
                 'response_format':'JSON'}
        call=Call('selector',config.model,config.reasoning,config.max_output_tokens,system,payload)
        attempted_turns+=1
        try:
            answer=provider.complete(f'{run_id}:turn:{turn}',call)
        except EpisodeFailure as exc:
            status='provider_failure';failure=type(exc).__name__;break
        if time.monotonic()-start >= config.max_run_seconds:
            records.append({'turn':turn,'answer':answer,'late':True})
            status='time_limit';break
        # Validate before executing any candidate-generated source.
        if not isinstance(answer,dict) or answer.get('type') not in ('python','final'):
            status='invalid_response';break
        if answer['type']=='final':
            if (set(answer)-{'type','decision','basis'} or not isinstance(answer.get('decision'),str)
                or not isinstance(answer.get('basis',''),str)):
                status='invalid_response';break
            final=answer;status='completed';records.append({'turn':turn,'answer':answer});break
        if set(answer)!={'type','code'} or not isinstance(answer.get('code'),str):
            status='invalid_response';break
        if code_calls >= config.max_code_calls:
            status='code_limit';break
        code_calls+=1
        source=answer['code']
        if len(source.encode())>config.max_code_bytes:
            result={'status':'source_limit','stdout':'','stderr':'Source exceeds the code limit.','artifacts':[]}
        else:
            (destination/f'code-{code_calls:02}.py').write_text(source,encoding='utf-8')
            result=worker.run(source)
        # The worker itself enforces bounded strings/artifacts and generic errors.
        receipt={'turn':turn,'answer':answer,'tool_result':result}
        records.append(receipt)
        visible.extend([{'role':'assistant','content':answer},
                        {'role':'tool','content':result}])
        atomic_json(destination/f'turn-{turn:02}.json',receipt)
        if result['status']=='unavailable':
            raise WorkerUnavailable('isolated_worker_unavailable')
        if time.monotonic()-start >= config.max_run_seconds:
            status='time_limit';break
    result={'run_id':run_id,'arm':arm,'status':status,'failure':failure,
            'final':final,'code_calls':code_calls,'turns':attempted_turns,
            'elapsed_seconds':time.monotonic()-start,
            'instruction_sha256':sha256(system.encode()).hexdigest(),
            'packet_sha256':sha256(json.dumps(packet,sort_keys=True).encode()).hexdigest(),
            'behavior':{'model_built':None,'form':None,'worth_doing':None,
                        'coding_status':'pending artifact review; code use alone is not model construction'},
            'records':records}
    atomic_json(destination/'decision.json',result)
    return result
