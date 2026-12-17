# Testing the proposed fixes together

The [December 17 run](https://github.com/sievary/sievary/actions/runs/50176173896) uses three upstream source checkouts. The [workflow](../../.github/workflows/verify-reports.yml) pins each revision, builds an editable installation, runs each selected regression before fixes, applies the proposals, and checks the affected suites. It requires previously failing tests to pass and will fail on collection errors. To repeat it, run **Verify proposed fixes** from the Actions tab on a reviewed revision. It writes no gate decisions.

| Source build | Reproduced failures | Passing after fixes | Skipped |
| --- | --- | --- | --- |
| [NumPy c2f8061](https://github.com/sievary/sievary/actions/runs/50176173896/job/154736765485) | 13 | 6,491 | 133 |
| [SciPy 3671940](https://github.com/sievary/sievary/actions/runs/50176173896/job/154736765550) | 20 | 133 | 0 |
| [pandas e35d5b5](https://github.com/sievary/sievary/actions/runs/50176173896/job/154736765036) | 24 | 318 | 0 |

These are the affected suites identified by the ten candidate manifests. Each of the 57 observed failures passed after the proposed fixes. All 6,942 passes count tests in those suites, including the regressions. This check does not confer owner approval.

## Integration notes

- For SciPy, use [randint.patch](randint.patch) **once** in place of the two original implementation patches for SV-0006 and SV-0061. The changes touch adjacent lines. Both test patches apply independently. The integer arithmetic uses object arrays, so benchmark large parameter arrays before sending a proposal. The [earlier measurements](../patch-checks.md) document the tradeoff.
- For pandas, SV-0052 already guards empty weights. Test SV-0060 with [empty_window.py](empty_window.py) in an isolated review environment. This keeps an interpreter exit in a child process visible as a test failure. On the pinned build both checks failed before SV-0052 and passed afterward. The 32 endpoint tests also passed with the fix.

## Additional held-case checks

Use disposable, isolated installations matching each candidate's pinned revision. Apply each test patch to the upstream checkout, run the following selections, then apply the corresponding fix patches and repeat. Run each command in the matching project. For SV-0060, set `SIEVARY_ROOT` to the absolute path of the Sievary checkout.

```sh
python -m pytest scipy/stats/tests/test_stats.py::TestTTestRel scipy/stats/tests/test_survival.py::TestLogRank -k 'integer_differences or log_rank_large_tie'
python -m pytest pandas/tests/window/test_ewm.py -k ewma_with_sub_microsecond_halflife
python -m pytest xarray/tests/test_dataset.py -k test_trapezoid_integral_inputs
python -m pytest "$SIEVARY_ROOT/calibration/integration/empty_window.py"
```

[Case-by-case findings](../../docs/review-queue.md) cover the remaining evidence and policy questions.
