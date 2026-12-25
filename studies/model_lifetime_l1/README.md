# Model lifetime L1

See [the protocol](../../L1_MODEL_LIFETIME_PROTOCOL.md). This is stable-mechanism reuse infrastructure and an offline integration check, not a completed build/maintenance experiment.

`lifecycle.py` admits a trusted standalone PythonPDEVS artifact, stores the source and review, and loads it once for reuse. `ReusableModel.service` plugs into `Controller(..., service_factory=...)`. Each decision gets a fresh snapshot-bound experiment service; each simulation gets an independent copy. The actual environment continues using its own mechanism.

`accounting.py` records upfront and recurring costs, with separate USD, seconds, and unresolved reservations. Dollar crossings require separate quality qualification.

`demo.py` admits the supplied reference, then uses it through three fresh operations with a scripted F controller. It makes no LLM calls, does not build an artifact with an LLM, and cannot establish savings. Native PythonPDEVS remains responsible for transitions. Each artifact needs a hash-bound source review in addition to public behavior checks; candidate execution is trusted local Python, not sandboxed.

The stable B2 interface cannot express a new prerequisite or state. Structural repair and hot-state migration remain unimplemented. There is no paid L1 runner yet.
