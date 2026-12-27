"""Evidence-only conventional estimates and supplied rule families."""
import copy
import math
from itertools import product

RULE_GRID=[tuple(map(float,p)) for p in product((.9,1.2,1.5),(0,4),(8,16,24))]
FIXED_GRID=[(h,q) for h in (48,40,32) for q in (4,2,0)]

def rule_action(state,law,params=(1.2,4.,16.),safeguard=False):
    from .independent import rule_action as action
    hours,quota=action(state,law,tuple(params))
    if safeguard and any(j["kind"]=="pm" and j["remaining"]>1e-8 for j in state["jobs"]):quota=4
    return int(hours),int(quota)

def fit_law(records,*,prior=None,prior_weeks=0):
    """Public counts/work/exposure only; capped failure estimate is approximate."""
    from .world import default_law
    model=default_law()
    model.update(arrival_rate=0.,productivity=1.,productivity_cv=0.,failure_rate=0.,failure_extra=0.,new_type_share=0.)
    if not records:
        if prior is None:raise ValueError("No operating evidence")
        return copy.deepcopy(prior)
    phases=model["seasonality"]
    denominator=sum(phases[int(r["week"])%4] for r in records)
    arrivals=sum(int(r.get("ordinary_count",0)) for r in records)
    work=sum(float(r.get("productive_work",0)) for r in records)
    busy=sum(float(r.get("busy_hours",0)) for r in records)
    exposed=sum(float(r.get("pm_exposure",0)) for r in records)
    corrective=sum(int(r.get("corrective_count",0)) for r in records)
    rates=[float(r["productive_work"])/float(r["busy_hours"]) for r in records if float(r.get("busy_hours",0))>1e-8]
    repairs=[j for r in records for j in r.get("arrivals",[]) if j.get("kind")=="repair"]
    model["arrival_rate"]=arrivals/max(denominator,1e-8)
    model["productivity"]=work/max(busy,1e-8)
    mean=sum(rates)/max(len(rates),1)
    variance=sum((x-mean)**2 for x in rates)/max(len(rates)-1,1)
    model["productivity_cv"]=min(1.,math.sqrt(variance)/max(mean,1e-8))
    model["failure_rate"]=corrective/max(exposed,1e-8)
    model["new_type_share"]=sum(j.get("job_type")=="new" for j in repairs)/max(len(repairs),1)
    ordinary=[float(j["work"]) for j in repairs if j.get("job_type")!="new"]
    novel=[float(j["work"]) for j in repairs if j.get("job_type")=="new"]
    model["ordinary_work_mean"]=sum(ordinary)/len(ordinary) if ordinary else (prior["ordinary_work_mean"] if prior else 4.)
    # Unseen categories have the observed ordinary-work mean, never true ten.
    model["new_work_mean"]=sum(novel)/len(novel) if novel else model["ordinary_work_mean"]
    if prior is not None and prior_weeks:
        w=len(records)/(len(records)+prior_weeks)
        for k in ("arrival_rate","productivity","productivity_cv","failure_rate","new_type_share","ordinary_work_mean"):
            model[k]=w*model[k]+(1-w)*prior[k]
    model["productivity"]=max(.1,model["productivity"]);model["failure_rate"]=min(.5,model["failure_rate"])
    return model

class EvidenceRepair:
    """Fixed rolling residual check and evidence-only conventional repair."""
    def __init__(self,initial,historical_records,window=16,cooldown=8):
        from .novelty import UnfamiliarTypeCheck
        self.initial=copy.deepcopy(initial);self.model=copy.deepcopy(initial)
        self.records=[];self.window=window;self.cooldown=cooldown
        self.last_alert=-10000;self.alerts=[]
        self.type_check=UnfamiliarTypeCheck.from_history([j for r in historical_records for j in r.get("arrivals",[])])
    def observe(self,record):
        self.records.append(record)
        unknown=self.type_check.observe(record["week"],record.get("arrivals",[]))
        recent=self.records[-self.window:];week=int(record["week"])
        reasons=["unfamiliar_job_type"] if unknown else []
        if len(recent)>=8 and week-self.last_alert>=self.cooldown:
            expected=sum(self.model["arrival_rate"]*self.model["seasonality"][int(r["week"])%4] for r in recent)
            count=sum(r["ordinary_count"] for r in recent)
            if abs(count-expected)>3*math.sqrt(max(expected,1.)):reasons.append("arrival_residual")
            busy=sum(r["busy_hours"] for r in recent)
            prod=sum(r["productive_work"] for r in recent)/max(busy,1e-8)
            if busy>8 and abs(prod/self.model["productivity"]-1)>.15:reasons.append("productivity_residual")
            expected=self.model["failure_rate"]*sum(r["pm_exposure"] for r in recent)
            observed=sum(r["corrective_count"] for r in recent)
            if abs(observed-expected)>3*math.sqrt(max(expected,1.)):reasons.append("failure_residual")
        if reasons:
            before=copy.deepcopy(self.model);self.model=fit_law(recent,prior=self.initial,prior_weeks=4)
            self.last_alert=week
            event={"week":week,"reasons":reasons,"before":before,"after":copy.deepcopy(self.model),"unfamiliar_types":[x.job_type for x in unknown]}
            self.alerts.append(event)
            return event
        return None
