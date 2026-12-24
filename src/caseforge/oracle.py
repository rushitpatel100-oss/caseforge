"""Expected results worked out from the requirements alone, then compared with what the code really does."""

import ast
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from .runner import _python

MAX_EXAMPLES = 40


class Example(BaseModel):
    requirement: str
    call: str
    working: str
    outcome: Literal["returns", "raises"]
    expected: str


@dataclass
class Checked:
    example: Example
    actual: str
    verdict: Literal["agrees", "conflict", "withdrawn", "unresolved"]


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


def validate(example: Example, functions: set[str]) -> Example:
    """Accept only a call of a public function with literal values. Returns it with the call normalised."""
    try:
        call = ast.parse(example.call.strip(), mode="eval").body
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id in functions):
            raise ValueError(f"call one of {sorted(functions)}")
        for value in [*call.args, *(k.value for k in call.keywords)]:
            ast.literal_eval(value)
        if any(k.arg is None for k in call.keywords):
            raise ValueError("** is not allowed")
        if example.outcome == "returns":
            ast.literal_eval(example.expected.strip())
        elif not example.expected.strip().isidentifier():
            raise ValueError("for raises, `expected` is only the exception's class name")
    except (ValueError, SyntaxError, TypeError) as e:
        raise ValueError(f"cannot use {example.call!r} with expected {example.expected!r}: {e}. "
                         "Use plain Python literals, already calculated.") from e
    return example.model_copy(update={"call": ast.unparse(call), "expected": example.expected.strip()})


# Runs in a subprocess, because the target's code may hang, crash or print.
RUN = """
import ast, importlib, inspect, json, math, sys
module, name, call, outcome, expected, out = sys.argv[1:]
function = getattr(importlib.import_module(module), name)
eval(call, {name: inspect.signature(function).bind})  # a call that does not fit the signature proves nothing
try:
    value = eval(call, {name: function})
except Exception as e:
    actual = "raises " + type(e).__name__
    same = outcome == "raises" and expected in [c.__name__ for c in type(e).__mro__]
else:
    actual, same = "returns " + repr(value), False
    if outcome == "returns":
        want = ast.literal_eval(expected)
        same = bool(value == want) or (isinstance(value, float) and isinstance(want, (int, float))
                                       and math.isclose(value, want))
with open(out, "w", encoding="utf-8") as f:
    json.dump([actual, same], f)
"""


def compare(root: Path, module: str, examples: list[Example]) -> list[tuple[str, bool | None]]:
    """(what the code did, whether that matches) per example; None when the call could not be judged."""
    def one(e: Example) -> tuple[str, bool | None]:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "out.json")
            _, output = _python(["-c", RUN, module, e.call.split("(")[0], e.call, e.outcome, e.expected, str(out)],
                                root, 20)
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
        a.outcome == "returns" and ast.literal_eval(a.expected) == ast.literal_eval(b.expected))


# Added to a copy of the target, so that it gives the required result for the conflicting calls only.
PATCH = """

def _caseforge_require(name, call, outcome, expected):
    import functools, inspect
    original = globals()[name]
    signature = inspect.signature(original)

    def arguments(bound):
        bound.apply_defaults()
        return bound.arguments

    wanted = arguments(eval(call, {name: signature.bind}))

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
        return eval(expected, {})

    globals()[name] = wrapper


for _caseforge_rule in RULES:
    _caseforge_require(*_caseforge_rule)
"""


def corrected(source: str, conflicts: list[Checked]) -> str:
    """The target as it would behave if the confirmed conflicts were fixed."""
    rules = [(c.example.call.split("(")[0], c.example.call, c.example.outcome, c.example.expected) for c in conflicts]
    return source + PATCH.replace("RULES", repr(rules))
