"""양도소득세 계산기 - 다주택 중과 판정과 세액 (소득세법 제104조 제7항, 시행령 제167조의3·제167조의10)

양도일 현재 세대가 2주택 이상이고 조정대상지역 안의 주택을 양도하면 기본세율에 2주택 20%p, 3주택 이상 30%p를 더하고
장기보유특별공제를 적용하지 않는다. 보유 2년 미만이면 단기보유 세율(70%, 60%)과 비교해 큰 세액을 쓴다.
중과 배제는 보유기간 2년 이상인 주택에 한한다. 2026.5.10.부터 중과가 재개되며,
토지거래허가 대상 여부에 따라 신청일·허가·계약일·지역별 기한을 구분한다.
"""

import calendar
from fractions import Fraction

from inputs import add_years, parse_date

LABELS = {"SURCHARGE": "다주택 중과", "MULTI_TAXABLE": "다주택 일반과세 (중과 아님)"}


def _flag(value):
    if isinstance(value, str):
        return value.strip().lower() in ("y", "yes", "예", "네", "true", "1")
    return bool(value)


def add_months(d, months):
    """d의 N개월 후 같은 날. 그 달에 해당 날짜가 없으면 그 달의 말일."""
    year, month0 = divmod(d.month - 1 + months, 12)
    year, month = d.year + year, month0 + 1
    return d.replace(year=year, month=month, day=min(d.day, calendar.monthrange(year, month)[1]))


