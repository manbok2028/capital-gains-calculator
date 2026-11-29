# 양도소득세 계산기 웹 버전 (Streamlit)

기존 파이썬 계산 엔진의 구조를 유지하면서 2026년 시행 법령 검증 결과를 안전 패치로 반영했습니다.
검증 브랜치 `review/safe-patch-v1`은 **시험판**입니다. 세무사 최종 검증과 사용자 승인 전에는 공개하지 않습니다.

## 파일 구성

| 파일 | 역할 |
|---|---|
| `app.py` | 한글 웹 화면 (PC·스마트폰 공용) |
| `webform.py` | 화면 입력값 → 엔진 입력 변환 (Streamlit 없이 시험 가능) |
| `explain.py` | 적용 법령, 예상세액 산출 과정 표, 구간별 세액 표 |
| `release.py`, `release.json` | **공개 승인 게이트** (승인 전에는 접속 코드 없이 열리지 않음) |
| `requirements.txt`, `.streamlit/config.toml` | 배포 설정 (사용 통계 수집 끔) |
| `test_*.py`, `run_all_tests.py` | 검증 (엔진 + 웹) |
| `VERIFICATION_CHECKLIST.md` | 세무사 검증·승인 체크리스트 |

엔진 변경 내용과 법적 근거는 `LEGAL_VERIFICATION_2026.md`를 참고하세요. `main` 브랜치는 변경하지 않았습니다.

## 1. 내 컴퓨터에서 실행 (시험)

```
cd ~/codyssey/capital-gains
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
ALLOW_LOCAL_PREVIEW=1 streamlit run app.py
```

터미널에 나오는 `Local URL`(보통 `http://localhost:8501`)을 Windows 브라우저에서 엽니다.
`ALLOW_LOCAL_PREVIEW=1`은 **내 컴퓨터에서만 쓰는 시험 실행 표시**입니다. 이것이 없으면 승인 전 앱은 열리지 않습니다.

## 2. 검증 실행

```
python3 run_all_tests.py
```

13개 항목이 모두 `PASS`여야 합니다. (화면 동작 시험은 `pip install -r requirements.txt` 후에 실행됩니다.)

## 3. 시험 배포 (비공개, 선택)

Streamlit Community Cloud에서 **공개 저장소로 만든 앱은 공개 앱**이 됩니다. 이 저장소는 Public이므로 아래를 반드시 지키세요.

1. https://share.streamlit.io 에 GitHub 계정으로 로그인합니다.
2. **Create app** → Repository `manbok2028/capital-gains-calculator`, Branch `review/safe-patch-v1`, Main file path `app.py`.
3. **Advanced settings → Secrets**에 접속 코드를 **배포 전에** 넣습니다. (코드 값은 직접 정하세요. 한글도 가능합니다.)
   ```
   preview_code = "여기에-접속-코드"
   ```
4. Python 버전은 3.12를 선택합니다.
5. 배포 후 주소(`https://….streamlit.app`)를 열면 접속 코드 입력 화면이 나와야 합니다. 코드 없이 계산 화면이 열리면 **즉시 앱을 삭제(Delete app)** 하세요.

`release.json`의 `approved`가 `false`인 동안에는 접속 코드가 설정되어 있지 않으면 화면이 열리지 않도록 막혀 있습니다.
시험판 주소를 워드프레스에 넣거나 외부에 알리지 마세요.

## 4. 공개 승인 절차 (모두 끝난 뒤에만)

1. `VERIFICATION_CHECKLIST.md`의 모든 항목을 세무사가 확인하고 서명합니다.
2. 실제 신고 사건 대조 결과가 일치하는지 확인합니다.
3. 사용자(사무소 대표)가 공개를 승인합니다.
4. `release.json`을 수정합니다.
   ```json
   {"approved": true, "approved_by": "성명", "approved_on": "2026-00-00", "note": "..."}
   ```
5. `main`에 병합하고, Streamlit 앱의 Branch를 `main`으로 바꿔 재배포합니다. Secrets의 `preview_code`는 지웁니다.
6. 앱 상단의 "시험판" 경고가 사라졌는지 확인합니다.

## 5. 워드프레스(https://taxcompass.kr/) 연결 (승인 후)

**방법 A: 버튼 링크 (스마트폰에서 가장 안정적)**
페이지에 "양도소득세 계산기 열기" 버튼을 만들고 Streamlit 앱 주소로 연결합니다.

**방법 B: 페이지 안에 삽입 (공개 앱만 가능)**
편집기에서 `사용자 지정 HTML` 블록을 추가하고 아래를 붙여넣습니다. `앱주소`를 실제 주소로 바꾸세요.

```html
<iframe src="https://앱주소.streamlit.app/?embed=true"
        title="양도소득세 계산기"
        style="width:100%; height:1500px; border:0;"
        loading="lazy"></iframe>
```

- 삽입이 안 되거나 스마트폰에서 높이가 어색하면 방법 A를 쓰세요.
- 워드프레스 사용자 지정 HTML 블록은 관리자 권한이 필요할 수 있습니다.
- 페이지에 아래 개인정보 안내를 함께 적어 두세요.

> 입력값은 계산을 위해 Streamlit 호스팅 서버로 전송되지만, 이 앱은 서버 파일이나 데이터베이스에 저장하지 않습니다.
> 이름, 주소, 주민등록번호 등 개인을 식별하는 정보는 입력받지 않습니다.
> 다만 호스팅 서비스(Streamlit)가 접속 기록(IP 주소 등)을 남길 수 있습니다.
> 계산 결과는 참고용이며 신고 전 세무사 확인이 필요합니다.

## 6. 개인정보 처리 방식

- 입력값은 호스팅 서버에서 계산되며 앱 코드가 파일·DB에 저장하거나 제3자 분석 서비스로 보내지 않습니다.
- 이름, 주소, 연락처 입력란이 없습니다.
- `test_privacy.py`가 저장·전송·기록 코드가 없는지 자동으로 점검합니다.
- 호스팅 서비스의 접속 로그는 이 앱이 통제하지 못합니다. 개인정보처리방침에 이 점을 적는 것을 권합니다.

## 7. 법령이 바뀌었을 때

1. `rules_2026.json`(또는 연도별 새 파일)의 수치를 고칩니다.
2. `cases.json`에 새 사건과 **손계산 기대값**을 추가합니다.
3. `python3 run_all_tests.py`로 확인합니다.
4. 체크리스트를 다시 진행한 뒤 `release.json`을 갱신합니다.
