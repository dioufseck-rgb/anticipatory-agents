# Independent alternative solutions: prospective building policy

4 December 2026. Recorded before any Q3 builder starts.

The study controller uses the root's inherited GPT-6 Astra Pro configuration.
Q3 explicitly selects `gpt-6.2-sol`, a different model configuration, for every
alternative builder. Each builder starts in a fresh context, receives the final
v2 prompt and a canonical historical export without Git objects, and sees no
reference patch, scored hidden oracle, other solution or probe response.

The builder may read and edit its exported tree. Candidate code executes only
through the same mandatory sandbox as qualification and study runs. Up to
twenty public-test runs are permitted per context. Public feedback can guide
repairs within that context. The builder then submits one final patch. Hidden
grading follows after that submission; its receipt is retained by the evaluator
and is not fed back to the builder.

For each task, start two independent contexts. Qualification requires two
passing alternatives. If a solution fails, review the Q2 trace and solution.
Do not remove a supported assertion to force a pass. If Q2 remains sound, at
most two further fresh contexts may be started from the identical public
inputs, with no hidden-failure feedback. Thus each prompt version has at most
four final alternative submissions, all retained. A task with fewer than two
passing independent solutions after that limit fails Q3. A changed prompt or
oracle is a new version requiring new qualification; it cannot overwrite prior
attempts or retroactively pass an old certificate.

These attempts establish the existence of independently constructed valid
solutions. Their selected success count is not an estimate of model accuracy.
Model selectors, context IDs, input hashes, public-test requests, final patches
and hidden receipts accompany the qualification records. Context separation
and permitted tool use are part of the controller protocol; the shared tool
environment is not represented as a separate operating-system account for
each model.
