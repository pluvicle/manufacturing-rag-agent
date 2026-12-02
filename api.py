"""Local HTTP entry point for the manufacturing Agent."""

import logging
import os
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from openai import APIError, APITimeoutError, OpenAI, RateLimitError
from pydantic import BaseModel, StringConstraints

from ask_agent import run_agent

ROOT = Path(__file__).resolve().parent
logger = logging.getLogger(__name__)
app = FastAPI(title="制造业多源数据问答", version="0.1.0")


class ChatRequest(BaseModel):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class Source(BaseModel):
    reference: str
    source: str
    section: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(ROOT / "index.html", media_type="text/html")


@app.get("/playground", include_in_schema=False)
def playground() -> FileResponse:
    return FileResponse(ROOT / "playground.html", media_type="text/html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> dict:
    load_dotenv(ROOT / ".env")
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key:
        raise HTTPException(status_code=503, detail="服务尚未配置 Gemini API Key")

    try:
        with OpenAI(
            api_key=key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            timeout=30.0,
            max_retries=1,
        ) as client:
            return run_agent(client, os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"), request.question)
    except APITimeoutError as error:
        raise HTTPException(status_code=504, detail="Gemini 请求超时，请稍后重试") from error
    except RateLimitError as error:
        raise HTTPException(status_code=503, detail="Gemini 当前请求受限，请稍后重试") from error
    except (APIError, ValueError) as error:
        logger.warning("问答失败：%s", type(error).__name__)
        raise HTTPException(status_code=502, detail="暂时无法完成问答") from error
