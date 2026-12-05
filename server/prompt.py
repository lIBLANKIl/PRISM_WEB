"""익명화 모델 입력 프롬프트.

학습·평가에 쓴 프롬프트 함수를 학습 코드 저장소에서 직접 가져다 씁니다(손으로 옮기면 어긋나기 쉬움).
start.local.bat 의 PRISM_REPO 에 학습 코드 저장소 폴더를 지정하세요.

    from src.anonymization.student_prompts import build_student_anonymization_prompt

가져오지 못하면 자리 표시용 프롬프트로 동작하고, 화면 상단에 경고가 뜹니다.
"""

import os
import sys

# 화면에 보이는 속성 이름 → 학습 코드의 보호 속성 키 (src/anonymization/contract.py 의 PROTECTED_ATTRIBUTES)
ATTR_KEYS = {
    "나이": "age",
    "성별": "sex",
    "지역": "region",
    "학력": "education",
    "직업": "occupation",
    "고용 형태": "employment_status",
    "생활수준": "income_level",
    "혼인 상태": "relationship_status",
    "동거 가족": "living_arrangement",
}
ALL_ATTRIBUTES = list(ATTR_KEYS)

# '직접 선택'에서 숨기지 않은 속성에 붙이는 허용 범위 문구.
# TODO: 학습 데이터의 manual keep 값이 구체적 범위(예: "수도권")라면 그 형식에 맞춰 바꿔 주세요.
MANUAL_KEEP_SCOPE = "글의 목적에 필요한 핵심 의미만 가장 넓은 수준으로 허용"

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


def _keep(mode: str, hide: list[str]) -> dict[str, str] | None:
    """보존 모드별 keep 사전. 화면의 '직접 선택'은 숨길 속성을 고르므로 나머지를 허용 범위로 넘깁니다."""
    if mode != "manual":
        return None  # auto: 미제공(모델이 판단), all: 허용 없음
    return {ATTR_KEYS[a]: MANUAL_KEEP_SCOPE for a in ALL_ATTRIBUTES if a not in hide}


def build_messages(text: str, mode: str, hide: list[str]) -> list[dict]:
    keep = _keep(mode, hide)
    if _build is not None:
        prompt = _build(text, preservation_mode=mode, keep=keep)
        return [{"role": "user", "content": prompt}]

    # 자리 표시용 (학습 프롬프트를 가져오지 못했을 때만)
    scope = {"all": "없음", "manual": str(keep)}.get(mode, "자동 판정")
    return [{"role": "user", "content": f"보존 모드: {mode}\n허용 범위: {scope}\n\n원문:\n{text}"}]
