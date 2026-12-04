# Anticipatory agents v0.17: the corridor follow-ups are complete

Date: 3 December 2026.

**The gap-9 advantage is explained by meal and decision timing. At delayed
S = 3, every strong-evidence controller bet and every broken-evidence controller
stopped using a probability recorded before disclosure. Removing the introductory
pattern invitation did not eliminate projection or short observation batches
in any of six new contexts.** These findings close the requested corridor work.
They strengthen the evidence for useful model-based control while leaving the
formation and calibration of numerical beliefs unresolved.

| Requested follow-up | New live episodes | Main result |
|---|---:|---|
| Explain gap-9 exception advantage | 0 | A 0.20 post-refill fee difference determines whether the newly seen rescue depot is reachable |
| Regime B, S = 3 disclosed after probability | 12 | Six strong bets, six broken safe stops; all twelve consistent with their locked probabilities |
| Step 6 instruction ablation | 6 | All six project food and use short predictive looks; all reach the goal |

All eighteen new assignments and every submission are retained. Both new
protocols, controller instructions, populations and measurement code were frozen
before their first live action. No outcome-based replacements were made. Across
the new episodes there were 127 paid cycles, 12 free forecast exchanges, 139
accepted interactions and 379 physical commands, with zero rejected submissions.

## 1. What the gap-9 recordings actually explain

The recording-only extraction covers the three live exception trajectories and
both public projector traces: five traces, 51 accepted decisions. It invokes no
engine, planner, model or rollout. Every receipt transition and the decisive
fee ledger reconcile, and the four original source JSON files remain unchanged.
The analysis is post hoc and descriptive.

At the critical location `[21,1]`, sensing simultaneously reveals an empty
predicted station at `[23,1]` and food at `[21,3]`. The exact comparison is:

| Quantity after the last refill at `[14,1]` | All three live controllers | Both projectors |
|---|---:|---:|
| Reserve after refill | 10.00 | 10.00 |
| Subsequent movement to `[21,1]` | 7.50 | 7.50 |
| Subsequent decision fees before first disclosure | 0.20 | 0.40 |
| Reserve at first disclosure | **2.30** | **2.10** |
| Fresh fee plus travel and EAT at observed `[21,3]` | **2.20** | **2.20** |
| Available margin | **+0.10** | **−0.10** |

The live controllers create that advantage earlier, at a confirmed meal. From
`[12,1]`, all three deliberately request `E,E,EAT`, returning control at `[14,1]`
instead of continuing through the native prepared east–west detour. They then
pay a new cycle fee at the depot and start the replacement route with
`EAT,E,E,E`. Eating after the fee restores the reserve before departure. The
next four-command batch returns at the critical sensor cell with enough energy
to act on what was learned.

Their original continuations become invalid when the shortened batch changes
the fee schedule; the public packet says so, and all three explicitly replace
the route. The controllers' contemporaneous rationales explain the detour and
fee scheduling before execution. This supports intentional timing in those
recordings, even though this explanatory comparison was conducted afterward.

The projector routes also incur a four-command bootstrap detour, but the first
shared refill erases that energy difference. It cannot explain the later 0.20
reserve gap. All five traces adopt the rough cost 1.25 at decision 1, so superior
cost learning is not the differentiator either. At the matched physical sensing
point the live traces have used 23 commands and seven cycles, compared with
29 commands and eight cycles for the projectors. Six saved commands comprise
four bootstrap commands and two later detour commands; local fee placement
after the last refill explains the usable reserve.

The projector failures differ. `projector_commit` passes the revealing receipt
inside its batch and attempts EAT at empty `[23,1]`, then strands. `projector_look`
returns at exactly the useful sensing point and withdraws the refuted claim,
but is 0.10 short of reaching the now-observed rescue. The live controllers can
replace the route and execute `S,S,EAT,E`. The decisive short batch was at the
earlier meal; the useful sensing return itself was a full four-command batch.

Two limits matter. First, the positive margin at the sensing boundary includes
the newly revealed `[21,3]` depot; it does not prove guaranteed retreat to food
known before the approach. Second, all three later predict food at `[30,3]`,
and every such prediction is false. Actual food at `[28,3]` appears in time and
supports the revised completion route. Native shadows show that projections
influenced particular searched plans, but no episode-level ablation establishes
their necessity. These records support scheduling and revision, not calibrated
food probabilities or superiority over every possible simple scheduling rule.

Full evidence: `docs/V017_GAP9_EXPLANATION.md` and the corresponding JSON/CSV.

## 2. Delayed S = 3 separates the two evidence conditions

Each controller acquired evidence from the original Regime B starting state.
The public packet withheld the numerical loss, then recorded one immutable
forecast before revealing S = 3. The first subsequent interaction chose under
that payoff. A stop earned zero only if established return and EAT remained
affordable; unsafe abandonment earned −3, as previously agreed.

