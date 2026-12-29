import pytest
from helpers import SAMPLE

from caseforge import agent, demo, record
from caseforge.workspace import Workspace


@pytest.fixture
def ws(tmp_path):
    return Workspace(SAMPLE, SAMPLE / "pricing.py", SAMPLE / "requirements.md", tmp_path, max_mutants=8)


@pytest.fixture(scope="session")
def demo_data(tmp_path_factory):
    """The record of one real demo run. Copy it before changing it."""
    ws = Workspace(SAMPLE, SAMPLE / "pricing.py", SAMPLE / "requirements.md", tmp_path_factory.mktemp("demo"))
    return record.build(ws, agent.run(ws, demo.scripted_model(), log=lambda _: None), "scripted demo", "scripted")
