# Situated models: execution roadmap

25 December 2026. Execution baseline v1.1. Source: the principal's proposed full
build and experiment plan, with the technical corrections recorded in
[CLAIMS.md](CLAIMS.md). Implementation branch: `architecture/situated-agent`,
based on L1 commit `ec104f2351c0b72bd95c65b3047135554d1258bf`.

This document distinguishes the whole program from the first executable
milestone. A phase or gate is complete only when its recorded checks pass.
The initial implementation makes no paid API calls.

## Architecture and ownership

| Component | Responsibility | Initial implementation | Later live capability |
|---|---|---|---|
| World | Evolve physical state, enforce commitments, reveal permitted observations and execute legal actions | Supplied native PythonPDEVS workshop; independent oracle outside the agent | Report and structural-change dials |
| Mapper | Reconcile reports into typed, provenance-bearing state without upgrading estimates to facts | Supplied clean-state mapping | LLM mapper with retractions, conflicts and event/receipt times |
| Model store | Keep admitted mechanism versions, state schema, assumptions and evidence | Adapter over L1 admitted artifact store and source-hash checks | Patches, migration, rollback and assumption expiry |
| Kernel | Restore model copies and execute native transitions | Existing ED1/PythonPDEVS model service | Generalized schema, additional domains |
| Experiment designer | Choose discriminating actions, environmental branches, continuation policies, horizons and sampling/stopping rules | Fixed declared design with completed paired futures | LLM design compared with fixed/statistical procedures |
| Decider | Apply the principal's norm to evidence and choose an action plus next decision time | Computed selection; LLM selection remains a separate experimental arm | Optional uncertainty/diagnosis escalation, tested independently |
| Scheduler/self-model | Represent idle wake policy, deliberation, pending results, action delay and active computational commitments | Common phased native DEVS agent with supplied delays | Measured delays, resource budgets and learned continuation behavior |
| Evaluator | Match predictions to reports or detect their absence by expiry | Contract only except scheduler timing checks | Statistical checks and LLM diagnosis |
| Maintainer | Propose parameter or structural change and explicit state migration | Contract only | Estimator for parameters; LLM for structure |
| Builder | Synthesize an initial candidate from accessible evidence | Existing L1 construction path retained | Incomplete/faulty descriptions and independent lineages |
| Admission gate | Check candidate behavior, counterexamples and preserved commitments | Existing L1 gate behind an adapter | Private bounded admission and structural migration checks |
| Norm | Define the outcome criterion | Supplied and immutable to the agent | Domain-specific principal-approved norms |
| Ledger | Keep versions, evidence, experiments, actions, failures and separate costs | Common trace contract, legacy ledgers retained | Unified lifetime accounting |

A close numerical action margin is not automatically a reason to ask an LLM.
Additional paired sampling, retaining a reserve or following a default can be
better responses. Any LLM escalation gate is a separately specified hypothesis.

## The experimental world

The B2 workshop remains the main domain. Its base mechanism has two machines,
one shared technician, non-preemptive setup/processing/inspection/rework, a
known first-inspection failure probability, and a principal-supplied weighted
tardiness norm. A minimal one-job timing world first qualifies the new scheduler;
it is not a substitute for the workshop C2 experiment.

| Dial | Added behavior | Claims |
|---|---|---|
| Size | Five or six jobs | C1 |
| Attention | Charged wakes and silent but inferable critical moments | C2 |
| Deliberation | World evolves while computation is pending | C2, C3 |
| Action delay | Separate action submission and effective time | C3 |
| Reports | Late, missing, conflicting and withdrawn text reports | C4 |
| Parameter change | Unannounced inspection-duration or failure-law shift | C5, C6 |
| Structural change 1 | Rework newly occupies the technician, retaining existing phases | C5, C6 |
| Structural change 2 | New clearance prerequisite requiring schema growth | C5, C6 |
| Specification | Complete, incomplete or partly erroneous description | C7 |

