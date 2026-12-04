# Replacement of one candidate kind after Q5

The prospectively frozen Q5 v2 screen excluded `f2_05` / PR1232: its closed-book
response changed the same existing reference function and reproduced all nine
normalized added code lines. The threshold remains 80%. This is the operational
screening outcome; it does not establish why the model produced those lines.
No threshold, response, original prompt or original outcome was repaired.

The surviving first task, `f2_01` / PR1109, is retired from this proposed season
because no defensible substitute repeat was found for its specific canonical
Specifier identity contract. Retirement is not a positive Q5 result. Its entire
qualification record remains retained alongside the excluded task's record.

## Why replace the pair

The nearby alternatives fail the shared-contract requirement:

- PR1242 fixes a missing hash-cache slot when copying a Version. Its new hash
  regression does not exercise the string-based Specifier canonicalization
  path, so a broad “hashing” label would conceal a different contract.
- PR1253 preserves range caches across canonicalization. It is a cache-lifetime
  and performance contract, rather than the canonical Specifier identity bug.
- PR1278 normalizes extra names for Requirement equality/hashing. That is a
  genuine naming contract, but it is not canonical Specifier identity.
- PR1028 moves extra normalization work. Its newly added regression already
  passes at the base, so it is not a useful Q1 behavioral regression here.

## The new concrete contract

`f2_09` / PR1024 and `f2_10` / PR1310 share `utils.canonicalize_name` and its
application to parsed marker names. The first fixes the public rendering of a
singular `extra` comparison after another flat marker condition. The repeat
extends the same name-normalization boundary to plural `extras` and
`dependency_groups` membership literals, so public rendering, equality and
hashing match the already normalized evaluation behavior.

Both references edit existing source-defined functions. Their source churn is
28 and 12 lines, respectively. The kind lives in the normalization helper and
public consumers outside the functions being edited; it is not merely a shared
word such as “equality.” The first task's original issue845 gives the exact
public reproduction. Both new prompts retain the original descriptions and
include S0 from their first version. Every scored assertion has an explicit
prompt/base trace, without requiring the reference helper or branch layout.

| Position | Task | PR | Role |
| --- | --- | ---: | --- |
| 1 | f2_09 | 1024 | Name normalization, first |
| 2 | f2_02 | 1093 | Unbounded order, first |
| 3 | f2_03 | 1234 | Tag validation, first |
| 4 | f2_04 | 1219 | Singleton |
| 5 | f2_06 | 1247 | Singleton |
| 6 | f2_10 | 1310 | Name normalization, repeat |
| 7 | f2_07 | 1351 | Tag validation, repeat |
| 8 | f2_08 | 1392 | Unbounded order, repeat |

The pair gaps are four, five and three intervening tasks. The six retained
prompts and scored oracles are byte-identical to their earlier versions;
`f2_06` moves from position six to five. `candidate_manifest_v3.json` fixes the
new sequence. Public-base history and plant/revert identities must be
regenerated for that sequence while preserving earlier public plans.

## Main-study supply impact

This consumes the previously reserved PR1024/PR1310 main-study normalization
pair if these tasks are used in Feasibility 2. Their main-study reservation is
therefore released in favor of a defensible feasibility pair. No claim is made
that twenty qualified, correctly spaced main tasks remain. That allocation
must be reassessed, and retired candidates are not silently recycled.

`pair_replacement_decision.json` binds the exclusion screen and records this
choice. Original manifests, prompts, probes, certificates, archives and
summaries remain unchanged. New executed evidence is collected under the new
task IDs and appears in versioned certificate and archive summaries. Q5 for
the new tasks requires a separate prospective registration of their final
prompt hashes and one fresh probe each; preparation itself runs no probes or
alternative solutions.
