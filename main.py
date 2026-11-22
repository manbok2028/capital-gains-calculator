"""양도소득세 계산기 (국내 주택, 1세대 1주택 중심) - 고객용 콘솔 프로그램"""

from calculator import calculate, describe_result
from exemption import parse_scope
from inputs import parse_date, parse_won
from run_cases import run_all

INTRO = """=== 양도소득세 계산기 (주택) ===
자동 계산 범위: 국내 주택을 매매로 취득해 양도하는 경우 (1세대 1주택 및 2주택 특례 비과세 판정 + 일반 과세)
일시적 2주택, 동거봉양 합가, 혼인 합가 비과세 특례와 다주택 중과를 판정합니다. 분양권·입주권, 상속·증여 취득 등은 계산하지 않고 상담을 안내합니다.
"""


def ask(prompt, parse=None, optional=False):
    """입력을 받아 parse로 검증한다. 형식이 틀리면 안내 후 다시 묻는다. 문자열을 돌려준다."""
    while True:
        text = input(prompt).strip()
        if optional and not text:
            return ""
        try:
            if parse:
                parse(text)
            return text
        except ValueError as e:
            print(f"  → {e}")


def ask_yes_no(prompt):
    while True:
        text = input(prompt + " (y/n): ").strip().lower()
        if text in ("y", "yes", "예", "네"):
            return True
        if text in ("n", "no", "아니오", "아니요"):
            return False
        print("  → y 또는 n으로 입력하세요.")


def parse_house_count(text):
    try:
        n = int(text)
    except ValueError:
        raise ValueError("주택 수는 숫자로 입력하세요.")
    if n < 1:
        raise ValueError("주택 수는 1 이상이어야 합니다. (양도하는 주택 포함)")


def parse_two_house_choice(text):
    if text not in ("1", "2", "3", "4"):
        raise ValueError("1, 2, 3, 4 중에서 입력하세요.")


def parse_acquisition(text):
    parse_scope({"acquisition_type": text})


