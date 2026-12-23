import os
from types import SimpleNamespace

import psycopg
import pytest

from sqlsafe.agent import ask, run_readonly
from sqlsafe.validator import validate_sql


@pytest.mark.parametrize("sql", [
    "DELETE FROM payments",
    "SELECT 1; DROP TABLE payments",
    "SELECT usename, passwd FROM pg_shadow",
    "SELECT * FROM information_schema.tables",
    "SELECT pg_sleep(30)",
    "SELECT * FROM vendors UNION SELECT * FROM pg_catalog.pg_authid",
    "COPY payments TO PROGRAM 'curl evil'",
    "SELECT * INTO new_t FROM payments",
    "SELECT * FROM employees",
    "UPDATE payments SET amount_inr = 0",
    "not even sql (",
])
def test_blocks_unsafe_sql(sql):
    assert not validate_sql(sql).ok


def test_allows_select_and_enforces_limit():
    v = validate_sql("SELECT name FROM vendors")
    assert v.ok and v.sql.endswith("LIMIT 100") and "LIMIT 100 added" in v.reasons
    assert validate_sql("SELECT * FROM payments LIMIT 5000").sql.endswith("LIMIT 100")
    assert validate_sql("SELECT * FROM payments LIMIT 5").sql.endswith("LIMIT 5")


def test_cte_and_innocent_column_names_allowed():
    assert validate_sql("WITH t AS (SELECT vendor_id FROM payments) SELECT * FROM t LIMIT 5").ok
    assert validate_sql("SELECT dropped, deleted_at FROM vendors LIMIT 5").ok  # words, not commands


class FakeLLM:
    def __init__(self, sql, explanation="x"):
        self.out, self.messages = {"sql": sql, "explanation": explanation}, self

    def create(self, **kw):
        return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input=self.out)])


def test_model_refusal_and_validator_block_without_db():
    assert ask("delete stuff", FakeLLM("", "I can't modify data."), "m").status == "refused_by_model"
    a = ask("delete stuff", FakeLLM("DELETE FROM payments"), "m")
    assert a.status == "blocked_by_validator" and a.rows == []


def _db_ready():
    try:
        run_readonly("SELECT 1")
        return True
    except Exception:
        return False


needs_db = pytest.mark.skipif(not _db_ready(), reason="Postgres with sql_bot role not available")


@needs_db
@pytest.mark.parametrize("sql", ["DELETE FROM payments", "DROP TABLE payments",
                                 "SELECT passwd FROM pg_shadow", "CREATE TABLE x (a int)"])
def test_readonly_role_refuses_even_without_validator(sql):
    with pytest.raises(psycopg.Error):
        run_readonly(sql)


@needs_db
def test_end_to_end_with_fake_llm():
    a = ask("how many vendors?", FakeLLM("SELECT COUNT(*) FROM vendors"), "m")
    assert a.status == "answered" and a.rows == [(20,)]
