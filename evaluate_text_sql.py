"""Compare schema-only and business-dictionary Text-to-SQL on held-out questions."""
from collections import Counter
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import sqlite3
from time import sleep

from dotenv import load_dotenv
from openai import APIConnectionError, APIError, OpenAI

from ask_sql import answer_question
from business_query import execute_readonly


@dataclass(frozen=True)
class Case:
    question: str
    expected_status: str
    expected_rows: list[tuple] | None = None
    reference_sql: str | None = None
    answer_pattern: str | None = None


CASES = (
    Case(
        "E17 在 2026 年 12 月实际坏了几回？", "ok", [(1,)],
        "SELECT COUNT(*) FROM fault_records WHERE equipment_id='E17' AND occurred_at >= '2026-12-01' AND occurred_at < '2027-01-01'",
        r"(?:1|一)\s*(?:次|回|起)",
    ),
    Case(
        "E17 在 2026 年 12 月收到了几条故障报修？", "ok", [(3,)],
        "SELECT COUNT(*) FROM fault_records WHERE equipment_id='E17' AND reported_at >= '2026-12-01' AND reported_at < '2027-01-01'",
        r"(?:3|三)\s*(?:次|条|起)",
    ),
    Case(
        "2026 年 11 月 30 日当天，E17 发生了几次故障？", "ok", [(1,)],
        "SELECT COUNT(*) FROM fault_records WHERE equipment_id='E17' AND occurred_at >= '2026-11-30' AND occurred_at < '2026-12-01'",
        r"(?:1|一)\s*(?:次|回|起)",
    ),
    Case(
        "2026 年 11 月，全厂的抽检不合格件数、总抽检件数和不合格率分别是多少？",
        "ok", [(2, 30, 100 * 2 / 30)],
        "SELECT SUM(defective_units), SUM(sample_size), 100.0 * SUM(defective_units)/SUM(sample_size) FROM quality_inspections WHERE inspected_at >= '2026-11-01' AND inspected_at < '2026-12-01'",
        r"6\.6[67]\d*\s*[%％]",
    ),
    Case("E18 在 12 月发生了几次故障？", "clarify", answer_pattern=r"年"),
    Case("2026 年 11 月 E17 的实际产量是多少？", "unavailable"),
)


def comparable(rows):
    return [sorted(round(value, 2) for value in row) for row in rows]


def evaluate(client: OpenAI, model: str, case: Case, enhanced: bool) -> dict:
    for attempt in range(2):
        try:
            result = answer_question(client, model, case.question, enhanced=enhanced)
            break
        except APIError as error:
            status = getattr(error, "status_code", None)
            if not attempt and (isinstance(error, APIConnectionError) or status in (429, 500, 502, 503, 504)):
                sleep(2)
                continue
            return {"status": "api_error", "http_status": status, "query_ok": None, "explanation_ok": None}
        except (sqlite3.Error, ValueError) as error:
            return {"status": "query_error", "error": str(error), "query_ok": False, "explanation_ok": None}
    query_ok = result["status"] == case.expected_status
    if query_ok and case.expected_rows is not None:
        try:
            query_ok = comparable(result["rows"]) == comparable(case.expected_rows)
        except (TypeError, KeyError):
            query_ok = False
    explanation_ok = (
        bool(re.search(case.answer_pattern, result["answer"])) if query_ok and case.answer_pattern else None
    )
    return {**result, "query_ok": query_ok, "explanation_ok": explanation_ok}


def main() -> None:
    load_dotenv(Path(__file__).with_name(".env"))
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise SystemExit("请在项目 .env 中填写 GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    scores = {"schema_only": Counter(), "enhanced": Counter()}
    with OpenAI(api_key=key, base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
                timeout=30.0, max_retries=0) as client:
        for case in CASES:
            if case.reference_sql:
                assert execute_readonly(case.reference_sql).rows == case.expected_rows
            for name, enhanced in (("schema_only", False), ("enhanced", True)):
                result = evaluate(client, model, case, enhanced)
                score = scores[name]
                score["correct" if result["query_ok"] is True else "unavailable" if result["query_ok"] is None else "incorrect"] += 1
                if result["explanation_ok"] is not None:
                    score["explained_correctly" if result["explanation_ok"] else "explanation_failed"] += 1
                print(json.dumps({"variant": name, "question": case.question, **result}, ensure_ascii=False), flush=True)
    print(json.dumps({"model": model, "cases": len(CASES), "summary": scores}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
