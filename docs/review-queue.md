# Review of the 43 held submissions

December 17, 2026. Each link opens the claim and its evidence. This review gives a recommended disposition for each case. It leaves independent verdicts intact. A reproduced discrepancy alone cannot authorize an upstream report.

## Two prior reports concern different functions

Both candidates have older downstream reviews that went stale after a second search. Recheck prior work and refresh the dependent reviews before considering either for owner approval.

- [SV-0032](https://sievary.github.io/sievary/candidates/sv-0032/) · pandas weighted means. [Issue 3707](https://github.com/pandas-dev/pandas/issues/3707) concerns resampling and was closed in favor of [11199](https://github.com/pandas-dev/pandas/issues/11199), about integer means. Neither identifies a fix for the loss of a one-nanosecond interval in the exponentially weighted window. The expected mean after one half-life is 2/3.
- [SV-0040](https://sievary.github.io/sievary/candidates/sv-0040/) · SciPy logrank. [Issue 2390](https://github.com/scipy/scipy/issues/2390) and the [linked tests](https://github.com/scipy/scipy/pull/2772) cover Wilcoxon. The logrank example has a different variance calculation. With 80,000 tied events the standardized difference is 70 divided by the square root of (40,000 squared divided by 159,999), about 0.70.

## Five related reports mention the same API

Keep these on hold. Any further assessment needs to distinguish the specific case from the earlier discussion.

- [SV-0004](https://sievary.github.io/sievary/candidates/sv-0004/) · Compare zero frequencies at expectile endpoints with the [frequency-weight discussion](https://github.com/scipy/scipy/pull/23941#issuecomment-3503554361). The expanded sample has endpoints 2 and 5.
- [SV-0017](https://sievary.github.io/sievary/candidates/sv-0017/) · The [NumPy review](https://github.com/numpy/numpy/pull/24126#discussion_r1253732362) already identified the possibility of discarding a supplied mean during subclass dispatch.
- [SV-0036](https://sievary.github.io/sievary/candidates/sv-0036/) · The [dtype proposal](https://github.com/numpy/numpy/pull/14528) covers omitted dtypes. [Issue 8000](https://github.com/numpy/numpy/issues/8000) discusses the same intermediate buffer. Here the caller explicitly requested float64.
- [SV-0050](https://sievary.github.io/sievary/candidates/sv-0050/) · A [SciPy reviewer](https://github.com/scipy/scipy/pull/18029#issuecomment-1442536921) anticipated integer overflow. Symmetry fixes the expected mean at 5, so retain this as a concrete example for that discussion.
- [SV-0056](https://sievary.github.io/sievary/candidates/sv-0056/) · [Statsmodels 10371](https://github.com/statsmodels/statsmodels/pull/10371) covers zero weights. Establish whether the intended behavior for a mixture of positive and zero frequencies differs from the all-zero case.

## Two cases blocked outside contract review

- [SV-0060](https://sievary.github.io/sievary/candidates/sv-0060/) · The weighted-window test originally terminated its own runner. The [isolated regression test](https://github.com/sievary/sievary/blob/main/calibration/integration/empty_window.py) runs each aggregation in a child. Both var and std terminated with signal 8 on the pinned pandas build. Both returned the expected missing values after the SV-0052 patch. Review the two claims together to avoid proposing the guard twice. The original test result remains inconclusive.
- [SV-0065](https://sievary.github.io/sievary/candidates/sv-0065/) · For two observations and ddof 3, division by N minus ddof gives −0.5. The covariance documentation describes another normalization, while variance returns NaN. Treat this as a documentation question until the covariance API defines the valid ddof range and missing-value behavior. The blind references did not establish NaN.

## Four contract cases worth closer review

The differences are observable on ordinary inputs or concern an explicit constraint. A second contract review must still resolve the objections in each case.

- [SV-0029](https://sievary.github.io/sievary/candidates/sv-0029/) · Three negative paired differences become a positive t-statistic when unsigned subtraction wraps. Require a decision on subtraction before promotion. The signed control is approximately −3.464.
- [SV-0049](https://sievary.github.io/sievary/candidates/sv-0049/) · The exact binomial variance is 5p(1−p) for five trials. The zero result loses the entire variance, though the absolute error is below 10⁻¹⁵. Assess relative and absolute accuracy separately.
- [SV-0062](https://sievary.github.io/sievary/candidates/sv-0062/) · A one-unit rounding error outside the correlation interval matters if clipping is promised. Verify that the inherited clipping text describes the distributed implementation before treating this as a code defect.
- [SV-0066](https://sievary.github.io/sievary/candidates/sv-0066/) · A constant int16 signal over a unit interval must integrate to the constant in exact arithmetic. The adjacent sum wraps before scaling. Clarify promotion rules and compare the [related NumPy work](https://github.com/numpy/numpy/pull/33395).

## Clarify the input or the promised result

- [SV-0002](https://sievary.github.io/sievary/candidates/sv-0002/) · Resolve the accumulator dtype promised for the masked weight total separately from the returned mean.
- [SV-0020](https://sievary.github.io/sievary/candidates/sv-0020/) · Repeat the shared-weight test with integer frequency weights. The supplied floating-point frequencies do not establish behavior for documented integer inputs.
- [SV-0028](https://sievary.github.io/sievary/candidates/sv-0028/) · Specify whether a zero weight removes an endpoint p-value before evaluating its inverse normal transform.
- [SV-0037](https://sievary.github.io/sievary/candidates/sv-0037/) · The proposed periodic interpolation reference requires exact integer coordinates after conversion to double precision. No such guarantee was established.
- [SV-0038](https://sievary.github.io/sievary/candidates/sv-0038/) · Distinguish optimizing the Stone bin count on the data span from extending a chosen grid across the requested range. Prior work also remains unresolved.
- [SV-0039](https://sievary.github.io/sievary/candidates/sv-0039/) · Establish support for extended complex precision during inferred domain selection before requiring a finite result.
- [SV-0057](https://sievary.github.io/sievary/candidates/sv-0057/) · Define how missing p-values should be handled before interpreting a rejection flag. NaN lies outside the ordinary p-value domain.
- [SV-0063](https://sievary.github.io/sievary/candidates/sv-0063/) · Define whether parallel edges contribute multiplicity to the numerator, the denominator or both before selecting a multigraph reference.

## Keep as numerical limitations pending stronger evidence

No corresponding accuracy guarantee was established for these examples. The controls below separate a proposed numerical improvement from the question of contractual correctness.

- [SV-0005](https://sievary.github.io/sievary/candidates/sv-0005/) · Compare integer mismatch counts to the rounded complement in the Russell–Rao distance.
- [SV-0008](https://sievary.github.io/sievary/candidates/sv-0008/) · Rank the original integer observations before a floating-point cast creates ties in pandas.
- [SV-0018](https://sievary.github.io/sievary/candidates/sv-0018/) · Rescale analytical weights by their maximum before evaluating the covariance normalization.
- [SV-0019](https://sievary.github.io/sievary/candidates/sv-0019/) · Compare the affine map with a centered evaluation before concluding that polynomial evaluation lost the translation.
- [SV-0021](https://sievary.github.io/sievary/candidates/sv-0021/) · Change the order of volume factors to distinguish a finite density from overflow in an intermediate quotient.
- [SV-0023](https://sievary.github.io/sievary/candidates/sv-0023/) · Compare timestamp ranks computed before and after SciPy promotes mixed inputs.
- [SV-0024](https://sievary.github.io/sievary/candidates/sv-0024/) · Check whether the documented numerical conversion preserves the distinct ranks required for Chatterjee correlation.
- [SV-0025](https://sievary.github.io/sievary/candidates/sv-0025/) · Center the Lomb–Scargle signal before normalization. The prior-art search also remains inconclusive.
- [SV-0026](https://sievary.github.io/sievary/candidates/sv-0026/) · Normalize the Lomb–Scargle weights before summing them to separate range limits from relative weighting.
- [SV-0027](https://sievary.github.io/sievary/candidates/sv-0027/) · Use a half-angle reference for the tiny circular variance and specify an absolute tolerance.
- [SV-0030](https://sievary.github.io/sievary/candidates/sv-0030/) · Compare power divergence near zero exponent with the logarithmic limit. The exponent is smaller than binary64 spacing at one.
- [SV-0031](https://sievary.github.io/sievary/candidates/sv-0031/) · Compare the solver tolerance with the two-point expectile after rescaling both observations.
- [SV-0035](https://sievary.github.io/sievary/candidates/sv-0035/) · Scale both complex magnitudes before applying the closeness threshold. The direct floating-point comparison can compare two infinities.
- [SV-0042](https://sievary.github.io/sievary/candidates/sv-0042/) · Reduce the angles relative to one another before evaluating the circular variance at a very large offset.
- [SV-0045](https://sievary.github.io/sievary/candidates/sv-0045/) · Subtract a common integer epoch before converting the Wasserstein inputs to floating point.
- [SV-0046](https://sievary.github.io/sievary/candidates/sv-0046/) · Center the integer coordinates before computing Theil–Sen slopes. Distinct coordinates can merge on conversion.
- [SV-0047](https://sievary.github.io/sievary/candidates/sv-0047/) · Test the weighted log-sum after adding log weights to the exponents. The promise of improved stability does not quantify the supported weight range.
- [SV-0048](https://sievary.github.io/sievary/candidates/sv-0048/) · Standardize residuals before squaring them to avoid dividing by a tiny variance after overflow.
- [SV-0051](https://sievary.github.io/sievary/candidates/sv-0051/) · Widen the interpolation index before computing differences. Confirm both extrapolation support and intended dtype semantics.
- [SV-0053](https://sievary.github.io/sievary/candidates/sv-0053/) · Subtract the common int64 offset before computing pandas variance. A float64 accumulator can lose the variation first.
- [SV-0054](https://sievary.github.io/sievary/candidates/sv-0054/) · Separate a strict monotonicity requirement for survival probabilities from an absolute-error tolerance at zero.
- [SV-0059](https://sievary.github.io/sievary/candidates/sv-0059/) · Compare the discrete Laplace variance with a negative-exponential reference at large shape and an expm1 reference near zero. Keep this separate from the kurtosis fix.

## Patch checks on the recorded builds

The selected regression tests for SV-0029 and SV-0040 had five failures and two passes before both corrections. All seven passed afterward. SV-0032 went from one failure to one pass. SV-0066 went from fourteen failures and two passes to sixteen passes. These results support the proposed implementations. The contract and publication questions above remain open.

[Reproduction instructions and source-build checks](https://github.com/sievary/sievary/tree/main/calibration/integration)
