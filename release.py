"""공개 승인 게이트: 세법 검증과 사용자 승인 전에는 앱이 일반 방문자에게 열리지 않게 한다.

판정 결과
  ok          승인 완료(release.json의 approved=true)
  ok_preview  승인 전이지만 접속 코드 확인 완료 또는 로컬 시험 실행(ALLOW_LOCAL_PREVIEW=1)
  need_code   승인 전이고 접속 코드가 필요함
  blocked     승인 전이고 접속 코드도 로컬 시험 설정도 없음 -> 계산 화면을 열지 않음
"""

import hmac
import json
from pathlib import Path

RELEASE_FILE = Path(__file__).with_name("release.json")


def load_release(path=RELEASE_FILE):
    """release.json을 읽는다. 읽지 못하면 '미승인'으로 본다(안전한 쪽)."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {"approved": False}
    except (OSError, json.JSONDecodeError):
        return {"approved": False}


def access_decision(release, secret_code, entered_code, allow_local):
    """접속 허용 여부를 정한다. approved는 JSON의 true(불리언)일 때만 승인으로 본다."""
    if release.get("approved") is True:
        return "ok"
    if secret_code:
        if entered_code and hmac.compare_digest(str(entered_code).encode("utf-8"), str(secret_code).encode("utf-8")):
            return "ok_preview"
        return "need_code"
    if allow_local:
        return "ok_preview"
    return "blocked"
