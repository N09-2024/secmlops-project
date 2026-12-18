import pytest

from monitoring.scan import scan


@pytest.mark.parametrize("name", ["gitleaks", "bandit", "pip-audit", "trivy"])
def test_one_failure_blocks_without_skipping_other_scanners(name):
    executed = []

    def check(tool):
        executed.append(tool)
        return 10 if tool == name else 0

    tools = ["gitleaks", "bandit", "pip-audit", "trivy"]
    assert scan({tool: lambda t=tool: check(t) for tool in tools}) == 1
    assert executed == tools


def test_missing_tool_is_not_success():
    def unavailable():
        raise FileNotFoundError

    assert scan({"example": unavailable}) == 1
    assert scan({"example": lambda: 0}) == 0
