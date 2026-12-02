from contextlib import closing
import sqlite3
from unittest.mock import Mock

import pytest

import business_query
from ask_sql import answer_question
from init_business_db import initialize
from sql_reference import REFERENCE_QUERIES


@pytest.fixture(scope="module")
def business_db(tmp_path_factory):
    path = tmp_path_factory.mktemp("business") / "fixture.sqlite3"
    initialize(path)
    initialize(path)
    return path


@pytest.mark.parametrize("_question, sql, params, expected", REFERENCE_QUERIES,
                         ids=["faults", "report-months", "category", "include-zero", "orders", "quality-rate", "no-inspections", "missing-equipment"])
def test_reference_sql(business_db, _question, sql, params, expected):
    with closing(sqlite3.connect(business_db.as_uri() + "?mode=ro", uri=True)) as connection:
        assert connection.execute(sql, params).fetchall() == expected


def test_generated_select_can_read_fixture(business_db, monkeypatch):
    monkeypatch.setattr(business_query, "DATABASE", business_db)
    assert business_query.execute_readonly("SELECT COUNT(*) FROM equipment").rows == [(4,)]


@pytest.mark.parametrize("sql", [
    "UPDATE equipment SET name = '测试'",
    "SELECT equipment_id FROM equipment; SELECT name FROM equipment",
    "SELECT missing_column FROM equipment",
    "SELECT name FROM sqlite_schema",
])
def test_generated_sql_guard(business_db, monkeypatch, sql):
    monkeypatch.setattr(business_query, "DATABASE", business_db)
    with pytest.raises((ValueError, sqlite3.Error)):
        business_query.execute_readonly(sql)


def test_ambiguous_month_asks_for_year_without_calling_gemini():
    client = Mock()
    assert answer_question(client, "offline", "E17 在 11 月发生几次故障？")["status"] == "clarify"
    client.chat.completions.create.assert_not_called()


@pytest.mark.parametrize("equipment_id, expected", [("E30", [(0,)]), ("UNKNOWN", [])])
def test_fault_count_distinguishes_zero_from_unknown(business_db, monkeypatch, equipment_id, expected):
    monkeypatch.setattr(business_query, "DATABASE", business_db)
    assert business_query.equipment_exists(equipment_id) is bool(expected)
    with closing(sqlite3.connect(business_db.as_uri() + "?mode=ro", uri=True)) as connection:
        rows = connection.execute(
            """SELECT COUNT(f.fault_id) FROM equipment AS e
            LEFT JOIN fault_records AS f ON f.equipment_id = e.equipment_id
                AND f.occurred_at >= '2026-11-01' AND f.occurred_at < '2026-12-01'
            WHERE e.equipment_id = ? GROUP BY e.equipment_id""",
            (equipment_id,),
        ).fetchall()
    assert rows == expected
