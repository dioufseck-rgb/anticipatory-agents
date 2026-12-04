# v0.20 completed-run package

Prepared 3 December 2026 (America/New_York).

This package extends the existing v0.19 Git checkout and the original uploaded v0.20 draft with the completed pre-live gates, prospective freeze, 28 live contexts, retained results, independent review and offline reconstruction tools. It is a local release package; packaging verification does not itself attest publication to an external repository.

## What is included

- The original uploaded v0.20 construction and controller text, plus the completed evaluator, collector, public-surface audit, lifecycle guards and tests finalized before live collection.
- The finalized prospective protocol, baseline and live predictions, independent design review, source-bound test validation and 185-file freeze manifest.
- The assignment and launch ledgers, compact all-context CSV and summary, full findings and independent results review.
- A lossless archive of every native session file, including raw controller responses, all 106 submitted attempts, public packets, synthetic private native states and exact replay metadata.
- A publication-only archive/restore helper, per-file hashes and independent offline relocation verification.
- The inherited selected v0.19 checkout, including its complete retained population and exact frozen dependencies, with one large fixture stored losslessly compressed.

The original uploaded build was published as commit `49508eee6bb1513447fc84e65acb27a4b3cc8f8a`. The completed scientific source was frozen locally before any live session at source-freeze SHA-256 `8a0249acd0ed6376316cff3612e85dfb0ef55b1630691febee3fc79141d1b3f6`. Results and packaging additions do not amend that freeze.

## Native-record preservation

`artifacts/v020/session_records.tar.gz` contains all 971 files under `runs/v020`, including the two directly readable ledgers. The uncompressed records total 76,099,713 bytes; the archive is 4,427,104 bytes. Archive SHA-256:

```text
7a9c9715908670861f843bf4b85e3d16683253c0c9c2f4f74ee058ec886eadcf
```

`artifacts/v020/session_records_manifest.json` lists each path, length and SHA-256. Tar members are regular files with deterministic metadata; the gzip header has no filename and a zero timestamp. The manifest retains its creation timestamp separately. No raw response is reformatted, dropped or normalized.

The offline helper checks the archive hash, every member's path, length and content hash, and every existing destination before restoring any missing file. It rejects unexpected members, traversal, symlink targets and mismatched existing records. Matching existing files are left alone. Raw session directories are ignored by Git because the complete byte-preserving archive is tracked instead.

## Reproduction

From the package or repository root:

```bash
python scripts/restore_v019_fixture.py
python scripts/package_navigation_v020.py restore
python -m studies.navigation_v020 verify
python scripts/report_navigation_v020.py --output results/v020
```

Optional verification of the archive without restoring missing files:

```bash
python scripts/package_navigation_v020.py verify
```

Optional rerun of the navigation test suite:

```bash
python -m unittest discover -s tests -p '*navigation*.py' -q
```

These operations use Python's standard library and require no model service or network. The full pre-live navigation suite passed 468 tests. A separate relocated checkout restored all 971 native files and reconstructed all 28 contexts while a Python audit guard rejected access to the original project directory and network connections. The context CSV was byte-identical. Detailed evidence matched after removing only its top-level collection timestamp; the summary also differs in the digest derived from that timestamp. Both the v0.20 and inherited v0.19 freezes remained unchanged. Repeated restoration wrote no files, and a deliberately mismatched existing record caused refusal without overwriting or publishing missing records. See [the verification record](../validation/v020-package-verification.json).

The retained original project directory in launch provenance is historical text used to validate the exact actor prompts. Replaying a relocated checkout does not read original session files through that path.

## Scope of the outputs

The compact CSV has all 28 assigned contexts. The summary retains conditional denominators, the three prospective prediction checks and launch provenance. The independent review preserves the five first-attempt expected-score flags and distinguishes its exploratory projection timing analysis from the frozen measures.

The approximately 166 MB `results/v020/navigation-v0.20-evidence.json` is derived and omitted from the distributable checkout. The collector regenerates it from the native archive. It contains raw response text, all public packets, native frames, private reconstruction states, metric details and verification records. Its private world layout is retrospective simulator truth, not a controller-facing packet.

The inherited full v0.18/v0.19 historical ZIP is outside this selected package. The existing `docs/GITHUB_PUBLICATION.md` documents the v0.19 checkout selection and its compressed fixture. Historical archive-building scripts may require external historical inputs; the reconstruction commands above are self-contained.

The live population is complete. Replaying preserved responses reproduces their transitions; it does not rerun language-model inference or create a fresh behavioral sample. Provider model version and sampling parameters were not exposed. To collect a new population, prepare a separate prospective study rather than reinitializing or replacing these sessions.
