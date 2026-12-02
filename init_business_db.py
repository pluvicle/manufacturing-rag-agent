import argparse
from contextlib import closing
from pathlib import Path
import sqlite3

from sql_reference import REFERENCE_QUERIES


ROOT = Path(__file__).resolve().parent
SCHEMA = ROOT / "business_fixture.sql"
DATABASE = ROOT / "business.sqlite3"


def initialize(database: Path) -> None:
    fixture = SCHEMA.read_text(encoding="utf-8")
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute(
            "SELECT name FROM sqlite_schema WHERE type = 'table'"
        ).fetchall()
        if existing:
            return
        statement = ""
        for line in fixture.splitlines(keepends=True):
            statement += line
            if sqlite3.complete_statement(statement):
                connection.execute(statement)
                statement = ""
        if statement.strip():
            raise ValueError("模拟数据库 SQL 文件包含未结束的语句")


def verify(database: Path) -> None:
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise ValueError(f"发现外键违规：{violations}")
        for question, query, parameters, expected in REFERENCE_QUERIES:
            actual = connection.execute(query, parameters).fetchall()
            if actual != expected:
                raise ValueError(f"{question} 预期 {expected}，实际 {actual}")
            print(f"通过 | {question} {actual}")
    print(f"{len(REFERENCE_QUERIES)} 条固定 SQL 基准全部通过")


def main() -> None:
    parser = argparse.ArgumentParser(description="初始化并验收模拟制造业 SQLite 数据库")
    parser.add_argument("--db", type=Path, default=DATABASE)
    args = parser.parse_args()
    initialize(args.db)
    verify(args.db)


if __name__ == "__main__":
    main()
