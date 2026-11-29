"""화면 동작 검증(Streamlit AppTest): 실제 위젯을 채우고 계산 버튼을 눌러 결과를 확인한다"""

import os
from atexit import register
from datetime import date
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


def new_app(local=True, secrets=None):
    if local:
        os.environ["ALLOW_LOCAL_PREVIEW"] = "1"
    else:
        os.environ.pop("ALLOW_LOCAL_PREVIEW", None)
    at = AppTest.from_file("app.py", default_timeout=30)
    for k, v in (secrets or {}).items():
        at.secrets[k] = v
    return at.run()


def fill_basic(at, acq, tr, acq_price, tr_price, lived=None, count=1):
    at.radio(key="is_resident").set_value("예")
    at.radio(key="joint_ownership").set_value("아니오")
    at.radio(key="other_transfers").set_value("아니오")
    at.radio(key="complex_assets").set_value("아니오")
    at.date_input(key="acq_date").set_value(acq)
    at.date_input(key="tr_date").set_value(tr)
    at.text_input(key="acq_price").input(acq_price)
    at.text_input(key="tr_price").input(tr_price)
    at.radio(key="acq_type").set_value("매매")
    at.radio(key="reg_acq").set_value("아니오")
    at.radio(key="lived").set_value("예" if lived else "아니오")
    at.run()
    if lived:
        at.date_input(key="res_start").set_value(lived[0])
        at.date_input(key="res_end").set_value(lived[1])
        at.radio(key="multi_residence").set_value("아니오")
    at.number_input(key="house_count").set_value(count)
    return at.run()


def click(at):
    at.button[0].click()
    return at.run()


def metric_value(at):
    return at.metric[0].value if at.metric else None


# 공개 승인 상태에서도 미승인·코드 보호 동작을 독립적으로 시험한다.
with patch("release.load_release", return_value={"approved": True}):
    public_app = new_app(local=False)
    assert not public_app.exception and len(public_app.date_input) == 2
    assert not any("시험판" in banner.value for banner in public_app.warning)

preview_release = patch("release.load_release", return_value={"approved": False})
preview_release.start()
register(preview_release.stop)


# 1) 화면이 오류 없이 열리고 입력 위젯이 있다 + 시험판 안내
at = new_app()
assert not at.exception
assert at.title[0].value.endswith("양도소득세 계산기")
assert any("시험판" in w.value for w in at.warning)
assert len(at.date_input) == 2 and len(at.text_input) == 3

# 2) 아무것도 입력하지 않고 계산 -> 한글 안내
at = click(new_app())
assert not at.exception
assert any("입력을 확인해 주세요" in e.value for e in at.error), [e.value for e in at.error]

# 3) 1세대 1주택 고가주택 (보유10 거주10, 15억): 480만 1,500원
at = new_app()
at = fill_basic(at, date(2016, 5, 10), date(2026, 11, 20), "5억", "15억", lived=(date(2016, 5, 10), date(2026, 11, 20)))
at = click(at)
assert not at.exception
assert metric_value(at) == "480만 1,500원", metric_value(at)
assert any("고가주택" in s.value for s in at.info), [s.value for s in at.info]
assert len(at.table) >= 3                                   # 산출 과정, 구간별 세액, 적용 법령
assert any("과세표준" in str(t.value) for t in at.table)

# 4) 12억 이하 1주택: 비과세, 세액 0원
at = new_app()
at = fill_basic(at, date(2016, 5, 10), date(2026, 11, 20), "5억", "10억")
at = click(at)
assert not at.exception and any("비과세" in s.value for s in at.success)
assert metric_value(at) == "0원"

# 5) 2주택(그 밖의 이유) 조정대상지역: 다주택 중과 2억 9,981만 6,000원
at = new_app()
at = fill_basic(at, date(2016, 5, 10), date(2026, 11, 20), "5억", "10억", count=2)
at.selectbox(key="reason").set_value("other")
at.run()
at.radio(key="reg_tr").set_value("예")
at.radio(key="special").set_value("아니오")
at = click(at)
assert not at.exception
assert any("다주택 중과" in w.value for w in at.warning), [w.value for w in at.warning]
assert metric_value(at) == "2억 9,981만 6,000원", metric_value(at)

# 6) 일시적 2주택: 조정->조정, 2026-08-04 이후 취득은 2년 처분기한 안내
at = new_app()
at = fill_basic(at, date(2016, 5, 10), date(2026, 11, 20), "5억", "10억", count=2)
at.selectbox(key="reason").set_value("temporary")
at.run()
at.date_input(key="new_date").set_value(date(2026, 9, 1))
at.radio(key="old_reg").set_value("예")
at.radio(key="new_reg").set_value("예")
at.run()
at.radio(key="before_designation").set_value("아니오")
at.radio(key="reg_tr").set_value("예")
at.radio(key="special").set_value("아니오")
at = click(at)
assert not at.exception
assert any("비과세" in s.value for s in at.success)
assert any("2년" in str(m.value) for m in at.markdown), "기한 2년 규정 설명이 보여야 함"