def collect_input():
    """고객에게 질문해서 계산용 입력(dict)과 기본공제 사용 가능 여부를 만든다."""
    raw = {}
    raw["acquisition_date"] = ask("취득일 (예: 2018-05-10): ", parse_date)
    raw["transfer_date"] = ask("양도일 (예: 2026-11-20): ", parse_date)
    raw["acquisition_price"] = ask("취득가액 (예: 5억, 500000000): ", parse_won)
    raw["transfer_price"] = ask("양도가액 (예: 13억5000만): ", parse_won)
    raw["expenses"] = ask("취득가액 외 필요경비 합계 - 취득세, 중개수수료, 자본적지출 등 (없으면 Enter): ",
                          parse_won, optional=True) or "0"
    raw["house_count"] = ask("양도일 현재 본인과 배우자 등 같은 세대가 보유한 주택 수 (양도하는 주택 포함): ",
                             parse_house_count)
    if raw["house_count"] == "2":
        print("\n[2주택 확인] 양도하는 주택 외에 한 채가 더 있는 이유를 알려주세요.")
        choice = ask("1) 신규주택을 새로 샀다  2) 부모님 동거봉양을 위해 세대를 합쳤다  3) 혼인으로 세대를 합쳤다  "
                     "4) 그 밖의 이유 : ", parse_two_house_choice)
        reason = {"1": "temporary", "2": "parent_care", "3": "marriage", "4": "other"}[choice]
        raw["two_house_reason"] = reason
        if reason == "other":
            pass
        elif reason == "temporary":
            raw["new_house_acquisition_date"] = ask("신규주택 취득일 (잔금일 등): ", parse_date)
            raw["new_house_contract_date"] = ask("신규주택 매매계약 후 계약금을 지급한 날 (모르면 Enter): ",
                                                 parse_date, optional=True)
            raw["house_count_before_new"] = ask("신규주택을 취득하기 직전 세대가 보유한 주택 수 (종전주택만 있었다면 1): ",
                                                parse_house_count)
            old_reg = ask_yes_no("신규주택 취득일 현재 종전주택이 조정대상지역에 있었습니까?")
            new_reg = ask_yes_no("신규주택이 취득일 현재 조정대상지역에 있었습니까?")
            raw["old_house_regulated_at_new_acquisition"] = "예" if old_reg else "아니오"
            raw["new_house_regulated_at_acquisition"] = "예" if new_reg else "아니오"
            if old_reg and new_reg:
                raw["new_area_designation_date"] = ask("신규주택 소재지가 조정대상지역으로 공고된 날 (모르면 Enter): ",
                                                       parse_date, optional=True)
        else:
            what = "합가한 날" if reason == "parent_care" else "혼인신고일"
            raw["merge_date"] = ask(f"{what}: ", parse_date)
            raw["one_house_each_before_merge"] = "예" if ask_yes_no(
                "합가(혼인) 직전에 양쪽 세대가 각각 정확히 1주택씩, 합쳐서 2주택이었습니까?") else "아니오"
            if reason == "parent_care":
                raw["parent_qualified"] = "예" if ask_yes_no(
                    "합가 당시 직계존속(배우자의 직계존속 포함) 중 60세 이상인 분이 계셨습니까? "
                    "(60세 미만이라도 질병 요양급여 대상 등 법령 요건에 해당하면 y)") else "아니오"
                raw["was_separate_household"] = "예" if ask_yes_no(
                    "합가 전에는 실제로 부모님과 별도 세대(생계를 따로)였습니까?") else "아니오"
        print()
    if int(raw["house_count"]) >= 2:
        print("[다주택 확인] 특례 요건을 충족하지 못하는 경우 다주택 과세 여부를 판단하는 데 필요한 질문입니다.")
        raw["transfer_house_regulated_at_transfer"] = "예" if ask_yes_no(
            "양도일 현재 양도하는 주택이 조정대상지역에 있습니까?") else "아니오"
        raw["has_special_houses"] = "예" if ask_yes_no(
            "분양권·입주권, 상속받은 주택, 지방 저가주택(기준시가 3억 이하), 장기임대주택 등 주택 수 계산에 영향을 줄 수 있는 주택이 있습니까?"
        ) else "아니오"
        if parse_date(raw["transfer_date"]) >= parse_date("2026-05-10"):
            raw["contract_date"] = ask("양도하는 주택의 매매계약을 맺고 계약금을 지급한 날 - 2026-05-09 이전 계약분 경과조치 확인용 (모르면 Enter): ",
                                       parse_date, optional=True)
            if raw["contract_date"]:
                raw["new_designated_area"] = "예" if ask_yes_no(
                    "양도하는 주택이 2025-10-16에 새로 조정대상지역으로 지정된 지역에 있습니까?") else "아니오"
        print()
    raw["acquisition_type"] = ask("취득 원인 (매매/상속/증여/기타): ", parse_acquisition)
    raw["regulated_at_acquisition"] = "예" if ask_yes_no("취득 당시 조정대상지역이었습니까?") else "아니오"
    if ask_yes_no("이 주택에 직접 거주하셨습니까?"):
        raw["residence_start"] = ask("거주 시작일: ", parse_date)
        raw["residence_end"] = ask("거주 종료일 (지금도 거주 중이면 양도일): ", parse_date)
    available = not ask_yes_no("올해 이미 다른 양도소득에서 기본공제(연 250만원)를 받으셨습니까?")
    return raw, available


def mode_calculate():
    while True:
        print()
        raw, available = collect_input()
        try:
            result = calculate(raw, basic_deduction_available=available)
        except ValueError as e:
            print(f"\n입력을 확인해 주세요: {e}\n처음부터 다시 입력합니다.")
            continue
        line = "#" + "-" * 39
        print(f"\n{line}\n# 계산 결과\n{line}")
        print(describe_result(result))
        return


def main():
    print(INTRO)
    print("[메뉴]\n1. 양도소득세 계산\n2. 테스트 케이스 실행 (검증용)")
    while True:
        choice = input("선택: ").strip()
        if choice == "1":
            mode_calculate()
            break
        if choice == "2":
            run_all()
            break
        print("입력 형식 오류: 1 또는 2를 입력하세요.")


if __name__ == "__main__":
    main()
