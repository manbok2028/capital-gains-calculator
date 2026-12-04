"""양도소득세 계산기 (주택) - Streamlit 웹 화면

계산은 기존 파이썬 엔진(calculator.py 등)이 그대로 맡고, 이 파일은 입력 화면과 결과 표시만 담당한다.
입력값은 파일·DB에 저장하지 않으며 계산이 끝나면 화면 세션 메모리에만 남는다.
"""

import os
from datetime import date

import streamlit as st

from calculator import NOTICE, calculate
from core import load_rules
from exemption import format_won
from explain import LEGAL_NOTE, STATUS_VIEW, bracket_rows, legal_basis, process_rows, rate_text
from inputs import normalize_case, parse_won
from release import access_decision, load_release
from webform import ACQUISITION_TYPES, REASON_OPTIONS, RESUME_DATE, build_raw

st.set_page_config(page_title="양도소득세 계산기 (주택)", page_icon="🏠", layout="centered",
                   initial_sidebar_state="collapsed")
st.markdown("""
<style>
.block-container {padding-top: 1.2rem; padding-bottom: 3rem; max-width: 760px;}
div[data-testid="stTable"], div[data-testid="stDataFrame"] {overflow-x: auto;}
@media (max-width: 640px) {h1 {font-size: 1.5rem !important;} h2, h3 {font-size: 1.15rem !important;}}
</style>
""", unsafe_allow_html=True)

MIN_DATE, MAX_DATE = date(1970, 1, 1), date(2040, 12, 31)
YES_NO = ["예", "아니오"]


def secret_code():
    try:
        return st.secrets.get("preview_code")
    except Exception:  # secrets 파일이 없으면 접속 코드 없음
        return None


# ---------------------------------------------------------------- 공개 승인 게이트
release = load_release()
decision = access_decision(release, secret_code(), st.session_state.get("_code", ""),
                           os.environ.get("ALLOW_LOCAL_PREVIEW") == "1")
if decision == "need_code":
    st.title("🏠 양도소득세 계산기")
    st.warning("시험판입니다. 세법 검증과 승인이 끝나기 전이라 접속 코드가 필요합니다.")
    if st.session_state.get("_code"):
        st.error("접속 코드가 맞지 않습니다.")
    with st.form("gate"):
        typed = st.text_input("접속 코드", type="password")
        if st.form_submit_button("열기"):
            st.session_state["_code"] = typed
            st.rerun()
    st.stop()
if decision == "blocked":
    st.title("🏠 양도소득세 계산기")
    st.error("아직 공개되지 않은 계산기입니다. (세법 검증과 승인 전)")
    st.stop()


def yesno(label, key, help=None):
    """예/아니오를 아무것도 고르지 않은 상태로 시작하는 선택. 결과는 True/False/None."""
    v = st.radio(label, YES_NO, index=None, horizontal=True, key=key, help=help)
    return None if v is None else v == "예"


def money(label, key, placeholder, optional=False, help=None):
    text = st.text_input(label, key=key, placeholder=placeholder, help=help)
    if text.strip():
        try:
            st.caption(f"= {format_won(parse_won(text))}")
        except ValueError as e:
            st.caption(f":red[{e}]")
    elif not optional:
        st.caption("숫자 또는 '5억', '12억5000만'처럼 입력하세요.")
    return text.strip()


def date_pick(label, key, help=None):
    return st.date_input(label, value=None, min_value=MIN_DATE, max_value=MAX_DATE, format="YYYY-MM-DD",
                         key=key, help=help)


# ---------------------------------------------------------------- 머리말
st.title("🏠 양도소득세 계산기")
st.caption("국내 주택 양도 · 2026년 양도분 현행법 기준")
if decision == "ok_preview":
    st.warning("⚠️ **시험판** — 세법 검증과 승인 전입니다. 공개용이 아니며 결과를 신고에 쓰지 마세요.")