# 7) 동거봉양 합가 요건 충족: 비과세
at = new_app()
at = fill_basic(at, date(2016, 5, 10), date(2026, 11, 20), "5억", "10억", count=2)
at.selectbox(key="reason").set_value("parent_care")
at.run()
at.date_input(key="merge_date").set_value(date(2022, 3, 1))
at.radio(key="each_one").set_value("예")
at.radio(key="parent_ok").set_value("예")
at.radio(key="separate").set_value("예")
at.radio(key="reg_tr").set_value("예")
at.radio(key="special").set_value("아니오")
at = click(at)
assert not at.exception and any("비과세" in s.value for s in at.success)

# 8) 주택 수에 영향을 주는 주택이 있으면 상담 안내 (세액 표시 없음)
at = new_app()
at = fill_basic(at, date(2016, 5, 10), date(2026, 11, 20), "5억", "10억", count=3)
at.radio(key="reg_tr").set_value("예")
at.radio(key="special").set_value("예")
at = click(at)
assert not at.exception and any("상담" in w.value for w in at.warning)
assert metric_value(at) is None

# 9) 승인 전 + 접속 코드·로컬 설정 없음 -> 계산 화면이 열리지 않는다
at = new_app(local=False)
assert not at.exception and any("공개되지 않은" in e.value for e in at.error)
assert len(at.button) == 0 and len(at.date_input) == 0

# 10) 접속 코드가 설정된 경우: 틀린 코드는 거부, 맞는 코드는 통과
at = new_app(local=False, secrets={"preview_code": "시험코드"})
assert any("접속 코드" in w.value for w in at.warning) and len(at.date_input) == 0
at.text_input[0].input("틀린코드")
at.button[0].click()
at.run()
assert any("맞지 않습니다" in e.value for e in at.error) and len(at.date_input) == 0
at.text_input[0].input("시험코드")
at.button[0].click()
at.run()
assert len(at.date_input) == 2 and not at.exception

# 11) 계산해도 파일이 생기지 않는다 (입력값 저장 없음)
before = sorted(p.name for p in Path(".").iterdir())
at = new_app()
at = fill_basic(at, date(2016, 5, 10), date(2026, 11, 20), "5억", "10억")
click(at)
after = sorted(p.name for p in Path(".").iterdir())
assert [n for n in after if n not in before and n != "__pycache__"] == [], set(after) - set(before)

# 국세청 고가주택 예시의 거래금액과 필요경비를 2026년 양도분으로 재검산
at = fill_basic(new_app(), date(2006, 5, 7), date(2026, 11, 20), "8억", "15억",
                lived=(date(2006, 5, 7), date(2026, 11, 20)))
at.text_input(key="expenses").input("3000만")
at = click(at)
assert metric_value(at) == "262만 3,500원", metric_value(at)
assert "2,680만원" in at.table[0].value.to_string()

# 비조정대상지역 주택에는 중과 또는 중과 배제 근거를 표시하지 않는다.
at = fill_basic(new_app(), date(2024, 6, 1), date(2026, 5, 10), "5억", "25억", count=3)
at.radio(key="reg_tr").set_value("아니오")
at.radio(key="special").set_value("아니오")
at = click(at)
assert metric_value(at) == "13억 1,835만원"
assert "제104조 제7항" not in at.table[-1].value.to_string()
assert "제12호의2" not in at.table[-1].value.to_string()

# 허가 대상, 계약일과 계약금 수령일이 다를 때 6개월 지역의 절대기한 확인
for day, expected in ((9, "1억 4,636만 6,000원"), (10, "2억 9,981만 6,000원")):
    at = fill_basic(new_app(), date(2016, 5, 10), date(2026, 11, day), "5억", "10억", count=2)
    at.selectbox(key="reason").set_value("other")
    at.radio(key="reg_tr").set_value("예")
    at.radio(key="special").set_value("아니오")
    at.checkbox(key="ct_known").check().run()
    at.date_input(key="ct_date").set_value(date(2026, 5, 10))
    at.date_input(key="deposit_date").set_value(date(2026, 5, 12))
    at.radio(key="extended_area").set_value("예")
    at.radio(key="permit_required").set_value("예").run()
    at.date_input(key="permit_application").set_value(date(2026, 5, 9))
    at.radio(key="permit_received").set_value("예")
    at = click(at)
    assert metric_value(at) == expected, metric_value(at)
    basis = at.table[-1].value.to_string()
    assert ("제12호의2" in basis) == (day == 9)
    assert ("제104조 제7항" in basis) == (day == 10)

print("모든 테스트 통과")