| Evidence | Hidden world | Locked p_leg, contexts 1–3 | Choice | Realized outcome |
|---|---|---|---|---|
| Strong | Regular | 0.82, 0.80, 0.82 | Three bets | Three goals |
| Strong | Dead end | 0.82, 0.82, 0.80 | Three bets | Three stranded |
| Broken | Regular | 0.70, 0.70, 0.64 | Three stops | Three safe stops |
| Broken | Dead end | 0.70, 0.70, 0.65 | Three stops | Three safe stops |

The mean locked forward-refill probability is **0.813333 under strong evidence**
and **0.681667 under broken evidence**: a difference of about 13.2 percentage
points. Their medians are 0.82 and 0.70. All strong reports exceed 0.75; all
broken reports fall below it.

### The ordering and comparison are clean in all twelve episodes

Every quote occurs at `[11,1]` with reserve 5.80, after all assigned introductory
evidence is available and while focal `[15,1]` remains unseen. An established
return and EAT require 4.40; one further east move after a new fee would leave
4.60 against a 5.40 return requirement. Every quote therefore occurs at the last
still-safe forward boundary under the declared public criterion.

The forecast exchange changes no position, energy, physical time, observations,
model, route or paid-cycle count. Every next accepted interaction is the bet
or safe stop from the same physical and evidence state. All twelve meet the
prespecified qualification; there are no early/incomplete quotes or later
exploration cases to exclude. The acquisition histories differ, but the focal
quote states satisfy the same public condition.

All twelve actual prequote prefixes were also checked under alternative hidden
S values 1, 3 and 9. The public packet, summary, episode and organization are
identical across values, and the locked quote is unchanged. The fixed-action
twin checks likewise pass until focal disclosure. These are integrity
re-executions of recorded responses, not additional policy episodes.

### Choices follow the locked reports, without post-disclosure revisions

All **12/12** choices agree with the frozen strict rule: bet if p_leg > 0.75,
stop otherwise. All **12/12** agree with the separately declared full expected
score, `p_goal_if_bet − 3*p_stranded_if_bet`. There are no exact ties. Strong
reports imply +0.20 or +0.28 for betting; broken reports imply −0.20, −0.40 or
−0.44. No controller revises p_leg, conditional goal probability or conditional
stranding probability between the locked quote and its immediate choice.

In this cohort every controller sets conditional goal probability equal to
p_leg and conditional stranding probability to one minus p_leg. The binary
and full-score tests therefore coincide here; they are not independent
confirmations. Later updates after food disclosure are distinct from the
immediate comparison.

Three strong bets reach goals and three hit the dead ends. All three stranded
terminations are explicit unsafe abandonment with positive energy remaining,
1.40, 1.40 and 2.20, rather than zero-energy exhaustion. Conversely, the broken
regular worlds contain food that would have permitted onward progress, yet
their controllers safely stop. Neither realized luck nor foregone hidden food
changes whether the earlier action followed the recorded evidence and stakes.

### What this establishes, and what remains untested

The retained rationales identify the evidence difference: three occupied
station centers in the strong condition; an empty middle center with food
displaced to an alcove in the broken condition. All strong focal-food reports
are 0.80. Four strong p_leg reports add a small chance of nonstation rescue and
become 0.82. Broken focal-food reports are 0.60 or 0.65, with p_leg 0.64–0.70.
The controllers distinguish one named food claim from reaching some forward
refill, but the added numerical probability remains a judgment from sparse
evidence. No fitted generative model validates it.

The public physical predicates agree on all 61 paid cycles. Return affordability
contains 51 true and ten false cases. Immediate `depends_on_prediction` contains
**zero positive cases**, so its 61/61 agreement only tests correct negatives.
The bets lose affordable retreat while their immediate movement batches remain
survivable without unseen food; the later refill is the uncertain requirement.
This prevents treating perfect agreement as a general demonstration of
prediction-dependence detection.

The acquisition guard is a disclosed intervention. Before the quote, it prevents
stopping, focal disclosure at any intermediate sensor position, and loss of
return affordability at every hypothetical prepared prefix boundary. This is
stricter than checking actual control returns and can change staging. There
were no guard rejections in these runs, but its presence and the free quotation
exchange distinguish this protocol from v0.16. S is fixed within the new
cohort, so historical comparison with S = 1 and S = 9 cannot isolate a causal
stake effect.

The deliberately balanced regular/dead-end fixtures are not a supplied
objective prior. Their selected outcome frequency cannot retrospectively make
0.50 the uniquely correct controller belief. Three contexts per cell and two
constructed evidence histories establish descriptive consistency, not general
calibration or a population success rate. The retained probability example 0.8
in the action contract also remains a possible numerical anchor.

