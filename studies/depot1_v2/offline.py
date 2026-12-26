"""Offline finite-law comparisons. No provider imports or paid calls."""
from dataclasses import asdict
from pathlib import Path
from hashlib import sha256
import csv,json,time
import numpy as np
from .worlds import *
from .packets import make_packet,fit_packet

def dump(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(obj,indent=2,sort_keys=True)+'\n')
def weighted_quantile(v,p,q):
    order=np.argsort(v);return float(np.asarray(v)[order[np.searchsorted(np.cumsum(p[order]),q)]])
def describe(c,choose):
    result=policy_distribution(c,choose)
    result['defer_probability_by_quarter']=[sum(x['probability'] for x in choices if x['action'][1]>0) for choices in result['choices']]
    return result

def audit_checks(c,adaptive):
    rng=np.random.default_rng(91911);checks=0;maxerr=0.;plans=all_plans(c);tapes,prob=future_tapes(c)
    for i in range(40):
        plan=plans[int(rng.integers(len(plans)))];tape=tapes[int(rng.integers(len(tapes)))];s=initial(c);total=0.
        for q,z in enumerate(tape):
            ns,cost,row=step(c,q,s,plan[q],z);rs,rc=reference_step(c,q,s,plan[q],z)
            assert ns==rs and abs(cost-rc)<1e-8
            assert row['maintenance_hours_completed']+row['opening_repair_hours_completed']+row['new_repair_hours_completed']<=max(0,plan[q][0]-c.absence[q])
            assert row['closing_repair_hours']==s[0]+row['ordinary_repair_hours']+row['corrective_repair_hours']-row['opening_repair_hours_completed']-row['new_repair_hours_completed']
            s=ns;total+=cost;checks+=1
        vector=float(vector_costs(c,[plan],np.array([tape]))[0,0]);maxerr=max(maxerr,abs(total-vector));assert abs(total-vector)<1e-8
    forward=policy_distribution(c,adaptive.choose);dp=adaptive.value(0,initial(c));assert abs(forward['mean']-dp)<1e-7
    prefix=tuple(shocks(c)[0][0]);t1=[prefix]*4;t2=[prefix]+[shocks(c)[-1][0]]*3
    a=rollout(c,adaptive.choose,t1);b=rollout(c,adaptive.choose,t2);assert a['actions'][:2]==b['actions'][:2]
    return dict(scalar_transition_checks=checks,vector_path_checks=40,max_vector_scalar_error=maxerr,dp_forward_error=abs(forward['mean']-dp),same_observed_prefix_same_next_action=True)
