"""Expected results worked out from the requirements alone, then compared with what the code really does."""

import ast
import json
import re
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, BeforeValidator

from .runner import Project, python

MAX_EXAMPLES = 40
ID = r"\b[A-Z][A-Z0-9]*-\d+\b"
STARTS_WITH_ID = re.compile(r"^[\s>|#*+\-\d.)(\[_`]*(" + ID + ")", re.MULTILINE)
# Business code often takes these. They are as harmless as literals.
TYPES = {t.__name__: t for t in (Decimal, Fraction, date, datetime, time, timedelta)}
TYPES_IMPORT = ("from datetime import date, datetime, time, timedelta\n"
                "from decimal import Decimal\nfrom fractions import Fraction\n")
LIMIT_WORDS = (r"\b(or (more|less|fewer|above|below|over|under|higher|lower|later|earlier)|at (least|most)|"
               r"between|up to|(more|less|fewer|greater|higher|lower) than|above|below|over|under|exceeds?|"
               r"inclusive|exclusive|minimum|maximum|limit)\b")


def _text(value: Any) -> Any:
    """Small models often send 9000 instead of "9000"."""
    return value if isinstance(value, str) else repr(value)


def _parsed(value: Any) -> Any:
    """Small models sometimes send the whole list as JSON text."""
    try:
        return json.loads(value) if isinstance(value, str) else value
    except ValueError:
        return value


class Example(BaseModel):
    requirement: str
    call: str
    working: str
    outcome: Literal["returns", "raises"]
    expected: Annotated[str, BeforeValidator(_text)]
    limit: Annotated[str, BeforeValidator(_text)] = ""


Examples = Annotated[list[Example], BeforeValidator(_parsed)]


def _numbers(text: str) -> set[float]:
    """Plain numbers. Skips percentages, IDs and names such as SAVE5."""
    found = re.findall(r"(?<![\w.,-])(-?\d[\d,]*(?:\.\d+)?)(?![\w%]|\s*%|\.\d)", re.sub(ID, " ", text))
    return {float(n.replace(",", "")) for n in found}


def ids(text: str) -> set[str]:
    """Whole IDs, so that REQ-10 is not taken for REQ-1."""
    return set(re.findall(ID, text))


def requirement_ids(requirements: str) -> list[str]:
    """IDs that name a requirement. UTF-8 or ISO-8601 in a sentence look the same but are not one.

    The prefixes in use are taken from the lines that start with an ID, if there are any."""
    prefixes = {found.rsplit("-", 1)[0] for found in STARTS_WITH_ID.findall(requirements)}
    found = [i for i in ids(requirements) if not prefixes or i.rsplit("-", 1)[0] in prefixes]
    return sorted(found, key=lambda i: (i.rsplit("-", 1)[0], int(i.rsplit("-", 1)[1])))


def requirement_texts(requirements: str) -> dict[str, str]:
    """The wording of each requirement: from its ID to the next one, or to an empty line or heading."""
    known, texts, current = set(requirement_ids(requirements)), {}, ""
    for line in requirements.splitlines():
        start = STARTS_WITH_ID.match(line)
        if start and start[1] in known:
            current = start[1]
            texts[current] = line[start.end():].lstrip(" :.*_`|)]-\u2013\u2014\t").rstrip(" *_|\t")
        elif not line.strip() or line.startswith("#"):
            current = ""
        elif current:
            texts[current] += " " + line.strip()
    return {i: " ".join(texts.get(i, "").split()) for i in requirement_ids(requirements)}


def limits(requirements: str) -> list[tuple[str, float]]:
    """(requirement ID, number) for each number in a sentence that sets a limit, such as `$100.00 or more`."""
    found, current, known = [], "", set(requirement_ids(requirements))
    for line in requirements.splitlines():
        if here := [i for i in re.findall(ID, line) if i in known]:
            current = here[0]
        for sentence in re.split(r"(?<=[.;!?])\s+", line):
            if re.search(LIMIT_WORDS, sentence, re.IGNORECASE):
                found += [(current, n) for n in sorted(_numbers(sentence)) if (current, n) not in found]
    return found


def missing_limits(requirements: str, examples: list[Example]) -> list[str]:
    """Limits that no example claims to sit exactly on."""
    return [f"{req} {n:g}".strip() for req, n in limits(requirements)
            if not any((not req or req in ids(e.requirement)) and n in _numbers(e.limit) for e in examples)]


@dataclass
class Checked:
    example: Example
    actual: str
    verdict: Literal["agrees", "conflict", "withdrawn", "unresolved", "unusable"]


def interface(source: str) -> tuple[str, set[str]]:
    """What a caller may know: docstrings and signatures of public functions. No bodies, constants or comments."""
    tree = ast.parse(source)
    parts, names = [], set()
    if doc := ast.get_docstring(tree):
        parts.append(f'"""{doc}"""')
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            names.add(node.name)
            returns = f" -> {ast.unparse(node.returns)}" if node.returns else ""
            doc = ast.get_docstring(node)
            parts.append(f"def {node.name}({ast.unparse(node.args)}){returns}:\n    "
                         + (f'"""{doc}"""' if doc else "..."))
    return "\n\n".join(parts), names


