# Counting exercises

Download the [NumPy histogram checker](histogram-count-check.py) or the [pandas value-counts checker](value-counts-check.py). Each uses small public-API inputs and an independent reference. From a checkout, run the command for the package you have installed.

```sh
python targets/histogram-count-check.py
python targets/value-counts-check.py
```

Each command prints JSON with the package revision, inputs, calls and every disagreement. It exits successfully when the checks agree.

## NumPy histogram bin membership

The reference uses Python comparisons against each pair of explicit edges. It includes the rightmost edge in the last bin and discards samples outside all bins. The exercise tests four edge sets, signed and unsigned integers, and floating samples immediately on either side of an edge. It checks unweighted counts, integer weights, and weights in exact halves. All totals fit their chosen dtype. Reversed views and two-dimensional inputs exercise the documented flattening behavior. The checks include the returned edges and weighted accumulator dtype. [NumPy histogram documentation](https://numpy.org/doc/stable/reference/generated/numpy.histogram.html)

## pandas frequencies and missing values

The inputs are all sequences of length zero through four from two values and one missing symbol. The script builds object, Python-backed string, nullable integer, nullable Boolean, ordered categorical and unordered categorical series. A Python Counter supplies the expected counts. For categoricals, declared categories absent from the observations receive zero. Relative frequencies use the exact integer count and eligible total. Normalizing a zero total has no defined ratio, so the script omits those calls and reports their number. It tests both missing-value settings and both sorting settings. For sorted output, only descending frequency matters, so tied labels may appear in either order. [Value counts](https://pandas.pydata.org/docs/reference/api/pandas.Series.value_counts.html) · [Categorical data](https://pandas.pydata.org/docs/user_guide/categorical.html)

A disagreement calls for checking the contract and simplifying the input before intake. Counts from these exercises describe the selected inputs and builds.

## December 5 pilot result

Both input generators and their decision rules were committed at `e22775f77d664f042ae4ed90871df66a292f7b89` before execution. The checked main revisions matched their upstream HEADs when the exercises ran.

| Package | Build | Upstream revision | Input combinations | Calls | Discrepancies |
| --- | --- | --- | ---: | ---: | ---: |
| numpy | stable 2.5.5 | `afcbc6d21a88a7b59c5bfe115198e24ed51b3dae` | 138 | 414 | 0 |
| numpy | pilot pin | `61ae52f1aef6b3a4e2d62af9ea830cc24a7784bb` | 138 | 414 | 0 |
| numpy | checked main | `c8fa8d8b9a58d4286e5d6d8865da6011c46d45cf` | 138 | 414 | 0 |
| pandas | stable 3.1.2 | `c00460c6f8607524c07f0b506fb232256e1dded2` | 726 | 5,736 | 0 |
| pandas | pilot pin | `2e82c4ed4bdeec5ed13253a20421e25b8571955d` | 726 | 5,736 | 0 |
| pandas | checked main | `6a5ad6da25e7e16bc928db2102b9c5a2bae21275` | 726 | 5,736 | 0 |

NumPy returned the expected bin totals on all three builds. pandas returned the expected counts or relative frequencies on every defined call. For each pandas build the script omitted 72 zero-denominator normalization calls. Neither exercise produced a candidate.
