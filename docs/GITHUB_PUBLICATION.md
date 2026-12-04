# GitHub checkout of the v0.19 release

Prepared 3 December 2026. This checkout makes the completed fork study inspectable and reproducible from its retained native records. It does not rerun the live controllers.

## Included

The checkout contains the source, studies, tests, configurations, experiments, documentation, examples, data and assets; all 159 files covered by the prospective v0.19 freeze, with one fixture stored losslessly compressed until restored; all 434 files under `runs/v019`; compact result tables; and the final report, paired film and presentation provenance. The raw sessions include the responses, public packets, synthetic private native states and exact replay metadata.

Three older fixtures are retained because the complete navigation test suite reads them: `results/v015/navigation-v0.15-evidence.json`, `runs/v015/study.json` and `runs/v015/session-e09a149ba3/private/state.json`. Their presence does not mean that every historical live cohort is included.

## Selection and provenance

`GITHUB_PUBLICATION_SOURCE_MANIFEST.json` lists 1,054 exact release records, with their uncompressed byte counts, original locations and SHA-256 hashes. One record additionally specifies its gzip storage path and storage hash. The manifest records the release inputs, not the later GitHub landing page or publication-check files. The original root README, MANIFEST and VALIDATION are preserved as `V019_RELEASE_README.md`, `V019_RELEASE_MANIFEST.json` and `V019_RELEASE_VALIDATION.json` in this directory. The latter two describe the complete release archive, rather than this smaller checkout.

No frozen scientific file was edited. `.gitattributes` disables automatic line-ending conversion so checking out the repository on another platform preserves the bytes required by the freeze.

### Restore the compressed fixture

Before verification, replay or collection, run:

```bash
python scripts/restore_v019_fixture.py
```

The publication connector rejected a single request carrying the large baseline fixture. The repository therefore stores `results/v019/baseline_preflight.json.gz` (587,800 bytes) instead of its raw JSON. It was generated with an empty gzip filename and `mtime=0`. The offline standard-library helper verifies the gzip hash, restores the original 16,609,792 bytes, checks SHA-256 `bada267357f9f54e4c3bf9482d8624200cdbd0249165f08bd9319a23da2482fe`, then publishes the completed file atomically. It leaves a matching target untouched and refuses to overwrite a mismatched target. The restored file is ignored by Git.

This packaging change preserves the exact 159-file frozen dependency closure after restoration. It does not alter the native engine, protocol, predictions or saved decisions.

The complete historical release ZIP is a separate 133,312,767-byte artifact, identified by SHA-256:

```text
bcfd7f4322a190e0a9f3564a47b36076c3124d8f12dc75711fafb23dca8ab3b9
```

That ZIP, accumulated historical raw outputs, engineering previews and the approximately 77 MB derived v0.19 cohort export are outside this Git checkout. The cohort export is rebuilt by `python scripts/report_navigation_v019.py --output results/v019` and is ignored by Git. The historical archive-building helpers require external archive inputs, including the prior v0.18 ZIP; they are not the commands for replaying this study.

## Validation of this checkout

Validation ran in the selected checkout with Python 3.12.16:

- All 159 frozen file hashes matched, along with the prospective freeze hash.
- All 1,054 copied release records matched their source hashes.
- A cold restore from the compressed baseline reproduced its exact length and hash; repeat restoration left the valid target untouched, and a mismatched target was refused without modification.
- All 399 navigation tests passed.
- The collector reconstructed all 12 assigned contexts, verified every retained attempt and passed all 12 native invariant audits and exact replays.
- The reconstructed outcomes remained 12 goals, with six upper and six lower first choices and 12 evidence-aligned first attempts.

The machine-readable result is `validation/github-publication.json` at the repository root. The test log and collector summary are retained beside it. These are publication checks on saved records; they add no live episodes to the study.