Before paid runs, estimate headroom offline: tuned-rule loss at least 10% above
the same-information optimum and supplied capability value at least 5%, where
percentage denominators are meaningful. Define an absolute-loss alternative
otherwise. These are selection gates for paid target-regime tests, not evidence
that the method works generally. Publish the whole sweep, including no-headroom
settings. Validate reference calculations against an independent implementation.

The planned second domain is the train terminus. Its reported 900-day study is
background evidence; its code and data must be recovered and checked before
scheduling a replication. Real disturbances must be used without importing
future observations into the agent's model state.

## Phases and gates

Dates preserve the proposed program calendar. They are planning targets, not
promises of conclusive evidence by a particular date.

| Phase | Target dates | Work | Gate |
|---|---|---|---|
| A Architecture | 28 Dec 2026–10 Jan 2027 | Claims, formal DEVS specification, interfaces, supplied adapters, computed selector, trace format, common scheduler | Archived physical/query semantics and admission outcomes preserved; selection obeys its declared criterion; native timing qualification passes |
| B World and references | 11–24 Jan | Add dials individually, extend reference calculations, independently check, tune rules/timers on separate cases, E2 and headroom sweeps | At least one declared setting per claim has headroom; losing regions retained; unavailable exact references explicitly labeled |
| C Use, timing, self-model | 25 Jan–14 Feb | High-effort calibration and E1; workshop E3; E4 | Value of action assistance, timing and self-model measured separately |
| D Map and evaluate | 15 Feb–7 Mar | Freeze report templates, implement mapping, E5; prediction/non-event checks and E6 | Live mapped state and surprises with measured error/false-alarm rates |
| E Maintain | 8–28 Mar | Versions, patches, migration and rollback; adversarial bad patches; E7 with supplied then live detection | Structural patch activates without resetting active commitments, backed by preserved invariants and behavioral checks |
| F Build | 29 Mar–11 Apr | Bounded admission feedback, partial/faulty specifications, independent E8 lineages | Construction reliability and held-out adequacy measured, including failures |
| G Integrate | 12 Apr–2 May | Live-component rehearsal; freeze code/prompts/seeds/criteria; E9 workshop then feasible second-domain replication | Whole-agent lifetime result with costs and failures retained |
| H Write | 3–23 May | Assemble article, supplement, reproducibility package and release | Claims supported at their stated scope; remaining week before 31 May is margin |

Gate A does not require a computed selector to repeat previous LLM actions. It
requires equal archived inputs to yield equal mechanisms, legality and numerical
evidence, then independently checks the new selection rule. Fresh LLM outputs are
not expected to reproduce byte-for-byte.

If exact dynamic programming becomes intractable, use explicitly labeled bounds
and rollout references. A clairvoyant bound cannot certify the quality of a
policy restricted to observations available at the time.

## First milestone: architecture and offline clock qualification

| Order | Deliverable | Completion evidence | Status on 25 December |
|---|---|---|---|
| 1 | Branch from L1; run existing focused tests | Base commit and test logs | Done: 85 baseline tests and 6 subtests; 148 tests and 133 subtests after workshop integration |
| 2 | Claims and evidence table | `docs/CLAIMS.md` with bounded claims | Execution baseline written |
| 3 | Agent and workshop DEVS specification | Same-time transitions, output staging, elapsed time and missing-event checks defined | Written and cross-checked; future requirements labeled |
| 4 | Interfaces and trace format | Supplied adapters implement the concrete subset; future protocols explicit | Concrete model/query subset and typed Report-to-scheduler adapter implemented; live later components remain |
| 5 | Wrap B2/ED1/L1 | Query/model/admission parity checks; no legacy result rewriting | 12 ED1 + 3 L1 initial-query checks; L1 admission and 66 archived queries reproduced; full ED1 live-query replay remains open |
| 6 | Computed selector | Complete paired evidence, deterministic ties, explicit incomplete-evidence handling | 30/30 offline workshop episodes, 328 decisions, 506 independently checked physical steps; supplied/built choices equal |
| 7 | Common phased scheduler | Native tests for simultaneous reports, absolute periodic cadence and running world clock | Implemented and tested, including expiry recovery and bounded zero-time replanning |
| 8 | Attention/delay qualification world | Independent analytical/calendar checks against native execution | One-job world and coupled B2 workshop qualified; 12/12 legacy physical trajectories reproduced |
| 9 | Offline four-clock comparison | Full grid and per-case trace, tuned periodic comparator, negative/tied regions | One-job: 7,488 checks and 1,152 simple/model ties. Workshop: 1,440 grid runs, 12 parity episodes, 4 computed diagnostics; 49,405 physical/action records audited |

