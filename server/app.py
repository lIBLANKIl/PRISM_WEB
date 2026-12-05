"""PRISM 웹 서버.

GPU가 있는 PC에서 실행합니다. 이 서버 하나가 웹 화면(server/web)과 익명화 API를 함께 제공하고,
추론은 같은 PC의 OpenAI 호환 서버(Ollama, llama.cpp server 등)에 맡깁니다.
입력 본문은 메모리에서만 다루며 파일이나 로그에 남기지 않습니다.

실행:  python -m uvicorn app:app --host 127.0.0.1 --port 8000   →  브라우저에서 http://localhost:8000
"""

import json
import os
import time
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from typing import Literal

from pydantic import BaseModel, Field

from prompt import build_messages

LLM_BASE_URL = os.getenv("PRISM_LLM_BASE_URL", "http://localhost:11434/v1")  # Ollama 기본값
LLM_MODEL = os.getenv("PRISM_LLM_MODEL", "prism-qwen3-8b")
LLM_API_KEY = os.getenv("PRISM_LLM_API_KEY", "local")
MAX_TOKENS = int(os.getenv("PRISM_MAX_TOKENS", "1024"))
TEMPERATURE = float(os.getenv("PRISM_TEMPERATURE", "0.2"))
# Qwen3는 사용자 메시지 끝의 /no_think 로 생각 모드를 끌 수 있음. 학습한 템플릿과 다르면 0으로.
NO_THINK = os.getenv("PRISM_NO_THINK", "1") == "1"
WEB_DIR = Path(__file__).parent / "web"  # npm run build 결과물

app = FastAPI(title="PRISM")


class AnonymizeIn(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    mode: Literal["auto", "manual", "all"] = "auto"
    hide: list[str] = []  # mode=manual일 때 사용자가 고른 숨길 속성


@app.get("/api/health")
async def health():
    return {"ok": True, "model": LLM_MODEL}


def sse(obj: dict) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


class ThinkFilter:
    """스트림에서 <think>...</think> 블록을 걸러 냄."""

    def __init__(self):
        self.buf = ""
        self.in_think = False

    def feed(self, s: str) -> str:
        self.buf += s
        out = ""
        while True:
            if self.in_think:
                end = self.buf.find("</think>")
                if end < 0:
                    self.buf = self.buf[-8:]  # 닫는 태그가 잘려 들어올 수 있음
                    return out
                self.buf = self.buf[end + len("</think>"):]
                self.in_think = False
            start = self.buf.find("<think>")
            if start < 0:
                # 여는 태그 일부가 끝에 걸려 있을 수 있으니 7글자는 보류
                keep = 0
                for k in range(1, min(7, len(self.buf) + 1)):
                    if "<think>".startswith(self.buf[-k:]):
                        keep = k
                out += self.buf[: len(self.buf) - keep]
                self.buf = self.buf[len(self.buf) - keep:]
                return out
            out += self.buf[:start]
            self.buf = self.buf[start + len("<think>"):]
            self.in_think = True

    def flush(self) -> str:
        rest = "" if self.in_think else self.buf
        self.buf = ""
        return rest


@app.post("/api/anonymize")
async def anonymize(body: AnonymizeIn):
    messages = build_messages(body.text, body.mode, body.hide)
    if NO_THINK:
        messages[-1]["content"] += " /no_think"

    async def gen():
        t0 = time.perf_counter()
        t_first = None
        tokens = 0
        filt = ThinkFilter()
        started = False
        payload = {
            "model": LLM_MODEL,
            "messages": messages,
            "stream": True,
            "temperature": TEMPERATURE,
            "max_tokens": MAX_TOKENS,
        }
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(120, connect=5)) as client:
                async with client.stream(
                    "POST",
                    f"{LLM_BASE_URL}/chat/completions",
                    json=payload,
                    headers={"Authorization": f"Bearer {LLM_API_KEY}"},
                ) as r:
                    if r.status_code != 200:
                        yield sse({"type": "error", "message": f"추론 서버 오류 ({r.status_code})"})
                        return
                    async for line in r.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            break
                        try:
                            delta = json.loads(data)["choices"][0]["delta"].get("content") or ""
                        except (KeyError, IndexError, json.JSONDecodeError):
                            continue
                        if not delta:
                            continue
                        tokens += 1  # 스트림 청크 1개 ≈ 토큰 1개 (Ollama·llama.cpp 기준 근사)
                        if t_first is None:
                            t_first = time.perf_counter()
                        text = filt.feed(delta)
                        if not started:  # 생각 블록 뒤 앞쪽 공백·줄바꿈 제거
                            text = text.lstrip()
                            started = bool(text)
                        if text:
                            yield sse({"type": "token", "text": text})
            rest = filt.flush()
            if rest:
                yield sse({"type": "token", "text": rest})
            t_end = time.perf_counter()
            yield sse({
                "type": "done",
                "ttft": (t_first or t_end) - t0,
                "tokens": tokens,
                "seconds": t_end - (t_first or t0),
            })
        except httpx.HTTPError:
            yield sse({"type": "error", "message": "추론 서버에 연결할 수 없습니다 (PRISM_LLM_BASE_URL 확인)"})

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


# 웹 화면: API 라우트 뒤에 마운트해야 /api 요청을 가로채지 않음
if WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
