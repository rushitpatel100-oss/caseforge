"""Change single tests in a test file, so the model need not send the whole file again."""

import ast
import re
import textwrap

Function = (ast.FunctionDef, ast.AsyncFunctionDef)


def count_tests(code: str) -> int:
    return sum(isinstance(n, Function) and n.name.startswith("test") for n in ast.walk(ast.parse(code)))


def without_checks(code: str) -> list[str]:
    """Tests that cannot fail on a wrong result: no assert, no pytest.raises, and no helper that has one."""
    functions = [n for n in ast.walk(ast.parse(code)) if isinstance(n, Function)]
    checking: set[str] = set()

    def checks(node: ast.AST) -> bool:
        if isinstance(node, ast.Assert):
            return not isinstance(node.test, ast.Constant)  # assert True checks nothing
        if not isinstance(node, ast.Call):
            return False
        name = ast.unparse(node.func).split(".")[-1]
        return name in checking or name in ("raises", "warns", "fail") or name.startswith("assert")

    while found := {f.name for f in functions if any(map(checks, ast.walk(f)))} - checking:
        checking |= found  # again, for helpers that call helpers
    return [f.name for f in functions if f.name.startswith("test") and f.name not in checking]


def _span(node: ast.stmt) -> tuple[int, int]:
    """First line, counted from 0 and including decorators, and the line after the last."""
    return min([node.lineno, *(d.lineno for d in getattr(node, "decorator_list", []))]) - 1, node.end_lineno


def _find(code: str, name: str) -> list[tuple[ast.stmt, ast.ClassDef | None]]:
    """Functions with this name at the top level or directly in a class."""
    body = ast.parse(code).body
    places = [(n, None) for n in body] + [(n, c) for c in body if isinstance(c, ast.ClassDef) for n in c.body]
    return [(n, c) for n, c in places if isinstance(n, Function) and n.name == name]


def _cut(code: str, node: ast.stmt, new: str = "") -> str:
    lines, (start, end) = code.splitlines(), _span(node)
    return "\n".join([*lines[:start], *new.splitlines(), *lines[end:]]) + "\n"


def _remove(code: str, name: str) -> str:
    while found := _find(code, name):
        node, owner = found[0]
        code = _cut(code, owner if owner and len(owner.body) == 1 else node)  # a class cannot be empty
    return code


def _fit_self(node: ast.stmt, text: str, method: bool) -> str:
    """Add or drop `self` so that the function fits the place it goes to."""
    args = [a.arg for a in node.args.posonlyargs + node.args.args]
    has_self = args[:1] == ["self"]
    if has_self == method or any(ast.unparse(d) in ("staticmethod", "classmethod") for d in node.decorator_list):
        return text
    start = rf"(def\s+{node.name}\s*\(\s*)"
    if method:
        return re.sub(start, r"\1self, " if ast.unparse(node.args) else r"\1self", text, count=1)
    if any(isinstance(n, ast.Name) and n.id == "self" for n in ast.walk(node)):
        raise ValueError(f"{node.name} uses self but is not in a class. Send it inside its class")
    return re.sub(start + r"self\s*,?\s*", r"\1", text, count=1)


def _put(code: str, node: ast.stmt, text: str, class_name: str = "") -> str:
    """Replace the function with this name, or add it: to the class if one is named, else at the end."""
    text = textwrap.dedent(text)
    if found := _find(code, node.name):
        old, owner = next((f for f in found if f[1] and f[1].name == class_name), found[0])
        return _cut(code, old, textwrap.indent(_fit_self(node, text, bool(owner)), " " * old.col_offset))
    for owner in ast.parse(code).body:
        if isinstance(owner, ast.ClassDef) and owner.name == class_name:
            lines, last = code.splitlines(), owner.body[-1]
            new = textwrap.indent(_fit_self(node, text, True), " " * last.col_offset)
            return "\n".join([*lines[:last.end_lineno], "", new, *lines[last.end_lineno:]]) + "\n"
    return code.rstrip("\n") + "\n\n\n" + _fit_self(node, text, False) + "\n"


def _put_class(code: str, node: ast.ClassDef, lines: list[str]) -> str:
    """Merge a class into the file, method by method. A class that is not there yet is added whole."""
    methods = [n for n in node.body if isinstance(n, Function)]
    if not any(isinstance(n, ast.ClassDef) and n.name == node.name for n in ast.parse(code).body):
        for method in methods:  # names must stay unique, because results are reported by name
            code = _remove(code, method.name)
        start, end = _span(node)
        return code.rstrip("\n") + "\n\n\n" + "\n".join(lines[start:end]) + "\n"
    for method in methods:
        start, end = _span(method)
        code = _put(code, method, "\n".join(lines[start:end]), node.name)
    return code


def _assign(code: str, node: ast.Assign | ast.AnnAssign, text: str) -> str:
    """Replace the module-level value with the same name, or add it below the imports."""
    def target(n: ast.stmt) -> str | None:
        if isinstance(n, ast.Assign):
            return ast.unparse(n.targets[0])
        return ast.unparse(n.target) if isinstance(n, ast.AnnAssign) else None

    body = ast.parse(code).body
    for old in body:
        if target(old) == target(node):
            return _cut(code, old, text)
    at = max((n.end_lineno for n in body if isinstance(n, (ast.Import, ast.ImportFrom))), default=0)
    lines = code.splitlines()
    return "\n".join([*lines[:at], "", text, *lines[at:]]) + "\n"


def edit(code: str, new: str, remove: list[str]) -> tuple[str, list[str]]:
    """Replace functions in `code` by the same-named ones in `new`, add the others, and drop those in `remove`.

    Returns the new code and the names in `remove` that were not there."""
    new = textwrap.dedent(new).strip("\n")
    lines, imports, body = new.splitlines(), [], ast.parse(new).body
    sent = {n.name for top in body for n in [top, *getattr(top, "body", [])] if isinstance(n, Function)}
    unknown = []
    for name in remove:
        if name in sent:  # removing and sending a test means replacing it
            continue
        if not _find(code, name):
            unknown.append(name)
        code = _remove(code, name)
    for node in body:
        start, end = _span(node)
        text = "\n".join(lines[start:end])
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            imports.append(ast.unparse(node))
        elif isinstance(node, Function):
            code = _put(code, node, text)
        elif isinstance(node, ast.ClassDef):
            code = _put_class(code, node, lines)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            code = _assign(code, node, text)
        elif not (isinstance(node, ast.If) and "__name__" in ast.unparse(node.test)
                  or isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):  # these add nothing
            raise ValueError("send only complete test functions, classes, constants and imports")
    present = {ast.unparse(n) for n in ast.parse(code).body if isinstance(n, (ast.Import, ast.ImportFrom))}
    if missing := [line for line in dict.fromkeys(imports) if line not in present]:
        body = ast.parse(code).body
        after = [n.end_lineno for n in body if isinstance(n, ast.ImportFrom) and n.module == "__future__"]
        if not after and body and ast.get_docstring(ast.parse(code)) is not None:
            after = [body[0].end_lineno]
        at, old = max(after, default=0), code.splitlines()
        code = "\n".join([*old[:at], *missing, *old[at:]]) + "\n"
    return code, unknown
