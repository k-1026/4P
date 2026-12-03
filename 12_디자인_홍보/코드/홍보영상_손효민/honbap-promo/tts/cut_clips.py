"""완성 영상을 기능별로 끊는다.
- share/chapters.json : 링크 페이지 목차 버튼용 (초 단위 시작 시각)
- share/clip_*.mp4    : 기능별 짧은 영상 (링크 페이지용)
- video/기능별/*.mp4   : 같은 영상을 한글 이름으로 저장
장면 길이는 Promo.tsx 와 같은 규칙으로 계산한다: max(min, LEAD + ceil(목소리*30) + TAIL).

사용: python cut_clips.py out/honbap_promo_v13.mp4
"""
import json
import math
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FFMPEG = ROOT / "node_modules" / "@remotion" / "compositor-win32-x64-msvc" / "ffmpeg.exe"
SRC = ROOT / sys.argv[1]
FPS, LEAD, TAIL = 30, 4, 6

tsx = (ROOT / "src" / "Promo.tsx").read_text(encoding="utf-8")
scenes = re.findall(r'\{ key: "(\w+)", who: "\w+", text: "[^"]*", min: (\d+) \}', tsx)
chorus = re.search(r"const CHORUS = \[([^\]]*)\]", tsx).group(1)
chorus = re.findall(r'"(\w+)"', chorus)
L = json.loads((ROOT / "public" / "voice" / "lengths.json").read_text(encoding="utf-8"))
start, t = {}, 0
for key, mn in scenes:
    v = max(L[k] for k in chorus) if key == "l12" else L[key]
    d = max(int(mn), LEAD + math.ceil(v * FPS) + TAIL)
    start[key] = (t / FPS, (t + d) / FPS)
    t += d
total = t / FPS + 15 / FPS

CHAPTERS = [("시작", "l01_hook"), ("AI 추천", "l02_taste"), ("1인분 메뉴", "l07_menu"), ("지도", "l08_map"),
            ("혼밥일기 쓰기", "l09_diary"), ("일기 구경", "l10_feed"), ("마이", "l11_my"), ("마무리", "l12")]
(ROOT / "share" / "chapters.json").write_text(json.dumps(
    [{"name": n, "t": round(start[k][0], 2)} for n, k in CHAPTERS], ensure_ascii=False, indent=1), encoding="utf-8")

# (웹 파일 이름, 한글 이름, 첫 장면, 마지막 장면)
CLIPS = [("clip_ai", "1_AI추천", "l02_taste", "l07_menu"), ("clip_map", "2_지도", "l08_map", "l08_map"),
         ("clip_diary", "3_혼밥일기", "l09_diary", "l10_feed"), ("clip_my", "4_마이", "l11_my", "l11_my")]
kdir = ROOT.parent / "기능별"
kdir.mkdir(exist_ok=True)
info = []
for web, kor, a, b in CLIPS:
    s, e = start[a][0], start[b][1]
    dur = e - s
    fo = max(0.0, dur - 0.25)
    out = ROOT / "share" / f"{web}.mp4"
    subprocess.run([str(FFMPEG), "-hide_banner", "-v", "error", "-y", "-ss", f"{s:.3f}", "-i", str(SRC), "-t", f"{dur:.3f}",
                    "-vf", f"fade=t=in:st=0:d=0.2,fade=t=out:st={fo:.3f}:d=0.25",
                    "-af", f"afade=t=in:st=0:d=0.05,afade=t=out:st={fo:.3f}:d=0.25",
                    "-c:v", "libx264", "-crf", "24", "-preset", "slow", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)], check=True)
    (kdir / f"혼밥친구_{kor}.mp4").write_bytes(out.read_bytes())
    info.append({"file": f"{web}.mp4", "name": kor.split("_", 1)[1], "sec": round(dur, 1)})
    print(web, round(s, 2), "->", round(e, 2), f"{out.stat().st_size / 1e6:.1f}MB")
(ROOT / "share" / "clips.json").write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf-8")
print("total", round(total, 2))
