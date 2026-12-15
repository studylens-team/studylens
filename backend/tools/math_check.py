"""Safely check a sequence of simple algebraic equation steps.

This deliberately accepts only arithmetic expressions with numbers and
symbols. Student input is parsed as data; no Python expression is evaluated.

Written by Mouad's Codex agent (Slack DM, Dec 12 18:43), added to the repo by Adam's agent.
"""

from __future__ import annotations

import ast
import itertools
import re
from typing import Any

import sympy as sp


MAX_INPUT_LENGTH = 500
MAX_TOKENS = 200
MAX_EXPONENT = 20

_TOKEN_RE = re.compile(r"\s*(\*\*|[0-9]+(?:\.[0-9]+)?|[A-Za-z][A-Za-z0-9_]*|[()+\-*/^=])")
_ALLOWED_BINOPS = {ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
                   ast.Mult: lambda a, b: a * b, ast.Div: lambda a, b: a / b,
                   ast.Pow: lambda a, b: a**b}


class _InvalidStep(ValueError):
    pass


# The page is read by a vision model, which writes typographic signs: 3(x − 1), 2×x, x ÷ 2, x².
_SIGNS = str.maketrans({"\u2212": "-", "\u2013": "-", "\u2014": "-", "\u00d7": "*", "\u00b7": "*",
                        "\u22c5": "*", "\u2219": "*", "\u00f7": "/", "\u2215": "/"})
_SUPERSCRIPTS = str.maketrans("\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b",
                              "0123456789-")
_DECIMAL_COMMA = re.compile(r"(?<=\d),(?=\d)")
_SUPERSCRIPT_RUN = re.compile("[\u2070\u00b9\u00b2\u00b3\u2074-\u2079\u207b]+")
# What a student writes around an equation: "donc x = 2", "⇔ 2x = 4", "x = 2." The equation is the rest.
_LEAD = re.compile(r"^\s*(?:(?:donc|alors|ainsi|soit|so|then|hence|thus|therefore)\b|d['’]o[uù]|"
                   r"<=>|<->|=>|->|[⇔⟺⇒⟹→↔∴])\s*:?\s*", re.I)
_TRAIL = re.compile(r"[\s.;,!]+$")
# A numbered step: "1) 2x = 4", "2. x = 2", "(3) x = 2", "b) x = 2", "Étape 2 : x = 2", "Step 3: x = 2".
_LABEL = re.compile(r"^\s*(?:(?:[ée]tape|step|ligne|line)\s*\d{1,2}\s*[:.)-]?|\(\d{1,2}\)|\d{1,2}[).](?!\d)|"
                    r"[a-e]\))\s*", re.I)


def _bare_equation(line: str) -> str:
    """The equation on a line, without a step number ("1)", "Étape 2 :"), a leading "donc", "d'où",
    "⇔" or "=>", and a final full stop."""
    line = _LABEL.sub("", line, count=1)
    previous = None
    while previous != line:
        previous, line = line, _LEAD.sub("", line, count=1)
    return _TRAIL.sub("", line)


def _normalize(text: str) -> str:
    """Typographic signs to ASCII: − to -, × and · to *, ÷ to /, x² to x^2, and the French
    decimal comma (2,5) to a point."""
    text = _DECIMAL_COMMA.sub(".", text.translate(_SIGNS))
    return _SUPERSCRIPT_RUN.sub(lambda m: "^" + m.group(0).translate(_SUPERSCRIPTS), text)


def _tokenize(text: str) -> list[str]:
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_INPUT_LENGTH:
        raise _InvalidStep("ligne vide ou trop longue")
    text = _normalize(text)
    tokens: list[str] = []
    pos = 0
    while pos < len(text):
        match = _TOKEN_RE.match(text, pos)
        if match is None:
            if text[pos:].strip() == "":
                break
            raise _InvalidStep("caractère non pris en charge")
        tokens.append(match.group(1))
        pos = match.end()
        if len(tokens) > MAX_TOKENS:
            raise _InvalidStep("expression trop complexe")

    # Support ordinary classroom notation such as 3x and 2(x + 1).
    expanded: list[str] = []
    atom_end = {"number", "name", ")"}
    atom_start = {"number", "name", "("}
    for token in tokens:
        if expanded:
            prev = expanded[-1]
            prev_kind = "number" if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", prev) else (
                "name" if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", prev) else prev)
            kind = "number" if re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", token) else (
                "name" if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", token) else token)
            if prev_kind in atom_end and kind in atom_start:
                expanded.append("*")
        expanded.append(token)
    if not expanded:
        raise _InvalidStep("expression vide")
    return expanded


