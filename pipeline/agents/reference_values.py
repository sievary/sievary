"""Compare literal scientific outputs under the candidate's declared policy.

`exact` compares numerical literals without rounding. `correctly rounded binary64`
rounds finite values to binary64 first. `missing versus finite` compares missing
and finite status. The fourth form accepts `rtol=R`, `atol=A`, or both separated
by a comma, with nonnegative decimal tolerances. Relative error scales with the
independently derived value. Complex values are compared component by component.
Exact comparisons also support booleans and built-in exception classes. Exception
messages are diagnostic text. Unsupported inputs or policies return None.
"""

import ast
import builtins
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import math
import re


@dataclass(frozen=True)
class _Complex:
    real: Decimal
    imag: Decimal


def _exception_class(name):
    value = getattr(builtins, name, None)
    return value if isinstance(value, type) and issubclass(value, Exception) else None


def _value(text):
    def visit(node, *, top=False):
        if isinstance(node, (ast.List, ast.Tuple)):
            items = tuple(visit(item) for item in node.elts)
            if any(isinstance(item, type) for item in items):
                if top and len(items) == 1:
                    return items[0]
                raise ValueError("An exception outcome must identify a single class")
            return items
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            scalar = visit(node.operand)
            if isinstance(scalar, _Complex):
                if isinstance(node.op, ast.USub):
                    return _Complex(scalar.real.copy_negate(), scalar.imag.copy_negate())
                return scalar
            if not isinstance(scalar, Decimal):
                raise ValueError("A sign requires a scalar")
            return scalar.copy_negate() if isinstance(node.op, ast.USub) else scalar
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub)):
            real, imag = visit(node.left), visit(node.right)
            if isinstance(real, Decimal) and isinstance(imag, _Complex) and imag.real.is_zero():
                return _Complex(real, imag.imag.copy_negate() if isinstance(node.op, ast.Sub) else imag.imag)
            raise ValueError("Only a real part followed by an imaginary literal is supported")
        if isinstance(node, ast.Name):
            if exc := _exception_class(node.id):
                return exc
            if node.id.lower() in {"nanj", "infj", "infinityj"}:
                return _Complex(Decimal(0), Decimal(node.id[:-1]))
        if isinstance(node, ast.Constant):
            if type(node.value) is bool:
                return node.value
            if isinstance(node.value, str) and (exc := _exception_class(node.value)):
                return exc
        if (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)
                and node.value.id in {"np", "numpy"} and node.attr in {"True_", "False_"}):
            return node.attr == "True_"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            exc = _exception_class(node.func.id)
            if exc and all(isinstance(arg, ast.Constant) for arg in node.args):
                return exc
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "float" and not node.keywords and len(node.args) == 1):
            arg = node.args[0]
            if (isinstance(arg, ast.Constant) and isinstance(arg.value, str)
                    and re.fullmatch(r"[+-]?(?:nan|inf(?:inity)?)", arg.value, re.I)):
                return Decimal(arg.value)
        if isinstance(node, ast.Name) and node.id.lower() in {"nan", "inf", "infinity"}:
            return Decimal(node.id)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float, complex):
            if type(node.value) is int:
                number = Decimal(node.value)
            else:
                # AST columns are UTF-8 byte offsets. Preserve the submitted
                # decimal spelling before Python rounds the float literal.
                token = lines[node.lineno - 1][node.col_offset:node.end_col_offset]
                spelling = token.decode("ascii").replace("_", "")
                number = Decimal(spelling.rstrip("jJ"))
            if abs(number.adjusted()) > 10000:
                raise ValueError("Reference exponent exceeds comparison range")
            return _Complex(Decimal(0), number) if type(node.value) is complex else number
        raise ValueError("Unsupported reference literal")

    text = text.strip()
    lines = text.encode("utf-8").splitlines()
    return visit(ast.parse(text, mode="eval").body, top=True)


_DEFAULT = "rtol=1e-7"


def _policy(text):
    text = text.strip().lower()
    if text in ("exact", "correctly rounded binary64", "missing versus finite"):
        return text, 0, 0
    tolerances = {}
    for part in text.split(","):
        match = re.fullmatch(r"\s*(atol|rtol)\s*=\s*([+]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?)\s*", part)
        if not match or match[1] in tolerances:
            raise ValueError("Unsupported or repeated tolerance")
        number = Decimal(match[2])
        if abs(number.adjusted()) > 10000:
            raise ValueError("Tolerance exponent exceeds comparison range")
        tolerances[match[1]] = Fraction(number)
    return "tolerance", tolerances.get("rtol", 0), tolerances.get("atol", 0)


def compare_reference(derived, submitted, tolerance=_DEFAULT):
    """Return True/False for a measured comparison, or None if it needs review."""
    if not all(isinstance(value, str) for value in (derived, submitted, tolerance)):
        return None
    try:
        policy, rtol, atol = _policy(tolerance)
        reference, reported = _value(derived), _value(submitted)

        def equal(a, b):
            if isinstance(a, type) or isinstance(b, type):
                if policy != "exact":
                    raise ValueError("Exception classes require an exact policy")
                return a is b
            if isinstance(a, tuple) or isinstance(b, tuple):
                if not (isinstance(a, tuple) and isinstance(b, tuple)):
                    sequence = a if isinstance(a, tuple) else b
                    if len(sequence) == 1:
                        raise ValueError("A singleton sequence does not establish a scalar value")
                    return False
                return len(a) == len(b) and all(equal(x, y) for x, y in zip(a, b))
            if type(a) is bool or type(b) is bool:
                if policy != "exact":
                    raise ValueError("Booleans require an exact policy")
                return a is b
            if isinstance(a, _Complex) or isinstance(b, _Complex):
                left = a if isinstance(a, _Complex) else _Complex(a, Decimal(0))
                right = b if isinstance(b, _Complex) else _Complex(b, Decimal(0))
                return equal(left.real, right.real) and equal(left.imag, right.imag)
            if a.is_nan() or b.is_nan():
                return a.is_nan() and b.is_nan()
            if not a.is_finite() or not b.is_finite():
                return a == b
            if policy == "missing versus finite":
                return True
            if policy == "exact":
                return a == b
            if policy == "correctly rounded binary64":
                left, right = float(a), float(b)
                if not math.isfinite(left) or not math.isfinite(right):
                    raise ValueError("Finite input outside the binary64 range")
                return left == right
            reference = Fraction(a)
            return abs(Fraction(b) - reference) <= atol + rtol * abs(reference)

        return equal(reference, reported)
    except (SyntaxError, ValueError, InvalidOperation, RecursionError, OverflowError):
        return None
