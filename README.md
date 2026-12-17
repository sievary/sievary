# Sievary

Sievary checks reported bugs in scientific software before anyone contacts a maintainer. Start with a [worked pandas example](https://sievary.github.io/sievary/candidates/sv-0052/), explore the [ledger](https://sievary.github.io/sievary/ledger/) or [contribute a case](docs/contributing.md).

A report needs a reproducible result, an independent reference, a documented contract, a search for prior work, a severity assessment and a tested patch. A second reviewer tries the report from scratch. Only the owner can authorize sending it upstream. Public cases include unresolved claims, rejected submissions and calibration examples with known outcomes.

[Review of all 43 held submissions](docs/review-queue.md) · [Verify the proposed fixes](calibration/integration/README.md) · [Owner review and key enrollment](pipeline/owner_review/README.md)

In the [December 17 source builds](https://github.com/sievary/sievary/actions/runs/50176173896), the ten proposals reproduced 57 failing tests. All 57 passed after patching. The affected suites recorded 6,942 passes and 133 skips.

## Reproduce the ledger

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -e pipeline
.venv/bin/python -m sievary --repo-root . ledger
.venv/bin/python -m unittest discover -s pipeline/tests
```

[Review standard](docs/process-standard.md) · [CLI](pipeline/README.md) · [Build the website](site/README.md) · [Calibration](calibration/README.md)

The public archive starts with a redacted snapshot. Local home directories were replaced with `~/` and hashes of changed records and their dependencies were recalculated. Gate outcomes and evidence freshness were checked against the original run. Test results describe the revisions in each record. Publication does not imply upstream confirmation.

<details>
<summary>Cite Sievary</summary>

If you use Sievary, please credit its authors and cite [Cinna Davis](https://itsdavis.com/) and the [repository](https://github.com/sievary/sievary) or the specific page or source record you used. For individual results, link the exact experiment, patch or upstream contribution and credit its authors. When author context helps, link Cinna Davis on [GitHub](https://github.com/1337isnot1337) and [X (Twitter)](https://x.com/1337isnot1337).

</details>
