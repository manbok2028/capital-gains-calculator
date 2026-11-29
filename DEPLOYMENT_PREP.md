# Streamlit Cloud·세금길라잡이 등록 준비

이 문서는 승인 후 실행할 절차만 정리한다. 현재 외부 배포나 WordPress 변경은 하지 않는다.

## 1. GitHub 검증 브랜치

- 원격 저장소: `https://github.com/manbok2028/capital-gains-calculator.git`
- 검증 브랜치: `review/safe-patch-v1`
- 기준 main: `5191a82e56594a67e6dd4625c5f1810bcaf26df6`
- 준비 완료 조건: 전체 테스트 통과, 변경 파일 커밋, `release.json`의 `approved=false` 유지

승인 전에는 push하지 않는다. 검토를 시작할 때 실행할 명령:

```bash
git push -u origin review/safe-patch-v1
```

## 2. Streamlit Community Cloud

공식 문서:

- [앱 배포 절차](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
- [Secrets 관리](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
- [공개 앱 iframe 삽입](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app/embed-your-app)

검증 배포 좌표:

- Repository: `manbok2028/capital-gains-calculator`
- Branch: `review/safe-patch-v1`
- Main file: `app.py`
- Python: 3.12
- Requirements: `streamlit==1.67.0`

공개 승인 전 시험 배포가 필요하면 Secrets에 `preview_code`를 설정한다. Secrets 파일은 Git에 커밋하지 않는다. `release.json`이 false이고 접속 코드가 없으면 앱은 계산 화면을 차단한다.

공개 승인 후에만 다음을 수행한다.

1. 승인 정보를 `release.json`에 기록한다.
2. 승인된 커밋을 main에 병합한다.
3. Community Cloud 배포 소스를 main으로 지정한다.
4. 앱 URL, 모바일 표시, 오류 로그, 개인정보 문구를 확인한다.

## 3. taxcompass.kr WordPress 하위 메뉴

현재 사이트는 Astra 테마를 사용하고 최상위 메뉴에 `양도소득세`가 있으며, 대상 카테고리 URL은 다음과 같다.

- 상위 메뉴: `https://taxcompass.kr/category/capital-gains-tax/`
- 새 하위 메뉴 표시명 제안: `양도소득세 자동계산기`
- 새 페이지 slug 제안: `capital-gains-tax-calculator`

권장 방식은 WordPress 고정 페이지에 안내문과 “계산기 열기” 버튼을 두는 것이다. iframe은 공개 Streamlit 앱에서만 지원되므로 모바일 높이와 접근성을 확인한 뒤 선택한다.

버튼 대상 URL:

```text
https://승인된-앱주소.streamlit.app/
```

iframe을 선택할 때의 승인 후 코드:

```html
<iframe
  src="https://승인된-앱주소.streamlit.app/?embed=true"
  title="2026년 주택 양도소득세 자동계산기"
  style="width:100%; min-height:1600px; border:0;"
  loading="lazy">
</iframe>
```

메뉴 등록 순서:

1. WordPress에서 고정 페이지 `양도소득세 자동계산기` 생성
2. 적용연도 2026년, 자동계산 범위, 상담 전환 사례, 개인정보·면책 문구 표시
3. 외모 → 메뉴에서 기존 `양도소득세` 아래 하위 항목으로 배치
4. PC·모바일에서 메뉴, 계산, 상담 안내, 뒤로가기 동작 확인
5. 캐시 삭제 후 비로그인 창에서 최종 확인

## 4. 승인 게이트

다음 조건이 모두 충족되기 전에는 배포·메뉴 등록 금지:

- `python3 run_all_tests.py` 전체 PASS
- 세무사 실제 신고사례 대조 완료
- `VERIFICATION_CHECKLIST.md` 서명
- 사용자의 명시적 공개 승인
- 공개용 개인정보처리방침 문구 확인
