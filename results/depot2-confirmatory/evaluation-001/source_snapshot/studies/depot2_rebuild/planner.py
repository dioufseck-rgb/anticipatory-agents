"""Bounded paired rollout. Reconstructed code; no provider dependency."""
from dataclasses import asdict, dataclass
import time

@dataclass(frozen=True)
class PlannerConfig:
    futures: int = 2
    horizon: int = 2
    continuation: str = "heuristic"
    def to_dict(self):
        return asdict(self)

def configurations():
    return [PlannerConfig(f,h,c) for f in (2,8,32,64,128)
            for h in (2,4,8) for c in ("heuristic","rule")]

def legal_candidates(state, safeguard=True):
    open_pm = any(j["kind"] == "pm" and j["remaining"] > 1e-8 for j in state["jobs"])
    quotas = (4,) if safeguard and open_pm else (4,2,0)
    return [(h,q) for h in (32,40,48) for q in quotas]

class Planner:
    def __init__(self, config=None, rule_params=(1.2,4.,16.), *, seed_base=930000,
                 safeguard=True, terminal=True):
        self.config = config or PlannerConfig()
        self.rule_params = tuple(rule_params)
        self.seed_base = int(seed_base)
        self.safeguard = bool(safeguard)
        self.terminal = bool(terminal)
        self.stats = {"requests":0,"candidate_futures":0,"forecast_weeks":0,
                      "wall_seconds":0.,"cpu_seconds":0.}
    def choose(self, state, law, *, return_details=False):
        from .independent import forecast_values
        actions = legal_candidates(state,self.safeguard)
        start,cpu=time.perf_counter(),time.process_time()
        result=forecast_values(state,actions,law,
          list(range(self.seed_base,self.seed_base+self.config.futures)),
          self.config.horizon,self.config.continuation,self.rule_params,
          self.safeguard,self.terminal)
        wall,elapsed_cpu=time.perf_counter()-start,time.process_time()-cpu
        values=list(map(float,result["values"]))
        index=min(range(len(actions)),key=lambda i:(values[i],i))
        self.stats["requests"]+=1
        self.stats["candidate_futures"]+=len(actions)*self.config.futures
        self.stats["forecast_weeks"]+=int(result["forecast_weeks"])
        self.stats["wall_seconds"]+=wall
        self.stats["cpu_seconds"]+=elapsed_cpu
        details={"actions":[list(a) for a in actions],"values":values,
                 "selected_index":index,"wall_seconds":wall,"cpu_seconds":elapsed_cpu,
                 "forecast_weeks":int(result["forecast_weeks"])}
        return (actions[index],details) if return_details else actions[index]