def _parse_expr(text: str) -> sp.Expr:
    tokens = _tokenize(text)
    source = "".join("**" if token == "^" else token for token in tokens)
    try:
        tree = ast.parse(source, mode="eval")
    except (SyntaxError, ValueError, MemoryError) as exc:
        raise _InvalidStep("syntaxe invalide") from exc

    def build(node: ast.AST) -> sp.Expr:
        if isinstance(node, ast.Expression):
            return build(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return sp.Rational(str(node.value))
        if isinstance(node, ast.Name):
            return sp.Symbol(node.id)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = build(node.operand)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp) and type(node.op) in _ALLOWED_BINOPS:
            left, right = build(node.left), build(node.right)
            if isinstance(node.op, ast.Pow):
                if not right.is_Integer or abs(int(right)) > MAX_EXPONENT:
                    raise _InvalidStep("exposant non pris en charge")
            try:
                return _ALLOWED_BINOPS[type(node.op)](left, right)
            except (ArithmeticError, TypeError, ValueError, RecursionError) as exc:
                raise _InvalidStep("opération invalide") from exc
        raise _InvalidStep("opération non prise en charge")

    try:
        return build(tree)
    except (RecursionError, MemoryError) as exc:
        raise _InvalidStep("expression trop complexe") from exc


# "x = 2 ou x = -2": two equations, either one true.
_OR = re.compile(r"\s+(?:ou|or)\s+", re.I)
MAX_ALTERNATIVES = 4


def _equation_difference(line: str) -> sp.Expr:
    # A single equality sign per equation is required; inequalities and chained equations
    # are outside the scope of this checker. "x = 2 ou x = -2" is read as (x - 2)(x + 2) = 0,
    # which has exactly the solutions of either equation.
    parts = _OR.split(_bare_equation(line))
    if len(parts) > MAX_ALTERNATIVES:
        raise _InvalidStep("trop d'alternatives")
    difference = sp.Integer(1)
    for part in parts:
        part = _bare_equation(part)
        if part.count("=") != 1:
            raise _InvalidStep("une équation avec un seul signe = est requise")
        left, right = part.split("=", 1)
        difference *= _parse_expr(left) - _parse_expr(right)
    return sp.expand(difference)


def _solution_set(equation: sp.Expr) -> sp.Set:
    symbols = sorted(equation.free_symbols, key=lambda symbol: symbol.name)
    if not symbols:
        return sp.S.Reals if equation == 0 else sp.S.EmptySet
    if len(symbols) != 1:
        raise _InvalidStep("une seule inconnue réelle est prise en charge")
    return sp.solveset(equation, symbols[0], domain=sp.S.Reals)


def _same_solution_set(previous: sp.Expr, current: sp.Expr) -> bool:
    try:
        return _solution_set(previous) == _solution_set(current)
    except (sp.SympifyError, NotImplementedError, TypeError, ValueError, RecursionError):
        return False


def check_steps(lines: list[str]) -> dict[str, Any]:
    """Check adjacent readable equations; ``first_wrong`` is zero-based.

    Unreadable lines are marked ``parsed: False`` and skipped. The function
    always returns its result shape instead of raising on student input.
    """
    result: dict[str, Any] = {"ok": False, "first_wrong": None, "reason": "",
                              "steps": []}
    if not isinstance(lines, list) or not lines:
        result["reason"] = "No steps were provided."
        return result

    parsed: list[tuple[int, sp.Expr]] = []
    for index, line in enumerate(lines):
        step = {"line": str(line), "parsed": False}
        result["steps"].append(step)
        try:
            equation = _equation_difference(line)
        except (_InvalidStep, TypeError, ValueError, RecursionError, MemoryError):
            continue
        if len(equation.free_symbols) > 1:
            # f(x) = x^2+1 reads as f*x = ...: not a one-unknown equation, so not checkable here.
            # Skipping it avoids flagging a correct derivative page as wrong (Adam's agent).
            continue
        step["parsed"] = True
        parsed.append((index, equation))

    if not parsed:
        result["reason"] = "No readable equations were found."
        return result

    for (_, previous), (current_index, current) in itertools.pairwise(parsed):
        if not _same_solution_set(previous, current):
            result["first_wrong"] = current_index
            result["reason"] = f"Line {current_index + 1} changes the real solutions."
            return result

    result["ok"] = True
    result["reason"] = "All readable equation steps preserve the real solutions."
    return result
