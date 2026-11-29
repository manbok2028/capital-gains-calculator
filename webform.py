"""웹 화면 입력값 -> 계산 엔진 입력(raw dict) 변환. Streamlit 없이 시험할 수 있는 순수 함수.

엔진(calculator.py 등)은 건드리지 않고, 콘솔 프로그램(main.py)이 만드는 raw와 같은 형태로 맞춘다.
"""

from datetime import date

REASON_OPTIONS = {
    "temporary": "신규주택을 새로 샀다 (일시적 2주택)",
    "parent_care": "부모님 동거봉양을 위해 세대를 합쳤다",
    "marriage": "혼인으로 세대를 합쳤다",
    "other": "그 밖의 이유 (단순 추가 취득 등)",
}
ACQUISITION_TYPES = ["매매", "상속", "증여", "기타"]
RESUME_DATE = date(2026, 5, 10)  # 다주택 중과 재개일: 이 날 이후 양도분에만 경과조치 질문이 필요


def yn(value):
    return "예" if value else "아니오"


def _iso(value):
    return value.isoformat() if isinstance(value, date) else ""


def _need(values, *keys):
    for k in keys:
        if values.get(k) in (None, ""):
            raise ValueError(f"입력이 필요합니다: {FIELD_LABELS.get(k, k)}")


FIELD_LABELS = {
    "acquisition_date": "취득일", "transfer_date": "양도일",
    "acquisition_price": "취득가액", "transfer_price": "양도가액",
    "house_count": "세대 보유 주택 수", "acquisition_type": "취득 원인",
    "regulated_at_acquisition": "취득 당시 조정대상지역 여부", "lived": "직접 거주 여부",
    "regulated_contract_exception": "조정대상지역 공고 전 계약 예외 여부",
    "residence_start": "거주 시작일", "residence_end": "거주 종료일",
    "two_house_reason": "2주택이 된 이유", "new_house_acquisition_date": "신규주택 취득일",
    "house_count_before_new": "신규주택 취득 직전 세대 보유 주택 수",
    "old_house_regulated_at_new_acquisition": "종전주택 조정대상지역 여부(신규주택 취득일 현재)",
    "new_house_regulated_at_acquisition": "신규주택 조정대상지역 여부",
    "merge_date": "합가일(혼인일)", "one_house_each_before_merge": "합가 직전 양쪽 1주택씩 여부",
    "parent_qualified": "직계존속 요건", "was_separate_household": "합가 전 별도 세대 여부",
    "transfer_house_regulated_at_transfer": "양도일 현재 조정대상지역 여부",
    "has_special_houses": "주택 수에 영향을 주는 주택 여부",
    "is_resident": "소득세법상 거주자 여부", "joint_ownership": "공동명의 여부",
    "other_transfers_same_year": "2026년 다른 양도 여부",
    "has_rights_or_complex_assets": "분양권·입주권 등 복합자산 여부",
    "multiple_residence_periods": "여러 거주기간 여부",
    "new_contract_before_designation": "조정대상지역 공고 전 계약 여부",
    "land_transaction_permit_required": "토지거래허가 대상 여부",
    "contract_date": "매매계약 체결일", "deposit_date": "계약금 수령일",
    "permit_application_date": "토지거래허가 신청일", "permit_received": "토지거래허가 여부",
}


