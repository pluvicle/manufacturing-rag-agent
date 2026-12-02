import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import APIError, OpenAI


def check_tool_call(client: OpenAI, model: str) -> int:
    messages = [{"role": "user", "content": "请调用设备状态查询工具检查 E17，并原样输出查询结果中的 status。"}]
    tools = [{
        "type": "function",
        "function": {
            "name": "get_equipment_status",
            "description": "查询模拟设备的状态",
            "parameters": {
                "type": "object",
                "properties": {"equipment_id": {"type": "string"}},
                "required": ["equipment_id"],
            },
        },
    }]
    response = client.chat.completions.create(
        model=model, messages=messages, tools=tools, max_tokens=512,
    )
    message = response.choices[0].message if response.choices else None
    calls = message.tool_calls if message else None
    if not calls or len(calls) != 1:
        print("预期 Gemini 返回一次设备状态查询。")
        return 1

    call = calls[0]
    if call.type != "function" or call.function.name != "get_equipment_status":
        print("Gemini 选错了查询工具。")
        return 1
    if json.loads(call.function.arguments) != {"equipment_id": "E17"}:
        print("Gemini 返回了错误的设备查询参数。")
        return 1
    print("get_equipment_status(equipment_id=E17)")

    messages.append(message.model_dump(exclude_none=True))
    messages.append({
        "role": "tool",
        "tool_call_id": call.id,
        "content": json.dumps({"status": "MAINTENANCE_CONFIRMED"}),
    })
    result = client.chat.completions.create(
        model=model, messages=messages, tools=tools, tool_choice="none", max_tokens=512,
    )
    content = result.choices[0].message.content if result.choices else None
    if not content or "MAINTENANCE_CONFIRMED" not in content:
        print("Gemini 未在最终回复中使用设备状态。")
        return 1
    print("Gemini 已使用模拟工具返回的设备状态。")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="检查 Gemini 文本回复与工具调用")
    parser.add_argument("--tool", action="store_true", help="执行模拟设备查询")
    args = parser.parse_args()
    load_dotenv(Path(__file__).with_name(".env"))
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        print("请在项目根目录的 .env 中填写 GEMINI_API_KEY。")
        return 2

    try:
        with OpenAI(
            api_key=key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            timeout=20.0,
            max_retries=0,
        ) as client:
            model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
            if args.tool:
                return check_tool_call(client, model)
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": "请只回复 OK。"}],
                max_tokens=256,
            )
    except APIError as error:
        status = getattr(error, "status_code", None)
        print(f"Gemini 请求失败 ({type(error).__name__}, HTTP {status})")
        return 1

    answer = response.choices[0].message.content if response.choices else None
    if not answer or not answer.strip():
        print("Gemini 返回了空内容。")
        return 1

    print(f"{response.model}: {answer.strip()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
