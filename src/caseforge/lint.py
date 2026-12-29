"""Finds tests that cannot fail on a wrong result, by reading them. No test is run here."""

import ast
from collections.abc import Iterator

Function = (ast.FunctionDef, ast.AsyncFunctionDef)


def count_tests(code: str) -> int:
    return sum(isinstance(n, Function) and n.name.startswith("test") for n in ast.walk(ast.parse(code)))


def _proves_nothing(test: ast.expr) -> bool:
    """`assert True`, `assert 1 == 1`, `assert f(1) == f(1)` and `assert result or True` can never fail."""
    if isinstance(test, ast.BoolOp):
        return (any if isinstance(test.op, ast.Or) else all)(_proves_nothing(v) for v in test.values)
    if isinstance(test, ast.Compare):
        sides = [ast.unparse(side) for side in (test.left, *test.comparators)]
        if len(set(sides)) == 1:
            return True
    return not any(isinstance(n, (ast.Name, ast.Attribute, ast.Call)) for n in ast.walk(test))


def _own_nodes(function: ast.AST) -> Iterator[ast.AST]:
    """Everything in a function except what stands in functions or classes defined inside it."""
    for child in ast.iter_child_nodes(function):
        if not isinstance(child, (*Function, ast.ClassDef, ast.Lambda)):
            yield child
            yield from _own_nodes(child)


def without_checks(code: str) -> list[str]:
    """Tests with no assert that can fail, no pytest.raises, no raise of their own, and no helper that has one."""
    functions = [n for n in ast.walk(ast.parse(code)) if isinstance(n, Function)]
    # `raise` in the test or its helper reports a failure too, but one in a fake defined inside the test does not.
    checking = {f.name for f in functions if any(isinstance(n, ast.Raise) and n.exc for n in _own_nodes(f))}

    def checks(node: ast.AST) -> bool:
        if isinstance(node, ast.Assert):
            return not _proves_nothing(node.test)
        if not isinstance(node, ast.Call):
            return False
        name = ast.unparse(node.func).split(".")[-1]
        return name in checking or name in ("raises", "warns", "fail") or name.startswith("assert")

    while found := {f.name for f in functions if any(map(checks, ast.walk(f)))} - checking:
        checking |= found  # again, for helpers that call helpers
    return [f.name for f in functions if f.name.startswith("test") and f.name not in checking]


def any_error_accepted(code: str, source: str) -> list[str]:
    """Tests with `pytest.raises(Exception)`: a typo in the test would satisfy them too.

    Not reported when the module itself raises a plain Exception, because then there is nothing better to name."""
    plain = {ast.unparse(n.exc.func if isinstance(n.exc, ast.Call) else n.exc)
             for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Raise) and n.exc}
    if plain & {"Exception", "BaseException"}:
        return []

    def broad(node: ast.AST) -> bool:
        return (isinstance(node, ast.Call) and ast.unparse(node.func).split(".")[-1] == "raises" and bool(node.args)
                and ast.unparse(node.args[0]) in ("Exception", "BaseException")
                and not any(k.arg == "match" for k in node.keywords))

    return [f.name for f in ast.walk(ast.parse(code)) if isinstance(f, Function) and f.name.startswith("test")
            and any(map(broad, ast.walk(f)))]


def sources(code: str) -> dict[str, str]:
    """The text of every test function, with decorators and the comment lines right above it."""
    lines, found = code.splitlines(), {}
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, Function) and node.name.startswith("test"):
            start = min([node.lineno, *(d.lineno for d in node.decorator_list)]) - 1
            while start and lines[start - 1].lstrip().startswith("#"):
                start -= 1
            found[node.name] = "\n".join(lines[start:node.end_lineno])
    return found
