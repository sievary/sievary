# Current-main patch checks

These are the fixture author's local checks of the imported patches on the December 5 [builds](builds.md). Independent review receipts determine a candidate's gate status. Each baseline was built from the corresponding upstream commit. For Python changes, an isolated test process mounted the changed files over that wheel after checking the original files against the checkout.

| Case | Submitted discrepancy on latest release | Added tests failing before | Added tests passing after | Previously passing neighbors preserved |
| --- | --- | ---: | ---: | ---: |
| SV-0001, NumPy gradient | No | 2 | 2 | 1,535 of 1,535 |
| SV-0002, masked-average count | Yes | 2 | 2 | 146 of 146 |
| SV-0003, signed histogram width | Yes | 6 | 6 | 89 of 89 |
| SV-0004, expectile endpoints | Yes | 2 | 2 | 18 of 18 |
| SV-0005, Russell–Rao distance | No | 4 | 4 | 20 of 20 |
| SV-0006, randint variance | Yes | 1 | 1 | 89 of 89 |
| SV-0007, corrwith minimum count | Yes | 6 | No fix submitted | Baseline only |
| SV-0008, Spearman ranks | Yes | 6 | 6 | 120 of 120 |

For SV-0006, both the int8 patch in `48a4187` and the plain-integer revision in `ecf6822` had one failing test before the patch and one passing test after it. All 89 existing tests in the discrete distribution module passed on both sides. The latter patch nonetheless regressed a previously correct mean. For the interval from `-(2**63)+1` to `2**63-1` (upper endpoint excluded), the clean build gave the exact mean of −0.5. The patch gave approximately −9.22 × 10¹⁸. Its integer subtraction overflowed before conversion to floating point. The G6 neighbor count alone missed this.

The variance-only revision `8b26348` leaves the mean calculation untouched. On 28,276 paired inputs near integer dtype boundaries, 10,770 variance results changed from incorrect to correct. All 21,451 input pairs with a common integer dtype matched a Python-integer reference to four binary64 epsilons. The 40 remaining variance discrepancies involved mixed integer dtypes that NumPy promotes to floating point. Every previously correct variance and mean remained correct in this sweep. The inputs are boundary examples, so the proportions do not estimate user impact.

The later width-only revision `8b2076e` also corrected the 40 mixed-type cases. On the same grid, all 28,276 variances were within four binary64 epsilons of the exact rational. Of those, 1,429 differed from the correctly rounded binary64 value. No previously correct result became wrong under either variance criterion. The mean was unchanged, including 1,529 pre-existing differences from its correctly rounded value.

The separate SV-0061 mean patch corrected exactly those 1,529 results. Across all 28,276 pairs it returned the correctly rounded mean, preserved every variance bit, and produced the same warnings as the clean build. Both patches touch adjacent lines. Applying the mean fragment directly after the variance fragment fails its context check. A private combination of their two line edits passed both numerical comparisons. The four runs and their exact rational references are in `scope-sv0061/` under the pilot cache.

A timing check alternated the clean and revised `randint.stats` methods over twelve measured blocks in the same Python process. On 100,000-element arrays, the median CPU time ratio was 3.29 for int32 and 2.95 for int64. For a scalar call it was 1.02. The machine was also compiling native wheels. The inputs and raw samples are in `scope-sv0006/v7-timing/` under the pilot cache.