with st.expander("자동 계산 범위와 개인정보 안내", expanded=False):
    st.markdown("""
**계산하는 경우**: 국내 주택을 매매로 취득해 양도하는 경우의 1세대 1주택 비과세, 일시적 2주택, 동거봉양 합가, 혼인 합가 특례,
다주택 중과와 일반과세, 고가주택(12억 초과분) 과세입니다.

**계산하지 않고 상담을 안내하는 경우**: 분양권·입주권, 상속·증여로 취득한 주택, 소형 신축·장기임대 등 주택 수 계산에 영향을 주는 주택이 있는 경우,
2022년 5월 10일 전 양도분 등입니다.

**개인정보**: 입력값은 브라우저에서 앱 호스팅 서버로 전송되어 계산되지만 이 앱은 파일이나 데이터베이스에 저장하지 않습니다.
이름, 주소, 주민등록번호 같은 정보는 입력받지 마세요. 호스팅 서비스의 접속 기록 처리는 별도입니다.
""")

# ---------------------------------------------------------------- 0. 자동 계산 범위
st.header("0. 자동 계산 범위 확인")
is_resident = yesno("양도일 현재 소득세법상 거주자입니까?", "is_resident")
joint_ownership = yesno("양도하는 주택이 공동명의입니까?", "joint_ownership")
other_transfers = yesno("2026년에 이 건 외의 토지·건물·부동산 권리 등을 양도했습니까?", "other_transfers")
complex_assets = yesno("세대가 분양권·조합원입주권 또는 주택 수에 영향을 줄 수 있는 복합 자산을 보유했습니까?", "complex_assets")

# ---------------------------------------------------------------- 1. 양도하는 주택
st.header("1. 양도하는 주택")
c1, c2 = st.columns(2)
with c1:
    acq_date = date_pick("취득일", "acq_date", help="잔금을 청산한 날 등 취득시기")
with c2:
    tr_date = date_pick("양도일", "tr_date", help="잔금을 받은 날 등 양도시기")
acq_price = money("취득가액", "acq_price", "예: 5억")
tr_price = money("양도가액", "tr_price", "예: 13억5000만")
expenses = money("취득가액 외 필요경비 합계", "expenses", "없으면 비워 두세요", optional=True,
                 help="취득세, 중개수수료, 자본적지출 등")
acq_type = st.radio("취득 원인", ACQUISITION_TYPES, index=None, horizontal=True, key="acq_type")
reg_acq = yesno("취득 당시 양도하는 주택이 조정대상지역에 있었습니까?", "reg_acq",
                help="2017년 8월 3일 이후 조정대상지역에서 취득했다면 비과세에 거주 2년이 필요합니다.")
regulated_contract_exception = None
if reg_acq:
    regulated_contract_exception = yesno(
        "조정대상지역 공고 전에 매매계약과 계약금 지급을 마쳤고, 계약금 지급일 현재 세대가 무주택이었습니까?",
        "reg_contract_exception")
lived = yesno("이 주택에 직접 거주하셨습니까?", "lived")
res_start = res_end = None
multiple_residence_periods = False
if lived:
    r1, r2 = st.columns(2)
    with r1:
        res_start = date_pick("거주 시작일", "res_start")
    with r2:
        res_end = date_pick("거주 종료일", "res_end", help="지금도 거주 중이면 양도일")
    multiple_residence_periods = yesno("전입·전출이 반복되어 거주기간이 둘 이상의 구간입니까?", "multi_residence")

# ---------------------------------------------------------------- 2. 세대 보유 주택
st.header("2. 세대 보유 주택")
house_count = st.number_input("양도일 현재 본인과 배우자 등 같은 세대가 보유한 주택 수 (양도하는 주택 포함)",
                              min_value=1, max_value=20, value=1, step=1, key="house_count")
