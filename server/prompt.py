"""익명화 모델 입력 프롬프트.

학습·평가에 쓴 프롬프트 함수를 학습 코드 저장소에서 직접 가져다 씁니다(손으로 옮기면 어긋나기 쉬움).
start.local.bat 의 PRISM_REPO 에 학습 코드 저장소 폴더를 지정하세요.

    from src.anonymization.student_prompts import build_student_anonymization_prompt

가져오지 못하면 자리 표시용 프롬프트로 동작하고, 화면 상단에 경고가 뜹니다.
"""

import os
import sys

ALL_ATTRIBUTES = ["나이", "성별", "지역", "학력", "직업", "고용 형태", "소득", "혼인", "거주 형태"]

# TODO: 화면의 속성 이름 → 학습 코드가 쓰는 속성 키. 학습 코드의 키 이름으로 바꿔 주세요.
ATTR_KEYS = {a: a for a in ALL_ATTRIBUTES}

PROMPT_SOURCE = "fallback"
_build = None
_repo = os.getenv("PRISM_REPO")
if _repo:
    sys.path.insert(0, _repo)
    try:
        from src.anonymization.student_prompts import build_student_anonymization_prompt as _build  # type: ignore

        PROMPT_SOURCE = "prism-student-prompt-v1"
    except Exception as e:  # noqa: BLE001
        PROMPT_SOURCE = f"fallback ({type(e).__name__}: {e})"


def _allowed(mode: str, hide: list[str]) -> list[str] | None:
    """보존 모드별 허용 속성. 화면의 '직접 선택'은 숨길 속성을 고르므로 나머지를 허용 범위로 넘깁니다."""
    if mode == "all":
        return []
    if mode == "manual":
        return [ATTR_KEYS[a] for a in ALL_ATTRIBUTES if a not in hide]
    return None  # auto: 범위를 주지 않음


def build_messages(text: str, mode: str, hide: list[str]) -> list[dict]:
    allowed = _allowed(mode, hide)
    if _build is not None:
        # TODO: 인자 이름·순서를 build_student_anonymization_prompt 정의와 맞춰 주세요.
        out = _build(text, mode, allowed)
        if isinstance(out, str):
            return [{"role": "user", "content": out}]
        return list(out)  # 이미 messages(list of dict)를 돌려주는 경우

    # 자리 표시용 (학습 프롬프트를 가져오지 못했을 때만)
    scope = {
        "all": "[보존 모드] all\n[허용 범위] 없음",
        "manual": f"[보존 모드] manual\n[허용 범위] {', '.join(allowed or []) or '없음'}",
    }.get(mode, "[보존 모드] auto")
    return [
        {"role": "system", "content": "한국어 글에서 개인 속성을 추론하게 하는 표현만 고쳐 쓰고, 고친 본문만 출력하세요."},
        {"role": "user", "content": f"{scope}\n[본문]\n{text}"},
    ]
