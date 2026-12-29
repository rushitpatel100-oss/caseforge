"""Plants one small bug at a time in a copy of the source."""

import ast
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

SWAPS = {
    ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq,
    ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is,
    ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Add, ast.Div: ast.Mult, ast.FloorDiv: ast.Mult,
    ast.Mod: ast.Mult, ast.And: ast.Or, ast.Or: ast.And,
}
CALLS = {"min": "max", "max": "min", "any": "all", "all": "any", "sorted": "list"}
CLEAN_UPS = ("strip", "lstrip", "rstrip", "lower", "upper", "casefold", "title", "copy")  # x.strip() -> x
SILENT = ("print", "debug", "info", "warning", "error", "exception", "critical", "log", "warn")


@dataclass
class Mutant:
    line: int
    operator: str  # comparison, arithmetic, logic, constant, text, condition, result, error, call
    before: str
    after: str
    source: str = field(repr=False, default="")
    statement: int = 0  # first line of the enclosing statement, which is the line that coverage reports
    status: str = ""  # killed, timeout, survived or not covered
    killed_by: list[str] = field(default_factory=list)

    def __str__(self) -> str:
        return f"line {self.line}: `{self.before}` -> `{self.after}`"


def _short(node: ast.AST) -> str:
    text = " ".join(ast.unparse(node).split())
    return text if len(text) <= 90 else text[:87] + "..."


def _is_main_guard(node: ast.AST) -> bool:
    return isinstance(node, ast.If) and "__name__" in ast.unparse(node.test)


def _parts(node: ast.AST) -> Iterator[tuple[ast.AST, bool]]:
    """Child nodes that affect results, and whether text in them does.

    Leaves out annotations, docstrings and the `__main__` block: a change there would be reported as a weakness
    of the tests although no unit test could notice it. Error and log messages are kept, but not their wording."""
    silent = isinstance(node, ast.Raise) or (
        isinstance(node, ast.Call) and ast.unparse(node.func).split(".")[-1] in SILENT)
    for name, value in ast.iter_fields(node):
        if name in ("annotation", "returns", "type_params"):
            continue
        for child in value if isinstance(value, list) else [value]:
            if not isinstance(child, ast.AST) or _is_main_guard(child):
                continue
            if isinstance(child, ast.Expr) and isinstance(child.value, ast.Constant):  # docstring
                continue
            if isinstance(child, ast.Assign) and ast.unparse(child.targets[0]).startswith("__"):  # __all__
                continue
            yield child, silent


def mutants(source: str) -> list[Mutant]:
    """Every mutant of the source, each with exactly one small bug planted."""
    tree, found = ast.parse(source), []

    def plant(node: ast.AST, statement: int, operator: str, shown: ast.AST, change: Callable, undo: Callable) -> None:
        before = _short(shown)
        change()
        found.append(Mutant(node.lineno, operator, before, _short(shown), ast.unparse(tree), statement))
        undo()

    def swap(holder: ast.AST, attribute: str, new: object, statement: int, operator: str, shown: ast.AST) -> None:
        old = getattr(holder, attribute)
        plant(holder, statement, operator, shown,
              lambda: setattr(holder, attribute, new), lambda: setattr(holder, attribute, old))

    def replace(parent: ast.AST, node: ast.AST, new: ast.AST, statement: int, operator: str) -> None:
        """Put another node in this one's place."""
        for name, value in ast.iter_fields(parent):
            if value is node:
                def put(n: ast.AST, name: str = name) -> None:
                    setattr(parent, name, n)
            elif isinstance(value, list) and any(v is node for v in value):
                at = next(i for i, v in enumerate(value) if v is node)

                def put(n: ast.AST, value: list = value, at: int = at) -> None:
                    value[at] = n
            else:
                continue
            put(new)
            found.append(Mutant(node.lineno, operator, _short(node), _short(new), ast.unparse(tree), statement))
            put(node)
            return

    def visit(node: ast.AST, statement: int, silent: bool) -> None:
        for child, quiet in _parts(node):
            at, muted = (child.lineno if isinstance(child, ast.stmt) else statement), silent or quiet
            look(node, child, at, muted)
            visit(child, at, muted)

    def look(parent: ast.AST, node: ast.AST, at: int, silent: bool) -> None:
        if isinstance(node, ast.Compare):
            for i, op in enumerate(node.ops):
                if type(op) in SWAPS:
                    def put(new: ast.cmpop, i: int = i, node: ast.Compare = node) -> None:
                        node.ops[i] = new
                    plant(node, at, "comparison", node, lambda put=put, op=op: put(SWAPS[type(op)]()),
                          lambda put=put, op=op: put(op))
        elif isinstance(node, (ast.BinOp, ast.BoolOp, ast.AugAssign)) and type(node.op) in SWAPS:
            swap(node, "op", SWAPS[type(node.op)](), at,
                 "logic" if isinstance(node, ast.BoolOp) else "arithmetic", node)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            replace(parent, node, node.operand, at, "logic")
        elif isinstance(node, ast.Constant) and isinstance(node.value, (bool, int, float)):
            swap(node, "value", not node.value if isinstance(node.value, bool) else node.value + 1, at, "constant",
                 node)
        elif (isinstance(node, ast.Constant) and isinstance(node.value, str) and not silent
              and not isinstance(parent, (ast.JoinedStr, ast.FormattedValue))):
            swap(node, "value", node.value + "XX", at, "text", node)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in CALLS:
            swap(node.func, "id", CALLS[node.func.id], at, "call", node)
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in CLEAN_UPS
              and not node.args):
            replace(parent, node, node.func.value, at, "call")
        elif isinstance(node, ast.Return) and node.value and not (
                isinstance(node.value, ast.Constant) and isinstance(node.value.value, (bool, type(None)))):
            swap(node, "value", ast.Constant(None), at, "result", node)
        elif isinstance(node, ast.Raise):
            replace(parent, node, ast.Pass(), at, "error")
        # `if ready:` has no operator to swap, so the whole condition is turned round.
        if isinstance(node, (ast.If, ast.While, ast.IfExp)) and isinstance(
                node.test, (ast.Name, ast.Attribute, ast.Call, ast.Subscript)):
            replace(node, node.test, ast.UnaryOp(ast.Not(), node.test), at, "condition")

    visit(tree, 0, False)
    return found


def sample(all_mutants: list[Mutant], limit: int) -> list[Mutant]:
    """An even sample over the whole file."""
    n = len(all_mutants)
    return all_mutants if n <= limit else [all_mutants[i * n // limit] for i in range(limit)]
