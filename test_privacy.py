"""개인정보 점검: 웹 화면 코드가 입력값을 저장·전송·기록하지 않는지 정적으로 확인한다"""

import re
from pathlib import Path

WEB_FILES = ["app.py", "webform.py", "explain.py", "release.py"]
ENGINE_FILES = ["core.py", "inputs.py", "exemption.py", "tax_base.py", "temporary_two.py",
                "merged_household.py", "surcharge.py", "calculator.py"]

# 외부 전송, 저장, 기록에 쓰이는 모듈/호출이 없어야 한다
FORBIDDEN = [r"\bimport\s+(requests|urllib|http|socket|smtplib|sqlite3|shelve|pickle|logging|subprocess)\b",
             r"\bfrom\s+(requests|urllib|http|socket|smtplib|sqlite3|logging)\b",
             r"\bprint\s*\(", r"st\.cache_data", r"st\.cache_resource", r"st\.experimental_user", r"st\.user",
             r"components\.html", r"st\.write_stream", r"unsafe_allow_javascript"]
for name in WEB_FILES + ENGINE_FILES:
    src = Path(name).read_text(encoding="utf-8")
    if name in ("exemption.py", "core.py", "tax_base.py", "calculator.py"):
        src = src.split('if __name__ == "__main__":')[0]   # 콘솔 시연용 print는 웹 실행 경로가 아님
    for pat in FORBIDDEN:
        assert not re.search(pat, src), (name, pat)

# 파일 쓰기 모드로 여는 코드가 없어야 한다 (읽기 전용 open만 허용)
for name in WEB_FILES + ENGINE_FILES:
    src = Path(name).read_text(encoding="utf-8")
    for m in re.finditer(r"open\s*\(([^)]*)\)", src):
        assert not re.search(r"['\"][wax+][b+]?['\"]", m.group(1)), (name, m.group(0))
    assert "write_text" not in src and ".write(" not in src, name

# 화면이 받는 입력 항목에 개인 식별 정보 입력란이 없어야 한다
app = Path("app.py").read_text(encoding="utf-8")
for word in ("이름", "주소", "주민등록", "전화", "이메일", "email", "휴대폰"):
    labels = re.findall(r'(?:text_input|number_input|date_input|radio|selectbox|checkbox)\(\s*["\']([^"\']*)', app)
    assert not any(word in label for label in labels), (word, labels)

# 사용 통계 수집이 꺼져 있어야 한다
cfg = Path(".streamlit/config.toml").read_text(encoding="utf-8")
assert re.search(r"gatherUsageStats\s*=\s*false", cfg)

print("모든 테스트 통과")