def build_raw(v):
    """화면 입력값 dict v를 엔진 입력으로 바꾼다. 반환: (raw, basic_deduction_available)

    필수 항목이 비어 있으면 ValueError(한글 메시지). 금액은 문자열 그대로 두고 엔진(parse_won)이 해석한다.
    """
    _need(v, "acquisition_date", "transfer_date", "acquisition_price", "transfer_price",
          "house_count", "acquisition_type", "regulated_at_acquisition", "lived",
          "is_resident", "joint_ownership", "other_transfers_same_year", "has_rights_or_complex_assets")
    house_count = int(v["house_count"])
    raw = {
        "acquisition_date": _iso(v["acquisition_date"]),
        "transfer_date": _iso(v["transfer_date"]),
        "acquisition_price": v["acquisition_price"],
        "transfer_price": v["transfer_price"],
        "expenses": v.get("expenses") or "0",
        "house_count": str(house_count),
        "acquisition_type": v["acquisition_type"],
        "regulated_at_acquisition": yn(v["regulated_at_acquisition"]),
        "is_resident": yn(v["is_resident"]),
        "joint_ownership": yn(v["joint_ownership"]),
        "other_transfers_same_year": yn(v["other_transfers_same_year"]),
        "has_rights_or_complex_assets": yn(v["has_rights_or_complex_assets"]),
    }
    if v["regulated_at_acquisition"]:
        _need(v, "regulated_contract_exception")
        raw["regulated_contract_exception"] = yn(v["regulated_contract_exception"])
    if v["lived"]:
        _need(v, "residence_start", "residence_end", "multiple_residence_periods")
        raw["residence_start"] = _iso(v["residence_start"])
        raw["residence_end"] = _iso(v["residence_end"])
        raw["multiple_residence_periods"] = yn(v["multiple_residence_periods"])

    if house_count == 2:
        _need(v, "two_house_reason")
        reason = v["two_house_reason"]
        raw["two_house_reason"] = reason
        if reason == "temporary":
            _need(v, "new_house_acquisition_date", "house_count_before_new",
                  "old_house_regulated_at_new_acquisition", "new_house_regulated_at_acquisition")
            raw["new_house_acquisition_date"] = _iso(v["new_house_acquisition_date"])
            if v.get("new_house_contract_date"):
                raw["new_house_contract_date"] = _iso(v["new_house_contract_date"])
            raw["house_count_before_new"] = str(int(v["house_count_before_new"]))
            old_reg, new_reg = v["old_house_regulated_at_new_acquisition"], v["new_house_regulated_at_acquisition"]
            raw["old_house_regulated_at_new_acquisition"] = yn(old_reg)
            raw["new_house_regulated_at_acquisition"] = yn(new_reg)
            if old_reg and new_reg and v.get("new_area_designation_date"):
                raw["new_area_designation_date"] = _iso(v["new_area_designation_date"])
            if old_reg and new_reg:
                _need(v, "new_contract_before_designation")
                raw["new_contract_before_designation"] = yn(v["new_contract_before_designation"])
        elif reason in ("parent_care", "marriage"):
            _need(v, "merge_date", "one_house_each_before_merge")
            raw["merge_date"] = _iso(v["merge_date"])
            raw["eligible_houses_before_merge"] = yn(v["one_house_each_before_merge"])
            if reason == "parent_care":
                _need(v, "parent_qualified", "was_separate_household")
                raw["parent_qualified"] = yn(v["parent_qualified"])
                raw["was_separate_household"] = yn(v["was_separate_household"])

    if house_count >= 2:
        _need(v, "transfer_house_regulated_at_transfer", "has_special_houses")
        raw["transfer_house_regulated_at_transfer"] = yn(v["transfer_house_regulated_at_transfer"])
        raw["has_special_houses"] = yn(v["has_special_houses"])
        if v["transfer_date"] >= RESUME_DATE and (v.get("contract_date") or v.get("grace_requested")):
            if v.get("grace_requested"):
                _need(v, "contract_date", "deposit_date")
                raw["deposit_date"] = _iso(v["deposit_date"])
            _need(v, "extended_grace_area", "land_transaction_permit_required")
            raw["contract_date"] = _iso(v["contract_date"])
            raw["extended_grace_area"] = yn(v["extended_grace_area"])
            raw["land_transaction_permit_required"] = yn(v["land_transaction_permit_required"])
            if v.get("land_transaction_permit_required"):
                _need(v, "permit_application_date", "permit_received")
                raw["permit_application_date"] = _iso(v["permit_application_date"])
                raw["permit_received"] = yn(v["permit_received"])

    return raw, not v.get("basic_deduction_used", False)
