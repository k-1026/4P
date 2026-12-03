"""앞 폴더(간단_실행.py)가 '모두 끝'이면 다음 폴더를 정한 묶음 수만 돌린다. 앞이 막히거나 멈추면 돌리지 않는다.

python -I -u 이어서_간단.py 3_간단 4_이전판정_사진47 1
멈추려면 두 폴더 가운데 하나에 멈춤.txt. 결과는 다음 폴더의 이어서.txt와 진행.txt.
"""
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
BASE = os.path.dirname(os.path.abspath(__file__))
A, B = (os.path.join(BASE, x) for x in sys.argv[1:3])
N = str(int(sys.argv[3]))
LOG = os.path.join(A, "진행.txt")


def say(x):
    x = time.strftime("%H:%M:%S ") + x
    print(x, flush=True)
    with open(os.path.join(B, "이어서.txt"), "a", encoding="utf-8") as f:
        f.write(x + "\n")


def state():
    """'대기'·'끝'·그 밖의 이유"""
    for d in (A, B):
        for x in ("막힘.txt", "멈춤.txt"):
            if os.path.exists(os.path.join(d, x)):
                return f"{x}: {os.path.basename(d)}"
    with open(LOG, encoding="utf-8", errors="replace") as f:
        last = ([x.strip() for x in f if x.strip()] or [""])[-1]
    if last == "모두 끝":
        return "끝"
    if last.endswith("여기서 끝냄"):
        return "앞 묶음이 끝까지 못 감: " + last
    if time.time() - os.path.getmtime(LOG) > 2400:   # 한 묶음은 25분을 넘지 못한다
        return "앞 묶음의 진행 기록이 40분 넘게 없음"
    return "대기"


def busy():
    """다른 Aside 수집 명령이 돌고 있거나, 확인하지 못하면 True. 한 번에 하나만 돌린다."""
    q = "@(Get-CimInstance Win32_Process -Filter \"Name='aside.exe'\" | Where-Object { $_.CommandLine -match 'aside\\S*\\s+exec\\s' }).Count"
    try:
        p = subprocess.run(["powershell", "-NoProfile", "-Command", q], capture_output=True, timeout=60)
        return p.stdout.decode("ascii", "replace").strip() != "0"
    except (OSError, subprocess.SubprocessError):
        return True


if "--busy" in sys.argv:
    print(busy())
    raise SystemExit
say("기다리기 시작")
while (s := state()) == "대기":
    time.sleep(5)
say(s)
if s != "끝":
    raise SystemExit(1)
time.sleep(10)
if busy():
    say("다른 Aside 작업이 있어 시작하지 않음")
    raise SystemExit(1)
p = subprocess.run([sys.executable, "-I", "-u", os.path.join(B, "간단_실행.py"), N], cwd=B, stdin=subprocess.DEVNULL)
say(f"끝남, 종료 값 {p.returncode}")
