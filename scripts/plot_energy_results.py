"""Optional publication-style figure for the frozen pilot (requires matplotlib).

The core experiment and HTML report use only the standard library. A generated
figure is embedded only when its recorded input hash matches the report data.
"""

import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    results = ROOT / "results-v0.4"
    baseline = json.loads((results / "baselines-7days.json").read_text())
    live = json.loads((results / "live-pilot.json").read_text())
    if len(live) != 4:
        raise SystemExit("Create the complete four-episode report before plotting")
    labels = {"no_battery":"No battery", "tariff_rule":"Fixed tariff rule",
              "constant_forecast":"Constant forecast", "lag24":"Previous-day forecast",
              "lag168":"Previous-week forecast", "mean7":"Seven-day mean forecast",
              "adaptive_validation":"Adaptive validation", "perfect_forecast_reference":"Perfect forecasts (reference)"}
    records = [{"label": labels[item["strategy"]], "value": item["summary"]["adjusted_objective"],
                "kind": "reference" if item["strategy"] == "perfect_forecast_reference" else "scripted"}
               for item in baseline]
    for item in live:
        label = ("History" if item["representation"] == "history" else "Self-model") + " / " + item["assessment_condition"]
        records.append({"label": label, "value": item["evaluation"]["adjusted_objective"], "kind": "live"})
    colors = {"scripted": "#8ca8b5", "reference": "#c9d4d9", "live": "#0c7771"}
    plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":10,
                         "axes.spines.top":False, "axes.spines.right":False})
    fig, axes = plt.subplots(3, 1, figsize=(12, 12.4), gridspec_kw={"height_ratios":[2.0,1.15,0.85]})
    ax = axes[0]
    positions = list(range(len(records)))
    ax.barh(positions, [r["value"] for r in records], color=[colors[r["kind"]] for r in records], height=.68)
    ax.set_yticks(positions, [r["label"] for r in records])
    ax.invert_yaxis()
    ax.set_xlabel("Terminal-adjusted objective · experimental cost units · lower is better")
    ax.set_title("Same seven days: actual controller outcomes", loc="left", fontsize=14, fontweight="bold", pad=14)
    ax.set_xlim(0, max(r["value"] for r in records)*1.11)
    for i,r in enumerate(records):
        ax.text(r["value"]+.4, i, f"{r['value']:.2f}", va="center", fontsize=9)
    ax.grid(axis="x", alpha=.15)
    ax.set_axisbelow(True)
    # Fixed illustrative choice: the reflective/stale cell, irrespective of result.
    selected = next(item for item in live if item["representation"] == "reflective" and item["assessment_condition"] == "stale")
    daily = selected["public_episode"]["daily"]
    actual = [value for day in daily for value in day["actual_load_kwh"]]
    prediction = [value for day in daily for value in day["forecast_kwh"]]
    soc = [daily[0]["outcome"]["start_soc_kwh"]] + [hour["soc_after"] for day in daily for hour in day["outcome"]["hourly"]]
    ax = axes[1]
    ax.plot(range(168), actual, label="Observed demand", color="#153e55", linewidth=1.5)
    ax.plot(range(168), prediction, label="Forecast committed before each day", color="#ba7430", linewidth=1.2, alpha=.9)
    ax.set_title("Illustrative trajectory: explicit self-model with initially stale evidence", loc="left", fontsize=12, fontweight="bold", pad=10)
    ax.set_ylabel("Virtual demand (kWh per hour)")
    ax.set_xlim(0,168); ax.set_ylim(bottom=0)
    ax.legend(loc="upper left", frameon=False, fontsize=9, ncols=2)
    ax.grid(alpha=.15)
    ax = axes[2]
    ax.plot(range(169),soc,color="#0c7771",linewidth=1.5)
    ax.fill_between(range(169),soc,color="#0c7771",alpha=.08)
    ax.axhline(2,color="#697d87",linestyle="--",linewidth=1,label="Daily minimum terminal charge")
    ax.scatter([24*i for i in range(1,8)],[soc[24*i] for i in range(1,8)],color="#0c7771",s=20,zorder=3)
    ax.set_xlim(0,168); ax.set_ylim(0,4.2)
    ax.set_ylabel("Stored energy (kWh)")
    ax.set_xlabel("Hour in the shared seven-day evaluation period")
    ax.legend(loc="upper right",frameon=False,fontsize=9)
    ax.grid(alpha=.15)
    for ax in axes[1:]:
        ax.set_xticks(range(0,169,24))
    fig.suptitle("V0.4 · Real demand, simulated battery, live model management",x=.04,y=.988,ha="left",fontsize=17,fontweight="bold",color="#17313e")
    fig.text(.04,.012,"Four live trajectories; one per condition. Fixed tariff and battery assumptions. Perfect forecasts are a reference, not an available policy.\nAll seven-day methods end at 2 kWh. The lower panels show one prespecified cell; they do not summarize all controllers.",fontsize=9,color="#536c77")
    fig.subplots_adjust(left=.29,right=.96,top=.94,bottom=.085,hspace=.48)
    assets = ROOT / "assets/v0.4"
    assets.mkdir(parents=True,exist_ok=True)
    target=assets/"energy-pilot.png"
    fig.savefig(target,dpi=150,facecolor="white",metadata={"Software":"Anticipatory agents V0.4 / matplotlib"})
    plt.close(fig)
    fingerprint=hashlib.sha256(json.dumps({"baselines_7days":baseline,"live_pilot":live},sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
    metadata={"input_sha256":fingerprint,"image":"energy-pilot.png","plotting_library":"matplotlib",
              "selected_trace":"reflective/stale cell, fixed independently of observed cost"}
    (assets/"energy-pilot.json").write_text(json.dumps(metadata,indent=2,sort_keys=True)+"\n")
    print(json.dumps({"figure":str(target),"input_sha256":fingerprint},indent=2))


if __name__ == "__main__":
    main()
