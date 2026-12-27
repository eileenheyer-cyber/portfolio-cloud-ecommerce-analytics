"""The load starts once a week, and again on the next days if it failed (D145). No Azure needed."""

import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import data_factory  # noqa: E402


def run(status, day, hour=3):
    return SimpleNamespace(status=status, run_start=datetime(2027, 1, day, hour, tzinfo=UTC))


@pytest.mark.parametrize(
    ("load_date", "runs", "starts"),
    [
        ("2027-01-03", [], True),  # Sunday
        ("2027-01-03", [run("Succeeded", 2, 23)], True),  # by hand on Saturday
        ("2027-01-04", [run("Succeeded", 3)], False),
        ("2027-01-04", [run("InProgress", 3)], False),
        ("2027-01-04", [run("Failed", 3)], True),
        ("2027-01-05", [run("Failed", 3), run("Succeeded", 4)], False),
        ("2027-01-09", [run("Succeeded", 3)], False),  # Saturday
        ("2027-01-09", [], True),  # nothing loaded all week
    ],
)
def test_one_load_per_week(monkeypatch, load_date, runs, starts):
    started, asked = [], []

    def query(group, factory, filters):
        asked.append(filters)
        return SimpleNamespace(value=runs)

    def create(group, factory, pipeline, parameters):
        started.append(parameters["load_date"])
        return SimpleNamespace(run_id="1")

    client = SimpleNamespace(
        pipeline_runs=SimpleNamespace(query_by_factory=query),
        pipelines=SimpleNamespace(create_run=create),
    )
    monkeypatch.setattr(data_factory, "get_client", lambda: client)
    data_factory.start_weekly_load(load_date)
    assert started == ([load_date] if starts else [])
    assert asked[0].last_updated_after == datetime(2027, 1, 3, tzinfo=UTC)