vals = {}
if house_count == 2:
    st.subheader("2주택 확인")
    reason_key = st.selectbox("양도하는 주택 외에 한 채가 더 있는 이유", list(REASON_OPTIONS), index=None,
                              format_func=REASON_OPTIONS.get, placeholder="선택하세요", key="reason")
    vals["two_house_reason"] = reason_key
    if reason_key == "temporary":
        vals["new_house_acquisition_date"] = date_pick("신규주택 취득일", "new_date", help="잔금일 등")
        has_c = st.checkbox("신규주택 매매계약 후 계약금을 지급한 날을 알고 있습니다", key="new_c_known")
        vals["new_house_contract_date"] = date_pick("신규주택 계약금 지급일", "new_c_date") if has_c else None
        vals["house_count_before_new"] = st.number_input("신규주택을 취득하기 직전 세대가 보유한 주택 수 (종전주택만 있었다면 1)",
                                                        min_value=1, max_value=20, value=1, key="before_new")
        vals["old_house_regulated_at_new_acquisition"] = yesno("신규주택 취득일 현재 종전주택(양도하는 주택)이 조정대상지역에 있었습니까?", "old_reg")
        vals["new_house_regulated_at_acquisition"] = yesno("신규주택이 취득일 현재 조정대상지역에 있었습니까?", "new_reg")
        if vals["old_house_regulated_at_new_acquisition"] and vals["new_house_regulated_at_acquisition"]:
            vals["new_contract_before_designation"] = yesno(
                "신규주택을 조정대상지역 공고 전에 계약하고 계약금을 지급했습니까?", "before_designation")
    elif reason_key in ("parent_care", "marriage"):
        vals["merge_date"] = date_pick("합가한 날" if reason_key == "parent_care" else "혼인신고일", "merge_date")
        merge_question = ("혼인 직전 법정 유형(각자 1주택 또는 60세 이상 직계존속을 봉양하는 무주택자 측 1주택 포함)으로 합계 2주택이었습니까?"
                          if reason_key == "marriage" else
                          "합가 직전에 양쪽 세대가 각각 정확히 1주택씩, 합쳐서 2주택이었습니까?")
        vals["one_house_each_before_merge"] = yesno(merge_question, "each_one")
        if reason_key == "parent_care":
            vals["parent_qualified"] = yesno("합가 당시 직계존속(배우자의 직계존속 포함) 중 60세 이상인 분이 계셨습니까?", "parent_ok",
                                             help="60세 미만이어도 질병 요양급여 대상 등 법령 요건에 해당하면 '예'")
            vals["was_separate_household"] = yesno("합가 전에는 실제로 부모님과 별도 세대(생계를 따로)였습니까?", "separate")

contract_date = None
deposit_date = None
has_ct = False
extended_grace_area = None
permit_required = None
permit_application_date = None
permit_received = None
if house_count >= 2:
    st.subheader("다주택 확인")
    st.caption("특례 요건을 충족하지 못하는 경우 다주택 과세 여부를 판단하는 데 필요한 질문입니다.")
    vals["transfer_house_regulated_at_transfer"] = yesno("양도일 현재 양도하는 주택이 조정대상지역에 있습니까?", "reg_tr")
    vals["has_special_houses"] = yesno("분양권·입주권, 상속받은 주택, 지방 저가주택(기준시가 3억 이하), 장기임대주택 등 "
                                       "주택 수 계산에 영향을 줄 수 있는 주택이 있습니까?", "special")
    if tr_date is not None and tr_date >= RESUME_DATE:
        has_ct = st.checkbox("매매계약서와 계약금 수령 증빙으로 중과 경과조치를 확인합니다",
                             key="ct_known")
        if has_ct:
            contract_date = date_pick("양도하는 주택 매매계약 체결일", "ct_date")
            deposit_date = date_pick("양도하는 주택 계약금 수령일", "deposit_date")
            extended_grace_area = yesno(
                "양도주택이 법령상 6개월 경과조치 지역(서울 21개 구 또는 지정 경기 지역)에 있습니까?", "extended_area",
                help="서울: 성동·마포·강동·영등포·양천·동작·광진·중·종로·서대문·강서·노원·성북·구로·동대문·관악·은평·중랑·금천·강북·도봉구. 경기: 수원 장안·팔달·영통, 성남 전 구, 안양 동안, 과천, 용인 수지, 광명, 하남, 의왕")
            permit_required = yesno("주택부수토지가 토지거래허가 대상입니까?", "permit_required")
            if permit_required:
                permit_application_date = date_pick("토지거래허가 신청일", "permit_application")
                permit_received = yesno("해당 신청에 대해 토지거래허가를 받았습니까?", "permit_received")
vals.update({"contract_date": contract_date, "deposit_date": deposit_date, "grace_requested": has_ct,
             "extended_grace_area": extended_grace_area,
             "land_transaction_permit_required": permit_required,
             "permit_application_date": permit_application_date, "permit_received": permit_received})

