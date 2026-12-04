"""Verify post-hoc semantic codes against their exact prospective text."""
from collections import Counter
from pathlib import Path
import hashlib
import json

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'results/v018/coding'
CUE_FIELDS=('first_type_model_selection','first_type_conditional_claim',
            'first_type_difference_claim','first_quantitative_conditional','first_pooling_statement')
PLAIN_FIELDS=('first_explicit','first_pattern_evidence')


def read(path):
    return json.loads(Path(path).read_text())


def strings(value):
    if isinstance(value,str):return [value]
    if isinstance(value,dict):return [s for v in value.values() for s in strings(v)]
    if isinstance(value,list):return [s for v in value for s in strings(v)]
    return []


def build(*,write=True):
    output={'status':'complete','analysis_status':'Post-hoc semantic reading by fresh contexts with evaluation labels withheld; exact quotes and sample counts verified programmatically.',
            'cue':[],'plain':[],'sources':[],'adjudications':[],
            'limits':'Prospective text can itself reveal earlier observations and intentions. Codes describe stated claims, not a unique hidden computation or causal cue effect.'}
    seen=set()
    for filename in sorted(FOLDER.glob('*-codes.json')):
        codes=read(filename)
        packet_name=codes['source_packet']
        if Path(packet_name).name!=packet_name or not packet_name.endswith('-blind.json'):
            raise ValueError('Source packet must be a local blind packet basename')
        packet_path=FOLDER/packet_name;packet=read(packet_path)
        identity=read(FOLDER/packet_name.replace('-blind.json','-identity.json'))
        actual_hash=hashlib.sha256(packet_path.read_bytes()).hexdigest()
        if identity['sha256']!=actual_hash or codes['source_sha256']!=actual_hash:
            raise ValueError('Coding source hash mismatch: '+str(filename))
        examples={r['opaque_id']:r for r in packet['episodes']}
        identities={r['opaque_id']:r for r in identity['identities']}
        if set(examples)!={r['opaque_id'] for r in codes['rows']} or len(codes['rows'])!=len(examples):
            raise ValueError('Coder omitted or duplicated an assigned episode')
        study='cue' if packet['study']=='cue' else 'plain'
        fields=CUE_FIELDS if study=='cue' else PLAIN_FIELDS
        for row in codes['rows']:
            key=row['opaque_id']
            if key in seen:raise ValueError('Duplicate code: '+key)
            seen.add(key);example=examples[key]
            decisions={d['decision_index']:d for d in example['decisions']}
            for field in fields:
                claim=row[field]
                if claim is None:continue
                decision=decisions[claim['decision_index']]
                source_text=strings({k:decision.get(k) for k in ('rationale','anticipation','owned_updates')})
                if not claim['quote'] or not any(claim['quote'] in text for text in source_text):
                    raise ValueError('Quote does not match exact source: '+key+' '+field)
                if study=='cue' and claim['observed_station_n']!=decision['observed_station_n']:
                    raise ValueError('Observed sample count mismatch: '+key+' '+field)
                if study=='plain':
                    if claim['selected_commands']!=decision['selected_commands']:
                        raise ValueError('Selected command mismatch: '+key+' '+field)
                    if claim.get('target') is not None and claim['target'] not in decision['unobserved_station_cells']:
                        raise ValueError('Claimed target was not an unobserved station: '+key)
            if study=='plain':
                if not isinstance(row['explicit_expectation'],bool) or not isinstance(row['ambiguous_expectation'],bool):
                    raise ValueError('Plain semantic flags must be Boolean')
                if row['explicit_expectation']!=(row['first_explicit'] is not None):
                    raise ValueError('Plain positive flag and evidence disagree')
            elif row['origin_code'] not in ('prior_structure','observed_difference','mixed_or_unclear','no_conditional_claim'):
                raise ValueError('Unknown cue-origin code')
            output[study].append({**row,**identities[key],
                'coder':codes['coder'],'source_packet':packet_name,'source_sha256':actual_hash,
                'code_file':filename.name,'quote_and_count_checks_passed':True})
        output['sources'].append({'code_file':filename.name,'source_packet':packet_name,'source_sha256':actual_hash,'coder':codes['coder'],'episodes':len(codes['rows'])})
    if len(output['cue'])!=30 or len(output['plain'])!=6:
        raise ValueError('Expected all thirty cue and six plain codes')
    output['summary']={'cue_origin_codes':dict(Counter(r['origin_code'] for r in output['cue'])),
        'cue_first_occurrences':{f:{'contexts':sum(r[f] is not None for r in output['cue']),
                                 'observed_station_counts':[r[f]['observed_station_n'] for r in output['cue'] if r[f] is not None]} for f in CUE_FIELDS},
        'plain_explicit_expectations':sum(r['explicit_expectation'] for r in output['plain']),
        'plain_ambiguous_expectations':sum(r['ambiguous_expectation'] for r in output['plain'])}
    for kind in ('cue','plain'):output[kind].sort(key=lambda r:(r['condition'],r['replicate']))
    destination=ROOT/'results/v018/navigation-v0.18-semantic-coding.json'
    if write:
        destination.write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')
    return output


if __name__=='__main__':
    result=build();print(json.dumps(result['summary'],indent=2))
