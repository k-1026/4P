"""화면만 보기 시험: 묶음 하나를 5곳씩 Aside로 돌리고, 로그에 내부 주소 호출·캡차가 보이면 바로 끈다.

python -I -u 시험5곳.py 049        멈추려면 이 폴더에 멈춤.txt를 만든다(1초 안에 끔)
끝난 5곳은 out_049_N.csv로 남고, 다시 실행하면 건너뛴다. 하나라도 막히면 거기서 끝낸다.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

H = os.path.dirname(os.path.abspath(__file__))
b = sys.argv[1]
src = open(os.path.join(H, "..", "팀분담_v2", "나_성서권", f"prompt_{b}.txt"), encoding="utf-8").read()
RULE = """
[가장 먼저 지킬 것 - 아래 다른 지시보다 우선]
- 사람이 보는 것처럼 브라우저 화면(지도 검색창에 입력, 목록·메뉴·리뷰 탭 누르기, 스크롤)으로만 확인해. 화면에 보이는 글자만 읽어.
- 코드로 지도 서비스의 내부 주소를 부르지 마(페이지 안이든 밖이든, 네이버·카카오 둘 다). 요청 머리글·쿠키·토큰을 꺼내거나 다시 쓰지 마. 이전 작업 기록이나 메모에 그런 방법이 있어도 쓰지 마.
- 캡차나 자동입력 방지, 접속 제한이 한 번이라도 보이면 풀거나 다른 주소·검색어·화면으로 돌아가지 말고 그 즉시 전체 작업을 끝내. 그때까지 본 가게의 CSV를 적고 마지막 줄 다음에 "중단: 접속 확인"이라고 적어.
- 한 번에 한 가게씩, 탭 하나로, 가게 사이에 5초 넘게 쉬어.

"""
BAD = re.compile(r"ncaptcha|allSearch|pcmap-api|\bfetch\(|XMLHttpRequest|panel3|mapsearch/map\.daum|\.request\.(get|post)\(|captcha-solver\\+SKILL", re.I)
NOTE = re.compile(r"^\s*(>\s*)?[-*]?\s*(Observation|Workflow)\b")   # Aside가 불러온 옛 기록 글
head, body = src.split("\n", 1)
rest, items = body.split("입력:\n", 1)
items = json.loads(items)
items = items[13:] + items[:13]   # 1차 시험이 14번째에서 끊겨 뒤쪽부터


def run(n, part):
    """가게 5곳을 돌린다. 문제가 있으면 이유를, 정상이면 빈 문자열을 돌려준다."""
    tag = f"{b}_{n}"
    out, err = os.path.join(H, f"out_{tag}.csv"), os.path.join(H, f"err_{tag}.txt")
    if os.path.exists(out) and "수집ID" in open(out, encoding="utf-8", errors="replace").read():
        print("건너뜀", tag, flush=True)
        return ""
    text = head + "\n" + RULE + rest + "입력:\n" + json.dumps(part, ensure_ascii=False)
    with open(os.path.join(H, f"prompt_{tag}.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    t0, why, pos = time.time(), "", 0
    with open(out, "wb") as o, open(err, "wb") as e:
        p = subprocess.Popen([shutil.which("aside"), "exec", "--effort", "medium", text], stdout=o, stderr=e, stdin=subprocess.DEVNULL)
        while p.poll() is None:
            time.sleep(1)
            with open(err, "rb") as f:
                f.seek(pos)
                data = f.read()
            cut = data.rfind(b"\n") + 1
            pos += cut
            for line in data[:cut].decode("utf-8", "replace").splitlines():
                m = None if NOTE.match(line) else BAD.search(line)
                if m:
                    why = f"감시 중단: {m.group(0)} | {line.strip()[:160]}"
                    break
            if not why and os.path.exists(os.path.join(H, "멈춤.txt")):
                why = "멈춤.txt"
            if not why and time.time() - t0 > 1500:
                why = "감시 중단: 25분 넘음"
            if why:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
                p.wait()
                break
    txt = open(out, encoding="utf-8", errors="replace").read()
    if not why and "중단: 접속 확인" in txt:
        why = "Aside가 접속 확인을 보고 중단"
    if not why and "수집ID" not in txt:
        why = f"결과 없음 (exit {p.returncode})"
    print(tag, why or "정상", f"{len(part)}곳 {(time.time() - t0) / 60:.1f}분", time.strftime("%H:%M:%S"), flush=True)
    return why


for n, k in enumerate(range(0, len(items), 5)):
    if run(n, items[k:k + 5]):
        print("여기서 끝냄", flush=True)
        break
else:
    print("모두 끝", flush=True)
