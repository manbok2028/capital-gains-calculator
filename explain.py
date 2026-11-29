"""계산 결과를 화면에 보여 주기 위한 설명 데이터: 적용 법령, 산출 과정 표, 구간별 세액 표 (순수 함수)

※ 2026-11-29 현재 시행 법령을 기준으로 검증했습니다.
"""

from fractions import Fraction

from exemption import format_won

LEGAL_NOTE = "2026-11-29 현재 국가법령정보센터 시행 법령 기준입니다. 사실관계와 증빙에 따라 결과가 달라질 수 있습니다."

# 판정별 화면 표시: (알림 종류, 제목)
STATUS_VIEW = {
    "EXEMPT": ("success", "비과세"),
    "HIGH_VALUE_PARTIAL": ("info", "고가주택 (12억 초과분만 과세)"),
    "TAXABLE": ("info", "일반 과세 (비과세 요건 미충족)"),
    "MULTI_TAXABLE": ("info", "다주택 일반과세 (중과 아님)"),
    "SURCHARGE": ("warning", "다주택 중과"),
    "CONSULT": ("warning", "세무사 상담 필요 (자동 계산 범위 밖)"),
}

_BASIS = {
    "gain": ("양도차익 = 양도가액 - 취득가액 - 필요경비", "소득세법 제95조 제1항, 제97조"),
    "one_house": ("1세대 1주택 비과세 (보유 2년, 조정대상지역 취득 시 거주 2년, 12억 기준)",
                  "소득세법 제89조 제1항 제3호, 시행령 제154조"),
    "high_value": ("고가주택 12억 초과분 안분 과세", "소득세법 제95조 제3항, 시행령 제160조"),
    "ltd": ("장기보유특별공제 (표1 일반, 표2 1세대 1주택)", "소득세법 제95조 제2항"),
    "basic_deduction": ("양도소득 기본공제 연 250만원", "소득세법 제103조"),
    "rate": ("양도소득세 세율 (기본세율, 단기보유 1년 미만 70%, 2년 미만 60%)", "소득세법 제104조 제1항"),
    "local": ("양도소득 개인지방소득세 (산출세액의 10%)", "지방세법 제103조의3"),
    "filing": ("예정신고·납부 (양도일이 속하는 달의 말일부터 2개월)", "소득세법 제105조"),
    "temporary": ("일시적 2주택 비과세 특례 (대통령령 제36737호 반영)", "소득세법 시행령 제155조 제1항"),
    "parent_care": ("동거봉양 합가 비과세 특례", "소득세법 시행령 제155조 제4항"),
    "marriage": ("혼인 합가 비과세 특례", "소득세법 시행령 제155조 제5항"),
    "surcharge": ("다주택 중과 (조정대상지역 2주택 +20%p, 3주택 이상 +30%p, 장기보유특별공제 배제)",
                  "소득세법 제104조 제7항, 시행령 제167조의3, 제167조의10"),
    "deferral": ("보유 2년 이상 다주택의 중과 배제와 토지거래허가 경과조치",
                 "소득세법 시행령 제167조의3 제1항 제12호의2, 제167조의10 제1항 제12호의2"),
}


def legal_basis(result, raw):
    """이번 계산에 실제로 쓰인 법령 항목을 [{'항목','근거'}...]로 돌려준다."""
    status = result["status"]
    keys = ["gain"]
    if status == "CONSULT":
        keys = []
    else:
        if status in ("EXEMPT", "HIGH_VALUE_PARTIAL") or result.get("temporary_two"):
            keys.append("one_house")
        if status == "HIGH_VALUE_PARTIAL":
            keys.append("high_value")
        base = result.get("base") or {}
        if base.get("ltd_table") in ("table1", "table2"):
            keys.append("ltd")
        keys += ["basic_deduction", "rate", "local", "filing"]
    reason = str(raw.get("two_house_reason", "")).strip()
    if result.get("temporary_two") is not None or status == "CONSULT":
        if reason in ("temporary", "parent_care", "marriage"):
            keys.insert(0 if status == "CONSULT" else 1, reason)
    if status == "SURCHARGE":
        keys.append("surcharge")
    if result["exemption"].get("multi_house_regime") in ("DEFERRED", "GRACE"):
        keys.append("deferral")
    seen, rows = set(), []
    for k in keys:
        if k not in seen:
            seen.add(k)
            rows.append({"항목": _BASIS[k][0], "근거": _BASIS[k][1]})
    return rows


