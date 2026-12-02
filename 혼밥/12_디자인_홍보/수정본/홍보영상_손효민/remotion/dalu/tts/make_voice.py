"""Narration for the Dallu video with Qwen3-TTS (runs locally on CPU)."""
import sys
from pathlib import Path

import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

MODEL = "Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice"
SPEAKER = "Sohee"
LINES = [
    "향긋한 아침, 약령시장이에요.",
    "안녕, 나는 달루!",
    "오늘은 한방화장품을 찾으러 왔어요.",
    "이 향기, 어디에서 오는 걸까?",
    "찾았다!",
    "함께 들어가 볼래요?",
]

out = Path(__file__).resolve().parent.parent / "public" / "voice"
out.mkdir(parents=True, exist_ok=True)
only = {int(a) for a in sys.argv[1:]}
model = Qwen3TTSModel.from_pretrained(MODEL, device_map="cpu", dtype=torch.float32)

for n, text in enumerate(LINES, 1):
    if only and n not in only:
        continue
    torch.manual_seed(100 + n)
    wavs, sr = model.generate_custom_voice(text=text, language="Korean", speaker=SPEAKER, max_new_tokens=240)
    sf.write(out / f"line{n}.wav", wavs[0], sr)
    print(f"line{n} {len(wavs[0]) / sr:.2f}s {text}", flush=True)
