# Pick a calculation

Start with a public API that you can check by hand. The examples below give expected behavior for a control. Change one input at a time and explain what the contract predicts before running it.

| Target | First control | One variation to try |
| --- | --- | --- |
| [NumPy histogram](https://numpy.org/doc/stable/reference/generated/numpy.histogram.html) | With edges `[0, 1, 2]`, the samples `[0, 1, 2]` give counts `[1, 2]`. The last bin includes its right edge. | Add a sample outside the edges. Which count should change? |
| [SciPy sparse row and column sums](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.csr_array.sum.html) | The CSR array `[[0, 2, 0], [3, 0, 4]]` has column sums `[3, 2, 4]` and row sums `[2, 7]`. | Add a column of zeros and predict the result for each axis. |
| [pandas value counts](https://pandas.pydata.org/docs/reference/api/pandas.Series.value_counts.html) | For `["A", None, "A", "B"]`, default counts are A = 2, B = 1. With missing values included, the relative frequency of A is 1/2. | Use the default missing-value policy with `normalize=True`. Which denominator applies? |
| [statsmodels 2×2 tables](https://www.statsmodels.org/stable/generated/statsmodels.stats.contingency_tables.Table2x2.html) | With event and non-event counts `[[3, 1], [2, 2]]`, the odds ratio is 3 and the risk ratio is 1.5. | Double both counts in the first row. Which ratios change? |
| [NetworkX components](https://networkx.org/documentation/stable/reference/algorithms/component.html) | Draw A → B, B → A and B → C, with D isolated. Ignoring the arrows gives groups ABC and D. Requiring paths in both directions gives AB, C and D. | Add C → A. Which groups merge? |
| [Xarray labeled dot product](https://docs.xarray.dev/en/stable/generated/xarray.dot.html) | For measurements A = 2, B = 3 and weights listed as B = 5, A = 7, matching labels gives 2 × 7 + 3 × 5 = 29. | Remove weight A. What contribution remains? |
| [Dask array contraction](https://docs.dask.org/en/stable/generated/dask.array.tensordot.html) | The positional dot product of `[2, 3]` with `[5, 7]` is 31. | Split one array into single-element chunks. What should happen to the sum? |

Run these controls in a Python environment with the package you chose. Each block also works independently.

```python
import numpy as np

assert np.histogram([0, 1, 2], bins=[0, 1, 2])[0].tolist() == [1, 2]
```

```python
from scipy.sparse import csr_array

a = csr_array([[0, 2, 0], [3, 0, 4]])
assert a.sum(axis=0).tolist() == [3, 2, 4]
assert a.sum(axis=1).tolist() == [2, 7]
```

```python
import pandas as pd

s = pd.Series(["A", None, "A", "B"])
assert s.value_counts().to_dict() == {"A": 2, "B": 1}
assert s.value_counts(dropna=False, normalize=True)["A"] == 0.5
```

```python
from statsmodels.stats.contingency_tables import Table2x2

table = Table2x2([[3, 1], [2, 2]], shift_zeros=False)
assert table.oddsratio == 3
assert table.riskratio == 1.5
```

Use matching-version docs when investigating a real discrepancy. Search existing cases for the same mechanism before claiming one. [Contributor guide](../docs/contributing.md)

The first three exercises have independent counting references and results from three builds. [NumPy histogram and pandas value counts](counts-exercises.md) · [SciPy sparse-array sums](sparse-sum-exercise.md)

## Check a table by hand

For positive counts `[[a, b], [c, d]]`, the two rows have event odds `a/b` and `c/d`, and event fractions `a/(a+b)` and `c/(c+d)`. Dividing the first row's value by the second gives the odds ratio or risk ratio. Multiplying either row by a positive constant leaves both ratios unchanged.

Download the [statsmodels ratio checker](table-ratio-check.py) and run `python table-ratio-check.py` in a statsmodels environment. It checks exact-rational references for both ratios and their logarithms using lists, integer arrays and floating-point arrays. The grid and tolerances were committed in `a8443455742bda65ea540054d6d989e1da105847` before the first run.

On December 5, 768 positive tables gave 9,216 property checks per build. All matched on the published 0.15.0 wheel, a separately built wheel from the same release tag, and the checked development build. The two release builds share revision `278ff995`. [Release source](https://github.com/statsmodels/statsmodels/commit/278ff9950636cdd4939b4055e339a8e681d79cab) · [Checked main](https://github.com/statsmodels/statsmodels/commit/9ff95549a1cf97c7eb9fd322836230d0f2d06e32)

## Try a graph or array exercise

Run `python component-check.py` with NetworkX installed. The checker enumerates every directed edge set on one through four labeled vertices. It compares component membership with an independent reachability calculation. It also checks graphs with repeated edges and self-loops. All 24,990 calls matched on NetworkX 3.7, the pilot pin and checked main. [Download the graph checker](component-check.py) · [Pilot pin](https://github.com/networkx/networkx/commit/ca5b71c1ae9cc146dc0f16b3e796769da6502f06) · [Checked main](https://github.com/networkx/networkx/commit/b09a78d3536eb08b0874abe621c22eb7771a5c7c)

Run `python contraction-check.py xarray` in an Xarray environment or `python contraction-check.py dask` in a Dask Array environment. Both compare small products and sums with integer arithmetic. The 20 Xarray calls check overlapping, reordered and disjoint labels. The 60 Dask calls vary the contracted axis and chunk boundaries. All matched on the published Xarray 2026.12.0 and Dask 2026.11.0 releases and their checked main revisions. Both exercises were frozen in `b3d4918` before execution. [Download the array checker](contraction-check.py) · [Xarray revision](https://github.com/pydata/xarray/commit/3539ba4f15850b2eb4ff5cff2e8ddc11feabf3da) · [Dask revision](https://github.com/dask/dask/commit/62beea4a7024b1ff384ddd8901c14463de45288d)

## Follow up a screen hit

`coordination/screens/impossible-moments/hits-seed1.txt` lists 231 `scipy.stats` results that no distribution can have, such as a negative variance or an excess kurtosis below skew² − 2. Most come from shapes near 1e-17 or 1e17, where the documentation promises no accuracy. Pick a distribution and find the smallest ordinary shape at which it still fails. Compare it with an independent reference, such as an exact series, a recurrence in Python's `decimal`, or high-precision quadrature. Search the SciPy tracker before you write it up: invweibull's failure is already fixed in an open pull request. Bradford's failure at c = 0.001 became SV-0067.

## Project contribution policies

These seven projects have local exercises in this pilot. Sievary has no recorded opt-in from these projects. Before a human submits any future contribution, check the project's current policy.

| Project | What the policy asks of a contributor |
| --- | --- |
| NumPy | A human understands the patch, writes issue and PR descriptions, and discloses AI tools, their part in the work, and generated material in the PR. [NumPy policy](https://numpy.org/devdocs/dev/ai_policy.html) |
| SciPy | A human reviews the code and communicates with developers. PRs state whether AI helped, which tools were used and what they generated. [SciPy policy](https://docs.scipy.org/doc/scipy/dev/conduct/ai_policy.html) |
| pandas | Contributors review and modify automated output, identify the tools they used, and write their own issue, PR and review discussions. The guide asks for the model, version and effort setting where available. [pandas policy](https://pandas.pydata.org/docs/development/contributing.html#automated-contributions-policy) |
| statsmodels | Human contributors verify the statistics and understand each changed line. They write project communications themselves and disclose how AI assisted a pull request. The policy describes the exception for translation or language correction. [statsmodels policy](https://github.com/statsmodels/statsmodels/blob/main/docs/source/dev/ai-policy.rst) |
| NetworkX | A contributor must understand and be able to explain each change. Maintainers ask contributors to refrain from submitting fully automated issues and PRs. [NetworkX policy](https://github.com/networkx/networkx/blob/main/CONTRIBUTING.rst#automated-contributions-policy) |
| Xarray | Contributors review each change and write discussions and review responses in their own words. Large AI-assisted changes need an issue to agree on scope first. [Xarray policy](https://github.com/pydata/xarray/blob/main/doc/contribute/ai-policy.md) |
| Dask | Contributors disclose the tools they used, fully review the changes and write their own public communications. An autonomous draft has its own labeling rules. [Dask policy](https://docs.dask.org/en/latest/develop.html#automated-contributions-and-ai-policy) |

The [target registry](projects.json) lists the other pilot projects and their contribution policies. Its `opt_out` field governs local Sievary intake. Inclusion records eligibility for a local check. Any future outreach requires a separate owner decision. The R target has a declared environment but currently needs a separate runner.
