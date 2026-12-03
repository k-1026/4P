"""앞 묶음 폴더가 '모두 끝'이면 다음 폴더를 돌린다. 앞이 막히거나 멈추면 다음도 돌리지 않는다.

python -I -u 이어서_실행.py 1_2인분의심 2_그밖
"""
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
BASE = os.path.dirname(os.path.abspath(__file__))
A, B = (os.path.join(BASE, x) for x in sys.argv[1:3])
LOG = os.path.join(A, "진행.txt")


def state():
    """'대기'·'끝'·그 밖의 이유"""
    for d in (A, B):
        if os.path.exists(os.path.join(d, "막힘.txt")):
            return f"막힘: {os.path.basename(d)}"
        if os.path.exists(os.path.join(d, "멈춤.txt")):
            return f"멈춤: {os.path.basename(d)}"
    with open(LOG, encoding="utf-8", errors="replace") as f:
        last = ([x.strip() for x in f if x.strip()] or [""])[-1]
    if last == "모두 끝":
        return "끝"
    if last == "여기서 끝냄" or "돌리지 않음" in last or "Error" in last:
        return "앞 묶음이 끝까지 못 감: " + last
    if time.time() - os.path.getmtime(LOG) > 2400:   # 한 묶음은 25분을 넘지 못한다
        return "앞 묶음의 진행 기록이 40분 넘게 없음"
    return "대기"


while (s := state()) == "대기":
    time.sleep(5)
print(time.strftime("%H:%M:%S"), s, flush=True)
if s == "끝":
    time.sleep(10)
    with open(os.path.join(B, "진행.txt"), "a", encoding="utf-8") as f:
        p = subprocess.run([sys.executable, "-I", "-u", os.path.join(BASE, "수집_화면만.py"), os.path.basename(B)], cwd=BASE, stdout=f, stderr=subprocess.STDOUT)
    print(time.strftime("%H:%M:%S"), "끝남, 종료 값", p.returncode, flush=True)
