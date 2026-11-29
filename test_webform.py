"""웹 입력 변환 검증: 화면 입력값 -> 엔진 입력이 콘솔 프로그램과 같은 결과를 내는지

cases.json의 모든 검증 사례(입력 오류 사례 제외)를 '화면 입력값'으로 되돌린 뒤 build_raw를 거쳐 계산하고,
손계산 기대값과 일치하는지 확인한다.
"""

import json
from datetime import date

from calculator import calculate
from core import load_rules
from inputs import parse_date
from merged_household import parse_two_house_reason
from webform import build_raw

rules = load_rules()
DATE_KEYS = ("acquisition_date", "transfer_date", "residence_start", "residence_end", "new_house_acquisition_date",
             "new_house_contract_date", "new_area_designation_date", "merge_date", "contract_date",
             "permit_application_date")
BOOL_KEYS = ("regulated_at_acquisition", "old_house_regulated_at_new_acquisition", "new_house_regulated_at_acquisition",
             "regulated_contract_exception",
             "one_house_each_before_merge", "parent_qualified", "was_separate_household",
             "transfer_house_regulated_at_transfer", "has_special_houses", "extended_grace_area",
             "land_transaction_permit_required", "permit_received", "new_contract_before_designation")
BOOL_KEYS = BOOL_KEYS + ("multiple_residence_periods",)


def raw_to_ui(raw):
    """엔진 입력(raw)을 화면 입력값 dict로 되돌린다. (화면이 항상 답을 받는 항목은 기본값을 채운다)"""
    v = {k: raw[k] for k in ("acquisition_price", "transfer_price") if k in raw}
    v["expenses"] = raw.get("expenses", "")
    for k in DATE_KEYS:
        v[k] = parse_date(raw[k]) if raw.get(k) else None
    for k in BOOL_KEYS:
        v[k] = str(raw.get(k, "아니오")).strip() in ("예", "y", "yes", "true", "1")
    if str(raw.get("new_designated_area", "아니오")).strip() in ("예", "y", "yes", "true", "1"):
        v["extended_grace_area"] = True
    v["house_count"] = int(raw.get("house_count", 1))
    v["house_count_before_new"] = int(raw.get("house_count_before_new", 1))
    v["acquisition_type"] = raw.get("acquisition_type", "매매")
    v["two_house_reason"] = parse_two_house_reason(raw)  # 화면은 한글 표기가 아니라 표준 키를 쓴다
    v["lived"] = bool(raw.get("residence_start"))
    v["basic_deduction_used"] = str(raw.get("basic_deduction_used", "")).strip() in ("예", "y", "yes", "true")
    v.update({"is_resident": True, "joint_ownership": False,
              "other_transfers_same_year": False, "has_rights_or_complex_assets": False})
    return v


# 1) 모든 검증 사례를 화면 입력 경로로 다시 계산
cases = json.load(open("cases.json", encoding="utf-8"))["cases"]
checked = 0
for c in cases:
    exp = c["expected"]
    if exp.get("error"):
        continue
    raw, available = build_raw(raw_to_ui(c["input"]))
    r = calculate(raw, rules, basic_deduction_available=available)
    assert r["status"] == exp["status"], (c["id"], r["status"], exp["status"])
    if exp["status"] != "CONSULT":
        got = (r["base"]["tax_base"], r["income_tax"], r["local_tax"], r["total_tax"])
        want = (exp["tax_base"], exp["income_tax"], exp["local_tax"], exp["total_tax"])
        assert got == want, (c["id"], got, want)
    checked += 1
assert checked >= 45, checked


# 2) 필수 입력 누락은 한글 안내와 함께 ValueError
def needs(**override):
    v = {"acquisition_date": date(2016, 5, 10), "transfer_date": date(2026, 11, 20),
         "acquisition_price": "5억", "transfer_price": "10억", "house_count": 1,
         "acquisition_type": "매매", "regulated_at_acquisition": False, "lived": False,
         "is_resident": True, "joint_ownership": False, "other_transfers_same_year": False,
         "has_rights_or_complex_assets": False}
    v.update(override)
    try:
        build_raw(v)
    except ValueError as e:
        return str(e)
    return None

assert needs() is None
assert "취득일" in needs(acquisition_date=None)
assert "양도가액" in needs(transfer_price="")
assert "취득 원인" in needs(acquisition_type=None)
assert "조정대상지역" in needs(regulated_at_acquisition=None)
assert "거주 시작일" in needs(lived=True)
assert "2주택이 된 이유" in needs(house_count=2)
assert "양도일 현재 조정대상지역" in needs(house_count=2, two_house_reason="other")
assert "신규주택 취득일" in needs(house_count=2, two_house_reason="temporary")
assert "합가일" in needs(house_count=2, two_house_reason="marriage")
assert "직계존속" in needs(house_count=2, two_house_reason="parent_care", merge_date=date(2022, 3, 1),
                          one_house_each_before_merge=True)
assert "양도일 현재 조정대상지역" in needs(house_count=3)

# 3) 거짓(False) 답변은 '입력 없음'이 아니라 유효한 답변이다
v = {"acquisition_date": date(2016, 5, 10), "transfer_date": date(2026, 11, 20), "acquisition_price": "5억",
     "transfer_price": "10억", "house_count": 3, "acquisition_type": "매매", "regulated_at_acquisition": False,
     "lived": False, "transfer_house_regulated_at_transfer": False, "has_special_houses": False,
     "is_resident": True, "joint_ownership": False, "other_transfers_same_year": False,
     "has_rights_or_complex_assets": False}
raw, available = build_raw(v)
assert raw["transfer_house_regulated_at_transfer"] == "아니오" and available is True
assert calculate(raw, rules)["status"] == "MULTI_TAXABLE"

# 4) 금액 문자열은 그대로 엔진에 전달 (엔진이 억/만 표기를 해석)
raw, _ = build_raw(dict(v, house_count=1, transfer_price="13억5000만"))
assert raw["transfer_price"] == "13억5000만" and raw["house_count"] == "1"

# 5) 2026-05-10 이전 양도에는 경과조치 질문을 보내지 않는다
raw, _ = build_raw(dict(v, transfer_date=date(2026, 5, 9), contract_date=date(2026, 5, 1)))
assert "contract_date" not in raw
raw, _ = build_raw(dict(v, contract_date=date(2026, 5, 1), extended_grace_area=True,
                        land_transaction_permit_required=False))
assert raw["contract_date"] == "2026-05-01" and raw["extended_grace_area"] == "예"

print("모든 테스트 통과")