def assess_multi_house(case, raw, scope, rules):
    """다주택 양도를 어떻게 과세할지 판정한다.

    반환: regime('CONSULT'/'DEFERRED'/'NOT_REGULATED'/'GRACE'/'SURCHARGE'), reasons(문장 목록), surcharge_pct
    """
    cfg = rules["surcharge"]
    transfer = case["transfer_date"]
    pct = cfg["pct_two_houses"] if scope["house_count"] == 2 else cfg["pct_three_or_more"]

    if scope["acquisition_type"] != "purchase":
        return {"regime": "CONSULT", "surcharge_pct": pct, "reasons": [
            f"취득 원인이 '{scope['acquisition_type']}'입니다. 상속·증여로 취득한 주택은 자동 판정 범위 밖이라 상담이 필요합니다."]}
    if _flag(raw.get("has_special_houses", False)):
        return {"regime": "CONSULT", "surcharge_pct": pct, "reasons": [
            "분양권·입주권, 상속받은 주택, 지방 저가주택, 장기임대주택 등은 주택 수 계산과 중과 배제 여부에 영향을 줍니다. "
            "자동 판정 범위 밖이라 상담이 필요합니다."]}

    d_from, d_to = parse_date(cfg["deferral_from"]), parse_date(cfg["deferral_to"])
    if transfer < d_from:
        return {"regime": "CONSULT", "surcharge_pct": pct, "reasons": [
            f"양도일이 {d_from.isoformat()} 전이라 당시의 중과 규정을 따로 확인해야 합니다."]}
    if raw.get("transfer_house_regulated_at_transfer") in (None, ""):
        raise ValueError("양도일 현재 양도하는 주택이 조정대상지역에 있는지(transfer_house_regulated_at_transfer) 입력해야 합니다.")
    if not _flag(raw["transfer_house_regulated_at_transfer"]):
        return {"regime": "NOT_REGULATED", "surcharge_pct": pct, "reasons": [
            f"세대 보유 주택이 {scope['house_count']}채이지만 양도일 현재 조정대상지역 주택이 아니므로 다주택 중과를 적용하지 않습니다."]}

    # 중과 대상 지역을 먼저 확인하고, 중과 배제의 보유기간 요건을 적용한다.
    min_holding = cfg["exclusion_min_holding_years"]
    if transfer < add_years(case["acquisition_date"], min_holding):
        return {"regime": "SURCHARGE", "surcharge_pct": pct, "reasons": [
            f"보유기간이 {min_holding}년 미만이라 2026년 다주택 중과 배제 및 경과조치를 적용할 수 없습니다.",
            f"기본세율에 {pct}%p를 더한 중과세액과 단기보유 세율 세액 중 큰 금액을 적용합니다.",
        ]}
    if transfer <= d_to:
        return {"regime": "DEFERRED", "surcharge_pct": pct, "reasons": [
            f"세대 보유 주택이 {scope['house_count']}채이지만 양도일({transfer.isoformat()})이 중과 유예 기간"
            f"({d_from.isoformat()}~{d_to.isoformat()}) 안이라 중과하지 않고 기본세율을 적용합니다."]}

    contract = None if raw.get("contract_date") in (None, "") else parse_date(raw["contract_date"])
    if _flag(raw.get("land_transaction_permit_required", False)) and contract is None:
        return {"regime": "CONSULT", "surcharge_pct": pct, "reasons": [
            "토지거래허가 대상 주택의 경과조치를 확인하려면 허가 신청일·허가 여부와 매매계약 및 계약금 수수일이 필요합니다."]}
    if contract is not None and contract > transfer:
        raise ValueError("매매계약일이 양도일보다 늦습니다.")
    notes = []
    if contract is not None:
        deposit = parse_date(raw["deposit_date"]) if raw.get("deposit_date") else contract
        if not contract <= deposit <= transfer:
            raise ValueError("계약금 수령일은 계약 체결일부터 양도일까지여야 합니다.")
        grace_until = parse_date(cfg["grace_contract_on_or_before"])
        extended = _flag(raw.get("extended_grace_area", raw.get("new_designated_area", False)))
        months = cfg["grace_months_extended_area"] if extended else cfg["grace_months_default"]
        contract_deadline = add_months(contract, months)
        permit_target = _flag(raw.get("land_transaction_permit_required", False))

        if permit_target:
            application = (None if raw.get("permit_application_date") in (None, "")
                           else parse_date(raw["permit_application_date"]))
            if application is None or not _flag(raw.get("permit_received", False)):
                return {"regime": "CONSULT", "surcharge_pct": pct, "reasons": [
                    "토지거래허가 대상 주택은 2026-05-09까지의 허가 신청, 실제 허가, 계약금 수수 및 양도기한을 모두 확인해야 합니다."]}
            if application > grace_until:
                notes.append(f"토지거래허가 신청일({application.isoformat()})이 {grace_until.isoformat()}보다 늦습니다.")
            else:
                absolute = parse_date(cfg["permit_absolute_deadline_extended"] if extended
                                      else cfg["permit_absolute_deadline_default"])
                deadline = min(contract_deadline, absolute) if contract > grace_until else contract_deadline
                if transfer <= deadline:
                    return {"regime": "GRACE", "surcharge_pct": pct, "reasons": [
                        f"토지거래허가를 {application.isoformat()} 신청해 허가받고 계약금을 수수한 뒤 "
                        f"법정 기한({deadline.isoformat()}까지) 안에 양도해 중과하지 않습니다."]}
                notes.append(f"토지거래허가 경과조치 양도기한({deadline.isoformat()})을 지났습니다.")
        elif contract <= grace_until and deposit <= grace_until:
            if transfer <= contract_deadline:
                return {"regime": "GRACE", "surcharge_pct": pct, "reasons": [
                    f"{grace_until.isoformat()}까지 매매계약과 계약금 수수를 마쳤고 계약일부터 "
                    f"{months}개월 이내({contract_deadline.isoformat()}까지) 양도해 중과하지 않습니다."]}
            notes.append(f"계약일부터 {months}개월 이내({contract_deadline.isoformat()}까지) 양도해야 하나 기한을 지났습니다.")
        else:
            notes.append(f"토지거래허가 대상이 아닌 주택은 {grace_until.isoformat()}까지 계약 체결과 계약금 수령을 모두 마쳐야 합니다.")
    return {"regime": "SURCHARGE", "surcharge_pct": pct, "reasons": [
        f"세대 보유 주택이 {scope['house_count']}채이고 양도하는 주택이 조정대상지역에 있어 기본세율에 {pct}%p를 더한 "
        "중과세율을 적용하고 장기보유특별공제는 적용하지 않습니다.",
        *notes,
        "중과 배제 주택(소형 신축, 장기임대 등)이 있는지는 입력하신 내용만으로 확인되지 않았습니다."]}


def surcharge_tax(base, pct, rules):
    """기본세율에 pct%p를 더한 중과세 산출세액 (원 미만 절사)."""
    if base <= 0:
        return 0
    for b in rules["basic_rates"]:
        if b["upper"] is None or base <= b["upper"]:
            return int(Fraction(base * (b["rate_pct"] + pct), 100) - b["deduction"])
    raise ValueError("세율표에 해당 구간이 없습니다")


def surcharge_final_tax(base, holding, pct, rules):
    """중과 대상 세액. 보유 2년 미만이면 단기보유 세율 세액과 중과 세액 중 큰 쪽."""
    sur = surcharge_tax(base, pct, rules)
    short_pct = None
    for rule in rules["short_term_rates_house"]:
        if holding < rule["under_years"]:
            short_pct = rule["rate_pct"]
            break
    if short_pct is None or base <= 0:
        return {"income_tax": sur, "kind": "surcharge", "short_pct": None, "short_tax": None, "surcharge_tax": sur}
    short = base * short_pct // 100
    return {"income_tax": max(short, sur), "kind": "short" if short >= sur else "surcharge",
            "short_pct": short_pct, "short_tax": short, "surcharge_tax": sur}