The release column uses the same eight submitted reproducers on [NumPy 2.5.5](https://pypi.org/project/numpy/2.5.5/), [SciPy 1.18.1](https://pypi.org/project/scipy/1.18.1/) and [pandas 3.1.2](https://pypi.org/project/pandas/3.1.2/), the latest stable releases checked on December 5. All three Linux wheel hashes matched their PyPI records. For SV-0005 the submitted float16 unit-weight example returned the right value on SciPy 1.18.1. The separate tiny-weight scalar and pairwise examples in its patch still returned zero on that release. To reproduce the release column in the prepared environments, run `PYTHONPATH=pipeline .venv/bin/python "$HOME/.cache/sievary-w5-20261205/release-comparison/check.py"` from the checkout.

SV-0008 includes tests from both changed pandas modules. A neighboring test counts as preserved only if the same collected test ID passed before and after. Skipped tests are excluded. Only the NumPy array backend was exercised for SciPy here.

The pilot cache retains the command arguments, source revision, file hashes and per-test results in `patch-checks/SV-*/result.json`, beside the pytest logs and JUnit XML. To repeat the Python patch checks in the prepared local environments, run:

```sh
builds="$HOME/.cache/sievary-w5-20261205"
python "$builds/patch-checks/replay.py" 1 2 3 4 6 7 8
```

SV-0005 changes a C++ header used by pairwise distances. We built the patched SciPy wheel from the same revision, with the submitted test and implementation applied. The clean wheel and the tests-only installation retained the original binary. With weights `[1, 2**-54]`, the scalar distance and both pairwise paths changed from zero to the representable value `2**-54`. The patched wheel SHA-256 is `17f7f6f7bfb39d8699f2aaf29a5ec579cf011a63347b9a9285779082a90a2177`. Re-run the selected tests and their neighbors in all three installations with:

```sh
"$HOME/.cache/sievary-w5-20261205/native-sv0005/replay-tests.sh"
```

## Which NumPy build is affected?

SV-0001 is a development regression. NumPy 2.5.5 was the latest release on PyPI on December 5. Its official CPython 3.14 Linux wheel returned four unit slopes for signed and unsigned 64-bit coordinates in both native and swapped byte order. Upstream PR 33174 merged after the release. Applying only its gradient change to that same wheel reproduced four slopes of `2**-56` for swapped coordinates, as on the checked main build. Native coordinates still gave one. [Release history](https://pypi.org/project/numpy/2.5.5/#history) · [Merged change](https://github.com/numpy/numpy/pull/33174/files)

The downloaded wheel SHA-256 matched the PyPI file record (`c48960d420e90cf305cb1fde0d4e6082cc90512cda87a9acf0b6e04e91cf4abe`). To repeat the three-way comparison in the local pilot cache:

```sh
builds="$HOME/.cache/sievary-w5-20261205"
check="$builds/release-sv0001"
for env in "$check/clean/sp" "$check/with-pr/sp" "$builds/envs/numpy/sp"; do
  "$env/bin/python" -I "$check/gradient.py"
done
```

## Checking a reported duplicate

SV-0003 has a direct prior report. An upstream NumPy patch already demonstrated negative density from increasing signed edges, in the same histogram implementation. A maintainer closed the PR and cited the project’s policy on AI-written descriptions. That comment addressed the submission process. The numerical regression still reproduces on the checked main build. [NumPy PR 33592](https://github.com/numpy/numpy/pull/33592) · [Closure comment](https://github.com/numpy/numpy/pull/33592#issuecomment-7431489011)

Other matches warranted a closer look. These observations support a second reviewer checking the scope of the earlier report.

| Candidate | Earlier report | Paired result on the checked main source |
| --- | --- | --- |
| SV-0002, masked float16 count | The NumPy report concerns the mean of a timedelta array in `numpy.average`. The proposed fix selects temporal dtypes in `numpy/lib/_function_base_impl.py`. [Issue](https://github.com/numpy/numpy/issues/27204) · [Proposed fix](https://github.com/numpy/numpy/pull/32530/files) | Applying the upstream hunk changed the original example from `ValueError` to `2 days`. The submitted `numpy.ma.average` example still returned `inf` for the count. Its implementation lives in `numpy/ma/extras.py`. |
| SV-0004, weighted expectile | The merged SciPy change concerns frequency weights in `stats.quantile`. Its implementation and tests live in the quantile module. [Original example](https://github.com/scipy/scipy/pull/23941#issuecomment-3502700271) · [Merged files](https://github.com/scipy/scipy/pull/23941/files) | On the upstream example, both reported quantile methods now return `[2, 3, 5]`. On the same observations, weighted `stats.expectile` returns endpoints `[0, 6]`. Expanding the integer frequencies returns `[2, 5]`. |
| SV-0017, masked standard deviation with a supplied mean | A reviewer explicitly discussed masked arrays and said an unsupported supplied mean should raise. The discussion records upstream awareness of the forwarding risk. [Review comment](https://github.com/numpy/numpy/pull/24126#discussion_r1253732362) | With a supplied mean of 100000004, the masked array returns variance 16 but standard deviation 5.656854249492381. Passing the same mean and unmasked observations gives standard deviation 4. |
| SV-0021, histogram density across four axes | The prior one-dimensional report raised an indexing error for a tiny range. Its fix changed bin assignment in `histogram`. [Issue](https://github.com/numpy/numpy/issues/23110) · [Merged patch](https://github.com/numpy/numpy/pull/24161/files) | The original input now returns counts [1, 0]. In `histogramdd`, six orderings of a single box with volume 1 gave infinity once, zero once and 1 four times. The order of the axes alone changed the result. |
| SV-0022, complex sign near the finite limit | Earlier work scaled finite inputs in the complex logarithm. The `sign` implementation was added later with its own magnitude calculation. [Logarithm patch](https://github.com/numpy/numpy/pull/5518/files) · [Sign implementation](https://github.com/numpy/numpy/pull/25441/files) | At `z = max_float + max_float*j`, `log(z)` agrees with an analytic reference for both components. `sign(z)` gives `1j`; the two equal components of the unit vector should each be about 0.70710678. |

On the pilot machine the input scripts, upstream hunk and observed output are in `$HOME/.cache/sievary-w5-20261205/prior-art-checks/`. Run each script with the named interpreter:

```sh
builds="$HOME/.cache/sievary-w5-20261205"
checks="$builds/prior-art-checks"
"$builds/envs/numpy/sp/bin/python" -I "$checks/numpy-input.py"
"$checks/numpy-32530/sp/bin/python" -I "$checks/numpy-input.py"
"$builds/envs/scipy/sp/bin/python" -I "$checks/scipy-input.py"
"$builds/envs/numpy/sp/bin/python" -I "$checks/second-batch/numpy.py"
```

## Follow-up SciPy and pandas cases

All nine SciPy examples reproduced on the official 1.18.1 wheel, the development pin `9542bb9`, and the checked upstream main `8eb5fdd`. The pandas example reproduced on release 3.1.2, pin `2e82c4e` and main `6a5ad6d`. The table gives tests selected by each manifest. Existing neighbors were compared by test ID. These are local NumPy-backend runs. [Builds and digests](builds.md)

| Case | Scalar result on stable | Reference | Focused failures before / passes after | Previously passing neighbors preserved |
| --- | ---: | ---: | ---: | ---: |
| SV-0023, timestamp Spearman correlation | 0.7745966692414834 | 1 | 2 / 2 | 1,263 / 1,263 |
| SV-0024, Chatterjee correlation | 0 | 0.4 | 4 / 4 | 10 / 10 |
| SV-0025, Lomb–Scargle with a fitted offset | ∞ | 1 | 9 / 9 | 15 / 15 |
| SV-0026, Lomb–Scargle with equal weights | NaN | 1 | 4 / 4 | 15 / 15 |
| SV-0027, two-angle circular variance | 0 | 5 × 10⁻¹⁹ | 4 / 4 | 32 / 32 |
| SV-0028, zero-weight Stouffer p-value | NaN | 0.05 | 2 / 2 | 42 / 42 |
| SV-0029, paired t-statistic for unsigned counts | 439.9409051224949 | −3.4641016151377544 | 4 of 6 / 6 | 158 / 158 |
| SV-0030, near-zero power divergence exponent | 0 | 0.903405746332953 | 12 / 12 | 48 / 48 |
| SV-0031, expectile at a small scale | 0 | 2⁻¹⁰²² | 9 / 9 | 18 / 18 |
| SV-0032, one-nanosecond exponentially weighted mean | 0.5 | 2/3 | 2 / 2 | 340 / 340 |

SV-0023 includes a masked-array test file in its neighbor run; 50 skipped test IDs were excluded. The submitted SV-0023 and SV-0024 patches both change shared dtype and missing-value handling. Passing this matrix leaves their patch scope and possible overlap for independent review. To repeat the local snapshot checks use `python "$HOME/.cache/sievary-w5-20261205/batch2-qa/replay.py" 23 24 25 26 27 28 29 30 31 32`. Two of the six SV-0029 dtype parameters were already correct before its patch.

Seven follow-up SciPy statistical cases also ran against the strict Array API implementation 2.6.1 and the PyTorch CPU nightly 2.17.0.dev20261204. The installed SciPy wheel and patch fragments matched the NumPy run. Across the selected tests, all 28 baseline failures turned green with the strict backend. All 36 baseline failures turned green with PyTorch. Each previously passing neighbor in each exercised run remained passing.

SciPy skipped all nine SV-0031 strict-backend parameters because its expectile solver uses `optimize.elementwise.find_root`. PyTorch skipped one SV-0029 unsigned-64-bit parameter because it lacks the relevant subtraction and shift operations. Skips provide no behavioral evidence. The local runners and per-test JUnit output are in `batch2-strict/` and `batch2-torch/` under the pilot build cache.


## Independent native numerical checks

The G6 script built wheels from each candidate's pinned source and ran the submitted regressions and original neighbors. A separate calculation then exercised the pristine and patched wheels on a wider input grid. NumPy's reference used 100-digit decimal magnitudes. SciPy's reference used exact rational weighted counts. The two grids check these finite inputs and their stated tolerances.

| Candidate | Upstream pin | Selected failures before / passes after | Original passing neighbors preserved | Numerical cases | Outside tolerance before / after |
| --- | --- | ---: | ---: | ---: | ---: |
| SV-0005, SciPy Russell–Rao | `9542bb9269102777b3498661380d3b7dc3ab591c` | 4 / 4 | 20 / 20 | 3,693 | 298 / 0 |
| SV-0022, NumPy complex sign | `61ae52f1aef6b3a4e2d62af9ea830cc24a7784bb` | 6 / 6 | 4,795 / 4,795 | 1,728 | 108 / 0 |

Both wheel pairs agreed on every previously correct case. The official SciPy 1.18.1 wheel had 252 discrepancies on the weighted-distance grid, including small positive contributions lost in scalar or pairwise calculations. NumPy 2.5.5 had the same 108 incorrect directions as the development pin. Both submitted patch pairs applied without conflict to the December 5 checked upstream main revisions. The table describes executions on the named pins. [Native build instructions](../pipeline/agents/native-builds.md)

Fresh native builds on checked main used the same report inputs and patch bytes. On NumPy `c8fa8d8` six regression failures turned green, all 4,797 previously passing neighbors still passed, and 60 stayed skipped. On SciPy `8eb5fdd` four failures turned green and all 20 neighbors remained passing. The independent grids reproduced the same 108 and 298 corrections, respectively, with no newly incorrect results. The checked compiled module changed in each fixed wheel. Local receipts and wheels are under `native-range-checks/head-candidates/` and `native-range-checks/head-wheels/` in the pilot cache.

The local cache retains both initial wheel pairs. To rerun the bounded check in an offline sandbox and compare paired results, select `numpy` or `scipy` below.

```sh
project=numpy
wheels="$HOME/.cache/sievary-w5-20261205/native-range-checks/wheels/$project"
out=$(mktemp -d)
for phase in base full; do
  .venv/bin/python calibration/native_patch_oracles.py wheel "$wheels/$phase/"*.whl > "$out/$phase.json"
done
.venv/bin/python calibration/native_patch_oracles.py compare "$out/base.json" "$out/full.json"
```

## Paired integer statistics

The SV-0029 patch was also checked on eight signed and unsigned dtype pairs, multiple scales and five observation masks. A Python-integer subtraction, rational sample variance and 60-digit Student t calculation supplied the references. Across 200 ordinary or masked API calls, 71 wrong results were repaired and no previously correct result became wrong. Ten ordinary calls with mixed int64/uint64 data near 2⁶³ still returned NaNs. Twenty calls to the deprecated masked API remained inaccurate when only the second input supplied masked observations. Both limitations were present on the clean build. The grid can be rerun with `.venv/bin/python "$HOME/.cache/sievary-w5-20261205/masked-pairs/replay.py"`.

## Current-main checks for SV-0033–0057

Twenty-two submitted patch pairs applied to the exact main revisions in G1. Three needed a refresh. Both SV-0041 fragments predated SciPy's Array API conversion of `geometric_slerp`. The SV-0055 test and both SV-0057 fragments had outdated statsmodels context. Those three rows are included below using separately prepared current-main patches. Each run compared collected test IDs before and after the change.

| Project | Candidates | Selected failures repaired | Selected passes after fix | Originally passing neighbor executions preserved | Original skips |
| --- | ---: | ---: | ---: | ---: | ---: |
| NumPy | 7 | 31 | 31 | 734 | 88 |
| SciPy | 11 | 20 | 21 | 869 | 0 |
| pandas | 3 | 52 | 60 | 762 | 15 |
| statsmodels | 4 | 11 | 11 | 785 | 0 |

All 114 discriminating tests changed from failure to pass. Nine selected parameters already passed on clean main. The 3,150 passing neighbor executions include repeated modules across candidates. The three refreshed cases account for 11 repaired tests and 737 preserved neighbors. The statsmodels suite needed Patsy for five original survival tests and two original multiple-testing tests. A separate test environment installed the PyPI-verified Patsy 1.0.3 wheel and reverified the statsmodels distribution against its original wheel before these runs.

The pilot cache contains the original patch checks and JUnit output in `batch4-patch-checks/`, the three alternative patch pairs in `batch4-main-refresh-2/candidates/`, and statsmodels results with Patsy in `batch4-statsmodels-qa/`. These are patch diagnostics. Candidate gate decisions use the receipts in the shared ledger.

Five SciPy cases also ran with strict Array API 2.6.1 and the PyTorch CPU backend. Each backend repaired all ten selected failures across SV-0041, 0042, 0046, 0047 and 0048 and preserved all 587 previously passing neighbor executions. One geometric interpolation neighbor was skipped per backend. The pytest IDs in `batch4-strict/` and `batch4-torch/` identify which backend ran.

### Survival statistics

For SV-0040, an independent calculation built exact rational expected event counts and hypergeometric variances for five finite risk-set designs, seven sample scales, both group orders and three alternatives. The clean SciPy build disagreed with the expected statistic or p-value on 42 of 210 calls. Loading the patched module over the same wheel repaired all 42. The relative tolerance was 10⁻¹² for both quantities, with absolute tolerances of 10⁻¹² for the statistic and 10⁻¹⁴ for the p-value. The grid included tied events, simultaneous censoring and a final risk set with one subject.

For SV-0054, the independent Kaplan–Meier calculation multiplied exact rational survival factors for 1,320 three-observation cohorts with delayed entry, each run unweighted, with integer weights, and with decimal-valued weights. The patch eliminated all 118 observed increases from zero and preserved every previously correct result. All 2,640 unweighted and integer-weighted estimates agreed with the reference. Of the 1,320 fractional-weight cases, 226 still differed at the chosen tolerance of 16 binary64 epsilons relative and zero absolute. A report can support the zero-absorption claim without promising exact fractional-weight estimates. The oracle and per-case observations are in `survival-range-checks/` under the pilot cache.

## Frozen Python patch run on the pins

At the revisions in `python-g6-qa/batch/snapshot.json`, 46 registry submissions had both patch fragments and used the Python G6 route. Across these submissions, all 201 selected failures became passes and 11 selected cases passed in both runs. All 12,657 previously passing neighboring test executions stayed green. The runs included 354 baseline skips. The estimates count each candidate's execution of a test, so one upstream test can contribute to several rows. G6 passed 43 submissions. SV-0023, SV-0024 and SV-0044 v1 exceeded the 60-line fix allowance at 186, 193 and 61 lines. The inputs, individual receipts, JUnit results and summary are under `$HOME/.cache/sievary-w5-20261205/python-g6-qa/batch/`.

## Distribution moments

For the first SV-0058 patch, direct positive sums of the Boltzmann PMF supplied 255 finite-support references. A separate geometric-cumulant calculation agreed on those inputs and supplied references for 107 larger-support pairs. On the 218 near-uniform pairs the patch corrected 200 variances, 203 skewnesses and 205 excess kurtoses. Every fixed value was within four binary64 ulps of the reference. Means across all 362 inputs and all four outputs on the 144 pairs outside the branch retained their previous values, including matching NaNs. The first G6 review found residual higher-moment errors beyond that branch.

The revision in `b4d0563` also repaired the reviewer's five higher-moment counterexamples. Across 4,406 held-out rate and support pairs, it corrected 3,381 variances, 3,214 skewnesses and 3,298 excess kurtoses. All three outputs met the tested tolerance of eight binary64 ulps or 5 × 10⁻¹⁵ relative error, whichever was larger, with an absolute allowance of 5 × 10⁻¹⁵ near zero excess kurtosis. The mean retained every baseline result, including the known errors covered by SV-0044. The [second G6 review](../candidates/SV-0058-boltzmann-near-uniform-higher-moments/evidence/G6-2-review.json) held the patch on scope and the remaining mean errors. Inputs, references and comparison code are in `boltzmann-variants/uniform-v2/` under the pilot cache.

For SV-0059, a 6,020-shape grid compared the discrete Laplace variance to the high-precision geometric-series result. Positive PMF sums with a bounded remaining tail independently confirmed 121 of the rounded references. The variance patch repaired 3,166 discrepancies and stayed within three ulps on the entire grid. The mean, skewness and kurtosis retained their previous values. The six added regressions failed before the fix and passed afterward. Run `python compare.py` in `dlaplace-variance/` under the pilot cache for the paired observations and five additional input-dtype checks.

### Bradford moments at small shapes

For SV-0067, the submitted fix with SHA-256 `c582313c59f96393850ccb7f5863de3470b71ec6ee3dfa6a94efc776ac968af4` corrected the two failing selected tests on SciPy main `8eb5fdd`. On the stable 1.18.1 wheel, the original excess kurtosis at `c=0.001` was −17.4652776706976. Direct integration gives −1.1999998687027384. [Version 2 main test receipt](../coordination/main-execution/SV-0067-v2.json)

The submitted fix still returned zero variance and undefined skewness and kurtosis for `c=np.float16(2**-24)` and for the smallest positive binary64 shape. For the float16 input the reference values are approximately 1/12, 2.0647654 × 10⁻⁸ and −1.2. The check integrated the density in decimal arithmetic. Independent 96-point quadrature of the quantile function agreed within 4.4 × 10⁻⁸² relative error on 40 comparison shapes.

The version 3 fix promotes the working dtype and factors the shape out of two expressions that otherwise underflow. It passed all four moments on 2,715 held-out shapes through 3.1 on both the pin and main, including checks with a shifted location and scaled distribution. The tolerance was eight binary64 ulps or 10⁻¹² relative error, whichever was larger. The expanded regression test repaired five baseline failures. The sixth selected case and the existing neighbor passed throughout. The submitted implementation matches the checked alternative after parsing, and its test patch is byte-identical. [Version 3 main test receipt](../coordination/main-execution/SV-0067.json)

Some much larger shapes already overflow the upstream formula. Under the pilot cache, `bradford/scaled/` contains the two alternative patch fragments, `bradford/quadrature.py` regenerates the second reference, and `python bradford-holdout/compare.py fixed scaled` compares the frozen submissions to the holdout.

## Rank correlation and integer promotion

SV-0023 and SV-0024 remain [held on whether SciPy promises this behavior](../coordination/g3-held.md). Their original fixes changed 186 and 193 lines. A private alternative preserves integer order before SciPy promotes mixed samples. For NumPy inputs it first checks whether promotion preserves every integer, or whether subtracting a common offset makes that possible. Otherwise it replaces each distinct integer by its rank before promotion.

Across 3,200 Spearman cases and 2,400 Chatterjee cases, the alternative repaired 1,281 and 1,019 results respectively under the tested tolerances. Separate boundary inputs exercise adjacent integers around 2⁵³ and the dtype limits. A combined 47-line implementation passed the nine originally failing selected tests on NumPy, Array API Strict and CPU PyTorch, preserving 1,304, 1,256 and 1,304 baseline test outcomes that passed on each backend, respectively. Its combined tests add 50 lines, beyond the ordinary allowance of 40.

In nine paired timing rounds on one CPU, the median runtime ratio for 65,536 ordinary integer inputs was 1.01 for Spearman and 0.99 for Chatterjee. Wide inputs clustered near a common offset cost 1.17 and 1.06 times baseline. Inputs spread across the full integer range cost 1.55 and 1.32 times baseline. The exact rank oracle, backend JUnit results, patches and individual timings are in `rank-patch-options/` under the pilot cache.

## Rechecking the 46 pinned Python patches

At snapshot `7cf9267c31860518a3931253424d2ae5d83ba03d`, 46 registry submissions had a Python patch and test. We reran their frozen manifests and fragments against each candidate's authenticated pin and upstream pytest configuration. **42 passed and four failed.** SV-0023, SV-0024 and the original SV-0044 exceeded the patch size limit. SV-0043 had passed with generic pytest settings. Its frozen patch still emitted warnings on three added regression tests, which SciPy's configuration turned into failures. The [independent main runs](../coordination/main-execution/) use later revisions of SV-0043 and SV-0044.

Across the 46 checks, 201 selected cases failed before patching and 11 already passed. After patching, 209 passed and three failed. All 12,657 passing baseline neighbor executions stayed green. The two phases each skipped 354 neighbor executions. These totals count executions across submissions, including shared upstream tests.

To repeat the checks in a fresh directory on the pilot machine, run from the checkout in Bash. The four statsmodels cases use its [isolated test environment](builds.md#recreate-the-statsmodels-patch-test-environment). Per-attempt evidence and JUnit XML stay in the scratch directory.

```bash
snapshot=7cf9267c31860518a3931253424d2ae5d83ba03d
scratch=$(mktemp -d)
git archive "$snapshot" candidates | tar -x -C "$scratch"
for n in {1..4} 6 8 {17..21} {23..57}; do
  id=$(printf 'SV-%04d' "$n")
  options=()
  if (( n >= 54 )); then
    options=(--review-root "$HOME/.cache/sievary-w5-20261205/pinned-pytest/statsmodels-clean")
  fi
  SIEVARY_RUNS="$scratch/runs" .venv/bin/python pipeline/agents/g6.py \
    "$scratch/candidates/$id"-* "${options[@]}" || break
done
```

## Independent main runs for the owner

The [per-candidate receipts](../coordination/main-execution/) identify the live upstream commit, the verified wheel, the upstream pytest configuration and the four test outcomes. The command copies the submitted reproducer and both patch fragments verbatim into private scratch, pins the diagnostic copy to the live revision, and runs the ordinary intake, reproduction and patch commands there. It checks upstream main again at the end. Canonical gate decisions and owner sign-off stay with the original candidate.

```sh
.venv/bin/python calibration/check_main_patch.py \
  candidates/SV-0001-gradient-byte-order \
  "$HOME/.cache/sievary-w5-20261205/envs/numpy" /tmp/SV-0001-main.json
```

The third argument specifies a new receipt file. Each receipt links the run to the original input hashes and records where to inspect the JUnit XML, logs and individual evidence records. For compiled patches it lists the pristine, tests-only and fixed wheel hashes.

## Rechecking the owner queue across dtypes

On December 5, the authenticated pin and the checked upstream main snapshot gave the same counts in each row below. The SciPy snapshot was `8eb5fdd`. Its subsequent two commits changed the CI configuration only. The fresh G1 check detected the change in revision. [SciPy comparison with the later HEAD](https://github.com/scipy/scipy/compare/8eb5fdd42669e363b8c66ca89ef75a8235c13fe5...8aa857d8c3669d7919f075c37ddf23a41efcc2c0)

Each comparison used the public API on a clean build and on the submitted patch. Inputs and outputs are retained under `edge-final/` in the pilot cache. Run `python edge-final/run.py 1 6 22 44 52 61` there to repeat these checks against the current submission files.

| Submitted patch | Cases per build | What the independent check found |
| --- | ---: | --- |
| SV-0001, NumPy gradient | 2,048 | All passed, including 256 repaired calls. Exact polynomial derivative weights covered native and swapped integer coordinates, both axis orientations, noncontiguous coordinates and both edge orders. |
| SV-0022, NumPy complex sign | 3,360 | All finite directions matched the decimal reference within four dtype epsilons or four minimum subnormals. The compiled fix repaired 312 directions. Strided outputs and `where` preserved the untouched elements. |
| SV-0052, pandas weighted windows | 864 | All matched the independently enumerated labels and weights, with 628 repaired calls. The tests used nonempty boxcar and Gaussian weights, width 3, 4 or 7, stepped labels, both centering options, four endpoint policies and missing observations. |
| SV-0006, SciPy discrete uniform variance | 130 | 128 passed. With a lower endpoint `np.int64(2**53+1)` or `np.uint64(2**53+1)` and upper endpoint `np.float64(2**53+4)`, the patch returned 1.25. The three supported values have variance 2/3. |
| SV-0061, SciPy discrete uniform mean | 130 | 125 passed. For `np.float64(-2**63)` and `np.int64(2**63-1)`, the mean was −0.5 instead of −1. At floating endpoints `9e307` and `1e308`, it overflowed despite a finite mean. These endpoint values are integral and pass the implementation's domain check. The API describes integer endpoints. |
| SV-0044, SciPy Boltzmann mean | 882 | 381 agreed with the direct finite sum within eight binary64 ulps or 10⁻¹² relative error. For `np.uint8(1)` and support size four, the result was NaN instead of 0.5073472654142303. Eight previously exact one-point means became small nonzero values. |

Three private alternatives matched all 130, 130 and 882 respective references. On the authenticated SciPy pin, the ordinary G6 script repaired two selected failures for SV-0006, five for SV-0061 and two for SV-0044. Each run retained all 89 previously passing neighbor tests. The variance alternative initially failed an exact existing regression on an ordinary integer range. Its revised arithmetic passed that regression and the mixed-dtype test. Their implementation and test fragments are `edge-final/{6,61,44}-option{,-test}.patch`. Every case above also ran on a list containing a masked scalar and on an array with an explicit mask. Their warning categories were unchanged. For the left-closed pandas sum the corrected output in both forms was `[NaN, 1, 1, 4]`. The other five submissions retained both masked-input outcomes.

For SV-0034, the original `x`-only hunk passed all four submitted regressions and all 146 current-main neighbors while the separate `y` argument still lost its imaginary part. Even with both hunks present, the variance of three adjacent imaginary `clongdouble` samples at offset 2⁵³ was 2 instead of 1 on this platform. Version 4 retains extended complex precision and tests separate inputs. It repaired five main regressions, preserved 146 neighbors, and recovered 852 additional results on a 3,888-call exact-reference panel without losing any previously correct result. In a separate 280-call compatibility panel, changes in output were confined to extended complex input. Warning categories and messages matched throughout. The scripts and independent patch variants are in `covariance-patch/` under the pilot cache. [Previous main receipt](../coordination/main-execution/SV-0034-v2.json) · [Version 4 main receipt](../coordination/main-execution/SV-0034.json)

For SV-0067 version 3, a second run extended the neighborhood to the complete upstream `test_distributions.py` module. All 2,610 previously passing JUnit outcomes stayed green, including nine upstream XPASS, and the same 81 cases skipped or xfailed. Five of the six new cases failed on the clean build, and all six passed with the fix. The full receipt and underlying JUnit files are in `bradford/main-v3-wide.json` and its `retained_work` directory.

## Xarray, Dask and NetworkX

Five additional numerical comparisons ran against the [source-built main wheels](builds.md) before and after applying the submitted fix. G3 separately weighs whether the project promises the observed behavior. All five canonical reproducers also returned their discrepancy on the verified stable-release snapshot.

| Case | Independent comparison | Result on the patched main build |
| --- | --- | --- |
| SV-0062, Dask correlation | 2,592 real and complex correlation entries, using centered integer products and a 75-digit square root | 282 entries had previously exceeded a component bound. Every finite component stayed within the bound and the complex error was at most 2 × 10⁻¹⁴. Shapes, chunks, dtypes and lazy construction were preserved. |
| SV-0063, NetworkX parallel edges | 12,000 node-level weighted or unweighted averages, enumerating literal edge incidences | On loop-free evaluated nodes in multigraphs and on all directed multigraph nodes, 2,540 incorrect averages were repaired. An undirected self-loop contributes two incidences to this oracle. Of 72 multigraph evaluations at a node with a self-loop, 68 still disagreed. The submitted example contains no loops. |
| SV-0064, Xarray weighted quantiles | 5,775 per backend, intersecting sorted sample-weight intervals with the exact rational quantile window | On both NumPy and Dask, 3,237 previously incorrect quantiles were repaired. All finite values agreed within 3 × 10⁻¹³ absolute error. Missing outputs agreed too. |
| SV-0065, Xarray covariance | 1,200 per backend, using pairwise differences with exact integer or Gaussian-integer numerators | All 656 defined values per backend agreed within 5 × 10⁻¹³ scaled by the larger of one and the reference magnitude. All 544 undefined values per backend were NaN. This repaired 531 NumPy and 532 Dask outputs. |
| SV-0066, Xarray trapezoids | 14,400 integral and cumulative outputs per backend on integer coordinates and integer or Boolean samples | On both NumPy and Dask, 8,848 previously incorrect results were repaired. Every output was within eight binary64 epsilons times the sum of the absolute exact segment areas. Of these outputs, 13,978 per backend were correctly rounded. |

The checker compares the source wheel's original files with the authenticated checkout before mounting the patched files. The pilot cache retains the input hashes, Python programs, per-case values and separate baseline and patched logs in `python-targets/math-checks/`. To repeat an individual check there, run e.g. `python run.py xarray-003 trapezoids`. The other pairs are `dask-001 correlation`, `networkx-001 neighbor`, `xarray-001 weighted` and `xarray-002 covariance`. Release results for the canonical reproducers are in `python-targets/canonical-release.json`.
