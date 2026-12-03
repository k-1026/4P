"""목소리 파일 앞뒤의 조용한 부분을 잘라 내고 lengths.json을 다시 쓴다."""
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfiltfilt

d = Path(__file__).resolve().parent.parent / "public" / "voice"
lens = {}
for f in sorted(d.glob("l*.wav")):
    y, sr = sf.read(f)
    # 웅웅(아주 낮은 소리)과 아주 높은 잡음만 걸러 낸다: 80Hz~10kHz (12-02 발음 또렷하게: 7.5kHz로 자르면 ㅅ·ㅊ가 뭉개짐)
    sos = butter(4, [80, min(10000, sr / 2 - 500)], btype="bandpass", fs=sr, output="sos")
    y = sosfiltfilt(sos, y, axis=0)
    # 튀는 점(틱 소리)은 앞뒤 평균으로 메운다
    m1 = y if y.ndim == 1 else y[:, 0]
    jump = np.where(np.abs(np.diff(m1)) > 0.5)[0]  # 진짜 틱만 (12-02: 0.3이면 ㅊ·ㅅ 소리까지 깎임)
    for j in jump:
        if 1 <= j < len(y) - 2:
            y[j + 1] = (y[j] + y[j + 2]) / 2
    # (12-02 뺌) 점프가 몰린 곳을 4kHz 아래로 바꾸던 단계는 ㅊ·ㅅ·ㅉ 같은 센 자음을 뭉개서 "도착"이 "도탁"으로 들렸다. 쓰지 않는다
    # 문장 안의 긴 쉼(0.26초 넘게 조용한 곳)은 0.2초로 줄인다: 복제 목소리가 쉼표마다 오래 쉬어 늘어지는 것 막기 (12-02)
    m2 = y if y.ndim == 1 else y.mean(axis=1)
    w10 = int(sr * 0.01)
    e10 = np.array([np.abs(m2[i:i + w10]).max() for i in range(0, len(m2), w10)])
    quiet = e10 < e10.max() * 0.04
    keep_w, max_w = 20, 26  # 10ms 칸 단위 (남기는 쉼 0.2초)
    cuts, i = [], 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]:
                j += 1
            if i > 0 and j < len(quiet) and j - i > max_w:  # 앞뒤 끝 쉼은 아래에서 따로 자른다
                s0 = (i + keep_w // 2) * w10
                s1 = (j - keep_w // 2) * w10
                cuts.append((s0, s1))
            i = j
        else:
            i += 1
    if cuts:
        parts, prev = [], 0
        for s0, s1 in cuts:
            parts.append(y[prev:s0])
            prev = s1
        parts.append(y[prev:])
        y = np.concatenate(parts, axis=0)
    mono = y if y.ndim == 1 else y.mean(axis=1)
    win = int(sr * 0.02)
    env = np.array([np.abs(mono[i:i + win]).max() for i in range(0, len(mono), win)])
    loud = np.where(env > max(0.02, env.max() * 0.06))[0]
    a = max(0, loud[0] * win - int(sr * 0.04))
    b = min(len(mono), (loud[-1] + 1) * win + int(sr * 0.12))
    y = y[a:b]
    # 잘라 낸 경계에서 틱 소리가 나지 않게 앞 15ms, 뒤 60ms 페이드
    fi, fo = int(sr * 0.015), int(sr * 0.06)
    ramp_in = np.linspace(0, 1, fi); ramp_out = np.linspace(1, 0, fo)
    if y.ndim > 1:
        ramp_in = ramp_in[:, None]; ramp_out = ramp_out[:, None]
    y = y.copy(); y[:fi] *= ramp_in; y[-fo:] *= ramp_out
    peak = np.abs(y).max()
    if peak > 0:
        y = y * (0.8 / peak)  # 줄마다 크기 맞추기
    sf.write(f, y, sr)
    lens[f.stem] = round(len(y) / sr, 3)
    print(f.stem, lens[f.stem])
(d / "lengths.json").write_text(json.dumps(lens, ensure_ascii=False, indent=1), encoding="utf-8")
