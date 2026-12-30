"""The copy of the data on the Mac, without a database."""

import mssql_python
import pandas as pd
import pytest

import data

WEDNESDAY = pd.Timestamp("2026-12-30 18:00")
PAUSED = (
    "This database has reached the monthly free amount allowance for the month of December 2026"
)


def error(text: str):
    return mssql_python.OperationalError("Driver Error", text)


@pytest.fixture
def database(monkeypatch, tmp_path):
    """A stand-in: counts the questions and can refuse to answer."""
    state = {"asked": 0, "error": None, "loaded": pd.Timestamp("2026-12-27 03:07")}

    def read():
        state["asked"] += 1
        if state["error"]:
            raise state["error"]
        tables = {t: pd.DataFrame({"a": [1]}) for t in data.TABLES}
        tables["fact_orders"] = pd.DataFrame({"loaded_at": [state["loaded"]]})
        return tables

    monkeypatch.setattr(data, "COPY", tmp_path / "folder" / "mart.pkl")
    monkeypatch.setattr(data, "read_database", read)
    monkeypatch.setattr(data, "now", lambda: WEDNESDAY)
    data.tables_and_problem.clear()
    yield state
    data.tables_and_problem.clear()


def start():
    data.tables_and_problem.clear()  # like a new start of the app
    return data.tables_and_problem()


@pytest.mark.parametrize(
    ("now", "due"),
    [
        ("2026-12-30 18:00", "2026-12-27 03:00"),
        ("2027-01-03 03:30", "2026-12-27 03:00"),  # the load is still running
        ("2027-01-03 04:00", "2027-01-03 03:00"),
        ("2027-01-04 00:30", "2027-01-03 03:00"),
    ],
)
def test_last_load_due(monkeypatch, now, due):
    monkeypatch.setattr(data, "now", lambda: pd.Timestamp(now))
    assert data.last_load_due() == pd.Timestamp(due)


def test_second_start_does_not_ask_the_database(database, monkeypatch):
    start()
    monkeypatch.setattr(data, "now", lambda: WEDNESDAY + pd.Timedelta(days=2))
    tables, problem = start()
    assert database["asked"] == 1 and problem is None
    assert set(tables) == set(data.TABLES)
    assert data.COPY.stat().st_mode & 0o077 == 0  # only the owner can read it


def test_new_data_after_sunday(database, monkeypatch):
    start()
    monkeypatch.setattr(data, "now", lambda: pd.Timestamp("2027-01-03 09:00"))
    start()  # the load failed: still the old data
    start()
    assert database["asked"] == 2  # not asked again at every start
    monkeypatch.setattr(data, "now", lambda: pd.Timestamp("2027-01-04 09:00"))
    database["loaded"] = pd.Timestamp("2027-01-04 03:07")
    assert start()[0]["fact_orders"]["loaded_at"].max() == database["loaded"]
    assert database["asked"] == 3


def test_old_copy_is_shown_when_the_database_is_paused(database, monkeypatch):
    start()
    monkeypatch.setattr(data, "now", lambda: pd.Timestamp("2027-01-03 09:00"))
    database["error"] = error(PAUSED)
    tables, problem = start()
    assert len(tables) == len(data.TABLES) and "free amount" in problem


def test_without_a_copy_the_error_is_shown(database):
    database["error"] = error(PAUSED)
    with pytest.raises(mssql_python.Error):
        start()


def test_damaged_copy_is_replaced(database):
    start()
    data.COPY.write_bytes(b"x")
    assert start()[1] is None and database["asked"] == 2


def test_load_new_data(database):
    start()
    database["loaded"] = WEDNESDAY
    data.load_new_data()
    assert data.tables_and_problem()[0]["fact_orders"]["loaded_at"].max() == WEDNESDAY


def test_no_waiting_when_the_free_amount_is_used_up(monkeypatch):
    waited = []

    def refuse(_):
        raise error(PAUSED)

    monkeypatch.setattr(data.mssql_python, "connect", refuse)
    monkeypatch.setattr(data.time, "sleep", waited.append)
    with pytest.raises(mssql_python.Error) as caught:
        data.connect()
    assert not waited and "do not need to sign in" in data.explain(caught.value)
