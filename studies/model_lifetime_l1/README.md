# Model lifetime L1

See [the protocol](../../L1_MODEL_LIFETIME_PROTOCOL.md). The first live construction-and-reuse development pilot is complete; see [its report](../../results/l1/live-001/REPORT.md). Structural maintenance remains untested.

`lifecycle.py` admits a trusted standalone PythonPDEVS artifact, stores the source and review, and loads it once for reuse. `ReusableModel.service` plugs into `Controller(..., service_factory=...)`. Each decision gets a fresh snapshot-bound experiment service; each simulation gets an independent copy. The actual environment continues using its own mechanism.

`accounting.py` records upfront and recurring costs, with separate USD, seconds, and unresolved reservations. Dollar crossings require separate quality qualification.

`demo.py` admits the supplied reference, then uses it through three fresh operations with a scripted F controller. It makes no LLM calls, does not build an artifact with an LLM, and cannot establish savings. Native PythonPDEVS remains responsible for transitions. Each artifact needs a hash-bound source review in addition to public behavior checks; candidate execution is trusted local Python, not sandboxed.

The stable B2 interface cannot express a new prerequisite or state. Structural repair and hot-state migration remain unimplemented. `pilot.py` now provides journaled build, source-review/admission, and paired operating stages. `scripts/run_l1_parallel.py` runs the arms independently with separate capped journals and exact response recovery. Construction emits source for review before any execution. Defaults are one build lineage, up to three construction attempts, three operations, and a USD 10 aggregate ceiling; larger scopes require a new protocol. Use a matching dated price quote and a privately configured OPENAI_API_KEY for live mode. Preserve the frozen source and configuration when resuming an existing run.
