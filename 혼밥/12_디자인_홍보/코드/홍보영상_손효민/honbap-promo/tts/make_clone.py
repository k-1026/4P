"""삼김이 목소리를 하나로 통일: ref/ 의 기준 목소리 하나를 Qwen3-TTS Base 모델로 복제해서 모든 대사를 만든다.
(VoiceDesign 은 줄마다 목소리를 새로 만들어 조금씩 달라짐 → 2026-12-02 사용자 "목소리 통합시켜")
대사 목록은 make_voice.py 의 LINES 를 그대로 쓴다. 결과는 tts/raw/ 에 저장하고, 그다음 speed.py → trim.py → chorus.py.

사용: python make_clone.py            -> 모든 줄
      python make_clone.py l08_map    -> 그 줄만
"""
import ast
import sys
from pathlib import Path

import sys as _sys
_sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent / "_stubs"))  # 막힌 numba DLL 대신 빈 모듈 (_stubs/numba 설명)
import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

HERE = Path(__file__).resolve().parent
MODEL = r"C:\Users\Green\.qwen-tts\models\Base-1.7B"
# 기준 목소리 = v12 영상의 "먼저 좋아하는 음식이랑…" 줄 (2026-12-02 사용자 지정). 이 줄은 원본을 그대로 쓰고 나머지를 이 목소리로 복제
REF = HERE / "raw_v12" / "l02_taste.wav"
REF_TEXT = "먼저 좋아하는 음식이랑, 별로인 음식을 골라 줘."
KEEP = {"l02_taste": REF}  # 다시 만들지 않고 기준 녹음을 그대로 쓰는 줄

# make_voice.py 의 LINES 목록만 읽어 온다 (그 파일을 실행하면 다른 모델을 불러오므로)
tree = ast.parse((HERE / "make_voice.py").read_text(encoding="utf-8"))
LINES = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "LINES")
SEED = {"samgim": 11, "group_b": 201, "group_c": 301}  # 다 같이 말하는 줄은 같은 목소리를 시드만 달리해 세 번

only = sys.argv[1:]
todo = [l for l in LINES if (l[0] in only if only else not (HERE / 'raw_clone' / f'{l[0]}.wav').exists()) and l[0] not in KEEP]
raw = HERE / "raw_clone"  # 세션이 끊겨도 이어서 만들도록 따로 모으고, 이미 만든 줄은 건너뛴다. 다 되면 raw 로 복사
raw.mkdir(exist_ok=True)
for k, src in KEEP.items():
    (raw / f"{k}.wav").write_bytes(src.read_bytes())

model = Qwen3TTSModel.from_pretrained(MODEL, device_map="cpu", dtype=torch.float32)
prompt = model.create_voice_clone_prompt(ref_audio=str(REF), ref_text=REF_TEXT)


def burst(y, sr):
    """50ms 안에 큰 점프가 몰려 있으면 생성 잡음으로 본다."""
    d = np.abs(np.diff(y)); w = int(sr * 0.05)
    return max(int((d[i:i + w] > 0.25).sum()) for i in range(0, len(d) - w, w // 2))


for name, who, text in todo:
    syll = sum(1 for ch in text if "가" <= ch <= "힣" or ch.isdigit())
    limit = syll * 0.24 + 1.2
    best = None
    for tryn in range(5):
        seed = SEED[who] + tryn
        torch.manual_seed(seed)
        np.random.seed(seed)
        wavs, sr = model.generate_voice_clone(text=text, language="Korean", voice_clone_prompt=prompt,
                                              max_new_tokens=200, do_sample=True, temperature=0.7, top_p=0.9)
        y = wavs[0]
        sec, b = len(y) / sr, burst(y, sr)
        ok = sec <= limit and b <= 40
        if best is None or (ok and not best[3]) or (ok == best[3] and sec < best[1]):
            best = (y, sec, seed, ok)
        if ok:
            break
        print(f"  {name} seed {seed}: {sec:.2f}s (limit {limit:.1f}) burst {b}, retry", flush=True)
    y, sec, seed, ok = best
    sf.write(raw / f"{name}.wav", y, sr)
    print(f"{name} seed {seed} {sec:.2f}s {'ok' if ok else 'CHECK'} {text}", flush=True)

# 모든 줄이 다 있으면 raw 로 복사 (speed.py 는 raw 를 읽는다)
if all((raw / f"{n}.wav").exists() for n, _, _ in LINES):
    dst = HERE / "raw"
    dst.mkdir(exist_ok=True)
    for f in dst.glob("*.wav"):
        f.unlink()
    for n, _, _ in LINES:
        (dst / f"{n}.wav").write_bytes((raw / f"{n}.wav").read_bytes())
    print("ALL DONE -> raw", flush=True)
