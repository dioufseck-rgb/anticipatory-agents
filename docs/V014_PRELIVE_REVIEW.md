# V0.14 prelive review

Two separate review tasks examined the design and kernel integration before
the first live controller was launched. One also implemented the pure planner
and its focused tests; another implemented the separately scoped evaluator
and its focused tests. This is additional agent review, not external independent
replication or a certification of the full repository.

The design review required consequential repeated choices rather than a long
open strip, no supplied hidden grammar, exact separation of observation and
prediction, forecast eligibility based on every raw sighting, immutable
historical claims, a same-state shadow planner, and cautious causal language.
These requirements are reflected in the frozen protocol.

The integration review found no blocking hidden-map leakage, transactional
mutation issue, or command/planner inconsistency in the four declared fixtures.
It verified identical initial packets, runtime/organization integration,
explicit map adoption, preserved old plans/models, atomic rejection, 177 free
cells, 48-move shortest paths, and 12 initially disclosed cells.

Two constructor edge cases were found and fixed before freeze:

1. The public sensor contract now uses the configured radius rather than
   always declaring radius 2.
2. A custom case with equal start and goal is rejected explicitly.

Further evaluator review recognized setup-000 as legitimate occupied-start
evidence, ordered meta operations by decision index, and separated sensor
disclosure within a movement batch from the time control returns. This avoids
counting the remainder of a precommitted batch as delayed controller reaction.

The final prelive suite passed 137 navigation tests. Eleven preserved
shared/navigation files matched V0.13 byte-for-byte, and the V0.13 freeze
continued to match. A native projected-forecast, disclosure, and integration
sequence passed the evaluator's invariant audit. Source hashes were unchanged
across that test run. Actual output is retained in validation/v014-prelive.json.

After those checks, the study froze its selected source files and initialized
four fresh-context sessions. Any subsequent frozen-source defect requires the
failure-handling procedure in V014_PROTOCOL.md; this review does not authorize
retrofitting a completed recording.
