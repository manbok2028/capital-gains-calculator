"""모든 검증을 한 번에 실행한다: python3 run_all_tests.py  (실패가 하나라도 있으면 종료 코드 1)"""

import subprocess
import sys

TESTS = [
    ("엔진: 세율표·누진세", "test_core.py"),
    ("엔진: 입력·기간", "test_inputs.py"),
    ("엔진: 1세대 1주택 비과세", "test_exemption.py"),
    ("엔진: 과세표준", "test_tax_base.py"),
    ("엔진: 일시적 2주택", "test_temporary_two.py"),
    ("엔진: 동거봉양·혼인 합가", "test_merged_household.py"),
    ("엔진: 다주택 중과", "test_surcharge.py"),
    ("엔진: 검증 사례 52건 (손계산 기대값)", "run_cases.py"),
    ("웹: 화면 입력 변환 (검증 사례 전체를 화면 경로로 재계산)", "test_webform.py"),
    ("웹: 경계값·무작위 3,000건 불변식", "test_boundaries.py"),
    ("웹: 공개 승인 게이트", "test_release.py"),
    ("웹: 개인정보 정적 점검", "test_privacy.py"),
    ("웹: 화면 동작 (Streamlit AppTest)", "test_app_ui.py"),
]

failed = []
for title, script in TESTS:
    p = subprocess.run([sys.executable, script], capture_output=True, text=True)
    tail = (p.stdout.strip().splitlines() or [""])[-1][:80]
    ok = p.returncode == 0 and "FAIL" not in p.stdout.split("총 테스트")[-1][:60] if script == "run_cases.py" else p.returncode == 0
    print(f"[{'PASS' if ok else 'FAIL'}] {title}  ({script})  {tail if ok else ''}")
    if not ok:
        failed.append(script)
        print((p.stdout + p.stderr)[-1200:])
print(f"\n총 {len(TESTS)}개 중 {len(TESTS) - len(failed)}개 통과, {len(failed)}개 실패")
sys.exit(1 if failed else 0)