def process_rows(case, result):
    """예상세액 산출 과정을 [{'단계','금액','설명'}...]로 돌려준다. (비과세·상담 사례는 해당 단계만)"""
    base = result.get("base")
    if base is None:
        return []
    gain = base["gain"]
    rows = [
        {"단계": "양도가액", "금액": format_won(case["transfer_price"]), "설명": ""},
        {"단계": "취득가액", "금액": _minus(case["acquisition_price"]), "설명": ""},
        {"단계": "필요경비", "금액": _minus(case["expenses"]), "설명": "취득가액 외 비용"},
        {"단계": "양도차익", "금액": _signed(gain), "설명": "양도가액 - 취득가액 - 필요경비"},
    ]
    if base["taxable_gain"] != gain or result["status"] == "HIGH_VALUE_PARTIAL":
        ratio = result["exemption"].get("taxable_ratio")
        note = f"고가주택 안분 비율 {ratio.numerator}/{ratio.denominator}" if ratio else ""
        rows.append({"단계": "과세 대상 양도차익", "금액": format_won(base["taxable_gain"]), "설명": note})
    if base["taxable_gain"] > 0:
        table = {"table1": "일반 공제표", "table2": "1세대 1주택 공제표", "none": "적용 안 함"}[base["ltd_table"]]
        rows += [
            {"단계": f"장기보유특별공제 ({base['ltd_rate_pct']}%)", "금액": _minus(base["ltd_amount"]), "설명": table},
            {"단계": "양도소득금액", "금액": format_won(base["income_amount"]), "설명": ""},
            {"단계": "기본공제", "금액": _minus(base["basic_deduction"]), "설명": "연 250만원"},
            {"단계": "과세표준", "금액": format_won(base["tax_base"]), "설명": ""},
        ]
    if result["income_tax"] is not None and base["tax_base"] > 0:
        rows += [
            {"단계": "양도소득세 납부예상액", "금액": format_won(result["income_tax"]),
             "설명": rate_text(result) + " · 10원 미만 절사"},
            {"단계": "지방소득세 납부예상액", "금액": format_won(result["local_tax"]), "설명": "10원 미만 절사"},
            {"단계": "납부할 세금 합계", "금액": format_won(result["total_tax"]), "설명": "산출세액 + 지방소득세"},
        ]
    return rows


def _minus(n):
    return "0원" if n == 0 else "-" + format_won(n)


def _signed(n):
    return format_won(n) if n >= 0 else "-" + format_won(-n)


def rate_text(result):
    kind = result.get("rate_kind")
    if kind == "short":
        return f"단기보유 세율 {result['rate_pct']}%"
    if kind == "surcharge":
        return f"중과세율 (기본세율 + {result['rate_pct']}%p)"
    return "기본세율 (6~45% 누진)"


def bracket_rows(result, rules):
    """구간별 세액 표. 기본세율·중과세율이 적용된 경우에만 돌려주고, 단기보유 세율이면 None.

    반환: (구간 행 목록, 합계 세액). 합계는 엔진의 산출세액과 같아야 한다(시험에서 검증).
    """
    base_info = result.get("base")
    if base_info is None or base_info["tax_base"] <= 0 or result.get("rate_kind") not in ("basic", "surcharge"):
        return None
    tax_base = base_info["tax_base"]
    extra = result["exemption"].get("surcharge_pct", 0) if result.get("rate_kind") == "surcharge" else 0
    rows, lower, total = [], 0, Fraction(0)
    for b in rules["basic_rates"]:
        upper = b["upper"] if b["upper"] is not None else tax_base
        part = min(tax_base, upper) - lower
        if part > 0:
            rate = b["rate_pct"] + extra
            tax = Fraction(part * rate, 100)
            total += tax
            span = f"{format_won(lower)} 초과 ~ {format_won(b['upper'])}" if b["upper"] else f"{format_won(lower)} 초과"
            rows.append({"과세표준 구간": span, "해당 금액": format_won(part), "세율": f"{rate}%", "세액": format_won(int(tax))})
        if tax_base <= upper:
            break
        lower = upper
    return rows, int(total)