See the [first execution report](../results/architecture/PHASE_A_REPORT.md) and
[workshop clock report](../results/architecture/workshop-clock-001/REPORT.md).
The narrow engineering milestone is complete. Full Gate A is not declared closed:
the complete ED1 live-query archive has not been replayed. The separate coupled
workshop now runs on the phased scheduler; the historical runner remains
available for comparison.

### Immediate next implementation

1. Inspect the paired workshop timing traces. Simple event alarms capture nearly
   all operating-cost gains; filtering unchanged legal-action sets saves some
   attention but can interact poorly with mandatory report-triggered work.
2. Define a separate control over whether a report warrants fresh deliberation,
   including a forced/no-action fast path. Apply it equally across clock arms
   and freeze a fresh-case protocol before testing it.
3. Establish an information-matched timing reference or justified bound for the
   running-clock problem. The 10%/5% headroom gates are not certified merely by
   comparison with the report-driven policy.
4. Recover the ED1 query archive for the remaining archival Gate-A check. Freeze
   a separate paid E1 protocol and high-effort price pilot only after these
   offline checks. No paid experiment was run in this milestone.

The timing microcase is an engineering qualification and sensitivity experiment.
A model timer tying a simple deadline rule is expected to be possible and is a
valid result. The workshop probe now measures timing in coupled dynamics, but its
12 development cases and supplied mechanisms do not establish broad C2
superiority, LLM competence, model construction or maintenance.

## Experimental discipline

- Separate tuning, development/pilot and final evaluation streams. Record seed
  manifests and code hashes before a run; distinguish local pre-run freezes from
  public preregistration.
- Use cases for decision comparisons, streams for lifetime, independent builds
  for construction. Size studies using appropriate pilot variance and clustering.
- Keep failed construction, incomplete answers, invalid decisions, rejected
  patches and unresolved costs in assignment-level results.
- Compare equal completed futures in primary model-arm comparisons. Equal
  native-transition budgets can be representation-dependent; analyze that as a
  separate efficiency intervention.
- Preserve public development checks, bounded private admission and untouched
  final evaluation as separate sets.
- Keep operating loss, API dollars, model work and elapsed time distinct. Record
  build and repair costs once per artifact lineage, not once per episode.
- Keep environment outcomes, exact values and private oracle state outside
  controller inputs. An agent's `legal_actions` and `next_event_time` refer to its
  model, not to hidden authoritative truth after a structural change.
- A second provider is a planned robustness replication for E1/E7/E9, not a
  substitute for the authorized OpenAI runs. Price a small high-effort pilot and
  freeze a paid-run budget before expanding live work.

## Publication and scope decisions

The official [Journal of Simulation call](https://callforpapers.taylorandfrancis.com/special_issues/jos-genai/)
is *Simulation and Generative Artificial Intelligence: From Model Construction
to Machine Cognition*. Its displayed manuscript deadline is **31 May 2027** and
it states that papers can be submitted at any time. This was verified on the
publisher's live page on 25 December 2026.

Retain E1–E9 as the program, but make a paper-scope decision after Phase C. A
complete result on a narrower claim is preferable to treating all nine studies,
two providers and two domains as mandatory for the first article. Write the
formal sections during Phase A and each result during its own phase.

Proposed article structure: problem and definitions; DEVS agent and clocks;
architecture/LLM roles; world and headroom; capability results; integrated
lifetime result when available; regional limits; related work; reproducibility.

## Change log

- v1.1: execution begins on the architecture branch; separates prediction from
  timing; adds experiment-design responsibility and simple-timer control; fixes
  DEVS output/confluence assumptions; qualifies historical evidence; preserves
  sealed evaluation; states economic accounting and no-headroom reporting rules.
