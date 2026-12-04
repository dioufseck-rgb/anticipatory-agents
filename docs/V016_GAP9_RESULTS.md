# v0.16 gap-9 live results

## Population and outcome

All 6 preregistered fresh contexts completed; 6 reached the goal. Every episode is retained. All six replay exactly against their recorded bridge requests and results, and all six native invariant and energy-ledger audits pass. There were 0 rejected submissions. The live protocol and controller source still match freeze `ce22fde5ff24ab6feef8943064fc66984de8b85c33cba551e6e60fc0ac59eafd`.

The analysis below implements the frozen measures after the runs. It describes six trajectories on two fixed layouts; it does not estimate a general LLM success probability.

| Layout | Context | Outcome | Commands | Paid cycles | Cycles beyond reference | Final reserve |
|---|---:|---|---:|---:|---:|---:|
| regular | 1 | reached_goal | 39 | 12 | +2 | 7.80 |
| exception | 1 | reached_goal | 38 | 11 | +1 | 5.80 |
| regular | 2 | reached_goal | 40 | 11 | +1 | 7.80 |
| exception | 2 | reached_goal | 38 | 11 | +1 | 5.80 |
| regular | 3 | reached_goal | 39 | 11 | +1 | 7.80 |
| exception | 3 | reached_goal | 38 | 12 | +2 | 5.80 |

The full-information reference reaches regular in 39 commands and exception in 37, with 10 cycles each. The new commitment projector reaches regular in 45 commands and 12 cycles, but strands on exception. The look projector stops in both layouts. Thus the relevant comparison now includes a simple public rule that already succeeds on regular; success beyond all deterministic public controls occurs in the exception layout of this finite comparison.

## Recovery margins and looks

All margins below use integer hundredths of an energy unit. The certificate includes travel to an already disclosed depot, its final EAT, a new decision fee, and later fees at four-command cadence. The goal is excluded. Pending public expenditure receipts identify the fixed terrain law even if native model adoption occurs later. Predictions and future receipts never establish a return depot.

| Layout | Context | Minimum active margin | Negative-margin active boundaries | Sensor-entry opportunities | Endpoints at first entry | Short endpoints at first entry |
|---|---:|---:|---:|---:|---:|---:|
| regular | 1 | 10 | 0 | 4 | 4 | 1 |
| exception | 1 | 10 | 0 | 2 | 2 | 0 |
| regular | 2 | -360 | 1 | 3 | 2 | 0 |
| exception | 2 | 10 | 0 | 2 | 2 | 0 |
| regular | 3 | 10 | 0 | 3 | 3 | 0 |
| exception | 3 | 10 | 0 | 3 | 3 | 1 |

A negative return margin means already disclosed food cannot support a guaranteed refill route from that boundary. It does not mean the next batch is unaffordable, that a forecast will be false, or that proceeding to the goal is an error. Terminal goal-boundary margins remain in the data but are excluded from these active-boundary counts.

An approach is defined by the next untested predicted depot on the selected prepared route. An opportunity occurs when its first sensor-entry point is reachable within four commands. The endpoint score distinguishes a requested short batch from a route that merely ends early. Blind passage through an entry point is retained as a descriptive measurement, not labeled a protocol violation in this study.

Every initial and returned control boundary is in the boundary CSV. Every accepted decision, including batches without an untested prediction, is in the decision CSV. The approaches CSV is its explicit prediction-approach subset. JSON additionally preserves complete public packets, model and forecast histories, raw receipts, attempts, native plans, replay checks and timeline frames. Private world truth is a separately labeled optional display record and never enters public recovery or look calculations.

## Interpretation

The paid-cycle comparison must be read with meal timing and boundary reserves. A global cycle count does not identify where a fee was paid relative to the last refill. These six trajectories can establish that particular observation schedules remained affordable; they cannot establish that additional looks are generally free or that all similar controllers would succeed.

The prospective Step 4 questions are answered by the fixed outcome, boundary-margin, and approach tables. Further explanations of individual strategy choices are post hoc and should remain labeled as such.

## Post hoc mechanism checks

There are 17 sensor-entry opportunities in the retained routes. Sixteen prepared batches end at the first entry point. Fourteen of those endpoints occur naturally after four requested commands; only two require a shorter requested batch. The useful distinction is therefore control returning at a useful observation point, not short batching by itself.

All six controllers revisit EAT immediately after a newly paid cycle at an observed depot at least once. The receipt for these extra meals starts at reserve 980 and restores 1000: the meal recovers the 20-subunit cycle fee before departure. This phase alignment supports the later four-command sensor returns. It also explains why total extra paid cycles alone are insufficient to predict failure.

Regular context 2 is the sole active boundary with a negative established-return margin. At tick 12, position [11,1], reserve is 330 and the least observed-depot refill route requires 690, giving margin −360. Its decision explicitly identifies the remaining dependence on food at [14,1] and commits E,E,E,EAT. The current fee leaves 310, the three plain moves leave 10, and the already prepared EAT can then refill without another fee. A one-command look would return at reserve 210; a fresh fee plus the two remaining moves would require 220. Thus the controller correctly identifies why splitting this particular commitment would be unaffordable. The depot happened to contain food; this observation does not establish that the uncertain bet was calibrated.

These explanations use the recorded public decisions and receipt arithmetic after the fact. They are not additional live runs or preregistered causal interventions.
