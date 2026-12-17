"""Checks for scientific output comparisons used by the blind reference lanes."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agents"))
from reference_values import compare_reference


class ReferenceValueTests(unittest.TestCase):
    def test_exact_preserves_large_integers_and_nested_shape(self):
        self.assertIs(compare_reference("9007199254740993", "9007199254740992", "exact"), False)
        self.assertIs(compare_reference("1.00000000000000001", "1.0", "exact"), False)
        self.assertIs(compare_reference("[1, [2, 3]]", "[[1, 2], 3]", "exact"), False)
        self.assertIs(compare_reference("[1., (NaN, -inf)]", "(1, [nan, -Infinity])", "exact"), True)

    def test_tiny_values_respect_the_declared_absolute_tolerance(self):
        tiny = "2.2250738585072014e-308"
        self.assertIs(compare_reference(tiny, "0", "rtol=1e-12, atol=0"), False)
        self.assertIs(compare_reference("0", "1e-14", "rtol=0, atol=1e-14"), True)
        self.assertIs(compare_reference("0", "1.000000000001e-14", "atol=1e-14"), False)
        self.assertIs(compare_reference("100", "101", "rtol=0.01"), True)

    def test_mathematical_reference_can_be_correctly_rounded_by_the_library(self):
        exact, rounded = "1537228672809129301.25", "1.5372286728091292e+18"
        self.assertIs(compare_reference(exact, rounded, "correctly rounded binary64"), True)
        self.assertIs(compare_reference(exact, rounded, "exact"), False)

    def test_missing_and_nonfinite_outputs(self):
        self.assertIs(compare_reference("65536", "inf", "exact"), False)
        self.assertIs(compare_reference("inf", "-inf", "rtol=0.1"), False)
        self.assertIs(compare_reference("float('-Inf')", "-Infinity", "exact"), True)
        self.assertIs(compare_reference("float('nan')", "nan", "missing versus finite"), True)
        self.assertIs(compare_reference("nan", "1", "missing versus finite"), False)
        self.assertIs(compare_reference("2", "1", "missing versus finite"), True)

    def test_unknown_formats_abstain(self):
        for value in ("4 bins", "array([1])", "2+3", "sin(1j)", "1e1000000000", None):
            with self.subTest(value=value):
                self.assertIsNone(compare_reference(value, "4", "exact"))
        for tolerance in ("project default", "rtol=-1", "rtol=0, rtol=1"):
            with self.subTest(tolerance=tolerance):
                self.assertIsNone(compare_reference("1", "2", tolerance))

    def test_complex_components_and_real_scalars(self):
        self.assertIs(compare_reference("(1+0j)", "1.0", "exact"), True)
        self.assertIs(compare_reference("(1+0j)", "0.0", "exact"), False)
        self.assertIs(compare_reference("9007199254740993j", "9007199254740992j", "exact"), False)
        self.assertIs(compare_reference("(-4+0j)", "(nan+nanj)", "missing versus finite"), False)
        self.assertIs(compare_reference("(nan+1j)", "(nan+nanj)", "missing versus finite"), False)
        self.assertIs(compare_reference("(inf-infj)", "(inf+infj)", "exact"), False)
        self.assertIs(compare_reference("[1-2j]", "[1.01-2.02j]", "rtol=0.01"), True)
        self.assertIs(compare_reference("1-2j", "1.01-2.03j", "rtol=0.01"), False)

    def test_boolean_types_and_ambiguous_singleton(self):
        self.assertIs(compare_reference("False", "numpy.False_", "exact"), True)
        self.assertIs(compare_reference("np.True_", "False", "exact"), False)
        self.assertIs(compare_reference("True", "1", "exact"), False)
        self.assertIs(compare_reference("[False]", "[np.False_]", "exact"), True)
        self.assertIsNone(compare_reference("[False]", "False", "exact"))
        self.assertIsNone(compare_reference("False", "(True,)", "exact"))

    def test_exact_exception_class_and_numeric_observation(self):
        expected = "ValueError('start and end are not on a unit n-sphere')"
        for derived in ("ValueError", "'ValueError'", "ValueError('different wording')",
                        "('ValueError',)", "[ValueError]", "[ValueError('different wording')]"):
            self.assertIs(compare_reference(derived, expected, "exact"), True)
            self.assertIs(compare_reference(derived, "[[2.0, 0.0], [2.0, 0.0]]", "exact"), False)
        self.assertIs(compare_reference("TypeError", expected, "exact"), False)
        for unsupported in ("ValueError(f())", "UserDefinedError('x')", "'an exception'",
                            "['ValueError', 'TypeError']", "[['ValueError']]", "[ValueError, 0]"):
            self.assertIsNone(compare_reference(unsupported, expected, "exact"))


if __name__ == "__main__":
    unittest.main()
