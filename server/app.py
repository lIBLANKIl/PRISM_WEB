"""PRISM 웹 서버.

GPU가 있는 PC에서 실행합니다. 이 서버 하나가 웹 화면(server/web)과 익명화 API를 함께 제공하고,
추론은 transformers + PEFT로 직접 합니다(engine.py). 쓸 모델은 server/models.json에 적습니다.
입력 본문은 메모리에서만 다루며 파일이나 로그에 남기지 않습니다.

실행: start.bat  →  브라우저에서 http://localhost:8000
"""

import json
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import prompt
from engine import Engine

HERE = Path(__file__).parent
WEB_DIR = HERE / "web"  # npm run build 결과물
CONFIG = HERE / "models.json"

# utf-8-sig: Windows PowerShell이 붙이는 BOM이 있어도 읽힘
config = json.loads(CONFIG.read_text(encoding="utf-8-sig")) if CONFIG.exists() else {"models": []}
engine = Engine(config["models"])
DEFAULT = config.get("default") or (config["models"][0]["id"] if config["models"] else None)

app = FastAPI(title="PRISM")


@app.on_event("startup")
def preload():
    if DEFAULT:
        threading.Thread(target=engine.load, args=(DEFAULT,), daemon=True).start()


class AnonymizeIn(BaseModel):
    text: str = Field(min_length=1, max_length=8000)
    mode: Literal["auto", "manual", "all"] = "auto"
    hide: list[str] = []  # mode=manual일 때 사용자가 고른 숨길 속성
    model: str | None = None


class LoadIn(BaseModel):
    model: str


@app.get("/api/models")
def models():
    return {
        "models": [{"id": m["id"], "label": m.get("label", m["id"])} for m in config["models"]],
        "default": DEFAULT,
        "prompt": prompt.PROMPT_SOURCE,
        **engine.state,
    }


@app.post("/api/load")
def load(body: LoadIn):
    if body.model not in engine.models:
        raise HTTPException(404, "없는 모델입니다")
    threading.Thread(target=engine.load, args=(body.model,), daemon=True).start()
    return {"ok": True}


def sse(obj: dict) -> str:
    return f"data: {json.dumps(obj, ensure_ascii=False)}\n\n"


@app.post("/api/anonymize")
def anonymize(body: AnonymizeIn):
    model_id = body.model or DEFAULT
    if model_id not in engine.models:
        raise HTTPException(404, "server/models.json에 모델이 없습니다")
    def gen():
        started = False
        try:
            messages = prompt.build_messages(body.text, body.mode, body.hide)
            for piece in engine.generate(model_id, messages):
                if not started:  # 앞쪽 공백·줄바꿈 제거
                    piece = piece.lstrip()
                    started = bool(piece)
                if piece:
                    yield sse({"type": "token", "text": piece})
            yield sse({"type": "done"})
        except Exception as e:  # noqa: BLE001
            yield sse({"type": "error", "message": f"생성 실패: {type(e).__name__}: {e}"})

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


# 웹 화면: API 라우트 뒤에 마운트해야 /api 요청을 가로채지 않음
if WEB_DIR.is_dir():
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
