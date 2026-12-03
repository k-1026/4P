"""지시문_v2로 시험10곳_v2를 돌린다. 감시·멈춤은 수집_화면만.py의 것을 그대로 쓴다.

python -I -u 시험_실행.py
"""
import csv
import importlib.util
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
D = os.path.dirname(os.path.abspath(__file__))
B = os.path.dirname(D)
X = os.path.join(D, "시험10곳_v2")
FIRST = os.path.join(B, "1_2인분의심")
sys.argv = ["x", os.path.relpath(X, B)]
s = importlib.util.spec_from_file_location("c", os.path.join(B, "수집_화면만.py"))
m = importlib.util.module_from_spec(s)
s.loader.exec_module(m)
with open(os.path.join(D, "지시문_v2.txt"), encoding="utf-8") as f:
    m.HEAD = f.read()
m.RULE = ""   # 안전 규칙은 지시문_v2 안에 있다
assert "[가장 먼저 지킬 것" in m.HEAD and os.path.normcase(m.H) == os.path.normcase(X)


print(time.strftime("%H:%M:%S"), "시험 시작", flush=True)
if os.path.exists(os.path.join(X, "막힘.txt")):
    raise SystemExit("막힘.txt가 있어 돌리지 않음")
with open(os.path.join(X, "대상목록.csv"), encoding="utf-8-sig", newline="") as f:
    items = [[r["수집ID"], r["상호"], r["도로명주소"], r["업종_소분류"]] for r in csv.DictReader(f)]
for n in (0, 1):
    if m.run(n, items[n * 5:n * 5 + 5])[0]:
        raise SystemExit("여기서 끝냄")
    if n == 0:
        time.sleep(10)
print(time.strftime("%H:%M:%S"), "시험 끝", flush=True)
