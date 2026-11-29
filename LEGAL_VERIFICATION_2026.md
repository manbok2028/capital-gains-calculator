# 2026년 양도소득세 계산기 법령 검증 보고

- 기준일: 2026-11-29
- 대상: 거주자가 2026년에 양도하는 국내 완공 주택
- 검증 브랜치: `review/safe-patch-v1`
- 기준 커밋: `5191a82e56594a67e6dd4625c5f1810bcaf26df6`
- 공개 상태: 미승인(`release.json: approved=false`)

## 1. 원본 보존

수정 전 저장소에는 별도 backup, tag, stash가 없었다. 다음 백업을 새로 만들고 검증했다.

`/home/kim_man_bok/codyssey/capital-gains-backups/20261129-pre-safe-patch/`

- `history.bundle`: 모든 로컬·원격 참조의 완전한 Git 이력, `git bundle verify` 통과
- `working-tree.tar.gz`: `.git`, `.venv`, `__pycache__`를 제외한 수정 전 작업트리
- `tracked-working-tree.patch`: 기존 추적 파일 변경분
- `git-status.txt`, `SHA256SUMS`: 상태와 무결성 기록

`main`과 `origin/main`은 기준 커밋에 그대로 남아 있다.

## 2. 공식 근거

아래 링크의 시행일과 조문을 직접 확인했다.

- [소득세법 시행령(2026-10-01 시행, 대통령령 제36737호)](https://law.go.kr/lsInfoP.do?lsId=003956)
- [시행령 제154조·제155조 포함 전체 원문 PDF](https://www.law.go.kr/LSW/lsPdfPrint.do?ancYnChk=0&bylChaChk=N&efGubun=Y&efYd=20261001&joAllCheck=Y&joEfOutPutYn=on&lsiSeq=290841&mokChaChk=N)
- [시행령 제155조 일시적 2주택·동거봉양·혼인 특례](https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1033241393)
- [소득세법 제89조 비과세 양도소득](https://law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1021860977)
- [소득세법 제95조 장기보유특별공제](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1030576453)
- [소득세법 제103조 양도소득 기본공제](https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1031623847)
- [소득세법 제104조 제7항 다주택 중과](https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1032216825)
- [소득세법 제105조 예정신고](https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1031176997)
- [국고금 관리법 제47조 국세 10원 미만 끝수](https://www.law.go.kr/LSW/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1028611839)
- [지방세기본법 제59조 국고금 관리법 준용](https://www.law.go.kr/LSW/lsSideInfoP.do?docCls=jo&joBrNo=00&joNo=0059&lsiSeq=290139&urlMode=lsScJoRltInfoR)
- [국세청 양도소득세 신고 안내(전액 비과세는 일반적으로 신고 불필요)](https://www.nts.go.kr/upload/ti_tax/04/%EC%96%91%EB%8F%84%EC%86%8C%EB%93%9D%EC%84%B8%20%EA%B0%9C%EC%9A%94%20%EB%B0%8F%20%EC%9E%AC%EC%99%B8%EA%B5%AD%EB%AF%BC%20%EC%9D%98%EB%AF%B8.pdf)

## 3. 수정 전후 비교

| 항목 | 수정 전 | 안전 패치 후 |
|---|---|---|
| 지원 연도 | 다른 연도도 현행 규칙으로 계산 가능 | 2026년 외 양도는 세액을 계산하지 않고 상담 안내 |
| 다주택 중과 배제 | 보유기간과 무관하게 유예·경과조치 적용 가능 | 보유 2년 이상 선행요건을 확인하고, 미달 시 단기세율과 중과세액 비교 |
| 토지거래허가 | 계약일과 4·6개월만 확인 | 2026-05-09까지 허가 신청, 실제 허가, 계약금 수수, 4·6개월 및 2026-09-09·11-09 절대기한 구분 |
| 일시적 2주택 | 2년/3년과 8월 4일·10월 1일 경계 구현 | 공고 전 계약·계약금 지급 예외를 명시적으로 확인 |
| 조정대상지역 거주요건 | 취득일·지역만 확인 | 공고 전 계약·계약금 지급 당시 무주택 예외 확인 |
| 거주자 | 미확인 | 비거주자는 자동 계산 차단 |
| 공동명의 | 단독명의처럼 계산 가능 | 지분별 계산·주택 수 문제로 상담 전환 |
| 분양권·입주권 | 다주택 질문에서만 일부 차단 | 주택 수와 무관하게 복합자산 확인 후 상담 전환 |
| 같은 해 복수 양도 | 기본공제 사용 여부만 확인 | 합산과세·확정신고 문제로 자동 계산 차단 |
| 동거봉양·혼인 | 기본적인 10년·60세·각 1주택 확인 | 혼인의 추가 법정 주택보유 유형 문구 보완 |
| 여러 거주구간 | 한 구간만 계산 | 여러 전입·전출 구간이면 상담 전환 |
| 세액 끝수 | 원 단위 결과 표시 | 국세·개인지방소득세 각각 10원 미만 절사 |
| 전액 비과세 안내 | 모든 결과에 2개월 예정신고 문구 | 전액 비과세는 일반적으로 예정신고 불필요, 증빙 보관 안내 |
| 테스트 러너 | 사례 실패여도 종료코드 0 가능 | 실패 시 종료코드 1 |

## 4. 자동 계산 범위와 제외 범위

자동 계산은 사용자가 확인한 사실만으로 판단 가능한 일반적인 국내 주택 매매에 한정한다. 다음은 세액을 임의 계산하지 않는다.

- 비거주자
- 공동명의
- 분양권·조합원입주권, 상속·증여 취득, 임대주택·농어촌주택 등 주택 수 특례
- 같은 과세기간의 다른 부동산·권리 양도
- 여러 거주구간, 수용·해외이주·취학·근무·질병 등 별도 특례
- 2026년 외 양도

계산값에는 감면세액, 예정신고납부세액, 가산세, 분납 등 신고서 전체 항목이 포함되지 않는다.

## 5. 테스트 결과

수정 전 기준선: 13/13 묶음 통과, 손계산 사례 52/52 통과.

안전 패치 후 2026-11-29 최종 결과: 13/13 묶음 통과, 손계산 사례 52/52 통과, 실패 0건.

- 세율·기간·비과세·과세표준·특례·중과 단위 테스트
- 손계산 기대값 52건
- 웹 입력 변환
- 경계값과 무작위 3,000건 불변식
- 공개 승인 게이트·개인정보 정적 검사·Streamlit AppTest

추가로 `python -m compileall -q .`와 `git diff --check`도 통과했다.

## 6. 공개 전 남은 사람 검증

자동 테스트는 입력된 법적 전제와 산술의 일관성을 확인할 뿐 실제 사건의 사실인정과 증빙 적격성을 보증하지 않는다. 공개 전 다음이 필요하다.

1. 세무사가 `VERIFICATION_CHECKLIST.md`의 법령·기산일·실제 신고사례 대조란을 서명한다.
2. 고가주택, 일시적 2주택, 다주택 중과, 토지거래허가 경과조치 실제 신고사례를 최소 1건씩 대조한다.
3. 사용자가 공개를 명시 승인한 뒤에만 `release.json`을 변경한다.
4. 그 전에는 GitHub push, Streamlit 공개 배포, WordPress 메뉴 등록을 실행하지 않는다.