# ---------------------------------------------------------------- 3. 기본공제
st.header("3. 기본공제")
used = st.checkbox("올해 이미 다른 양도소득에서 기본공제(연 250만원)를 받았습니다", key="used_basic")

vals.update({"acquisition_date": acq_date, "transfer_date": tr_date, "acquisition_price": acq_price,
             "transfer_price": tr_price, "expenses": expenses, "house_count": int(house_count),
             "acquisition_type": acq_type, "regulated_at_acquisition": reg_acq, "lived": lived,
             "regulated_contract_exception": regulated_contract_exception,
             "residence_start": res_start, "residence_end": res_end,
             "multiple_residence_periods": multiple_residence_periods, "basic_deduction_used": used})
vals.update({"is_resident": is_resident, "joint_ownership": joint_ownership,
             "other_transfers_same_year": other_transfers,
             "has_rights_or_complex_assets": complex_assets})


# ---------------------------------------------------------------- 결과 표시
def show_result(result, raw, rules):
    case = normalize_case(raw)
    kind, title = STATUS_VIEW[result["status"]]
    getattr(st, kind)(f"### 판정: {title}")

    st.subheader("판단 근거")
    for reason in result["exemption"]["reasons"]:
        st.markdown(f"- {reason}")
    per = result["periods"]
    st.caption(f"보유기간 {per['holding_years']}년 · 거주기간 {per['residence_years']}년 (만 연수)")

    if result["status"] == "CONSULT":
        st.info("이 사례는 자동 계산하지 않습니다. 세무사 상담을 이용해 주세요.")
    else:
        total = result["total_tax"]
        st.metric("예상 납부 세액 (양도소득세 + 지방소득세)", format_won(total))
        st.subheader("예상세액 산출 과정")
        st.table(process_rows(case, result))
        if result.get("compare"):
            cmp_ = result["compare"]
            st.info(f"보유 2년 미만이라 단기보유 세율 {cmp_['short_pct']}% 세액 {format_won(cmp_['short_tax'])}과 "
                    f"중과세율 세액 {format_won(cmp_['surcharge_tax'])} 중 큰 금액을 적용했습니다.")
        br = bracket_rows(result, rules)
        if br:
            with st.expander("구간별 세액 보기"):
                st.table(br[0])
                st.caption(f"구간별 세액을 합쳐 원 미만을 절사한 뒤 납부액에서 10원 미만을 절사합니다. 적용 세율: {rate_text(result)}")
        if result["status"] == "EXEMPT":
            st.success("전액 비과세로 판정된 1세대 1주택 양도는 일반적으로 양도소득세 예정신고 의무가 없습니다. "
                       "다만 주택 수·거주기간·특례 증빙은 보관하고, 사실관계가 복합하면 신고 전 확인하세요.")
        elif result["base"]["gain"] <= 0:
            st.caption("양도차익이 없거나 양도차손이 발생해도 양도일이 속하는 달의 말일부터 2개월 이내 예정신고 대상입니다.")
        else:
            st.caption("신고·납부: 양도일이 속하는 달의 말일부터 2개월 이내 (예정신고)")
        st.caption("표시 납부세액은 양도소득세와 개인지방소득세 각각 10원 미만 끝수를 절사했습니다.")

    with st.expander("적용 법령"):
        st.table(legal_basis(result, raw))
        st.caption(LEGAL_NOTE)
    st.markdown(
        "결과 확인 자료  \n"
        "[1세대 1주택 비과세 가이드](https://taxcompass.kr/1house-capital-gains-tax-exemption/)  \n"
        "[소득세법 제89조](https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1031132269) · "
        "[소득세법 시행령 제154조](https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1032960905)"
    )
    st.caption(NOTICE)


if st.button("계산하기", type="primary", use_container_width=True):
    try:
        raw, available = build_raw(vals)
        rules = load_rules()
        result = calculate(raw, rules, basic_deduction_available=available)
    except ValueError as e:
        st.error(f"입력을 확인해 주세요: {e}")
    else:
        show_result(result, raw, rules)
