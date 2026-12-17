"""Test SV-0060 in a child so an unpatched kernel cannot end the test runner."""

import subprocess
import sys

import pytest


@pytest.mark.parametrize("method", ["var", "std"])
def test_weighted_window_zero_no_crash(method):
    code = """
import sys

import pandas as pd

values = pd.Series([1.0, 2.0, 3.0])
result = getattr(values.rolling(0, win_type="boxcar"), sys.argv[1])()
pd.testing.assert_series_equal(result, pd.Series([float('nan')] * 3))
"""
    child = subprocess.run([sys.executable, "-c", code, method], capture_output=True,
                           text=True, timeout=60)
    assert child.returncode == 0, f"{method} exited with {child.returncode}: {child.stderr}"
