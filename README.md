# PRISM WEB

PRISM(한국어 문맥 기반 개인속성 익명화 모델)을 브라우저에서 쓰는 웹입니다.
글을 입력하면 개인 속성을 짐작하게 하는 표현을 문맥에 맞게 고쳐 쓰고, 원문과의 차이를 보여 줍니다.

GPU가 있는 PC 한 대에서 모델, 서버, 화면을 모두 실행하는 구조입니다. 입력한 글은 그 PC 밖으로 나가지 않으며, 서버는 글을 파일이나 로그에 저장하지 않습니다.

```
[GPU PC]  브라우저 http://localhost:8000
            └─ server/app.py (FastAPI) ── 화면(server/web) + /api/anonymize
                  └─ Ollama (localhost:11434) ── PRISM 익명화 모델
```

## 구성

| 경로 | 내용 |
|---|---|
| `server/app.py` | 웹 화면과 익명화 API를 함께 제공하는 서버 |
| `server/prompt.py` | 모델 입력 프롬프트 (**학습 형식과 맞춰야 함**) |
| `server/web/` | 빌드된 화면. 이미 포함되어 있어 GPU PC에는 Node.js가 필요 없음 |
| `src/` | 화면 소스 (Astro + Tailwind CSS) |
| `start.bat` | GPU PC에서 서버를 켜고 브라우저를 여는 스크립트 |

## GPU PC에서 처음 한 번 준비

1. **Ollama 설치**: [ollama.com](https://ollama.com)에서 Windows용을 설치합니다. 관리자 권한 없이 사용자 폴더에 설치됩니다. AMD GPU가 ROCm으로 잡히지 않으면 Vulkan으로 동작합니다.
2. **모델 등록**: 학습한 LoRA를 베이스 모델에 병합한 뒤 GGUF로 변환하고 양자화합니다(예: Q4_K_M, llama.cpp의 `convert_hf_to_gguf.py` + `llama-quantize`). 그다음 등록합니다.
   ```
   # Modelfile
   FROM ./prism-qwen3-8b-Q4_K_M.gguf
   ```
   ```
   ollama create prism-qwen3-8b -f Modelfile
   ```
3. **프롬프트 맞추기**: `server/prompt.py`를 학습에 쓴 익명화 SFT 프롬프트 형식과 똑같이 고칩니다.
4. **Python 확인**: 3.10 이상이 필요합니다.

## 실행

GPU PC에서 `start.bat`을 더블클릭합니다. 처음 실행할 때 가상환경과 패키지를 설치하고, 서버가 켜지면 브라우저에서 `http://localhost:8000`이 열립니다. 창을 닫으면 서버도 꺼집니다.

환경 변수(선택)

| 변수 | 기본값 | 설명 |
|---|---|---|
| `PRISM_LLM_MODEL` | `prism-qwen3-8b` | Ollama에 등록한 모델 이름 |
| `PRISM_LLM_BASE_URL` | `http://localhost:11434/v1` | OpenAI 호환 추론 서버 주소 |
| `PRISM_NO_THINK` | `1` | Qwen3 생각 모드 끄기(`/no_think` 덧붙임). 학습 템플릿과 다르면 `0` |
| `PRISM_TEMPERATURE` | `0.2` | |
| `PRISM_MAX_TOKENS` | `1024` | |

## 숨길 범위

| 화면 | 모델 입력 (보존 모드) |
|---|---|
| 자동 | `auto`: 글의 목적에 필요한 범위를 모델이 판단 |
| 직접 선택 | `manual`: 화면에서 고른 *숨길* 속성을 뺀 나머지를 허용 범위로 전달 |
| 모두 숨기기 | `all`: 9개 보호 속성을 모두 가림 |

## 화면 수정하기 (개발용 PC)

```bash
npm install
npm run dev       # http://localhost:4321, /api는 localhost:8000 서버로 넘어감
npm run build     # server/web 다시 생성 → 커밋
```

## API

`POST /api/anonymize` `{ "text": "...", "mode": "auto" | "manual" | "all", "hide": ["지역", "직업"] }` → `text/event-stream`

```
data: {"type":"token","text":"..."}
data: {"type":"done", ...}
data: {"type":"error","message":"..."}
```

`GET /api/health` → `{ "ok": true, "model": "prism-qwen3-8b" }`
