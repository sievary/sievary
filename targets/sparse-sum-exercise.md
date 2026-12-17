# A prospective check of sparse sums

The contributor starter asks how row and column sums change when a sparse array gains a zero column. This exercise extends that question to small, valid compressed sparse row (CSR) arrays. The input generator and decision rule were fixed before the first run. Its scientific question is whether storage order, explicit zeros or duplicate coordinates change the exact sum or the documented accumulator dtype. [SciPy CSR format](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.csr_array.html) · [Sum contract](https://docs.scipy.org/doc/scipy/reference/generated/scipy.sparse.csr_array.sum.html)

The shapes are 0×0, 0×3, 3×0, 1×4, 4×1, 2×3 and 3×2. The three stored dtypes are int8, uint8 and int16. One pattern contains positive values slightly above half the dtype maximum. A second includes zeros and, for signed arrays, negative values. Each *individual cell* is representable in its stored dtype. Each mathematical sum fits a 64-bit integer.

The same cells are encoded in increasing column order, reverse column order with explicit zeros, and reverse order with two entries per coordinate. Identical storage within a shape and dtype is counted once. Each call receives fresh arrays. A Python list supplies the independent row, column and grand totals. The checks cover the default axis, both positive and both negative axis numbers, and default and explicit int64 accumulation. A mismatch in values, result shape or dtype, or an exception on a valid input, is a discrepancy requiring human interpretation.

Download the [SciPy sum checker](sparse-sum-check.py) and run it in a SciPy environment. From a checkout, use the following command.

```sh
python targets/sparse-sum-check.py
```

The JSON records the package versions, upstream revision, number of distinct inputs, number of calls and every discrepancy. The command exits zero when they all match. A numerically correct grid is worth recording. A discrepancy proceeds to intake only after the input and contract have been checked. This is a check of one bounded numerical operation; its counts cannot measure how often bugs occur across a project.

## December 5 pilot result

The exercise was committed at `94655c107bff0e5b2e10b4e7bc6172c0fc558bfe` before its first run. It generated 78 distinct CSR inputs and made ten calls per input on each build.

| SciPy build | Upstream revision | Calls | Discrepancies |
| --- | --- | ---: | ---: |
| Stable 1.18.1 | `e4e854eaa8f18d807cd3496028e257e36caa93cc` | 780 | 0 |
| Pilot pin | `9542bb9269102777b3498661380d3b7dc3ab591c` | 780 | 0 |
| Checked main | `8eb5fdd42669e363b8c66ca89ef75a8235c13fe5` | 780 | 0 |

All three builds matched the Python-integer values, shapes and accumulator dtypes. This exercise produced no candidate for review.
