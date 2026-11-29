"""양도소득세 계산기 - 세율 적용, 지방소득세, 최종 세액
(국내 주택: 1세대 1주택, 일시적 2주택·합가 특례, 다주택 중과·일반과세)"""

from core import load_rules, tax_by_formula, local_income_tax, truncate_payment_10
from exemption import STATUS_LABELS, describe, format_won, judge_exemption, parse_scope
from inputs import compute_periods, normalize_case
from merged_household import REASON_TITLES, check_merged_household, parse_two_house_reason
from surcharge import LABELS as MULTI_LABELS, assess_multi_house, surcharge_final_tax
from tax_base import calc_tax_base, describe_base
from temporary_two import check_temporary_two_house

NOTICE = ("※ 입력하신 내용만으로 계산한 참고용 결과입니다. 실제 신고 세액은 세대 구성, 보유 주택 수, "
          "취득·양도 시기, 필요경비 증빙 및 같은 해 다른 양도에 따라 달라질 수 있습니다. "
          "분양권·입주권, 공동명의, 비거주자, 복수 양도 등 복합 사례는 자동 계산하지 않습니다.")


def pick_rate(exemption_status, holding, rules):
    """적용 세율을 고른다. 반환: ('short', 세율%) 또는 ('basic', None)

    비과세 요건을 못 채운 주택(또는 중과 대상이 아닌 다주택)을 2년 안에 팔면 단기보유 세율
    (1년 미만 70%, 2년 미만 60%), 그 밖에는 기본세율(6~45%)을 쓴다.
    """
    if exemption_status in ("TAXABLE", "MULTI_TAXABLE"):
        for rule in rules["short_term_rates_house"]:
            if holding < rule["under_years"]:
                return "short", rule["rate_pct"]
    return "basic", None


def _consult(exemption_reasons, periods, temp):
    exemption = {"status": "CONSULT", "label": STATUS_LABELS["CONSULT"], "taxable_ratio": None,
                 "reasons": exemption_reasons}
    return {"status": "CONSULT", "exemption": exemption, "periods": periods, "base": None,
            "rate_kind": None, "rate_pct": None, "income_tax": None, "local_tax": None,
            "total_tax": None, "temporary_two": temp, "compare": None}


def _finish(case, periods, exemption, temp, rules, basic_deduction_available):
    """판정(exemption)이 정해진 뒤 과세표준과 세액을 계산한다."""
    result = {"status": exemption["status"], "exemption": exemption, "periods": periods,
              "base": None, "rate_kind": None, "rate_pct": None, "income_tax": None,
              "local_tax": None, "total_tax": None, "temporary_two": temp, "compare": None}
    if exemption["status"] == "CONSULT":
        return result

    surcharge = exemption["status"] == "SURCHARGE"
    base = calc_tax_base(case, periods, exemption, rules, basic_deduction_available, ltd_allowed=not surcharge)
    holding = periods["holding_years"]
    if surcharge:
        fin = surcharge_final_tax(base["tax_base"], holding, exemption["surcharge_pct"], rules)
        income_tax, kind = fin["income_tax"], fin["kind"]
        rate_pct = exemption["surcharge_pct"] if kind == "surcharge" else fin["short_pct"]
        result["compare"] = fin if fin["short_pct"] is not None else None
    else:
        kind, rate_pct = pick_rate(exemption["status"], holding, rules)
        if base["tax_base"] <= 0:
            income_tax = 0
        elif kind == "short":
            income_tax = base["tax_base"] * rate_pct // 100
        else:
            income_tax = tax_by_formula(base["tax_base"], rules["basic_rates"])
    income_tax_before_rounding = income_tax
    local_tax_before_rounding = local_income_tax(income_tax_before_rounding, rules)
    income_tax = truncate_payment_10(income_tax_before_rounding)
    local_tax = truncate_payment_10(local_tax_before_rounding)
    result.update({"base": base, "rate_kind": kind, "rate_pct": rate_pct,
                   "income_tax_before_rounding": income_tax_before_rounding,
                   "local_tax_before_rounding": local_tax_before_rounding,
                   "income_tax": income_tax, "local_tax": local_tax,
                   "total_tax": income_tax + local_tax})
    return result


