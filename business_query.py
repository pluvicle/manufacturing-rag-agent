from contextlib import closing
from dataclasses import dataclass
import sqlite3
from time import monotonic

import sqlglot
from sqlglot import exp
from sqlglot.errors import SqlglotError

from init_business_db import DATABASE

TABLES = ("equipment", "fault_records", "production_orders", "quality_inspections")
FUNCTIONS = frozenset("abs avg coalesce count date datetime ifnull length lower max min nullif round strftime substr substring sum total trim upper".split())
ROW_LIMIT = 50


@dataclass(frozen=True)
class QueryResult:
    columns: list[str]
    rows: list[tuple]
    truncated: bool


def connect_readonly():
    connection = sqlite3.connect(DATABASE.resolve().as_uri() + "?mode=ro", uri=True, timeout=2)
    connection.setconfig(sqlite3.SQLITE_DBCONFIG_DQS_DML, False)
    return connection


def equipment_exists(equipment_id: str) -> bool:
    with closing(connect_readonly()) as connection:
        return connection.execute(
            "SELECT 1 FROM equipment WHERE equipment_id = ?", (equipment_id,),
        ).fetchone() is not None


def execute_readonly(sql: str) -> QueryResult:
    if not sql.strip() or len(sql) > 4000:
        raise ValueError("查询为空或过长")
    try:
        statements = sqlglot.parse(sql, read="sqlite")
    except SqlglotError as error:
        raise ValueError("SQL 无法解析") from error
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise ValueError("只允许一条 SELECT 查询")
    tables = list(statements[0].find_all(exp.Table))
    if not tables or any(table.catalog or table.db or table.name.lower() not in TABLES for table in tables):
        raise ValueError("查询包含未开放的表")

    with closing(connect_readonly()) as connection:
        columns = {
            table: {row[0] for row in connection.execute(
                "SELECT name FROM pragma_table_info(?)", (table,),
            )}
            for table in TABLES
        }

        def authorize(action, first, second, database, _source):
            if action == sqlite3.SQLITE_SELECT:
                return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_READ and first in columns:
                if not second and database in (None, "main"):
                    return sqlite3.SQLITE_OK
                if database == "main" and second in columns[first]:
                    return sqlite3.SQLITE_OK
            if action == sqlite3.SQLITE_FUNCTION and second in FUNCTIONS:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY

        connection.set_authorizer(authorize)
        deadline = monotonic() + 2
        connection.set_progress_handler(lambda: int(monotonic() >= deadline), 1000)
        cursor = connection.execute(sql)
        rows = cursor.fetchmany(ROW_LIMIT + 1)
        return QueryResult([column[0] for column in cursor.description], rows[:ROW_LIMIT], len(rows) > ROW_LIMIT)
