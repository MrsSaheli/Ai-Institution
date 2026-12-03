import pytest

from tests.evaluate import run_scenario
from tests.scenarios import SCENARIOS


def test_at_least_100_scenarios():
    assert len(SCENARIOS) >= 100
    assert len({s["id"] for s in SCENARIOS}) == len(SCENARIOS)


@pytest.mark.parametrize("sc", SCENARIOS, ids=[s["id"] for s in SCENARIOS])
def test_scenario(sc):
    r = run_scenario(sc)
    assert r["passed"], f"{sc['id']} failed checks {[k for k, v in r['checks'].items() if not v]}: {r['notes']} | reply: {r['reply_preview']}"


def test_transfer_rate_is_rare():
    results = [run_scenario(s) for s in SCENARIOS]
    rate = sum(r["transferred"] for r in results) / len(results)
    # The suite deliberately over-samples hard escalation cases; real traffic target is ~1%.
    assert rate <= 0.08
    assert all(not r["transferred"] or r["expected_transfer"] for r in results)
