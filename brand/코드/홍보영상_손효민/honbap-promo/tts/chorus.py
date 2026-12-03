"""마지막 합창(l12_*) 세 목소리를 완전히 겹치게 맞춘다. trim.py 다음에 실행.
각 목소리를 '혼밥친구!' / '홈 화면에 ... 써 봐!' 두 덩어리로 나눈 뒤, 덩어리마다 같은 길이로 늘이거나 줄여서
시작·쉼·끝이 똑같이 맞도록 한다. 길이는 세 목소리의 평균에 맞춘다 (ffmpeg atempo, 음 높이 그대로)."""
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

root = Path(__file__).resolve().parent
FFMPEG = root.parent / "node_modules" / "@remotion" / "compositor-win32-x64-msvc" / "ffmpeg.exe"
voice = root.parent / "public" / "voice"
NAMES = ["l12_a", "l12_b", "l12_c"]


def split_point(y, sr):
    """가장 긴 쉼(조용한 구간)의 가운데를 찾아 두 덩어리로 나눈다. 앞 20%~70% 사이에서만 찾는다."""
    win = int(sr * 0.01)
    env = np.array([np.abs(y[i:i + win]).max() for i in range(0, len(y) - win, win)])
    quiet = env < env.max() * 0.08
    lo, hi = int(len(env) * 0.2), int(len(env) * 0.7)
    best, run, start = (0, lo), 0, lo
    for i in range(lo, hi):
        if quiet[i]:
            if run == 0:
                start = i
            run += 1
            if run > best[0]:
                best = (run, start)
        else:
            run = 0
    return (best[1] + best[0] // 2) * win


def stretch(y, sr, target):
    """y 를 target 샘플 길이로 (음 높이 그대로) 바꾼다."""
    rate = len(y) / target
    with tempfile.TemporaryDirectory() as td:
        a, b = Path(td) / "a.wav", Path(td) / "b.wav"
        sf.write(a, y, sr)
        subprocess.run([str(FFMPEG), "-hide_banner", "-v", "error", "-y", "-i", str(a),
                        "-af", f"atempo={rate:.5f}", str(b)], check=True)
        z, _ = sf.read(b)
    z = z[:target]
    return np.pad(z, (0, target - len(z)))


parts = {}
sr = None
for n in NAMES:
    y, sr = sf.read(voice / f"{n}.wav")
    if y.ndim > 1:
        y = y.mean(axis=1)
    p = split_point(y, sr)
    parts[n] = (y[:p], y[p:])
    print(n, "split at", round(p / sr, 2), "s of", round(len(y) / sr, 2))

t1 = int(np.mean([len(parts[n][0]) for n in NAMES]))
t2 = int(np.mean([len(parts[n][1]) for n in NAMES]))
lens = json.loads((voice / "lengths.json").read_text(encoding="utf-8"))
for n in NAMES:
    y = np.concatenate([stretch(parts[n][0], sr, t1), stretch(parts[n][1], sr, t2)])
    y = y * (0.8 / np.abs(y).max())
    sf.write(voice / f"{n}.wav", y, sr)
    lens[n] = round(len(y) / sr, 3)
    print(n, "->", lens[n])
(voice / "lengths.json").write_text(json.dumps(lens, ensure_ascii=False, indent=1), encoding="utf-8")