def calculate(raw, rules=None, basic_deduction_available=True):
    """입력값(dict)으로 양도소득세를 끝까지 계산한다. 입력 오류는 ValueError.

    반환 dict: status(판정), exemption, periods, base(과세표준 계산 과정), rate_kind, rate_pct,
               income_tax(산출세액), local_tax(지방소득세), total_tax(합계), compare(단기보유와 중과 비교)
    '상담 필요' 사례는 세액 없이(None) 판정 결과만 돌려준다.
    """
    rules = rules or load_rules()
    case = normalize_case(raw)
    periods = compute_periods(case)
    scope = parse_scope(raw)

    supported_year = int(rules.get("meta", {}).get("year", 2026))
    if case["transfer_date"].year != supported_year:
        return _consult([
            f"이 계산기는 {supported_year}년 양도분만 지원합니다. 입력한 양도일은 {case['transfer_date'].isoformat()}입니다.",
            "다른 연도 양도분은 당시 시행 법령과 부칙을 별도로 확인해야 하므로 자동 계산하지 않습니다.",
        ], periods, None)

    scope_reasons = []
    if not scope["is_resident"]:
        scope_reasons.append("양도일 현재 소득세법상 비거주자입니다.")
    if scope["joint_ownership"]:
        scope_reasons.append("공동명의 주택은 소유자별 지분 계산과 주택 수 판정이 필요합니다.")
    if scope["other_transfers_same_year"]:
        scope_reasons.append("2026년 중 다른 부동산 등의 양도가 있어 합산과세와 기본공제 순서를 확인해야 합니다.")
    if scope["has_rights_or_complex_assets"]:
        scope_reasons.append("분양권·조합원입주권 또는 주택 수에 영향을 주는 복합 자산이 있습니다.")
    if scope["multiple_residence_periods"]:
        scope_reasons.append("거주기간이 여러 구간이어서 주민등록 전입·전출 기간 합산이 필요합니다.")
    if scope_reasons:
        return _consult(scope_reasons + ["자동 계산 범위 밖이므로 세무사 상담이 필요합니다."], periods, None)

    temp, title, multi = None, None, False
    if scope["house_count"] == 2:
        # 2주택이면 2주택이 된 이유에 맞는 특례(일시적 2주택/동거봉양 합가/혼인 합가) 요건부터 확인한다.
        reason = parse_two_house_reason(raw)
        title = REASON_TITLES[reason]
        if reason == "other":
            multi = True
        else:
            temp = (check_temporary_two_house(case, raw, rules) if reason == "temporary"
                    else check_merged_household(case, raw, rules, reason))
            if temp["qualifies"]:
                scope = dict(scope, house_count=1)  # 특례: 양도하는 주택을 1세대 1주택으로 본다
            elif temp.get("definitive", True):
                multi = True  # 특례 요건 불충족 -> 2주택자의 양도
            else:
                return _consult([f"{title} 요건을 확인하지 못했습니다."] + temp["reasons"]
                                + ["자동 판정 범위 밖이라 계산하지 않습니다. 상담이 필요합니다."], periods, temp)
    elif scope["house_count"] >= 3:
        multi = True

    if multi:
        assess = assess_multi_house(case, raw, scope, rules)
        lead = ([f"{title} 요건을 충족하지 못했습니다."] + temp["reasons"]
                + ["그래서 2주택자의 양도로 보아 판정합니다."]) if temp is not None else []
        if assess["regime"] == "CONSULT":
            return _consult(lead + assess["reasons"], periods, temp)
        status = "SURCHARGE" if assess["regime"] == "SURCHARGE" else "MULTI_TAXABLE"
        exemption = {"status": status, "label": MULTI_LABELS[status], "taxable_ratio": None,
                     "multi_house_regime": assess["regime"],
                     "surcharge_pct": assess["surcharge_pct"], "reasons": lead + assess["reasons"]}
        return _finish(case, periods, exemption, temp, rules, basic_deduction_available)

    exemption = judge_exemption(case, periods, scope, rules)
    if temp is not None:
        if exemption["status"] == "TAXABLE":
            # 특례 요건은 맞지만 양도하는 주택이 1세대 1주택 비과세 요건(보유 2년, 거주 2년)을 못 채운 경우
            return _consult(temp["reasons"]
                            + ["그러나 양도하는 주택이 1세대 1주택 비과세 요건을 충족하지 못했습니다."]
                            + exemption["reasons"]
                            + ["이 경우 특례에 따른 중과 배제 여부 등 별도 검토가 필요해 자동 계산하지 않습니다. "
                               "상담이 필요합니다."], periods, temp)
        exemption = dict(exemption, reasons=temp["reasons"] + exemption["reasons"])
    return _finish(case, periods, exemption, temp, rules, basic_deduction_available)


def describe_result(r):
    """계산 결과 전체를 사람이 읽는 문장으로 만든다."""
    lines = [describe(r["exemption"])]
    if r["status"] == "CONSULT":
        lines += ["", "→ 이 사례는 자동 계산하지 않습니다. 세무사 상담을 이용해 주세요."]
    else:
        lines += ["", "[과세표준 계산]", describe_base(r["base"]), "", "[세액 계산]"]
        if r["base"]["tax_base"] <= 0:
            lines.append("과세표준이 0원이라 납부할 세금이 없습니다.")
        else:
            if r["rate_kind"] == "short":
                rate_text = f"단기보유 세율 {r['rate_pct']}%"
            elif r["rate_kind"] == "surcharge":
                rate_text = f"중과세율 (기본세율 + {r['rate_pct']}%p)"
            else:
                rate_text = "기본세율(6~45% 누진)"
            lines.append(f"적용 세율: {rate_text}")
            cmp_ = r.get("compare")
            if cmp_:
                lines.append(f"  (보유 2년 미만이라 비교: 단기보유 세율 {cmp_['short_pct']}% 세액 "
                             f"{format_won(cmp_['short_tax'])} / 중과세율 세액 {format_won(cmp_['surcharge_tax'])} "
                             "중 큰 금액 적용)")
            lines += [f"{'양도소득세(10원 미만 절사)':<22}{format_won(r['income_tax']):>20}",
                      f"{'지방소득세(10%)':<22}{format_won(r['local_tax']):>20}",
                      f"{'납부할 세금 합계':<22}{format_won(r['total_tax']):>20}",
                      "", "신고·납부: 양도일이 속하는 달의 말일부터 2개월 이내 (예정신고)"]
    lines += ["", NOTICE]
    return "\n".join(lines)


if __name__ == "__main__":
    demo = {
        "acquisition_date": "2018-05-10", "transfer_date": "2026-11-20",
        "acquisition_price": "5억", "transfer_price": "15억",
        "residence_start": "2018-05-10", "residence_end": "2026-11-20",
    }
    print(describe_result(calculate(demo)))
