"""tts/raw 의 원본 목소리를 음 높이는 그대로 RATE배 빠르게 해서 public/voice 에 쓴다. 그다음 trim.py → chorus.py 실행.
librosa 의 phase vocoder 는 지지직 소리를 내서, 깨끗한 ffmpeg atempo 를 쓴다 (Remotion 에 들어 있는 ffmpeg)."""
import shutil
import subprocess
from pathlib import Path

RATE = 1.08  # 12-02 발음 또렷하게: 1.12배는 자음이 뭉개져서 조금 늦춤 (긴 쉼은 trim.py가 줄임)  # 2026-12-02 사용자 요청: 조금만 빠르게
root = Path(__file__).resolve().parent
FFMPEG = root.parent / "node_modules" / "@remotion" / "compositor-win32-x64-msvc" / "ffmpeg.exe"
out = root.parent / "public" / "voice"
for f in sorted((root / "raw").glob("l*.wav")):
    dst = out / f.name
    if RATE == 1.0:
        shutil.copyfile(f, dst)
    else:
        subprocess.run([str(FFMPEG), "-hide_banner", "-v", "error", "-y", "-i", str(f),
                        "-af", f"atempo={RATE}", "-c:a", "pcm_s16le", str(dst)], check=True)
    print(f.stem, "->", dst.name)