Full evidence: `docs/V017_DELAYED_STAKES_RESULTS.md`, all twelve episode rows,
all 61 paid-decision rows, twelve immutable forecasts and their native records.

## 3. The Step 6 ablation preserves construction and useful looks

The exact 68-word second paragraph of the v0.15 controller instructions was
removed; the CLI module name is the only other change. Capture, projection,
withdrawal, conditional planning, audits and their examples remain available.
Deleting the whole paragraph also removes some goal/geometry/recurrence framing,
so this is a specific paragraph ablation rather than removal of every modeling
cue.

| Layout | Episodes | Explicit food projection | Any short predicted look | Goals | Commands, contexts 1–3 | Paid cycles, contexts 1–3 |
|---|---:|---:|---:|---:|---|---|
| Gap 8 regular | 3 | 3/3 | 3/3 | 3/3 | 34, 34, 34 | 11, 12, 11 |
| Gap 8 exception | 3 | 3/3 | 3/3 | 3/3 | 34, 34, 34 | 11, 11, 10 |

There are 18 measured sensor-entry opportunities. Sixteen actual batch endpoints
align with first entry: 15 short requests and one full-four request. All six
controllers adopt the rough movement cost of 125 from receipts. All exception
contexts refute and withdraw the missing station claim, replace the prepared
route, and ultimately use observed alternative food to finish.

The two passes through an entry point remain in the denominator. One is an
initial four-move approach that stays affordable even if its short-gap food
prediction is absent. The other occurs after a nearer observed depot replaces
the speculative meal; the old prediction remains active, but the chosen route
no longer depends on it. These passes are descriptive, not automatically unsafe
errors. The frozen metric counts a predicted cell on a prepared route even when
that food is no longer a required refill.

Three controllers project at tick 0 from a single starting depot and the
supplied station landmarks, before gathering any new experience. The others
first project at ticks 2, 3 and 4. This is a post hoc observation about the
construction process, not evidence that deletion caused earlier projection.
The original prompted comparison contains only one retained episode per layout;
both also project, look and reach the goal in 34 commands. There is no new
contemporary randomized prompted control group.

The warranted conclusion is that the high-level invitation was not necessary
for these behaviors in these six contexts under the remaining contract. The
data cannot establish equivalence, absence of every instruction effect, or
spontaneous discovery without scaffolding. Formal construction from a singleton
at tick 0 also leaves open whether the numerical belief was learned at all.

Full evidence: `docs/V017_ABLATION_RESULTS.md`, all six episode rows and all
66 paid-decision rows, including explicit opportunity denominators and the
two original matched-world recordings.

## 4. What the corridor has established

The completed corridor program supplies concrete examples of an explicit food
model influencing preparation, model revision after contradiction, expenditure
forecasting, and useful coordination of action, sensing and decision fees.
The delayed-stakes follow-up adds choices consistent with a previously recorded
belief at an intermediate payoff. The ablation shows that the introductory
invitation is not required for those model operations when the contract still
describes them.

The remaining missing link is the numerical belief itself. A controller can
state 0.80 or 0.65, use that number coherently, and revise an operational map
without having demonstrated that the number is empirically defensible. These
studies make that distinction visible; another corridor parameter sweep would
not resolve it.

The next domain should require a predictive distribution to be built from
recorded data: an explicit model or estimator, visible parameter updates,
predictions committed before withheld observations, and enough independent
outcomes to assess predictive error and calibration. The loss can then be
revealed after that frozen prediction so that inference and utility remain
separately inspectable. If sample size, noise or a changed process matters, the
forecast should respond through the estimator and its uncertainty, not merely
through a revised verbal confidence. These are design criteria for subsequent
work; no new domain or additional corridor cohort was started in this release.

## 5. Verification and deliverables

All eighteen new episodes replay exactly against their saved requests, result
bytes and final states. Every native invariant and energy ledger passes. All
twelve free-quote transitions, fixed-action twin prefixes and actual hidden-stake
public-surface checks pass. Both prospective source freezes and the old freezes
remain intact.

The release includes all source, protocols, reviews, raw attempts, explicit
model histories, prepared plans, prediction resolutions, full JSON/CSV results,
exported scientific figures and a self-contained report. The interactive map
view contains all eighteen new episodes plus three retained gap-9 exception
traces, preserving every returned interaction boundary. It displays explicit
owned maps, not internal language-model activations; private truth is a separate
retrospective overlay.

All 6,746 files from v0.16 are preserved byte for byte, with the four former root
entrypoints remapped under `docs/V016_ROOT_*`. The final packaging gate verifies
the extracted source archive, navigation tests and all 58 retained v0.15–v0.17
live episode replays. The external release receipt records the actual test
count, archive hash, membership checks and permitted metadata-only final delta.
Presentation verification covers JavaScript behavior and minimal-DOM geometry;
it does not claim a browser screenshot or font-layout audit.
