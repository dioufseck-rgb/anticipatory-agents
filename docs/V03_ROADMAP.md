# Research progression

| Release | Implemented capability |
|---|---|
| V0/V1 | Regulation and anticipation with a supplied action-cost model. |
| V2 | Learning an action-cost estimate from measured receipts. |
| V2.1 | Separating accepted estimates, unresolved evidence and precautionary planning assumptions. |
| V0.3 reflective branch | Explicit self/environment models; finite representation of the agent as holder/user of both; real LLM decisions, evidence-backed model changes and scored predictions of later revisions. |

The research direction shifted toward the architecture of self before the earlier
planned repair stages. Physical repair, maintenance of repair mechanisms, and
recursive improvement of the learning algorithm remain future work.

## Next questions supported by this release's findings

1. Make cognitive choices consequential: which internal evidence to retrieve,
   which assumption to challenge, and when to spend more computation. The current
   ordinary packet already reveals much of what the paid reflect action exposes.
2. Isolate the contribution of the reflective self representation with matched
   information and computation budgets, repeated fresh LLM runs and ablations.
3. Test active discovery of interaction terms. The present interaction controller
   avoided informative consecutive work, and its final model failed that probe.
4. Expand the representational language only when a concrete experiment requires
   new variables or relationships; retain explicit empirical uncertainty.
5. Measure actual LLM usage and deliberation latency before comparing net cost.

These are research questions, not capabilities claimed by this release.
