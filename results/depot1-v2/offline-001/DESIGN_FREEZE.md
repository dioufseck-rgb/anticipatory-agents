# Depot-1 v2 offline design, before comparison results

25 December 2026. No paid calls. Four fixed settings: easy slack; seasonal demand
with quarter-2 absence; variable demand and feedback with quarter-3 absence; and
a deterministic seasonal negative control. All have a 24-hour annual overtime cap
above 48 paid hours per quarter. Actions: 36/48/60 hours and 0/50/100% deferral.

This new finite quarterly workload-stock model deliberately sacrifices the old
continuous queue's within-quarter timing. It is not DEVS. Repair durations take
3 or 6 hours, and ordinary counts vary around the seasonal level. Independent
corrective failure draws create work proportional to opening overdue maintenance.
One pool serves old repairs, booked maintenance, then incoming repairs. Partial
work carries over. Delay costs use an explicit half-quarter convention for new
unserved work, not individual-job waiting. Exact claims apply only to this law.

Compare exhaustive constant and fixed quarterly plans with an optimal
nonanticipative policy. The policy observes opening stocks and remaining overtime,
never the current or future shocks. Check backward values by forward occupancy
recursion and the resource ledger by an independently coded scalar transition.
Enumerate finite futures; report exact expectations and predictive standard
deviations separately. No sampling confidence intervals are needed for exact
expectations. Parameter uncertainty is not covered by that statement.

Fit an evidence-only reference from historical records within a researcher-supplied
structural family and support. Disclose this structural advantage. Also report
current plan, simple mean-load rule, average-only planning and quarter-myopic
choices. One extra quarterly staffing tier costs 12 x $65 = $780. Report absolute
annual savings and break-even quarterly review costs, with no universal percentage
gate. Preserve all negative findings. No LLM capability is tested offline.
