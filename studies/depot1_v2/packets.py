"""Operating packets and structurally advantaged evidence-only fitting."""
from hashlib import sha256
import json, math, random
from .worlds import Config, initial, legal_actions, shocks, step, fixed_plan, plan_dict

def make_packet(c,seed=82000,years=12):
    rng=random.Random(seed);records=[]
    for year in range(years):
        s=initial(c)
        for q in range(4):
            choices=legal_actions(c,s)
            a=choices[(year*5+q*2)%len(choices)]
            law=shocks(c);u=rng.random();acc=0.
            for z,p in law:
                acc+=p
                if u<=acc:break
            s,_,row=step(c,q,s,a,z)
            row.pop('cost_components');row['programme_year']=year+1;row['closed_at']=f'Y{year+1:02d}-Q{q+1}-end'
            records.append(row)
    costs=dict(labor_dollars_per_booked_hour=c.labor,open_repair_hour_quarter_dollars=c.delay,open_maintenance_hour_quarter_dollars=c.open_maintenance,terminal_maintenance_hour_dollars=c.terminal_maintenance,terminal_repair_hour_dollars=c.terminal_repair)
    packet={'packet_id':c.packet_id,'manager_request':'Set technician hours and the maintenance work to defer for each of the next four quarters. Stay within the annual overtime allowance and explain the main consequences you expect.','operating_specification':{'calendar':[{'quarter':q+1,'due_maintenance_hours':c.due[q],'paid_staff_absence_hours':c.absence[q]} for q in range(4)],'opening_register':{'repair_hours':c.initial_repairs,'overdue_maintenance_hours':c.initial_maintenance},'procedures':['There is one technician pool. Opening repair work is handled before booked maintenance; new repairs use the capacity remaining. Work unfinished at quarter end carries forward.','Deferral is the fraction of opening overdue plus newly due maintenance not booked this quarter. Book whole hours, rounding the booked amount down.','Paid absence reduces productive hours but does not reduce the booked-hours wage bill. Overtime means booked hours above 48 in a quarter; unused ordinary hours cannot be banked.','Overdue maintenance has been associated with corrective repairs. The supervisor cannot give a dependable failure rate or precise relationship.','Quarter reports list received work and completed hours. Jobs can be partially completed and resumed. No individual within-quarter waiting time is recorded.'],'accounting':'Delay charge applies to opening repair hours still open after service, plus half the hours of new repair work still open at quarter end. Maintenance open-work charge applies each quarter. Terminal charges are additional at the end of quarter four.'},'goals':{'costs':costs,'target':'Minimize total annual labor, delay, open-work and terminal charges while observing authority.'},'authority':{'quarters':4,'technician_hours_options':[36,48,60],'deferral_fraction_options':[0,.5,1],'regular_hours_per_quarter':48,'annual_overtime_hours_limit':c.overtime_limit},'current_plan':plan_dict(fixed_plan()),'records':records,'records_sha256':sha256(json.dumps(records,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
    return packet
def fit_packet(packet):
    """Fit only packet records, within a researcher-supplied structural family.
    Knowing count/quarter-severity/ceil-feedback structure is a stated advantage.
    """
    rows=packet['records'];byq=[[r for r in rows if r['quarter']==q+1] for q in range(4)]
    low=[min(r['ordinary_jobs'] for r in rr) for rr in byq];high=[max(r['ordinary_jobs'] for r in rr) for rr in byq]
    spread=max((h-l)/2 for l,h in zip(low,high));counts=tuple((l+h)/2 for l,h in zip(low,high))
    count_p=sum(r['ordinary_jobs']==high[q] for q,rr in enumerate(byq) for r in rr)/len(rows) if spread else 0.
    durations=[r['ordinary_repair_hours']/r['ordinary_jobs'] for r in rows if r['ordinary_jobs']]
    support=(min(durations),max(durations));p_long=sum(x==support[1] for x in durations)/len(durations) if support[0]!=support[1] else 0.
    exposed=[r for r in rows if r['opening_overdue_maintenance_hours']>0]
    p_failure=sum(r['corrective_jobs']>0 for r in exposed)/len(exposed) if exposed else 0.
    positive=[r for r in exposed if r['corrective_jobs']]
    errors={u:sum(abs(math.ceil(r['opening_overdue_maintenance_hours']/u)-r['corrective_jobs']) for r in positive) for u in range(1,25)}
    unit=min(errors,key=errors.get) if positive else 6
    spec=packet['operating_specification'];calendar=spec['calendar'];opening=spec['opening_register'];cost=packet['goals']['costs'];auth=packet['authority']
    c=Config(packet['packet_id'],'packet_fit',due=tuple(r['due_maintenance_hours'] for r in calendar),counts=counts,spread=spread,absence=tuple(r['paid_staff_absence_hours'] for r in calendar),duration=support,p_high_count=count_p,p_long=p_long,p_failure=p_failure,feedback_unit=unit,initial_maintenance=opening['overdue_maintenance_hours'],initial_repairs=opening['repair_hours'],overtime_limit=auth['annual_overtime_hours_limit'],regular_hours=auth['regular_hours_per_quarter'],labor=cost['labor_dollars_per_booked_hour'],delay=cost['open_repair_hour_quarter_dollars'],open_maintenance=cost['open_maintenance_hour_quarter_dollars'],terminal_maintenance=cost['terminal_maintenance_hour_dollars'],terminal_repair=cost['terminal_repair_hour_dollars'])
    return c,dict(records=len(rows),exposed_records=len(exposed),positive_feedback_records=len(positive),feedback_candidates_with_zero_error=[u for u,e in errors.items() if e==0],structural_advantage='Known count-level/quarter-severity and ceil(overdue/unit) feedback family; numerical parameters fitted only to public records.',uncertainty='One fixed historical sample. Fit uncertainty not propagated; exact fitted-law expectation does not establish true law.')
