import pytest
from helpers import call

from caseforge import editing, lint

SUITE = """\"\"\"Doc.\"\"\"
from m import f

# keep me
class TestA:
    @staticmethod
    def helper(): pass

    @mark
    def test_a(self):
        assert f(1) == 1

    def test_b(self): pass

class TestB:
    def test_c(self): pass

def test_d(): pass
"""


def test_single_tests_are_replaced_added_and_removed():
    sent = ("import pytest\nfrom m import f\n\n@pytest.mark.x\ndef test_a(self):\n    assert f(2)\n\n"
            "def test_e():\n    pass\n")
    new, _ = editing.edit(SUITE, sent, ["test_c", "test_d"])
    assert new.startswith('"""Doc."""\nimport pytest\nfrom m import f\n') and new.count("import f") == 1
    assert "    @pytest.mark.x\n    def test_a(self):\n        assert f(2)\n\n    def test_b" in new
    assert "# keep me" in new and "@mark\n" not in new and "TestB" not in new and "test_d" not in new
    assert lint.count_tests(new) == 3


@pytest.mark.parametrize("code, remove, problem", [
    ("def test_new(self): self.x()", "", "uses self"), ("print(1)", "", "send only complete"),
    ("def test_a():\nassert 1", "", "The line is: assert 1"),
    ("", "test_x", "no test named test_x"), ("", "", "send code")])
def test_bad_edits_change_nothing(ws, code, remove, problem):
    call(ws, "write_tests", code=SUITE)
    with pytest.raises(ValueError, match=problem):
        call(ws, "edit_tests", code=code, remove=remove)
    assert ws.test_code == (ws.root / ws.test_file).read_text() == SUITE


@pytest.mark.parametrize("code, remove, expected", [
    ("def test_a(): X", "", "    def test_a(self): X"),  # self is added in a class
    ("def test_a(p): X", "", "    def test_a(self, p): X"),
    ("def test_d(self): X", "", "def test_d(): X"),  # and dropped outside one
    ("def test_d(self, p): X", "", "def test_d(p): X"),
    ("def test_a(self): X", "test_a", "    def test_a(self): X"),  # removed and sent: replaced where it was
    ("class TestA:\n    @mark2\n    def test_a(self): X", "", "    @mark2\n    def test_a(self): X\n\n    def test_b"),
    ("class TestA:\n    def test_new(self): X", "", "    def test_b(self): pass\n\n    def test_new(self): X\n"),
    ("class TestNew:\n    def test_d(self): X", "", "\n\n\nclass TestNew:\n    def test_d(self): X\n"),
    ("def test_d(): X", "test_x", "\ndef test_d(): X"),  # an unknown name does not stop the rest
])
def test_edits_are_taken_in_any_sensible_form(ws, code, remove, expected):
    """A 9B model had 21 of 27 edits refused over such details."""
    call(ws, "write_tests", code=SUITE)
    answer = call(ws, "edit_tests", code=code, remove=remove)
    assert expected in ws.test_code and ("no test named" in answer) == (remove == "test_x")
    name = expected.split("def ")[-1].split("(")[0] if "test_b" not in expected else "test_a"
    assert ws.test_code.count(f"def {name}(") == (0 if name == "test_b" else 1)


def test_constants_and_a_whole_file_can_be_sent_as_an_edit():
    old = "import a\n\nX = 1\n\ndef test_a(): pass\n"
    new, _ = editing.edit(old, '"""Doc."""\nimport a\nX = 2\nY = 3\ndef test_b(): pass', [])
    assert [line for line in new.splitlines() if line] == [
        "import a", "Y = 3", "X = 2", "def test_a(): pass", "def test_b(): pass"]
