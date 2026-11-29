"""다주택 중과 검증: 중과세율 계산, 단기보유 비교, 유예·경과조치 경계"""

from datetime import date

from calculator import calculate
from core import load_rules, tax_by_formula
from inputs import normalize_case
from exemption import parse_scope
from surcharge import add_months, assess_multi_house, surcharge_final_tax, surcharge_tax

rules = load_rules()
br = rules["basic_rates"]

# 1) 중과세 = 기본세 + 과세표준 x 가산율 (구간 안에서 항상 성립)
for base in (1, 14_000_000, 50_000_000, 497_500_000, 1_000_000_000, 2_000_000_000):
    for pct in (20, 30):
        # 각각 원 미만 절사하므로 최대 1원 차이
        assert abs(surcharge_tax(base, pct, rules) - (tax_by_formula(base, br) + base * pct // 100)) <= 1, (base, pct)
assert surcharge_tax(497_500_000, 20, rules) == 272_560_000     # 손계산
assert surcharge_tax(497_500_000, 30, rules) == 322_310_000
assert surcharge_tax(0, 20, rules) == 0

# 2) 보유 2년 미만이면 단기보유와 중과 중 큰 세액
r = surcharge_final_tax(97_500_000, 0, 20, rules)
assert r["kind"] == "short" and r["income_tax"] == 68_250_000
r = surcharge_final_tax(2_000_000_000, 1, 20, rules)
assert r["kind"] == "surcharge" and r["income_tax"] == 1_234_060_000
r = surcharge_final_tax(497_500_000, 5, 20, rules)                  # 2년 이상은 비교 없음
assert r["kind"] == "surcharge" and r["short_pct"] is None

# 3) 개월 계산
assert add_months(date(2026, 5, 9), 4) == date(2026, 9, 9)
assert add_months(date(2026, 5, 9), 6) == date(2026, 11, 9)
assert add_months(date(2025, 10, 31), 4) == date(2026, 2, 28)       # 말일 보정
assert add_months(date(2026, 8, 31), 6) == date(2027, 2, 28)


# 4) 판정 경계
def regime(**override):
    raw = {"acquisition_date": "2016-05-10", "transfer_date": "2026-11-20",
           "acquisition_price": "5억", "transfer_price": "10억", "house_count": 2,
           "transfer_house_regulated_at_transfer": "예"}
    raw.update(override)
    case = normalize_case(raw)
    return assess_multi_house(case, raw, parse_scope(raw), rules)["regime"]

assert regime() == "SURCHARGE"
assert regime(house_count=3) == "SURCHARGE"
assert regime(transfer_house_regulated_at_transfer="아니오") == "NOT_REGULATED"
assert regime(transfer_date="2026-05-09") == "DEFERRED"            # 유예 마지막 날
assert regime(transfer_date="2026-05-10") == "SURCHARGE"           # 재개 첫날
assert regime(transfer_date="2022-05-10") == "DEFERRED"            # 유예 첫날
assert regime(transfer_date="2022-05-09") == "CONSULT"
assert regime(has_special_houses="예") == "CONSULT"
assert regime(acquisition_type="상속") == "CONSULT"
g = dict(contract_date="2026-05-09")
assert regime(transfer_date="2026-08-20", deposit_date="2026-05-10", **g) == "SURCHARGE"
assert regime(transfer_date="2026-09-09", **g) == "GRACE"
assert regime(transfer_date="2026-09-10", **g) == "SURCHARGE"
assert regime(transfer_date="2026-11-09", new_designated_area="예", **g) == "GRACE"
assert regime(transfer_date="2026-11-10", new_designated_area="예", **g) == "SURCHARGE"
assert regime(transfer_date="2026-08-20", contract_date="2026-05-10") == "SURCHARGE"

# 보유 2년 미만은 유예 마지막 날 양도라도 중과 배제 대상이 아니다.
assert regime(acquisition_date="2025-05-10", transfer_date="2026-05-09") == "SURCHARGE"
for transfer in ("2026-05-09", "2026-05-10"):
    for count in (2, 3):
        result = calculate({
            "acquisition_date": "2024-06-01", "transfer_date": transfer,
            "acquisition_price": "5억", "transfer_price": "25억", "house_count": count,
            "two_house_reason": "other", "transfer_house_regulated_at_transfer": "아니오",
        }, rules)
        assert result["status"] == "MULTI_TAXABLE"
        assert result["rate_kind"] == "short" and result["rate_pct"] == 60
        assert result["income_tax"] == 1_198_500_000

# 토지거래허가 대상 주택의 신청·허가·계약·양도기한 경계
permit = dict(contract_date="2026-05-10", land_transaction_permit_required="예",
              permit_application_date="2026-05-09", permit_received="예")
assert regime(transfer_date="2026-09-09", **permit) == "GRACE"
assert regime(transfer_date="2026-09-10", **permit) == "SURCHARGE"
assert regime(transfer_date="2026-11-09", extended_grace_area="예", **permit) == "GRACE"
assert regime(transfer_date="2026-11-10", extended_grace_area="예", **permit) == "SURCHARGE"
late_apply = dict(permit, permit_application_date="2026-05-10")
assert regime(transfer_date="2026-08-20", **late_apply) == "SURCHARGE"

# 5) 입력 누락은 오류
try:
    regime(transfer_house_regulated_at_transfer="")
    raise AssertionError("조정대상지역 입력 누락이 통과됨")
except ValueError:
    pass

print("모든 테스트 통과")
