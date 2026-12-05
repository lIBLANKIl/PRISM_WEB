"""익명화 모델 입력 프롬프트.

TODO: 학습에 쓴 익명화 SFT 프롬프트 형식과 글자 단위로 맞춰 주세요.
학습 때와 프롬프트가 다르면 성능이 떨어집니다. 아래는 학습 데이터의 입력 구성
(익명화 지시문 + 본문 + 보존 모드(auto·manual·all)와 허용 범위)을 따른 자리 표시용입니다.

화면의 '직접 선택'은 사용자가 *숨길* 속성을 고르고, 학습 형식의 manual은 *남길* 범위를 받으므로
여기서 남길 속성 = 전체 − 숨길 속성으로 뒤집어 넘깁니다.
"""

ALL_ATTRIBUTES = ["나이", "성별", "지역", "학력", "직업", "고용 형태", "소득", "혼인", "거주 형태"]

SYSTEM = (
    "당신은 한국어 글의 익명화 도우미입니다. "
    "글의 사건, 조건, 인과 관계, 말투는 유지하고 원문에 없는 사실은 추가하지 마세요. "
    "개인 속성을 추론하게 하는 표현만 삭제하거나 더 넓은 표현으로 바꾸고, 고친 본문만 출력하세요."
)


def build_messages(text: str, mode: str, hide: list[str]) -> list[dict]:
    if mode == "all":
        scope = "[보존 모드] all\n[허용 범위] 없음 (모든 보호 속성을 가린다)"
    elif mode == "manual":
        keep = [a for a in ALL_ATTRIBUTES if a not in hide]
        scope = f"[보존 모드] manual\n[허용 범위] {', '.join(keep) if keep else '없음'}"
    else:
        scope = "[보존 모드] auto\n[허용 범위] 지정하지 않음 (글의 목적에 필요한 범위를 스스로 판단)"
    user = f"{scope}\n[본문]\n{text}"
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]
