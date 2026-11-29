"""추가 경계값·불변식 검증: 무작위 입력 3,000건에서도 계산 결과가 서로 모순되지 않는지 확인한다."""

import random
from datetime import date, timedelta

from calculator import calculate
from core import load_rules, local_income_tax, tax_by_formula, truncate_payment_10
from explain import bracket_rows, process_rows
from inputs import add_years, normalize_case

rules = load_rules()
BR = rules["basic_rates"]
random.seed(20261128)


def iso(d):
    return d.isoformat()


def rand_raw():
    tr = date(2026, 1, 1) + timedelta(days=random.randint(0, 364))
    acq = date(2005, 1, 1) + timedelta(days=random.randint(0, (tr - date(2005, 1, 1)).days))
    acq_price = random.randint(50, 2000) * 1_000_000
    price = max(1_000_000, int(acq_price * random.uniform(0.6, 3.5)))
    raw = {"acquisition_date": iso(acq), "transfer_date": iso(tr), "acquisition_price": str(acq_price),
           "transfer_price": str(price), "expenses": str(random.choice([0, 0, 5_000_000, 30_000_000])),
           "house_count": str(random.choice([1, 1, 1, 2, 2, 3])),
           "acquisition_type": random.choice(["매매"] * 9 + ["상속"]),
           "regulated_at_acquisition": random.choice(["예", "아니오"]),
           "transfer_house_regulated_at_transfer": random.choice(["예", "아니오"]),
           "has_special_houses": random.choice(["아니오"] * 9 + ["예"])}
    if random.random() < 0.5:
        s = acq + timedelta(days=random.randint(0, max(0, (tr - acq).days)))
        raw["residence_start"], raw["residence_end"] = iso(s), iso(tr)
    reason = random.choice(["temporary", "parent_care", "marriage", "other"])
    raw["two_house_reason"] = reason
    mid = acq + timedelta(days=random.randint(0, max(0, (tr - acq).days)))
    raw["new_house_acquisition_date"] = raw["merge_date"] = iso(mid)
    raw.update({"house_count_before_new": random.choice(["1", "1", "2"]),
                "old_house_regulated_at_new_acquisition": random.choice(["예", "아니오"]),
                "new_house_regulated_at_acquisition": random.choice(["예", "아니오"]),
                "one_house_each_before_merge": random.choice(["예", "예", "아니오"]),
                "parent_qualified": random.choice(["예", "아니오"]),
                "was_separate_household": random.choice(["예", "아니오"])})
    return raw


# 1) 무작위 3,000건: 오류는 ValueError뿐이어야 하고, 결과는 불변식을 지켜야 한다
stats = {}
for _ in range(3000):
    raw = rand_raw()
    try:
        r = calculate(raw, rules, basic_deduction_available=random.random() < 0.8)
    except ValueError:
        stats["입력오류"] = stats.get("입력오류", 0) + 1
        continue
    st = r["status"]
    stats[st] = stats.get(st, 0) + 1
    if st == "CONSULT":
        assert r["income_tax"] is None and r["total_tax"] is None and r["base"] is None, raw
        continue
    b = r["base"]
    assert b["tax_base"] >= 0 and r["income_tax"] >= 0 and r["local_tax"] >= 0, raw
    assert r["income_tax"] % 10 == 0 and r["local_tax"] % 10 == 0, raw
    assert r["local_tax"] == truncate_payment_10(local_income_tax(r["income_tax_before_rounding"], rules)), raw
    assert r["total_tax"] == r["income_tax"] + r["local_tax"], raw
    assert isinstance(r["total_tax"], int), raw
    assert b["income_amount"] == b["taxable_gain"] - b["ltd_amount"], raw
    assert b["tax_base"] == b["income_amount"] - b["basic_deduction"], raw
    assert 0 <= b["basic_deduction"] <= rules["basic_deduction"], raw
    if st == "EXEMPT":
        assert r["total_tax"] == 0, raw
    if st == "SURCHARGE":
        assert b["ltd_amount"] == 0, raw                                   # 중과는 장기보유특별공제 배제
        assert r["income_tax"] >= tax_by_formula(b["tax_base"], BR), raw   # 중과 세액 >= 기본세율 세액
    if st in ("TAXABLE", "MULTI_TAXABLE", "HIGH_VALUE_PARTIAL") and r["periods"]["holding_years"] < 3:
        assert b["ltd_amount"] == 0, raw                                   # 보유 3년 미만은 공제 없음
    # 화면의 구간별 세액 표 합계가 엔진 산출세액과 같아야 한다
    br = bracket_rows(r, rules)
    if br is not None:
        assert br[1] == r["income_tax_before_rounding"], (raw, br[1], r["income_tax_before_rounding"])
    process_rows(normalize_case(raw), r)                                    # 화면용 표 생성이 오류 없이 되는지
assert stats.get("SURCHARGE", 0) > 50 and stats.get("EXEMPT", 0) > 50 and stats.get("CONSULT", 0) > 50, stats


# 2) 양도가액이 늘면 세금은 줄지 않는다 (고정 조건별)
def total(price, **kw):
    raw = {"acquisition_date": "2016-05-10", "transfer_date": "2026-11-20", "acquisition_price": "500000000",
           "transfer_price": str(price), "house_count": "1"}
    raw.update(kw)
    return calculate(raw, rules)["total_tax"]

grid = [600_000_000 + i * 97_000_000 for i in range(40)]
for kw in ({}, {"residence_start": "2016-05-10", "residence_end": "2026-11-20"},
           {"house_count": "2", "two_house_reason": "other", "transfer_house_regulated_at_transfer": "예"},
           {"acquisition_date": "2025-06-01"}):
    vals = [total(p, **kw) for p in grid]
    assert vals == sorted(vals), kw

# 3) 12억 경계: 정확히 12억은 0원, 1원 넘어도 세금이 급증하지 않는다
res = {"residence_start": "2016-05-10", "residence_end": "2026-11-20"}
assert total(1_200_000_000, **res) == 0
assert total(1_200_000_001, **res) < 1_000
assert total(1_200_100_000, **res) < 100_000

# 4) 보유 2년 경계: 양도일이 2년 응당일 전날이면 과세, 당일부터 비과세 (비조정지역 취득, 기본 기준)
acq = date(2024, 3, 15)
for delta, want in ((-2, "TAXABLE"), (-1, "TAXABLE"), (0, "EXEMPT"), (1, "EXEMPT")):
    tr = add_years(acq, 2) + timedelta(days=delta)
    raw = {"acquisition_date": iso(acq), "transfer_date": iso(tr), "acquisition_price": "500000000",
           "transfer_price": "800000000", "house_count": "1"}
    assert calculate(raw, rules)["status"] == want, (delta, want)

# 5) 중과 유예/재개 경계를 날짜로 훑어도 2026-05-10에서만 바뀐다
prev = None
flips = []
for d in range(-5, 6):
    tr = date(2026, 5, 10) + timedelta(days=d)
    raw = {"acquisition_date": "2016-05-10", "transfer_date": iso(tr), "acquisition_price": "500000000",
           "transfer_price": "1000000000", "house_count": "2", "two_house_reason": "other",
           "transfer_house_regulated_at_transfer": "예"}
    s = calculate(raw, rules)["status"]
    if prev is not None and s != prev:
        flips.append(tr)
    prev = s
assert flips == [date(2026, 5, 10)], flips

print("모든 테스트 통과", stats)