def value(text: str) -> Any:
    """Evaluate a literal, or one built with a date or decimal type. Anything else is refused."""
    def plain(node: ast.AST) -> bool:
        if isinstance(node, ast.Call):
            return (isinstance(node.func, ast.Name) and node.func.id in TYPES
                    and all(map(plain, node.args)) and all(k.arg and plain(k.value) for k in node.keywords))
        if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            return all(map(plain, node.elts))
        if isinstance(node, ast.Dict):
            return all(k is not None and plain(k) for k in node.keys) and all(map(plain, node.values))
        if isinstance(node, ast.UnaryOp):
            return isinstance(node.op, (ast.USub, ast.UAdd)) and isinstance(node.operand, (ast.Constant, ast.Call))
        return isinstance(node, ast.Constant)

    tree = ast.parse(text.strip(), mode="eval")
    if not plain(tree.body):
        raise ValueError(f"{text.strip()!r} is not a plain value")
    try:
        return eval(compile(tree, "<value>", "eval"), {"__builtins__": {}}, dict(TYPES))  # noqa: S307 - checked above
    except (ArithmeticError, TypeError) as e:
        raise ValueError(f"{text.strip()!r} has no value: {e!r}") from e


def validate(example: Example, functions: set[str]) -> Example:
    """Accept only a call of a public function with literal values. Returns it with the call normalised."""
    try:
        call = ast.parse(example.call.strip(), mode="eval").body
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id in functions):
            raise ValueError(f"call one of {sorted(functions)}")
        for argument in [*call.args, *(k.value for k in call.keywords)]:
            value(ast.unparse(argument))
        if any(k.arg is None for k in call.keywords):
            raise ValueError("** is not allowed")
        if example.outcome == "returns":
            value(example.expected)
        elif not example.expected.strip().isidentifier():
            raise ValueError("for raises, `expected` is only the exception's class name")
    except (ValueError, SyntaxError, TypeError) as e:
        raise ValueError(f"cannot use {example.call!r} with expected {example.expected!r}: {e}. "
                         "Use plain Python values, already calculated.") from e
    return example.model_copy(update={"call": ast.unparse(call), "expected": example.expected.strip()})


# Runs in a subprocess, because the target's code may hang, crash or print.
RUN = """
import _caseforge_guard
import importlib, inspect, json, math, sys
""" + TYPES_IMPORT + """
types = {t.__name__: t for t in (Decimal, Fraction, date, datetime, time, timedelta)}
module, name, call, outcome, expected, out = sys.argv[1:]
function = getattr(importlib.import_module(module), name)
eval(call, types | {name: inspect.signature(function).bind})  # a call that does not fit the signature proves nothing
try:
    value = eval(call, types | {name: function})
except Exception as e:
    actual = "raises " + type(e).__name__
    if "CaseForge blocked" in str(e):  # says nothing about the code
        sys.exit(str(e))
    same = outcome == "raises" and expected in [c.__name__ for c in type(e).__mro__]
else:
    actual, same = "returns " + repr(value), False
    if outcome == "returns":
        want = eval(expected, dict(types))
        same = bool(value == want) or (isinstance(value, float) and isinstance(want, (int, float))
                                       and math.isclose(value, want))
with open(out, "w", encoding="utf-8") as f:
    json.dump([actual, same], f)
"""


def compare(project: Project, module: str, examples: list[Example]) -> list[tuple[str, bool | None]]:
    """(what the code did, whether that matches) per example; None when the call could not be judged."""
    def one(e: Example) -> tuple[str, bool | None]:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            scratch = Path(tmp).resolve()
            out = scratch / "out.json"
            _, output = python(project, ["-c", RUN, module, e.call.split("(")[0], e.call, e.outcome, e.expected,
                                         str(out)], 20, scratch)
            if out.exists():
                actual, same = json.loads(out.read_text(encoding="utf-8"))
                return actual, same
            return "no result: " + (output.strip().splitlines() or ["crashed"])[-1], None

    with ThreadPoolExecutor(8) as pool:
        return list(pool.map(one, examples))


def same_answer(a: Example, b: Example) -> bool:
    if a.outcome != b.outcome:
        return False
    return a.expected == b.expected or (
        a.outcome == "returns" and value(a.expected) == value(b.expected))


# Added to a copy of the target, so that it gives the worked-out result for one call only.
PATCH = """

def _caseforge_require(name, call, outcome, expected):
    import functools, inspect
    from datetime import date, datetime, time, timedelta
    from decimal import Decimal
    from fractions import Fraction
    types = {t.__name__: t for t in (Decimal, Fraction, date, datetime, time, timedelta)}
    original = globals()[name]
    signature = inspect.signature(original)

    def arguments(bound):
        bound.apply_defaults()
        return bound.arguments

    wanted = arguments(eval(call, types | {name: signature.bind}))

    @functools.wraps(original)
    def wrapper(*args, **kwargs):
        try:
            hit = arguments(signature.bind(*args, **kwargs)) == wanted
        except TypeError:
            hit = False
        if not hit:
            return original(*args, **kwargs)
        if outcome == "raises":
            raise eval(expected, globals())("required by the specification")
        return eval(expected, dict(types))

    globals()[name] = wrapper


_caseforge_require(*RULE)
"""


def corrected(source: str, checked: Checked) -> str:
    """The target as it would behave if this call gave the worked-out result."""
    e = checked.example
    rule = (e.call.split("(")[0], e.call, e.outcome, e.expected)
    return source + PATCH.replace("RULE", repr(rule))