def main(directory='results/depot1-v2/offline-001'):
    out=Path(directory);rows=[];full={};checks={};manifest={};started=time.time()
    for i,(pid,c) in enumerate(settings().items()):
        packet=make_packet(c,82000+i);p=out/'packets'/f'{pid}.json';dump(p,packet)
        manifest[pid]={'packet_sha256':sha256(p.read_bytes()).hexdigest(),'seed':82000+i,'records':len(packet['records'])}
        fit,fitinfo=fit_packet(packet);const=best_fixed(c,True);quarter=best_fixed(c);ad=Adaptive(c)
        ec=best_fixed(fit,True);eq=best_fixed(fit);ead=Adaptive(fit);avg=best_average(fit)
        policies={'full_constant':lambda q,s,p=const['plan']:p[q],'full_quarterly':lambda q,s,p=quarter['plan']:p[q],'full_adaptive':ad.choose,'packet_constant':lambda q,s,p=ec['plan']:p[q],'packet_quarterly':lambda q,s,p=eq['plan']:p[q],'packet_adaptive':ead.choose,'current':lambda q,s:fixed_plan()[q],'simple_rule':simple_policy(fit),'averages':lambda q,s,p=avg['plan']:p[q],'myopic':myopic_policy(fit)}
        stats={name:describe(c,chooser) for name,chooser in policies.items()};checks[pid]=audit_checks(c,ad)
        tapes,prob=future_tapes(c);costpaths={}
        for name in ('full_constant','full_quarterly','full_adaptive'):
            costs=np.array([rollout(c,policies[name],t)['cost'] for t in tapes]);costpaths[name]=costs
            stats[name]['future_cost_p05']=weighted_quantile(costs,prob,.05);stats[name]['future_cost_p95']=weighted_quantile(costs,prob,.95)
        gaps={}
        for label,left,right in [('quarterly_over_constant','full_constant','full_quarterly'),('adaptive_over_quarterly','full_quarterly','full_adaptive')]:
            values=costpaths[left]-costpaths[right];mean=float(values@prob)
            gaps[label]={'expected_annual_saving':mean,'future_saving_sd':float(np.sqrt(((values-mean)**2)@prob)),'fraction_of_futures_positive':float(prob[values>1e-8].sum()),'fraction_of_futures_negative':float(prob[values < -1e-8].sum())}
        gain=gaps['adaptive_over_quarterly']['expected_annual_saving'];gaps['review_break_even']={'three_incremental_replans_dollars_each':gain/3,'four_reviews_dollars_each':gain/4,'excludes_build_and_fit_costs':True}
        examples=[]
        for q,choices in enumerate(stats['full_adaptive']['choices']):
            acts={tuple(x['action']) for x in choices}
            if len(acts)>1:
                for action in sorted(acts):
                    x=max((x for x in choices if tuple(x['action'])==action),key=lambda x:x['probability']);examples.append({'quarter':q+1,**x})
                break
        full[pid]={'config':asdict(c),'fitted_config':asdict(fit),'fit':fitinfo,'full_constant':const,'full_quarterly':quarter,'packet_constant':ec,'packet_quarterly':eq,'averages_plan':avg,'statistics':stats,'gaps':gaps,'adaptive_examples':examples}
        for name,st in stats.items():rows.append({'setting':pid,'comparator':name,'expected_cost':st['mean'],'future_cost_sd':st['sd'],**st['components']})
        print(pid,'constant',stats['full_constant']['mean'],'quarterly',stats['full_quarterly']['mean'],'adaptive',stats['full_adaptive']['mean'],'packet adaptive',stats['packet_adaptive']['mean'],flush=True)
    dump(out/'comparison_PRIVATE.json',full);dump(out/'checks.json',checks)
    with (out/'comparison.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    source={str(p):sha256(p.read_bytes()).hexdigest() for p in (Path('studies/depot1_v2/worlds.py'),Path('studies/depot1_v2/packets.py'),Path('studies/depot1_v2/offline.py'),Path('studies/depot1_v2/diagnostics.py'))}
    dump(out/'manifest.json',dict(packets=manifest,source_sha256=source,configurations={pid:asdict(c) for pid,c in settings().items()},paid_calls=0,elapsed_seconds=time.time()-started,method='Exact finite-law development comparison; no sampling error for expectations; fitting uncertainty not propagated.'))
    from .diagnostics import main as attribution
    attribution(str(out))
    write_report(out,full,checks)

def write_report(out,full,checks):
    text=['# Depot-1 v2 offline comparison','', '25 December 2026. Development evidence only; zero paid calls. The remaining twelve original probe runs remain held.','', 'Exact means below concern the new finite quarterly workload law and stated policy classes, not the old continuous-time queue or a real-world optimum. Each fixed-plan search enumerates all 5,832 legal plans; only six constant plans satisfy the overtime cap. Sixty hours every quarter consumes 48 overtime hours and is illegal under the 24-hour allowance. The adaptive reference observes completed quarters only.','', '| Setting | Best constant | Best quarterly | Best adaptive | Quarterly saving | Additional adaptive saving |','|---|---:|---:|---:|---:|---:|']
    for pid,r in full.items():
        st=r['statistics'];vals=[st[k]['mean'] for k in ('full_constant','full_quarterly','full_adaptive')]
        text.append(f"| {pid} | ${vals[0]:,.2f} | ${vals[1]:,.2f} | ${vals[2]:,.2f} | ${vals[0]-vals[1]:,.2f} | ${vals[1]-vals[2]:,.2f} |")
    text += ['', 'There is no universal percentage gate. One staffing step costs $780 per quarter. The additional adaptive saving is the maximum annual allowance for its incremental review, computation, model-building and maintenance costs. Dividing by three gives the break-even price of each after-quarter replanning; dividing by four also charges the initial review. Those costs are not included in operating outcomes. Stop after step 5 for review at this modest scale; no continuing experiment is drafted or launched.','', '## Fixed choices and adaptive branches','']
    for pid,r in full.items():
        text += [f"### {pid}", '', f"Best constant: {r['full_constant']['plan']}. Best fixed quarterly: {r['full_quarterly']['plan']}. Pairs are (booked hours, deferral fraction).",'', f"Adaptive deferral probabilities by quarter: {r['statistics']['full_adaptive']['defer_probability_by_quarter']}.", '',f"Break-even review costs: {r['gaps']['review_break_even']}.", '']
        for x in r['adaptive_examples']:text.append(f"- Quarter {x['quarter']}: observed opening (repair hours, overdue maintenance hours, overtime left) = {x['state']}; choose {x['action']}; occupancy probability {x['probability']:.5f}.")
        text+=['']
    text += ['## Evidence-fitted and simple references','','All fitted choices use only the packet, within a researcher-supplied structural family. Their values below are evaluated in the same hidden law as the full-law references. They are engineered diagnostic references, not LLM agents. The simple load rule and quarter-myopic chooser both adapt to observed opening stocks. The averages comparator is a fixed four-quarter plan. Comparing an adaptive rule with a fixed-plan optimum compares different information classes; the variable-case rule beating the fixed plan is not a solver failure.','', '| Setting | Packet fixed | Packet adaptive | Current | Simple load rule | Averages | Quarter-myopic |','|---|---:|---:|---:|---:|---:|---:|']
    for pid,r in full.items():
        st=r['statistics'];text.append('| '+pid+' | '+' | '.join(f"${st[k]['mean']:,.2f}" for k in ('packet_quarterly','packet_adaptive','current','simple_rule','averages','myopic'))+' |')
    text += ['', '## Limits and checks','', '- This redesign is a quarterly workload-stock process, not DEVS. It drops individual queue timing. All jobs in a quarter share a short/long work-severity draw. Corrective jobs share a quarter failure shock; these correlations are simplifying assumptions.', '- Repair duration remains random (3 or 6 hours), and counts vary. Shared capacity, stock carryover, seasonal demand, paid absence and overtime conservation are explicit. Work may resume across quarter boundaries.', '- Delay uses open repair-work hours with a half-quarter convention for new unserved work. It is not an estimate of individual waiting times.', '- Corrective work depends on opening overdue maintenance, even when some of that work is cleared during the quarter.', '- All best fixed plans use zero deferral. Adaptive probabilities are reported above; do not describe the entire two-dimensional action space as difficult if deferral remains trivial.', '- Exact expectations have no Monte Carlo error. JSON includes predictive standard deviations and 5th/95th percentiles, which describe future variation, not parameter uncertainty. Historical-fit uncertainty is not propagated.', '- The fitted reference knows the finite structural family. Feedback-unit identification may be ambiguous; all zero-error candidates are retained. One chosen fitted law does not prove the mechanism identified.', '- Easy and deterministic cases tie across the three main references. The simple rule and averages also work in easy settings; all comparator rows are retained.', f"- Independent scalar ledger checks: {sum(x['scalar_transition_checks'] for x in checks.values())}; array/scalar path checks: {sum(x['vector_path_checks'] for x in checks.values())}. Backward DP agrees with forward occupancy expectation. Same observed prefix produces the same next action despite different future tapes.", '- These results establish available operating value only. No LLM model-building, confirmation effectiveness, or constitution claim is established.']
    text += ['', '## What carries the adaptive gain', '', 'The objective is risk-neutral expected monetary cost, not service maximization. Adaptive policies save labor but accept more delay and terminal repair work than the best fixed quarterly plans. Predictive cost standard deviation increases in both stochastic settings. In V202, labor falls $746.48 while delay rises $173.11 and terminal charges rise $371.60. In V203, labor falls $975.00 while terminal charges rise $493.59. This tradeoff follows the stated norm; it is not uniformly better service.', '', 'A post-result action-set diagnostic restricts adaptive choices to zero deferral while retaining every other setting. The loss is $0 in V201, V202 and V204, and $1.27 per year in V203. Almost all adaptive value therefore comes from adjusting technician hours; maintenance deferral remains economically nearly trivial here. The diagnostic is stored separately and is not a new tuned setting.', '', 'Packet-fitted choices matching full-law choices demonstrate robustness on these records and settings. They do not identify the hidden mechanism, establish model-building skill, or measure uncertainty across independently generated evidence packets.']
    (out/'REPORT.md').write_text('\n'.join(text)+'\n')

if __name__=='__main__':main()
