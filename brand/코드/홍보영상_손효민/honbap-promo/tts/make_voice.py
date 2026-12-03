"""혼밥친구 홍보영상 내레이션 (Qwen3-TTS VoiceDesign, 이 PC CPU에서 만듦).
캐릭터마다 목소리를 다르게 만든다. 같은 캐릭터는 같은 설명·같은 시드를 써서 목소리를 맞춘다.
결과는 tts/raw/ 에 저장하고, 그다음 speed.py → trim.py 를 돌린다.

사용: python make_voice.py                  -> raw 에 없는 줄만
      python make_voice.py l03_weather      -> 그 줄만 다시
      python make_voice.py --all            -> 모든 줄 다시
"""
import argparse
from pathlib import Path

import sys as _sys
_sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent / "_stubs"))  # 막힌 numba DLL 대신 빈 모듈 (_stubs/numba 설명)
import numpy as np
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

# 허깅페이스 캐시는 이 PC에서 바로가기(symlink) 권한이 없어 실패하므로 일반 폴더에 받아 둔 것을 쓴다.
MODEL = r"C:\Users\Green\.qwen-tts\models\VoiceDesign-1.7B"
# 2026-12-02 사용자 요청: 삼김이 한 명이 모든 설명을 한다. 나긋나긋하고 발랄한 여자 목소리 하나로 말투까지 통일.
# 마지막 줄(l12)만 다 같이 말한다: 같은 목소리 설명에 시드만 달리한 여자 목소리 셋을 겹친다.
# 2026-12-02 두 번째: "너무 튄다" → 발랄함을 빼고 차분하고 나긋나긋하게
SAMGIM = ("A Korean woman in her twenties with a soft, calm, tender voice, medium pitch. "
          "Gentle and soothing like talking kindly to a friend, warm and relaxed, quietly smiling. "
          "Even, smooth intonation without sudden jumps in pitch or volume, no shouting, no excited exclamations. "
          "Smooth, flowing delivery at a natural, slightly quick pace; short connected phrases with only brief pauses, "
          "no drawn-out vowels, not slow, not childish, standard Seoul Korean.")
VOICES = {"samgim": SAMGIM, "group_b": SAMGIM, "group_c": SAMGIM}
SEEDS = {"samgim": 11, "group_b": 201, "group_c": 301}
# (파일 이름, 말하는 목소리, 대사)
LINES = [
    ("l01_hook", "samgim", "오늘 점심, 혼자 뭐 먹지?"),
    ("l02_taste", "samgim", "먼저 좋아하는 음식이랑, 별로인 음식을 골라 줘!"),
    ("l02_rank", "samgim", "날씨, 자리, 취향, 가격, 거리! 중요한 순서대로 눌러 봐!"),
    ("l02_start", "samgim", "업종이랑 예산까지 고르고 추천 시작! 그럼 우리가 딱 맞게 추천해 줄게!"),
    ("l03_weather", "samgim", "쌀쌀한 날엔 뜨끈한 국밥이지!"),
    ("l04_dist", "samgim", "걸어서 이 분이면 도착!"),
    ("l05_price", "samgim", "구천 원, 예산 딱 맞아!"),
    ("l06_pick", "samgim", "그래서 오늘의 혼밥 가게는, 이 세 곳!"),
    ("l07_menu", "samgim", "1인분, 1인석 중심! 2인분 메뉴는 쏙 뺐어."),
    ("l08_map", "samgim", "지도에선 내 주변 혼밥집이 한눈에!"),
    ("l09_diary", "samgim", "다녀온 곳은 혼밥일기에! 사진이랑 별점, 혼밥 포인트를 남기고, 공개 범위도 골라."),
    ("l10_feed", "samgim", "다른 혼밥러들 일기도 구경해! 공감, 댓글, 식당 찜까지!"),
    ("l11_my", "samgim", "마이에선 찜한 가게랑 내 레벨을 확인해! 혼밥 기록이 쌓일수록 레벨이 올라가!"),
    ("l12_a", "samgim", "혼밥친구! 홈 화면에 추가해서 앱처럼 써 봐!"),
    ("l12_b", "group_b", "혼밥친구! 홈 화면에 추가해서 앱처럼 써 봐!"),
    ("l12_c", "group_c", "혼밥친구! 홈 화면에 추가해서 앱처럼 써 봐!"),
]

ap = argparse.ArgumentParser()
ap.add_argument("only", nargs="*")
ap.add_argument("--all", action="store_true")
ap.add_argument("--seed", type=int, help="시드를 직접 정한다 (앞부분 튐 등으로 다시 만들 때)")
a = ap.parse_args()

raw = Path(__file__).resolve().parent / "raw"
raw.mkdir(exist_ok=True)
todo = [l for l in LINES if (l[0] in a.only) or (not a.only and (a.all or not (raw / f"{l[0]}.wav").exists()))]
model = Qwen3TTSModel.from_pretrained(MODEL, device_map="cpu", dtype=torch.float32)

for name, who, text in todo:
    syll = sum(1 for ch in text if "가" <= ch <= "힣" or ch.isdigit())
    limit = syll * 0.24 + 1.2  # 이보다 길면 말을 지어냈거나 늘어진 것으로 보고 다시 만든다
    for tryn in range(4):
        seed = (a.seed if a.seed is not None else SEEDS[who]) + tryn
        torch.manual_seed(seed)
        np.random.seed(seed)
        wavs, sr = model.generate_voice_design(
            text=text.replace("!", "."), language="Korean", instruct=VOICES[who], max_new_tokens=150,
            do_sample=True, temperature=0.7, top_p=0.9,
        )
        sec = len(wavs[0]) / sr
        if sec <= limit:
            break
        print(f"  {name} seed {seed}: {sec:.2f}s > {limit:.1f}s, retry", flush=True)
    sf.write(raw / f"{name}.wav", wavs[0], sr)
    print(f"{name} [{who}] seed {seed} {sec:.2f}s {text}", flush=True)
