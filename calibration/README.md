# Calibration

The pilot contains 49 registry submissions (SV-0001–0008 and SV-0017–0057) and eight controls with a published resolution (SV-0009–0016). In a fresh 57-case replay, all passed intake. All 49 registry submissions and four refuted controls reproduced the submitter's discrepancy on both the pinned and checked main revisions. The four historical bugs reproduced only at their original revisions. The registry cases were selected from previously investigated numerical discrepancies and the controls deliberately balance accepted and refuted reports. Estimating how often a new submission is correct requires a prospective sample.

Four separate contributor exercises fixed their input grids before their first run. On each of three builds, the NumPy histogram check made 414 calls, the SciPy sparse-sum check made 780, the pandas frequency check made 5,736, and the statsmodels table check evaluated 9,216 ratio properties. All matched independent references. These exercises produced zero candidates, so they supply no denominator for candidate precision. [NumPy and pandas counts](../targets/counts-exercises.md) · [SciPy sparse sums](../targets/sparse-sum-exercise.md) · [statsmodels ratios](../targets/README.md#check-a-table-by-hand)

## Which reviewers see the answer?

The eight control manifests contain their historical labels and source links. On the first attempt, G2 gets the bare API call and its documentation. G3 gets the submitted claim, reproducer and contract. G4 searches for prior work. We inspected all 24 packet directories for these controls. Neither the outcome labels nor their source URLs appeared in G2 or G3. G4 retries reuse links found by earlier G4 searches. Four of the eight live retry packets contained the original issue or resolution link through that list. Only first attempts measure independent discovery.

The pilot numbers historical controls in alternating order. The packets still identify the candidate. These eight cases can catch workflow regressions. A blinded accuracy study needs separate, randomized identifiers and held-out cases. Run the first-attempt packet regression locally with `.venv/bin/python -m unittest discover -s calibration`.

## Read the results

From the checkout, run the command below after installing the [pipeline](../pipeline/README.md). It prints a table with a source link for each historical label, the verified pinned and main replay observations, the blind-reference and contract decisions, and the current pipeline status. It reads existing receipts and leaves the candidate files untouched.

```sh
.venv/bin/python calibration/score.py
```

The site reads the same results with `calibration/score.py --json`. Each case is keyed by its ID. A discrepancy value of `null` means that the ledger has no decisive verified observation for that revision.

A G2 or G3 decision counts only when each deciding reviewer records the interpreter from G1's pinned review environment. The JSON field `qualifications` explains a decision withheld for this reason. The table shows the first unpassed gate in normal execution order. Some later gates have separate diagnostic reviews of a historical pin after its main-branch fix stopped G1. The pipeline status comes from the ledger.

“Differs” means that the library result differs from the **submitter's** reference. For example, the four-bin histogram claim reproduces a numeric difference even though the reporter interpreted bin edges as category labels. G2 and G3 test that interpretation. A bug present on its historical pin can correctly stop at G1 once it is fixed on main. The totals use decisive gate results and state how many controls lack one. The fixed cases test the stale-report filter. They stop before later gates and cannot measure how many live bugs would survive the full pipeline. [Histogram refutation](https://github.com/numpy/numpy/issues/16698#issuecomment-650621611) · [Historical fix](https://github.com/numpy/numpy/pull/27148)

| Historical controls | Source of the decision |
| --- | --- |
| SV-0009, histogram bin count | A NumPy contributor traced the result to the documented final bin and its two endpoints. [Adjudication](https://github.com/numpy/numpy/issues/16698#issuecomment-650621611) |
| SV-0010, indistinguishable bin edges | A merged patch rejects requested equal-width bins when the computed edges coincide. [Merged fix](https://github.com/numpy/numpy/pull/27148) |
| SV-0011, rounding 4.5 | A NumPy maintainer cited the tie-to-even rule. [Adjudication](https://github.com/numpy/numpy/issues/3382#issuecomment-18692720) |
| SV-0012, negative Wald samples | NumPy merged a correction and a seeded support check. The fixture uses the seed and parameters from the merged regression. [Merged fix](https://github.com/numpy/numpy/pull/29609) |
| SV-0013, standard-deviation divisor | The reporter confirmed they called a pandas Series method while reading the NumPy docs. The fixture uses a two-point Series because the report supplied no data. [Author confirmation](https://github.com/numpy/numpy/issues/22426#issuecomment-1275453583) |
| SV-0014, zero counts in the G-test | A statsmodels fix handles the zero-count limit in the log-likelihood statistic. [Merged fix](https://github.com/statsmodels/statsmodels/pull/10704) |
| SV-0015, Sobol projection | The discussion distinguishes the guarantees of different coordinate projections. A SciPy maintainer closed the report and the author accepted the explanation. The fixture counts occupied boxes in the original example. [Discussion](https://github.com/scipy/scipy/issues/24955#issuecomment-4183120426) |
| SV-0016, Wilcoxon exact tail | SciPy corrected which probability tail it sums. The fixture reorders the original signed differences by absolute rank and computes the reference with integer subset counts. [Merged fix](https://github.com/scipy/scipy/pull/26027) |

Public fixes can already be familiar to reviewers. OpenAI's follow-up on SWE-bench Verified found evidence that each tested model had seen some public problems or solutions. In its deliberately selected group of 138 difficult tasks, 59.4% also had a material test or specification problem. For this pilot, check what the regression actually asserts and use a future, previously unseen cohort to measure screening performance. [Original screening method](https://openai.com/index/introducing-swe-bench-verified/) · [Follow-up audit](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)

For the open registry cases, the [patch checks and duplicate comparisons](patch-checks.md) give the fixture author's measured current-main results.

## Measuring future submissions

For a prospective study, announce the eligible projects, collection period and unit of counting before reviewing the first submission. Enroll consecutive eligible private claims, including those screening rejects. Record their original inputs and versions. Count repeat submissions separately, then count distinct mechanisms after an independent duplicate review. Keep searches with no submitted claim in the activity totals.

Give reviewers randomly assigned case identifiers. Keep the mapping, submitter expectations and eventual outcome labels outside blind-reference packets and their working paths. A separate reviewer can adjudicate both passed and rejected cases against the public contract at the pinned revision. Record current-main status, prior upstream knowledge and whether a report would be worth sending as separate decisions. If only a sample receives adjudication, record how it was selected.

Report the total, confirmed, refuted and unresolved claims at a stated cutoff. For an entirely enrolled cohort of `N` eligible claims, with `T` confirmed and `U` unresolved, its possible true fraction runs from `T/N` to `(T+U)/N`. Give the fraction among decided claims with its own denominator. Use the same accounting for the subset that reached the owner and the share of verified bugs that screening stopped. A downstream maintainer response is optional evidence.

Anthropic's property-testing study drew its 50-report human-review sample from the top 80% by model score. OpenAI's follow-up audit selected 138 tasks that o3 had difficulty solving. Both are examples of why the selection should travel with any reported fraction. [Anthropic study](https://arxiv.org/html/2510.09907v1) · [OpenAI audit](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)

## Check for shared work

Run `.venv/bin/python calibration/compare_submissions.py` to compare the non-calibration submissions in this checkout. Add case numbers to compare a subset. The output lists repeated source links, matching stable Git patch IDs, and identical edits in the same upstream file and hunk context. A match can identify a shared prerequisite across distinct bugs. A missing match leaves semantic duplicates possible. The tool reads the local files and leaves gate decisions to their reviewers.

The SV-0023 Spearman and SV-0024 Chatterjee proposals share 11 hunks, or 170 changed lines, out of 186 and 193 respectively. On checked SciPy main, the Spearman patch corrected the submitted Spearman result from 0.7745966692 to 1 and left Chatterjee at 0. The Chatterjee patch corrected its own result from 0 to 0.4 and left Spearman at 0.7745966692. The two observations have distinct API-specific fixes and share extensive changes to sample handling.

Among all 49 registry submissions, no two shared a source URL or complete stable patch ID. The only other identical hunk was a two-line import edit shared by SV-0024 and SV-0046.

## Replay the pilot locally

With the [prepared environments](builds.md), rerun intake and both reproduction lanes in a new directory. The command copies only the manifest, reproducer and submitted patches, then calls the installed pipeline CLI. Current main is resolved again for each comparison. The shared evidence stays intact. To run only selected cases, append their numbers to the replay command, for example `10 14`.

```sh
pilot=$(mktemp -d)
.venv/bin/python calibration/replay_pilot.py "$pilot/candidates"
.venv/bin/python calibration/score.py --candidates "$pilot/candidates"
```

The command defaults to cases 1–16. Append case numbers to select later imports, for example `23 24 25`. In Bash, append `{1..57}` to replay the entire overnight collection. A decisive G1 rejection is a completed replay. Unavailable environments and other inconclusive comparisons produce a nonzero exit. This fresh collection contains G0/G1 only. G2 and later receipts remain with the independently reviewed candidates in the shared checkout.

## Reproduce a historical comparison

Install the baseline and main builds into separate local roots, each containing its own `sp` environment. The runtime revision must match the candidate manifest or the current upstream head. `sievary reproduce` appends the comparison and records both SHAs. A missing or unverifiable runtime keeps the result inconclusive. [Builds and replay roots for all 57 cases](builds.md) · [Runtime and provenance options](../pipeline/README.md)

For example, the histogram-width comparison uses the NumPy 1.26.4 runtime and the locally built main wheel. In this pilot those installations live at the paths below. Run from a disposable checkout to keep an exploratory replay out of the shared ledger.

```sh
builds="$HOME/.cache/sievary-w5-20261205"
.venv/bin/sievary reproduce candidates/SV-0010-histogram-edge-precision \
  --review-root "$builds/historical/numpy-1.26.4" \
  --main-review-root "$builds/envs/numpy"
```

Look at the GitHub discussion before assigning a historical label. Two proposed SciPy controls were closed after reviewers acknowledged a numerical difference and questioned its practical cost. They are evidence for the worth-reporting gate and are excluded from the false-bug denominator. [Mann–Whitney U discussion](https://github.com/scipy/scipy/issues/26658#issuecomment-6927907824) · [Subnormal tail discussion](https://github.com/scipy/scipy/issues/26290#issuecomment-5858319705)
