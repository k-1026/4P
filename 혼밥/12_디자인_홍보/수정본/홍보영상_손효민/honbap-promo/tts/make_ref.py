"""삼김이 기준 목소리(복제용 샘플)를 VoiceDesign 으로 만든다. 후보 몇 개를 ref/ 에 저장.
2026-12-02 사용자: v12(차분)보다 조금 더 발랄하게, 목소리는 하나로 통일."""
from pathlib import Path

import sys as _sys
_sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent / "_stubs"))  # 막힌 numba DLL 대신 빈 모듈 (_stubs/numba 설명)
import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

MODEL = r"C:\Users\Green\.qwen-tts\models\VoiceDesign-1.7B"
INSTRUCT = ("A Korean woman in her twenties with a soft, gentle, warm voice, medium-high pitch. "
            "Cheerful and lively with a light, friendly bounce and a smile in the voice, but tender and smooth, "
            "never shrill or shouting. Natural, slightly quick conversational pace, no drawn-out vowels, "
            "not childish, standard Seoul Korean.")
REF_TEXT = "안녕, 나는 삼김이야. 오늘 점심 혼자 뭐 먹을지 고민될 때, 내가 딱 맞는 혼밥집을 찾아 줄게. 같이 가 보자!"

out = Path(__file__).resolve().parent / "ref"
out.mkdir(exist_ok=True)
model = Qwen3TTSModel.from_pretrained(MODEL, device_map="cpu", dtype=torch.float32)
for seed in (11, 12, 13, 14):
    torch.manual_seed(seed)
    np.random.seed(seed)
    wavs, sr = model.generate_voice_design(text=REF_TEXT, language="Korean", instruct=INSTRUCT, max_new_tokens=300,
                                           do_sample=True, temperature=0.7, top_p=0.9)
    sf.write(out / f"ref_s{seed}.wav", wavs[0], sr)
    print(f"ref_s{seed} {len(wavs[0]) / sr:.2f}s", flush=True)
(out / "ref_text.txt").write_text(REF_TEXT, encoding="utf-8")
