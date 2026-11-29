"""공개 승인 게이트 검증: 승인 전에는 접속 코드 없이 열리지 않는다"""

import json
import os
import tempfile

from release import access_decision, load_release

NO, YES = {"approved": False}, {"approved": True}

# 승인 전
assert access_decision(NO, None, "", False) == "blocked"            # 코드도 로컬 시험 설정도 없음 -> 차단
assert access_decision(NO, None, "아무거나", False) == "blocked"
assert access_decision(NO, None, "", True) == "ok_preview"          # 로컬 시험 실행
assert access_decision(NO, "코드", "", False) == "need_code"
assert access_decision(NO, "코드", "틀림", False) == "need_code"
assert access_decision(NO, "코드", "코드", False) == "ok_preview"
assert access_decision(NO, "코드", "코드", True) == "ok_preview"
# 승인 후
assert access_decision(YES, None, "", False) == "ok"
assert access_decision(YES, "코드", "", False) == "ok"
# 'true' 문자열, 1, 빈 값 같은 애매한 값은 승인으로 보지 않는다
for bad in ("true", "True", 1, "yes", None, [], {}):
    assert access_decision({"approved": bad}, None, "", False) == "blocked", bad
assert access_decision({}, None, "", False) == "blocked"

# release.json이 없거나 깨져 있으면 미승인으로 처리
assert load_release("/no/such/file.json") == {"approved": False}
with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
    f.write("{ 깨진 JSON")
try:
    assert load_release(f.name) == {"approved": False}
finally:
    os.unlink(f.name)

# 저장소의 release.json은 항상 불리언 approved를 가진다 (승인 전에는 false)
cur = load_release()
assert isinstance(cur.get("approved"), bool)

print("모든 테스트 통과")
