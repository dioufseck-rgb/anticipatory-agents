# Research track provenance and recovery

B1 was added on 23 December 2026 to the existing `anticipatory-agents`
repository, on branch `research/model-build-b1`. Its base was commit `7bbc4d6`
(completed navigation v0.20). The existing navigation studies are a different
experimental lineage and remain unchanged.

The scheduling/incident Use experiments discussed in the research conversation
were developed in a separate workspace as `situated-agents-lab` v0.6.1. That
workspace was reset before its final report/archive was saved. The recovered
Library archive is `Situated_Agents_v0.6.1_Headroom.zip`, version 2. Its internal
checkpoint records 80 baseline episodes, 103 returned pilot responses and three
provider failures, with the pilot still running. The conversation subsequently
reported completion at 197 returned responses and three provider failures.

The recovered archive is **not the complete final pilot evidence**. Neither the
missing response records nor the final report have been reconstructed from the
conversation. No new API calls were made to replace those missing observations.
Publication of the complete pilot requires recovery of its final raw records or
a clearly labeled new replication; the checkpoint cannot substantiate a complete
200-attempt result by itself. It remains saved separately in Library.

B1 reuses the pinned PythonPDEVS 2.4.2 wheel and its license/notice from that
checkpoint. Its small scheduling reference, generator, independent oracle,
construction loop and evaluation harness were written for this new study. It
does not silently substitute the checkpoint for the earlier evidence or inherit
the earlier no-go result as a Build finding.

Repository policy: keep each study's protocol, immutable dependency freeze,
raw assigned attempts, derived results and interpretation separate. Do not
overwrite historical study results when code or protocols change. Commit source
and engineering checks now; audit live records before publishing them. All
generated models must retain provenance and source review before a publication
claim of DEVS conformance.
