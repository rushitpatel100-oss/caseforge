import pytest

from caseforge import lint


def test_tests_without_a_check_are_found():
    code = """
def check(x): assert x
def outer(x): check(x)
class TestA:
    def test_empty(self): "Doc."
    def test_method(self): self.assertEqual(1, 1)
def test_forgot(): expected = 1
def test_true(): assert True
def test_helper(): outer(1)
def test_raises():
    with pytest.raises(ValueError): f()
"""
    assert sorted(lint.without_checks(code)) == ["test_empty", "test_forgot", "test_true"]


@pytest.mark.parametrize("statement, weak", [
    ("assert 1 == 1", True), ("assert f(1) == f(1)", True), ("assert x or True", True), ("assert not False", True),
    ("assert 'a' in 'abc'", True), ("assert x == 1", False), ("assert f(1)", False), ("assert x and True", False),
    ("assert x.y is not None", False)])
def test_asserts_that_can_never_fail_do_not_count(statement, weak):
    assert lint.without_checks(f"def test_a(): {statement}") == (["test_a"] if weak else [])


@pytest.mark.parametrize("code, weak", [
    # Found in a real project: the helper reports a missing error by raising one itself.
    ("def expect(x):\n    try: f(x)\n    except KeyError as e: return e\n    raise ValueError(x)\n"
     "def test_a(): expect(1)", False),
    ("def test_a():\n    if f(1) != 2: raise AssertionError('wrong')", False),
    ("def test_a():\n    try: f(1)\n    except KeyError: raise", True),
    ("def test_a():\n    def broken(): raise OSError\n    f(broken)", True)])
def test_raising_an_error_is_a_check_unless_a_fake_does_it(code, weak):
    assert lint.without_checks(code) == (["test_a"] if weak else [])


@pytest.mark.parametrize("raises, source, found", [
    ("pytest.raises(Exception)", "", True), ("raises(BaseException)", "", True),
    ("pytest.raises(ValueError)", "", False), ("pytest.raises(Exception, match='full')", "", False),
    ("pytest.raises(Exception)", "def f(): raise Exception('x')", False),
    ("pytest.raises(Exception)", "def f(): raise ValueError('x')", True)])
def test_a_test_that_accepts_any_error_is_found(raises, source, found):
    assert lint.any_error_accepted(f"def test_a():\n    with {raises}: f()", source) == (["test_a"] if found else [])


def test_the_text_of_a_test_includes_its_decorators_and_comments():
    code = "x = 1\n# REQ-1\n@mark('REQ-2')\ndef test_a():\n    '''REQ-3'''\n\nclass T:\n    def test_b(self): pass\n"
    assert lint.sources(code) == {"test_a": "# REQ-1\n@mark('REQ-2')\ndef test_a():\n    '''REQ-3'''",
                                  "test_b": "    def test_b(self): pass"}
