import ast

import pytest

from caseforge.mutation import mutants, sample


def shown(source):
    return [str(m).split(": ", 1)[1].replace("`", "") for m in mutants(source)]


def test_mutants_plant_one_bug_each_and_leave_the_source_alone():
    source = "def f(a, b):\n    return a < b and a + 1 > 0\n"
    found = {str(m): m.source for m in mutants(source)}
    assert "line 2: `a < b` -> `a <= b`" in found
    assert all(code.count("\n") == 1 for code in found.values())
    assert len(set(found.values())) == len(found) == 7
    assert ast.unparse(ast.parse(source)) not in found.values()


@pytest.mark.parametrize("body, expected", [
    ("return not a", ["return not a -> return None", "not a -> a"]),
    ("if a: b()", ["a -> not a"]),
    ("if a:\n        raise ValueError('text')", ["a -> not a", "raise ValueError('text') -> pass"]),
    ("return max(a, b)", ["return max(a, b) -> return None", "max(a, b) -> min(a, b)"]),
    ("return a.strip()", ["return a.strip() -> return None", "a.strip() -> a"]),
    ("a['key']", ["'key' -> 'keyXX'"]),
    ("return True", ["True -> False"]),
    ("return None", []), ("log.info('text')", []), ("'docstring'", []), ("return", []),
    ("x: Literal['a'] = b", []), ("c(f'{a} text')", []),
])
def test_what_is_changed(body, expected):
    assert shown(f"def f(a, b):\n    {body}\n") == expected


def test_annotations_exports_and_the_main_block_are_left_alone():
    assert shown("__all__ = ['f']\ndef f(a: Literal[1] = None) -> Literal[2]: pass\n"
                 "if __name__ == '__main__':\n    f(1 + 2)\n") == []


def test_a_mutant_knows_its_statement_for_coverage():
    found = mutants("def f(a):\n    return (a +\n            1)\n")
    assert {(m.line, m.statement) for m in found} == {(2, 2), (3, 2)}


@pytest.mark.parametrize("count, limit, expected", [(3, 5, [0, 1, 2]), (5, 5, [0, 1, 2, 3, 4]), (10, 4, [0, 2, 5, 7])])
def test_sampling_is_even_over_the_file(count, limit, expected):
    assert sample(list(range(count)), limit) == expected
