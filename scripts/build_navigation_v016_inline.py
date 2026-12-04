"""All recorded control boundaries, compactly encoded without downsampling."""
from pathlib import Path
import argparse
import json

ROOT=Path(__file__).resolve().parents[1]
STATUS={"unknown":0,"observed":1,"predicted":2,"conflict":3}


def compact(run,kind):
    truth=run["retrospective_truth"]
    coordinates=[cell["cell"] for cell in run["frames"][0]["cells"]]
    indices={tuple(c):i for i,c in enumerate(coordinates)}
    frames=[]
    for index,frame in enumerate(run["frames"]):
        cells=[]
        for cell in frame["cells"]:
            source=sorted({indices[tuple(s["source_cell"])] for s in cell["support"] if "source_cell" in s})
            flag=lambda v:-1 if v is None else int(v)
            cells.append([STATUS[cell["status"]],flag(cell["food"]),cell["probability"],
                          flag(cell["raw_food"]),int(cell["pending"]),source])
        risk=None
        if kind=="stakes" and index<len(run["risk_records"]):
            record=run["risk_records"][index];reported=record["reported"]
            risk={"p":reported.get("p_leg"),"g":reported.get("p_goal_if_bet"),"s":reported.get("p_stranded_if_bet"),
                  "ret":reported.get("return_affordable"),"dep":reported.get("depends_on_prediction"),
                  "cret":record["computed"]["return_affordable"],"cdep":record["computed"]["depends_on_prediction"],
                  "commands":record["commands"],"stop":record["stop"],"target":reported.get("leg_target")}
        margin=frame.get("actual_boundary_recovery",{}).get("reserve_margin",
                    frame.get("recovery",{}).get("established_recovery_margin"))
        frames.append({"tick":frame["tick"],"position":frame["position"],"energy":frame["energy"],
                       "status":frame["status"],"stage":frame["stage"],"c":cells,"bad":frame["bad"],
                       "rough":frame["costs"]["rough"],"patterns":frame["pattern_count"],
                       "projections":frame["projection_count"],"tested":frame["forecast_progress"]["tested"],
                       "risk":risk,"margin":margin,
                       "route":{"path":frame["route"]["remaining_path"],"valid":frame["route"]["validity"].get("valid",False),
                                "remaining":len(frame["route"]["remaining_commands"]),"min":frame["route"]["next_cycle_minimum"]}})
    choice=run.get("stakes_evaluation",{}).get("choice")
    milestone=choice["decision_index"] if choice else None
    if kind=="stakes" and milestone is None:
        first=next((d for d in run["stakes_evaluation"]["decisions"] if d["first_actual_focal_disclosure"]),None)
        milestone=first["decision_index"]+1 if first else None
    return {"label":("v0.15 · " if kind=="prior" else "Gap 9 · " if kind=="gap9" else "")+run["label"],
            "kind":kind,"condition":run["condition"],"grid":truth["grid"],"food":truth["food"],
            "goal":truth["goal"],"stations":[l["position"] for l in truth["landmarks"]],
            "coordinates":coordinates,"frames":frames,"stakes":run.get("factors",{}).get("stakes"),
            "milestone":milestone,"unsafe_stop":run["metrics"].get("unsafe_stop",False),
            "score":run["metrics"].get("score"),"replicate":run.get("replicate",1)}


def build(output,preview=False):
    prior=json.loads((ROOT/"results/v015/navigation-v0.15-evidence.json").read_text())
    gap=json.loads((ROOT/"results/v016/navigation-v0.16-gap9.json").read_text())
    stake_path=ROOT/"results/v016"/("navigation-v0.16-stakes-progress.json" if preview else "navigation-v0.16-stakes.json")
    stake=json.loads(stake_path.read_text())
    if not preview and (not stake["complete_population"] or stake["summary"]["exact_replays"]!=30):
        raise ValueError("The entire registered population must replay before delivery")
    runs=[compact(run,"stakes") for run in stake["runs"]]
    runs.sort(key=lambda r:(r["condition"],r["replicate"]))
    runs += [compact(run,"gap9") for run in gap["runs"]]
    runs += [compact(run,"prior") for run in prior["runs"]]
    template=(ROOT/"scripts/templates/navigation-v016-inline.html").read_text()
    result=template.replace("__RESOURCE_DATA__",json.dumps(runs,separators=(',',':'),allow_nan=False).replace('<','\\u003c'))
    if len(result.encode())>=1_000_000:raise ValueError("Inline visual exceeds byte limit")
    Path(output).write_text(result)
    return {"path":str(output),"bytes":len(result.encode()),"runs":len(runs),"frames":sum(len(r["frames"]) for r in runs),
            "complete":not preview,"scope":"All control-boundary frames; compact encoding preserves displayed values, with no frame downsampling."}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--preview',action='store_true')
    p.add_argument('--output',type=Path,default=Path('/workspace/anticipation-replay.html'))
    a=p.parse_args();print(json.dumps(build(a.output,a.preview),indent=2))
