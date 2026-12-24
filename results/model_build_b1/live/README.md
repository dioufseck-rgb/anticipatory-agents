# B1 live pilot records — 23 December 2026

Start with [B1_Pilot_Report.md](B1_Pilot_Report.md). This is a completed,
descriptive development pilot: three construction contexts, 36 paired cases,
144 episodes, and 538 returned API calls. No provider failures or retries.

- [Protocol](../../../docs/MODEL_BUILD_B1.md)
- [Generated-source review](../../../docs/MODEL_BUILD_B1_SOURCE_REVIEW.md)
- [Analysis audit](audit.json), [episodes](episodes.csv), [decisions](decisions.csv)
- [Publication audit](publication_audit.json)
- [Complete records](B1_Pilot_Records_20261223.zip)
- [Generated sources](models/), including the rejected first attempt

The archive contains `pilot-local-002`, the completed empirical run, and
`pilot-local-001`, an SDK-initialization failure before any API calls. It also
contains the report-generation script and analysis files under `analysis/`.
The top-level `CHECKPOINT.json` marks the final run complete and hashes each
archived entry. It is no longer a partial checkpoint.

The frozen source in the archive is authoritative for the run. The protocol's
current introductory status and the repository README were updated afterward;
the pre-collection protocol remains in `frozen_source`. The runtime amendment
was made before empirical calls, not after observing the results.

Reconstruct the report without API calls or executing generated source:

```bash
unzip results/model_build_b1/live/B1_Pilot_Records_20261223.zip -d /tmp/b1-records
python3 scripts/report_model_build_b1.py \
  --run /tmp/b1-records/pilot-local-002 \
  --output /tmp/b1-report
```

The script checks the frozen hashes, exact paired inputs, independent Bellman
action values, realized costs, regret accounting, request records, and lifetime
curves. Its narrative source review is specific to these three artifacts; it
refuses different accepted source hashes. The script does not launch another
paid experiment.

The two schedule-replay implementations remain in the assigned built arm.
Do not report numerical admission as three equivalent successes at mechanistic
DEVS synthesis. The user did not hand-author these generated model sources.
