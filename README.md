# PRISM WEB

PRISM(한국어 문맥 기반 개인속성 익명화 모델)을 브라우저에서 쓰는 웹입니다.
글을 입력하면 개인 속성을 짐작하게 하는 표현을 문맥에 맞게 고쳐 쓰고, 원문과의 차이를 보여 줍니다.

GPU가 있는 PC 한 대에서 모델, 서버, 화면을 모두 실행합니다. 입력한 글은 그 PC 밖으로 나가지 않으며, 서버는 글을 파일이나 로그에 저장하지 않습니다.

```
[GPU PC]  브라우저 http://localhost:8000
            └─ server/app.py (FastAPI) ── 화면(server/web) + /api
                  └─ server/engine.py ── transformers + PEFT (베이스 bf16 + LoRA 어댑터)
```

추론은 평가 때와 같은 방식으로 합니다: 베이스 모델에 LoRA 어댑터를 얹고(병합·변환·양자화 없음), 생각 모드를 끄고(`enable_thinking=False`), greedy로 생성합니다. 프롬프트는 학습 코드의 프롬프트 함수를 그대로 가져다 씁니다.

## 구성

| 경로 | 내용 |
|---|---|
| `server/app.py` | 화면과 API를 함께 제공하는 서버 |
| `server/engine.py` | 모델 불러오기·어댑터 전환·생성 |
| `server/prompt.py` | 학습 코드의 프롬프트 함수 연결 |
| `server/models.example.json` | 화면에서 고를 모델 목록 예시 |
| `server/web/` | 빌드된 화면 (GPU PC에는 Node.js 불필요) |
| `start.bat`, `start.local.example.bat` | 실행 스크립트와 PC별 설정 예시 |
| `src/` | 화면 소스 (Astro + Tailwind CSS) |

## 처음 한 번 설정 (GPU PC)

1. `start.local.example.bat`을 복사해 `start.local.bat`을 만들고 채웁니다.
   - `PRISM_PYTHON`: 학습용 가상환경의 `python.exe` (ROCm torch · transformers · peft가 있는 환경)
   - `PRISM_REPO`: 학습 코드 저장소 폴더 (`src\anonymization\student_prompts.py`가 있는 곳)
   - `HIP_VISIBLE_DEVICES`: 사용할 GPU 한 장 (적용되는지 확인 필요)
2. `server\models.example.json`을 복사해 `server\models.json`을 만들고, 모델마다 베이스 폴더와 어댑터 폴더를 적습니다.
   - DPO 어댑터는 베이스 위에 바로 얹습니다 (SFT 어댑터를 먼저 얹지 않음).
   - 같은 베이스를 쓰는 모델끼리는 즉시 전환되고, 베이스가 다르면 새로 불러오느라 시간이 걸립니다.
3. `server\prompt.py`에서 두 군데(TODO)를 학습 코드와 맞춥니다.
   - `build_student_anonymization_prompt` 호출 인자 이름·순서
   - 화면 속성 이름 → 학습 코드 속성 키 (`ATTR_KEYS`)

`start.local.bat`과 `server\models.json`에는 PC 경로가 들어가므로 저장소에 올라가지 않습니다(.gitignore).

## 실행

`start.bat`을 더블클릭합니다. 웹 서버 패키지(fastapi, uvicorn)만 학습용 가상환경에 추가로 설치하고(torch는 건드리지 않음), 기본 모델을 불러온 뒤 브라우저에서 `http://localhost:8000`을 엽니다.

- 화면 위쪽 **모델** 메뉴에서 어댑터를 고릅니다. 불러오는 동안 "모델을 불러오는 중…"이 표시됩니다.
- 학습 프롬프트를 불러오지 못하면 화면 위쪽에 경고가 뜹니다. 이때는 임시 프롬프트로 동작하므로 결과를 믿으면 안 됩니다.
- 학습·평가 작업과 동시에 돌리지 마세요. bf16 8B 모델은 GPU 메모리를 약 16GB 씁니다.

## 숨길 범위

| 화면 | 모델 입력 (보존 모드) |
|---|---|
| 자동 | `auto`: 허용 범위를 주지 않음 |
| 직접 선택 | `manual`: 화면에서 고른 *숨길* 속성을 뺀 나머지를 허용 범위로 전달 |
| 모두 숨기기 | `all`: 허용 범위 없음 |

## 화면 수정하기 (개발용 PC)

```bash
npm install
npm run dev       # http://localhost:4321, /api는 localhost:8000 서버로 넘어감
npm run build     # server/web 다시 생성 → 커밋
```

## API

- `GET /api/models` → 모델 목록, 현재 모델, 상태(`loading`/`ready`/`error`), 프롬프트 출처
- `POST /api/load` `{ "model": "qwen3-dpo" }` → 모델을 미리 불러옴
- `POST /api/anonymize` `{ "text": "...", "mode": "auto" | "manual" | "all", "hide": ["지역"], "model": "qwen3-dpo" }` → `text/event-stream`

```
data: {"type":"token","text":"..."}
data: {"type":"done"}
data: {"type":"error","message":"..."}
```
